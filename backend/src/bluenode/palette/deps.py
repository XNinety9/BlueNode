"""A pack's Python dependencies: `requirements.txt` at the root of its repository.

They are installed into the project, never into BlueNode's environment:
`nodes/packs/.deps/<pack>/<tag>/`, where `<tag>` names the interpreter and the platform (compiled packages
only work there; a project copied to another machine gets them installed again). The folder is appended
to `sys.path`, so BlueNode's own packages always win, and the install is resolved with every package
BlueNode and the other packs already have as constraints: one interpreter cannot hold two versions.

Only named packages from the index are accepted (no `-r`, `-e`, options, URLs or paths), and only as
binaries (`--only-binary :all:`): nothing of a package runs while it is installed.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import shutil
import sys
import sysconfig
import tempfile
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

REQUIREMENTS_FILE = "requirements.txt"
DEPS_DIR = ".deps"
MARKER = ".bluenode-deps.json"
INSTALL_TIMEOUT = 300.0  # seconds
EXTRA_ARGS: list[str] = []  # tests: ["--no-index", "--find-links", <folder>]


class DepsError(RuntimeError):
    """The dependencies could not be installed: a missing package, a conflict, no network… (a problem)."""


class DepsUnavailable(RuntimeError):
    """This BlueNode cannot install dependencies: no uv, no pip, or the standalone build (503)."""


def parse_requirements(text: str) -> list[str]:
    """The requirement lines, normalised. ValueError names the first line that is not a named package."""
    out = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip() if not raw.lstrip().startswith("#") else ""
        if not line:
            continue
        error = f"requirements.txt line {n}: only package names with versions are accepted ({raw.strip()!r})"
        if line.startswith("-"):
            raise ValueError(error)
        try:
            req = Requirement(line)
        except InvalidRequirement as exc:
            raise ValueError(error) from exc
        if req.url:
            raise ValueError(error)
        out.append(str(req))
    return out


def requirements_hash(reqs: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted(reqs)).encode()).hexdigest()


def platform_tag() -> str:
    """The interpreter and platform the installed packages are for, e.g. `cpython_313_linux_x86_64`."""
    return re.sub(r"[^a-z0-9_]", "_", f"{sys.implementation.cache_tag}-{sysconfig.get_platform()}".lower())


def deps_root(packs_dir: Path) -> Path:
    return packs_dir / DEPS_DIR


def deps_path(packs_dir: Path, pack: str, tag: str | None = None) -> Path:
    return deps_root(packs_dir) / pack / (tag or platform_tag())


def installed_hash(folder: Path) -> str | None:
    """The hash of the requirements installed in `folder`, or None (nothing installed, or unreadable)."""
    try:
        value = json.loads((folder / MARKER).read_text()).get("hash")
    except (OSError, ValueError, AttributeError):
        return None
    return value if isinstance(value, str) else None


def constraints(extra_dirs: list[Path]) -> str:
    """`name==version` of every package of BlueNode's environment, then of `extra_dirs` (first one wins)."""
    pins: dict[str, str] = {}
    own = [p for p in sys.path if DEPS_DIR not in Path(p).parts]  # BlueNode's environment, not the packs' folders
    sources = [importlib.metadata.distributions(path=own), *(importlib.metadata.distributions(path=[str(d)]) for d in extra_dirs)]
    for dists in sources:
        for dist in dists:
            name = dist.metadata["Name"]
            if name and dist.version:
                pins.setdefault(canonicalize_name(name), dist.version)
    return "".join(f"{name}=={version}\n" for name, version in sorted(pins.items()))


def installer_command(target: Path, req_file: Path, constraints_file: Path) -> list[str]:
    """The install command: uv when it is on the PATH, else this Python's pip."""
    if getattr(sys, "frozen", False):
        raise DepsUnavailable(
            "this standalone BlueNode cannot install a pack's dependencies: use the Docker image or run BlueNode with Python"
        )
    files = ["-c", str(constraints_file), "-r", str(req_file)]
    uv = shutil.which("uv")
    if uv:
        return [uv, "pip", "install", "--target", str(target), "--python", sys.executable, "--only-binary", ":all:", *EXTRA_ARGS, *files]
    if importlib.util.find_spec("pip") is None:
        raise DepsUnavailable("installing a pack's dependencies needs uv or pip on this server")
    return [sys.executable, "-m", "pip", "install", "--target", str(target), "--only-binary=:all:", "--no-input", *EXTRA_ARGS, *files]


async def install(reqs: list[str], target: Path, extra_dirs: list[Path]) -> None:
    """Install `reqs` into `target` (created), resolved against BlueNode's packages and `extra_dirs`."""
    if not reqs:
        return
    with tempfile.TemporaryDirectory(prefix="bluenode-deps-") as tmp:
        req_file, constraints_file = Path(tmp) / "requirements.txt", Path(tmp) / "constraints.txt"
        req_file.write_text("".join(f"{r}\n" for r in reqs))
        constraints_file.write_text(constraints(extra_dirs))
        cmd = installer_command(target, req_file, constraints_file)
        target.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "UV_NO_PROGRESS": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1"}
        proc = await asyncio.create_subprocess_exec(
            *cmd, env=env, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        try:
            _out, err = await asyncio.wait_for(proc.communicate(), INSTALL_TIMEOUT)
        except TimeoutError as exc:
            await _stop(proc)
            raise DepsError(f"the install stopped after {INSTALL_TIMEOUT:g} s") from exc
        except BaseException:  # cancelled (the server stops): never leave the installer running
            await _stop(proc)
            raise
    if proc.returncode != 0:
        lines = [line for line in err.decode(errors="replace").strip().splitlines() if line.strip()]
        raise DepsError("\n".join(lines[-6:]) or "the install failed")
    (target / MARKER).write_text(json.dumps({"hash": requirements_hash(reqs), "requirements": reqs, "tag": platform_tag()}))


async def _stop(proc: asyncio.subprocess.Process) -> None:
    if proc.returncode is None:
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
    await proc.wait()
