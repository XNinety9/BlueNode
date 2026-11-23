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

import hashlib
import importlib.metadata
import json
import re
import sys
import sysconfig
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

REQUIREMENTS_FILE = "requirements.txt"
DEPS_DIR = ".deps"
MARKER = ".bluenode-deps.json"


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
    sources = [importlib.metadata.distributions(), *(importlib.metadata.distributions(path=[str(d)]) for d in extra_dirs)]
    for dists in sources:
        for dist in dists:
            name = dist.metadata["Name"]
            if name and dist.version:
                pins.setdefault(canonicalize_name(name), dist.version)
    return "".join(f"{name}=={version}\n" for name, version in sorted(pins.items()))
