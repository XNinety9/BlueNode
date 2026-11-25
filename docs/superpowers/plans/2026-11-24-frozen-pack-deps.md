# Pack dependencies in the desktop app — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The packaged desktop app (PyInstaller) installs a pack's `requirements.txt` like the Python app does, with a uv binary it ships and a Python that uv downloads the first time one is needed.

**Architecture:** The build puts the uv binary (`_internal/uv/uv[.exe]`) and `bundled-packages.txt` (the `name==version` of every distribution the app really bundles) into the bundle. At run time, frozen only, `palette/deps.py` runs that uv with a Python request pinned to the app's version and architecture, an environment pointing uv at BlueNode's data folder, and the bundled list as constraints. Everything else (preview, start-up install, Retry, update, removal) already goes through `deps.install` and is unchanged.

**Tech Stack:** Python 3.13, PyInstaller spec, uv (`uv` PyPI package at build time), pytest, GitHub Actions (macOS Intel).

**Spec:** `docs/superpowers/specs/2026-11-24-voice-pack-design.md`, section "Part 3 — pack dependencies in the desktop app" (read also Approaches, Spike result, Anti-goals).

Branch: `feature/frozen-pack-deps` (from `develop`, already created).

## Global Constraints

- Not frozen: unchanged (uv on the PATH with `--python sys.executable`, else pip).
- Frozen command: `uv pip install --target <dir> --python <request> --only-binary :all: -c <constraints> -r <requirements>`.
- `<request>` pins version **and architecture**: `cpython-3.13-macos-x86_64-none`, `cpython-3.13-linux-x86_64-gnu`, `cpython-3.13-windows-x86_64-none` (from `sys.version_info` and `platform.machine()`).
- uv environment, frozen: `UV_PYTHON_INSTALL_DIR=<data dir>/uv/python`, `UV_CACHE_DIR=<data dir>/uv/cache`, `UV_PYTHON_DOWNLOADS=automatic`, `UV_NO_CONFIG=1`, `UV_PYTHON_PREFERENCE=system`; `<data dir>` = `bluenode.desktop.data_dir()`.
- musl Linux or an unknown architecture → refused with a plain message.
- Constraints, frozen = `bundled-packages.txt` + the other packs' deps folders (first one wins), never `importlib.metadata` on `sys.path`.
- `bundled-packages.txt`: names canonicalised, only distributions owning a top-level module PyInstaller collected (not pyinstaller, pillow, uv…).
- `INSTALL_TIMEOUT` = 900 s.
- No network on the first install → the pack's usual failure; the message says the first install also downloads Python.
- Anti-goals: a pack's dependency never replaces a bundled package; no network outside a pack install (never at start-up, never for a pack without dependencies); a pack without `requirements.txt` behaves as today.
- Deps folder tag stays `platform_tag()`.
- Messages and README in English (the project's language); the user-facing replies stay in French.

## Review Focus

1. **PyInstaller's `LD_LIBRARY_PATH` leaking into uv and the Python it runs** (Linux onedir): the downloaded Python would load the app's bundled libssl/libz and crash or fail TLS. Expected: uv runs with the user's own `LD_LIBRARY_PATH` (restored from `LD_LIBRARY_PATH_ORIG`, or removed). Test in Task 2.
2. **`bundled-packages.txt` missing or empty in a frozen build** (a build made without the new spec): installing with no constraints would let a pack replace pydantic or numpy. Expected: refused (`DepsUnavailable`), nothing installed. Test in Task 3.
3. **A system Python 3.13 of another architecture** (arm64 Homebrew Python on a Mac running the Intel app): the request pins the architecture so uv cannot pick it. Test in Task 2 (the request always carries the arch).
4. **No network on the very first install**: the error must say Python is downloaded too, otherwise "No interpreter found" puzzles the user. Test in Task 2.
5. **`Application Support` and other paths with spaces** (macOS data dir): the command is a list and the paths go through the environment, never a shell. Test in Task 2 (a data dir with a space ends up verbatim in the env).

---

### Task 1: Check the unknowns before coding (throwaway)

The spec asks to repeat the spike from the frozen app first. What the spike did not prove is the uv side as the app will run it: the request string, `UV_PYTHON_PREFERENCE=system` with no Python on the PATH, and uv run from inside a PyInstaller bundle. This task checks exactly that, in the scratchpad, with no change to the repo. The end-to-end run with the real code (bundled uv, faster-whisper installed and loading in the frozen app) is Task 5.

- [ ] **Step 1:** Build the current spec as is (`cd frontend && npm run build && cd .. && uv run --project backend --extra desktop --with pyinstaller pyinstaller desktop/bluenode.spec --noconfirm`), then copy `$(uv run --with uv python -c 'import uv; print(uv.find_uv_bin())')` to `dist/BlueNode/_internal/uv/uv`.
- [ ] **Step 2:** In a fresh scratch folder `S`, run that uv with `env -i HOME=$HOME PATH=/nonexistent LD_LIBRARY_PATH=$PWD/dist/BlueNode/_internal UV_NO_CONFIG=1 UV_PYTHON_PREFERENCE=system UV_PYTHON_DOWNLOADS=automatic UV_PYTHON_INSTALL_DIR=S/python UV_CACHE_DIR=S/cache` and `pip install --target S/deps --python cpython-3.13-linux-x86_64-gnu --only-binary :all: faster-whisper sounddevice numpy`.
  Expected: uv downloads a CPython 3.13 into `S/python` and installs. If it fails because of `LD_LIBRARY_PATH`, run again without it: that confirms Review Focus 1 (Task 2 handles it either way).
- [ ] **Step 3:** Run the same command a second time. Expected: no download (Python reused), install quick.
- [ ] **Step 4:** With `PATH=/usr/bin:/bin` (system Python of this machine) and an empty `S/python`: expected, uv uses the system 3.13 if `/usr/bin/python3` is 3.13, else downloads. Note which.
- [ ] **Step 5:** Ledger the results (request accepted? `LD_LIBRARY_PATH` harmful?). If the request string is refused by uv, rule on the form uv accepts and carry it into Task 2. No commit.

### Task 2: The frozen installer command (`palette/deps.py`)

**Files:**
- Modify: `backend/src/bluenode/palette/deps.py`
- Test: `backend/tests/palette/test_deps.py`

**Interfaces:**
- Produces:
  - `python_request(system: str = sys.platform, machine: str | None = None, libc: str | None = None, version: tuple[int, int] = sys.version_info[:2]) -> str` — `machine` defaults to `platform.machine()`, `libc` to `platform.libc_ver()[0]`; raises `DepsUnavailable`.
  - `bundled_uv() -> Path` — `Path(sys._MEIPASS) / "uv" / ("uv.exe" if win32 else "uv")`; missing → `DepsUnavailable`.
  - `uv_home() -> Path` — `bluenode.desktop.data_dir() / "uv"` (import inside the function).
  - `installer_env(environ: Mapping[str, str] | None = None) -> dict[str, str]` — the whole environment of the install process (defaults to `os.environ`).
  - `FIND_LINKS_ENV = "BLUENODE_DEPS_FIND_LINKS"` — when set, the command gets `--no-index --find-links <value>` (test hook for the CI smoke test, all installers).
  - `installer_command(...)` keeps its signature; frozen branch below.

- [ ] **Step 1: Write the failing tests** (replace `test_frozen_is_unavailable`)

```python
@pytest.mark.parametrize(("system", "machine", "libc", "want"), [
    ("darwin", "x86_64", "", "cpython-3.13-macos-x86_64-none"),
    ("darwin", "arm64", "", "cpython-3.13-macos-aarch64-none"),
    ("linux", "x86_64", "glibc", "cpython-3.13-linux-x86_64-gnu"),
    ("linux", "aarch64", "glibc", "cpython-3.13-linux-aarch64-gnu"),
    ("win32", "AMD64", "", "cpython-3.13-windows-x86_64-none"),
    ("win32", "ARM64", "", "cpython-3.13-windows-aarch64-none"),
])
def test_python_request(system, machine, libc, want) -> None:
    assert deps.python_request(system, machine, libc, (3, 13)) == want

@pytest.mark.parametrize(("system", "machine", "libc"), [
    ("linux", "x86_64", ""),          # musl
    ("linux", "riscv64", "glibc"),
    ("freebsd14", "amd64", ""),
])
def test_python_request_refused(system, machine, libc) -> None:
    with pytest.raises(deps.DepsUnavailable):
        deps.python_request(system, machine, libc, (3, 13))

def test_frozen_command_uses_bundled_uv(tmp_path, frozen) -> None:
    cmd = deps.installer_command(tmp_path / "t", tmp_path / "r", tmp_path / "c")
    assert cmd[0] == str(frozen / "uv" / ("uv.exe" if sys.platform == "win32" else "uv"))
    assert cmd[1:5] == ["pip", "install", "--target", str(tmp_path / "t")]
    assert cmd[cmd.index("--python") + 1] == deps.python_request()
    assert cmd[-4:] == ["-c", str(tmp_path / "c"), "-r", str(tmp_path / "r")]
    assert "--only-binary" in cmd and sys.executable not in cmd

def test_frozen_without_uv_is_unavailable(tmp_path, frozen) -> None:
    (frozen / "uv").rename(frozen / "gone")
    with pytest.raises(deps.DepsUnavailable):
        deps.installer_command(tmp_path, tmp_path / "r", tmp_path / "c")

def test_frozen_env(tmp_path, frozen, monkeypatch) -> None:
    home = tmp_path / "Application Support" / "BlueNode"
    monkeypatch.setattr("bluenode.desktop.data_dir", lambda: home)
    env = deps.installer_env({"PATH": "/x", "LD_LIBRARY_PATH": "/app/_internal", "LD_LIBRARY_PATH_ORIG": "/mine"})
    assert env["UV_PYTHON_INSTALL_DIR"] == str(home / "uv" / "python")
    assert env["UV_CACHE_DIR"] == str(home / "uv" / "cache")
    assert (env["UV_PYTHON_DOWNLOADS"], env["UV_NO_CONFIG"], env["UV_PYTHON_PREFERENCE"]) == ("automatic", "1", "system")
    assert env["LD_LIBRARY_PATH"] == "/mine" and env["PATH"] == "/x"
    assert "LD_LIBRARY_PATH" not in deps.installer_env({"LD_LIBRARY_PATH": "/app/_internal"})

def test_env_not_frozen_has_no_uv_settings() -> None:
    env = deps.installer_env({"PATH": "/x", "LD_LIBRARY_PATH": "/keep"})
    assert not any(k.startswith("UV_PYTHON") for k in env) and env["LD_LIBRARY_PATH"] == "/keep"
    assert env["UV_NO_PROGRESS"] == "1"

def test_find_links_hook(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(deps.shutil, "which", lambda _name: "/usr/bin/uv")
    monkeypatch.setenv(deps.FIND_LINKS_ENV, str(tmp_path / "wheels"))
    cmd = deps.installer_command(tmp_path / "t", tmp_path / "r", tmp_path / "c")
    i = cmd.index("--find-links")
    assert cmd[i + 1] == str(tmp_path / "wheels") and "--no-index" in cmd

@pytest.mark.skipif(sys.platform == "win32", reason="shell script as fake uv")
async def test_first_install_failure_mentions_python_download(tmp_path, frozen) -> None:
    fail_like_uv(frozen / "uv" / "uv")  # no Python installed yet under uv_home()
    with pytest.raises(deps.DepsError, match="downloads Python"):
        await deps.install(["demo-dep"], tmp_path / "t", [])

@pytest.mark.skipif(sys.platform == "win32", reason="shell script as fake uv")
async def test_later_failure_does_not_mention_python(tmp_path, frozen) -> None:
    fail_like_uv(frozen / "uv" / "uv")
    (tmp_path / "data" / "uv" / "python" / "cpython-3.13").mkdir(parents=True)  # already downloaded once
    with pytest.raises(deps.DepsError) as err:
        await deps.install(["demo-dep"], tmp_path / "t", [])
    assert "downloads Python" not in str(err.value)

def test_timeout_is_900() -> None:
    assert deps.INSTALL_TIMEOUT == 900.0
```

The `frozen` fixture (in the test file): sets `sys.frozen = True` and `sys._MEIPASS = tmp_path / "meipass"` (`raising=False`), creates `meipass/uv/uv[.exe]` as an executable file, writes a `meipass/bundled-packages.txt` with one pin (Task 3 reads it), points `bluenode.desktop.data_dir` at `tmp_path / "data"`, and returns the meipass path. `fail_like_uv(path)` (test helper) writes a `#!/bin/sh` script there printing `error: No interpreter found for Python 3.13` to stderr and exiting 2, mode 0o755.

- [ ] **Step 2: Run, watch them fail**

Run: `cd backend && uv run pytest tests/palette/test_deps.py -q`
Expected: FAIL (`python_request`, `installer_env`, `FIND_LINKS_ENV` not defined; frozen still refused).

- [ ] **Step 3: Implement in `deps.py`**
  - `python_request`: os from `{"darwin": "macos", "linux": "linux", "win32": "windows"}`; arch from `{"x86_64": "x86_64", "amd64": "x86_64", "arm64": "aarch64", "aarch64": "aarch64"}` on `machine.lower()`; libc `gnu` on Linux only when `libc == "glibc"`, else `none`. Refusals say what is supported, e.g. "installing a pack's dependencies in the desktop app needs glibc Linux (musl is not supported)".
  - `installer_command`: frozen → `[str(bundled_uv()), "pip", "install", "--target", t, "--python", python_request(), "--only-binary", ":all:", *EXTRA_ARGS, *find_links, *files]`; the uv and pip branches also get `*find_links`.
  - `installer_env`: start from `environ`, add `UV_NO_PROGRESS=1`, `PIP_DISABLE_PIP_VERSION_CHECK=1`; frozen only: the five `UV_*` settings, and `LD_LIBRARY_PATH` restored from `LD_LIBRARY_PATH_ORIG` (PyInstaller's saved copy) or removed when there is none.
  - `install`: uses `installer_env()`; before running, frozen and `uv_home() / "python"` empty or missing → remember it is the first install; on failure, append `"\n(the first install also downloads Python, which needs the network)"` to the `DepsError` message.
  - `INSTALL_TIMEOUT = 900.0`; update the module docstring (the desktop app's way).
  - Delete the old frozen refusal.

- [ ] **Step 4: Run the deps tests, then the palette tests**

Run: `cd backend && uv run pytest tests/palette -q`
Expected: all pass (the non-frozen tests unchanged).

- [ ] **Step 5: Commit**

```bash
git add backend/src/bluenode/palette/deps.py backend/tests/palette/test_deps.py
git commit -m "Deps: the desktop app installs with its own uv and a Python pinned to its version and architecture"
```

### Task 3: Constraints from the bundled list

**Files:**
- Modify: `backend/src/bluenode/palette/deps.py`
- Test: `backend/tests/palette/test_deps.py`

**Interfaces:**
- Consumes: the `frozen` fixture of Task 2.
- Produces:
  - `BUNDLED_FILE = "bundled-packages.txt"`
  - `bundled_pins(modules: Iterable[str], owners: Mapping[str, list[str]] | None = None, version: Callable[[str], str] = importlib.metadata.version) -> str` — build time: `name==version\n` lines, canonical names, sorted, unique, for the distributions owning the top-level name of each module (`owners` defaults to `importlib.metadata.packages_distributions()`); a module no distribution owns is skipped.
  - `constraints(extra_dirs)` keeps its signature; frozen → pins from `Path(sys._MEIPASS) / BUNDLED_FILE` instead of `importlib.metadata` on `sys.path`.

- [ ] **Step 1: Write the failing tests**

```python
def test_bundled_pins_only_collected_distributions() -> None:
    owners = {"pydantic": ["pydantic"], "pydantic_core": ["pydantic-core"], "yaml": ["PyYAML"], "PyInstaller": ["pyinstaller"]}
    versions = {"pydantic": "2.9.0", "pydantic-core": "2.23.0", "PyYAML": "6.0.2", "pyinstaller": "6.0"}
    text = deps.bundled_pins(["pydantic.main", "pydantic", "pydantic_core._pydantic_core", "yaml", "launcher"], owners, versions.__getitem__)
    assert text == "pydantic==2.9.0\npydantic-core==2.23.0\npyyaml==6.0.2\n"

def test_frozen_constraints_from_bundled_list(tmp_path, frozen) -> None:
    (frozen / "bundled-packages.txt").write_text("numpy==2.1.0\npydantic==2.9.0\n")
    other = tmp_path / "other"; make_dist_info(other, "numpy", "1.0"); make_dist_info(other, "demo-dep", "1.2")
    assert deps.constraints([other]) == "demo-dep==1.2\nnumpy==2.1.0\npydantic==2.9.0\n"

def test_frozen_constraints_ignore_sys_path(tmp_path, frozen) -> None:
    assert "pytest" not in deps.constraints([])  # pytest is on sys.path, not in the bundled list

@pytest.mark.parametrize("content", [None, ""])
def test_frozen_without_bundled_list_is_unavailable(tmp_path, frozen, content) -> None:
    f = frozen / "bundled-packages.txt"
    f.unlink() if content is None else f.write_text(content)
    with pytest.raises(deps.DepsUnavailable):
        deps.constraints([])
```

- [ ] **Step 2: Run, watch them fail**

Run: `cd backend && uv run pytest tests/palette/test_deps.py -q -k "bundled or frozen_constraints"`
Expected: FAIL (`bundled_pins` not defined; frozen constraints read `sys.path`).

- [ ] **Step 3: Implement** `bundled_pins`, and split `constraints` so the first source is `_bundled()` (frozen: parsed `name==version` lines of the file, missing/empty → `DepsUnavailable("this desktop build does not list the packages it bundles: rebuild it")`) or the current `importlib.metadata` over BlueNode's `sys.path` (not frozen). Then the extra dirs, first one wins, as today.

- [ ] **Step 4: Run the backend suite**

Run: `cd backend && uv run pytest -q -x 2>&1 | tail -3`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add backend/src/bluenode/palette/deps.py backend/tests/palette/test_deps.py
git commit -m "Deps: the desktop app's constraints are the packages it bundles, listed at build time"
```

### Task 4: The build and the CI smoke test

**Files:**
- Modify: `desktop/bluenode.spec`
- Modify: `.github/workflows/desktop.yml`

**Interfaces:**
- Consumes: `deps.bundled_pins`, `deps.BUNDLED_FILE` (Task 3), `deps.FIND_LINKS_ENV` (Task 2), the bundle layout `_MEIPASS/uv/uv[.exe]` and `_MEIPASS/bundled-packages.txt`.

- [ ] **Step 1: The spec.** After `a = Analysis(...)` and the `wanted()` filtering, before `PYZ`:
  - `from uv import find_uv_bin` — `ImportError` → `SystemExit("add --with uv to the build command: the app ships uv to install packs' dependencies")`.
  - `a.binaries += [("uv/uv.exe" if win32 else "uv/uv", find_uv_bin(), "BINARY")]` (binaries, not datas: kept executable and signed with the app on macOS).
  - Modules collected = names of `a.pure` + for each `a.binaries` entry of type `EXTENSION`, the first path part of its destination, cut at the first `.`. Write `bundled_pins(modules)` to `Path(workpath) / "bundled-packages.txt"`; `a.datas += [("bundled-packages.txt", <that path>, "DATA")]`; print the number of pins.
  - Build command in the header comment: add `--with uv`.

- [ ] **Step 2: Build locally and look**

Run: `uv run --project backend --extra desktop --with pyinstaller --with uv pyinstaller desktop/bluenode.spec --noconfirm && ls -l dist/BlueNode/_internal/uv/ && wc -l dist/BlueNode/_internal/bundled-packages.txt && grep -iE "^(pydantic|fastapi|uvicorn|pyinstaller|uv|pillow)==" dist/BlueNode/_internal/bundled-packages.txt`
Expected: `uv` executable; a few dozen pins; pydantic, fastapi, uvicorn listed; pyinstaller, uv, pillow absent. Without `--with uv`: the build stops with the message.

- [ ] **Step 3: CI.** In `desktop.yml`:
  - build command: add `--with uv`;
  - an `actions/cache` step for `~/Library/Application Support/BlueNode/uv/cache`, key `uv-cache-${{ runner.os }}-3.13` (uv's download cache kept between runs; the Python install itself is not cached, so the download stays part of the test);
  - a step "Smoke test (a pack's dependency installed by the app)" after the existing smoke test: build a pure-Python wheel `bluenode_smoke_dep-1.0-py3-none-any.whl` with `python3` and `zipfile` (same layout as `build_wheel` in `backend/tests/palette/conftest.py`) into `$RUNNER_TEMP/wheels`; a project `$RUNNER_TEMP/smoke` with `nodes/packs/smoke/requirements.txt` = `bluenode-smoke-dep==1.0`, `nodes/packs/smoke/smoke.py` = a node of type `smoke-node` that does `import bluenode_smoke_dep` (same shape as `node_using` in `backend/tests/palette/test_git_deps.py`), and `flows/main.yaml` using it; start the app with `env PATH=/usr/bin:/bin BLUENODE_DEPS_FIND_LINKS=$RUNNER_TEMP/wheels "$BIN" "$RUNNER_TEMP/smoke"` (macOS's `/usr/bin/python3` is not 3.13, so uv downloads one); poll `/api/node-types` up to 300 s for `smoke-node`; on failure print `/api/palette/packs` and the log; then stop the app as the first smoke test does.

- [ ] **Step 4: Check the workflow parses**

Run: `uv run --with pyyaml python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/desktop.yml'))" && echo ok`
Expected: `ok`. (The run itself happens on GitHub: Task 6.)

- [ ] **Step 5: Commit**

```bash
git add desktop/bluenode.spec .github/workflows/desktop.yml
git commit -m "Desktop build: ships uv and the list of its packages; CI installs a pack's dependency from the app"
```

### Task 5: End to end from the frozen app on this machine, and the docs

**Files:**
- Modify: `README.md` (the "A pack's Python dependencies" paragraph, ~line 230)

- [ ] **Step 1: The spike again, from the real app.** With the build of Task 4: a project in the scratchpad with `bluenode-voice` cloned into `nodes/packs/voice`; start `env -i HOME=$HOME DISPLAY=$DISPLAY WAYLAND_DISPLAY=$WAYLAND_DISPLAY XDG_RUNTIME_DIR=$XDG_RUNTIME_DIR XDG_DATA_HOME=<scratch>/data PATH=/nonexistent dist/BlueNode/BlueNode <project>` (no Python reachable, data in the scratchpad).
  Expected: `<scratch>/data/bluenode/uv/python` gets a CPython 3.13; `/api/palette/packs` shows `voice` without error; `/api/node-types` lists the four voice types; a Speech to text node transcribes a WAV (Whisper `tiny`) in a flow made through the API. Restart the app: no download, nothing reinstalled. Ledger the result.
- [ ] **Step 2: No network on first install.** Same with an empty data folder and `unshare -rn` (or the network off): the pack shows `failed` with the message about the Python download; Retry works once the network is back.
- [ ] **Step 3: README.** Replace "the standalone desktop build cannot install them" by: the desktop app ships uv and, the first time a pack needs dependencies, downloads a Python 3.13 into its data folder (≈ 30 MB, needs the network once; a matching Python of the machine is used instead when there is one). Add the known limit: PyInstaller bundles only the parts of a package the app imports; a pack's dependency pinned to a bundled package gets the bundled copy, and a pack using a part of it the app never imports fails with an ImportError — run BlueNode with Python or Docker for such a pack. musl Linux is not supported by the desktop app.
- [ ] **Step 4: Commit**

```bash
git add README.md
git commit -m "README: the desktop app installs packs' dependencies"
```

### Task 6: The CI run

- [ ] **Step 1:** With the user's go (pushes the branch): `git push -u origin feature/frozen-pack-deps && gh workflow run desktop.yml --ref feature/frozen-pack-deps`, then watch it (`gh run watch`).
  Expected: build, both smoke tests and packaging green. A failure is debugged on the branch (systematic-debugging), never by loosening the test.
- [ ] **Step 2:** Tell the user the artifact is ready for the by-hand test of the spec (build or download the app, install `bluenode-voice` from Manage palette, run the example flow).
