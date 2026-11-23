# Pack dependencies Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a git pack can declare Python dependencies (`requirements.txt`) and ship one shared Python package; BlueNode shows them in the preview, installs them into the project, puts them on the path, reinstalls them for a new machine, and gives nodes a data folder.

**Architecture:** a new `palette/deps.py` owns requirements parsing, the platform tag, constraints and the installer call (uv, else pip). `Studio` owns the import paths of each pack (its root when it has a package, its deps folder) and passes them to the worker. `palette/git.py` folds dependencies into preview / install / update / remove. `server.py` installs missing dependencies in the background at start-up and redeploys. `Node.data_dir()` goes through the runtime.

**Tech Stack:** Python 3.13, FastAPI, asyncio subprocesses, `packaging` (requirements), uv / pip, Svelte 5 + vitest.

**Spec:** `docs/superpowers/specs/2026-11-23-apple-home-design.md` (Part 0).

## Global Constraints

- Dependencies go to `nodes/packs/.deps/<pack>/<tag>/`; `<tag>` = `f"{sys.implementation.cache_tag}-{sysconfig.get_platform()}"` with every char not in `[a-z0-9_]` replaced by `_` (e.g. `cpython_313_linux_x86_64`).
- `nodes/packs/.deps/` is added to the project's `.gitignore`.
- Installer: `uv pip install --target <dir> --python <sys.executable> --only-binary :all: -c <constraints> -r <requirements>`; fallback `sys.executable -m pip install --target <dir> --only-binary=:all: -c … -r …`; frozen app (`getattr(sys, "frozen", False)`) or neither available → refused with a plain message. Timeout 300 s, argument list, never a shell, stdin closed.
- Accepted requirement lines: a named package with optional extras, version specifiers and marker (`packaging.requirements.Requirement`); blank lines and `#` comments allowed; everything else (`-r`, `-e`, `--…`, URLs `name @ url`, paths) refused, naming the line.
- Constraints: every distribution of BlueNode's environment (`importlib.metadata.distributions()`) and of the other packs' deps folders (for this tag), as `name==version`.
- Deps folders are **appended** to `sys.path`; BlueNode's packages always win.
- A pack may hold at most one package: a root folder with `__init__.py`, name matching `^[a-z][a-z0-9_]{0,40}$`, not already importable (`importlib.util.find_spec(name) is None`, unless it is this pack's own); no symbolic link anywhere in the commit tree.
- Errors keep the palette's codes: 400 bad input, 409 conflict / stale, 422 validation (a deps install failure in a preview is a *problem*, not an HTTP error), 503 installer missing.
- `packaging>=24` becomes a direct dependency in `backend/pyproject.toml`.

## Review Focus

- A requirement already satisfied by BlueNode (e.g. `websockets`) must install fine and leave BlueNode's copy in use (constraint pins the same version; folder appended).
- No network at start-up on a new machine: the pack stays "failed — <reason>", flows using it show unknown type, nothing crashes, Retry works later.
- A pack without `requirements.txt` behaves exactly as today (no `.deps`, no installer needed, no uv/pip required).
- An update whose `requirements.txt` is unchanged must not run the installer nor ask for a restart.
- Remove of a pack whose deps failed to install (no folder) must not error.

Each of these has a test in the task that owns the code (marked *RF*).

---

### Task 1: requirements, tag, constraints (`palette/deps.py`, pure part)

**Files:**
- Create: `backend/src/bluenode/palette/deps.py`
- Modify: `backend/pyproject.toml` (add `packaging>=24`), `backend/uv.lock` (`uv lock`)
- Test: `backend/tests/palette/test_deps.py`

**Interfaces:**
- Produces:
  - `class DepsError(RuntimeError)` (install failed: 422 / problem), `class DepsUnavailable(RuntimeError)` (no installer: 503)
  - `REQUIREMENTS_FILE = "requirements.txt"`, `DEPS_DIR = ".deps"`, `MARKER = ".bluenode-deps.json"`
  - `parse_requirements(text: str) -> list[str]` — normalised lines (`str(Requirement(line))`); `ValueError("requirements.txt line N: …")` on a refused line
  - `requirements_hash(reqs: list[str]) -> str` — sha256 hex of the sorted lines joined by `\n`
  - `platform_tag() -> str`
  - `deps_root(packs_dir: Path) -> Path` (= `packs_dir / DEPS_DIR`), `deps_path(packs_dir: Path, pack: str, tag: str | None = None) -> Path`
  - `installed_hash(folder: Path) -> str | None` (reads MARKER; None if missing / unreadable)
  - `constraints(extra_dirs: list[Path]) -> str` — `name==version` lines, sorted, names normalised (`packaging.utils.canonicalize_name`), first seen wins

- [ ] **Step 1: Write the failing tests**

```python
def test_parse_accepts_names_specifiers_extras_markers():
    text = "# deps\nHAP-python>=4.9,<5\n\nzeroconf[async] ; python_version >= '3.12'\n"
    assert parse_requirements(text) == ["HAP-python<5,>=4.9", 'zeroconf[async]; python_version >= "3.12"']

@pytest.mark.parametrize("line", ["-r other.txt", "-e .", "--index-url https://x", "pkg @ https://x/p.whl", "./local", "not a req!"])
def test_parse_refuses(line):
    with pytest.raises(ValueError, match="line 2"):
        parse_requirements(f"ok-pkg\n{line}\n")

def test_hash_ignores_order():
    assert requirements_hash(["a", "b"]) == requirements_hash(["b", "a"]) != requirements_hash(["a"])

def test_platform_tag_shape():
    assert re.fullmatch(r"[a-z0-9_]+", platform_tag())
    assert platform_tag().startswith(sys.implementation.cache_tag.replace("-", "_"))

def test_constraints_pin_bluenode_env_and_other_packs(tmp_path):
    other = tmp_path / "other"
    make_dist_info(other, "demo-dep", "1.2.0")   # helper: writes demo_dep-1.2.0.dist-info/METADATA
    text = constraints([other])
    assert "pydantic==" in text and "demo-dep==1.2.0" in text
```

- [ ] **Step 2: Run** `cd backend && uv run pytest tests/palette/test_deps.py -v` — Expected: FAIL (module missing).
- [ ] **Step 3: Implement** the interface above in `deps.py`; `constraints` reads `importlib.metadata.distributions()` then `distributions(path=[str(d)])` per dir.
- [ ] **Step 4: Run** the same command — Expected: PASS.
- [ ] **Step 5: Commit** — `git commit -m "Palette: requirements of a pack (parse, hash, platform tag, constraints)"`

### Task 2: the installer call

**Files:**
- Modify: `backend/src/bluenode/palette/deps.py`
- Test: `backend/tests/palette/test_deps.py`, fixture in `backend/tests/palette/conftest.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `INSTALL_TIMEOUT = 300.0`; `EXTRA_ARGS: list[str] = []` (tests set `["--no-index", "--find-links", <dir>]`)
  - `installer_command(target: Path, req_file: Path, constraints_file: Path) -> list[str]` — the uv command if `shutil.which("uv")`, else pip; `DepsUnavailable` when frozen or `pip` is not importable (`importlib.util.find_spec("pip") is None`)
  - `async install(reqs: list[str], target: Path, extra_dirs: list[Path]) -> None` — writes requirements and constraints to temp files, runs the command (env `UV_NO_PROGRESS=1`, `PIP_DISABLE_PIP_VERSION_CHECK=1`), kills on timeout or cancel (as `git.py`'s `_stop`), `DepsError` with the last 6 stderr lines on failure, writes MARKER `{"hash", "requirements", "tag"}` on success. Empty `reqs` → creates nothing, returns.
- Fixture `wheelhouse(tmp_path) -> Path` in conftest: builds `demo_dep-1.0-py3-none-any.whl` and `demo_dep-2.0-…whl` by hand with `zipfile` (`demo_dep/__init__.py` holding `VERSION = "1.0"`, `.dist-info/METADATA`, `WHEEL`, `RECORD`), and monkeypatches `deps.EXTRA_ARGS`.

- [ ] **Step 1: Write the failing tests**

```python
async def test_install_into_target(tmp_path, wheelhouse):
    target = tmp_path / "t"
    await deps.install(["demo-dep==1.0"], target, [])
    assert (target / "demo_dep" / "__init__.py").exists()
    assert deps.installed_hash(target) == deps.requirements_hash(["demo-dep==1.0"])

async def test_install_unknown_package_is_deps_error(tmp_path, wheelhouse):
    with pytest.raises(deps.DepsError):
        await deps.install(["no-such-package-xyz"], tmp_path / "t", [])

async def test_conflict_with_constraints_is_deps_error(tmp_path, wheelhouse):
    other = tmp_path / "other"; make_dist_info(other, "demo-dep", "1.0")
    with pytest.raises(deps.DepsError):
        await deps.install(["demo-dep==2.0"], tmp_path / "t", [other])

async def test_pip_fallback_when_uv_missing(tmp_path, wheelhouse, monkeypatch):
    monkeypatch.setattr(deps.shutil, "which", lambda _: None)
    assert deps.installer_command(tmp_path, tmp_path / "r", tmp_path / "c")[:3] == [sys.executable, "-m", "pip"]
    # the real run only if pip is importable in the test env
    if importlib.util.find_spec("pip"):
        await deps.install(["demo-dep==1.0"], tmp_path / "t", [])

def test_no_installer_is_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(deps.shutil, "which", lambda _: None)
    monkeypatch.setattr(deps.importlib.util, "find_spec", lambda _: None)
    with pytest.raises(deps.DepsUnavailable, match="uv or pip"):
        deps.installer_command(tmp_path, tmp_path / "r", tmp_path / "c")

def test_frozen_is_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    with pytest.raises(deps.DepsUnavailable, match="standalone"):
        deps.installer_command(tmp_path, tmp_path / "r", tmp_path / "c")
```

- [ ] **Step 2: Run** `uv run pytest tests/palette/test_deps.py -v` — Expected: the new tests FAIL.
- [ ] **Step 3: Implement** `installer_command` and `install`. Messages: `"this standalone BlueNode cannot install a pack's dependencies: use the Docker image or run BlueNode with Python"`, `"installing a pack's dependencies needs uv or pip on this server"`.
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** — `"Palette: install a pack's requirements into a folder (uv, else pip; binaries only)"`

### Task 3: import paths of packs (Studio and worker)

**Files:**
- Modify: `backend/src/bluenode/studio/service.py`, `backend/src/bluenode/studio/worker.py`
- Test: `backend/tests/palette/test_studio_packs.py`

**Interfaces:**
- Consumes: `deps.deps_path`, `deps.platform_tag`, `deps.installed_hash`, `deps.parse_requirements` (Task 1).
- Produces:
  - worker requests accept `"paths": list[str]`, appended to `sys.path` (if absent) before loading the code — for `describe` and `run`
  - `pack_package(root: Path) -> str | None` (module function in `service.py`): the pack's package folder name per the Global Constraints, `ValueError` when there are two or the name is importable elsewhere
  - `Studio.pack_paths(pack: str, root: Path | None = None) -> list[Path]` — `[root]` if it has a package, plus the pack's deps folder for this tag if its MARKER exists; `root` defaults to `pack_path(pack)`
  - `Studio.extra_paths() -> list[str]` — every installed pack's `pack_paths`, deduplicated, in pack order
  - `Studio.validate(name, code, key=None, paths: list[str] | None = None)` — sends `paths` (default `extra_paths()`) to the worker; `Studio.run` sends `extra_paths()`
  - `Studio.load_pack` appends the pack's paths to `sys.path` before loading its files
  - `Studio.pack_requirements(pack: str) -> list[str]` — parsed `requirements.txt` of the pack's folder (`[]` if none)
  - `Studio.deps_state: dict[str, dict]` — `pack -> {"state": "none" | "installed" | "installing" | "failed" | "restart", "error": str | None}`
  - `load_packs()`: a pack whose requirements are not installed for this tag (missing MARKER or hash differs) is **not** loaded; its state is `"installing"` and `self.problems[f"packs/{pack}/{stem}"]` holds one `"installing dependencies…"` warning per file

- [ ] **Step 1: Write the failing tests**

```python
async def test_pack_package_is_importable_from_its_files(studio, tmp_path):
    root = make_pack(studio, "demo", {"demo_lib/__init__.py": "X = 41\n",
                                       "uses_lib.py": node_using("from demo_lib import X")})
    studio.load_packs()
    assert studio.registry.get("uses-lib") is not None
    assert (await studio.validate("uses_lib", (root / "uses_lib.py").read_text(), key="packs/demo/uses_lib"))["ok"]

def test_two_packages_or_shadowing_name_refused(tmp_path):
    (tmp_path / "a").mkdir(); (tmp_path / "a/__init__.py").touch()
    (tmp_path / "b").mkdir(); (tmp_path / "b/__init__.py").touch()
    with pytest.raises(ValueError, match="one package"):
        pack_package(tmp_path)
    shadow = tmp_path / "s"; (shadow / "json").mkdir(parents=True); (shadow / "json/__init__.py").touch()
    with pytest.raises(ValueError, match="json"):
        pack_package(shadow)

def test_pack_with_missing_deps_waits(studio):
    make_pack(studio, "demo", {"requirements.txt": "demo-dep==1.0\n", "n.py": node("n")})
    studio.load_packs()
    assert studio.registry.get("n") is None
    assert studio.deps_state["demo"]["state"] == "installing"

def test_pack_without_requirements_unchanged(studio):  # RF
    make_pack(studio, "demo", {"n.py": node("n")})
    studio.load_packs()
    assert studio.registry.get("n") is not None and studio.deps_state["demo"]["state"] == "none"
    assert not (studio.packs_dir / ".deps").exists()

def test_deps_folder_on_path_after_load(studio, installed_demo_dep):  # fixture: MARKER + demo_dep in deps_path
    make_pack(studio, "demo", {"requirements.txt": "demo-dep==1.0\n", "n.py": node_using("import demo_dep")})
    studio.load_packs()
    assert str(deps.deps_path(studio.packs_dir, "demo")) in sys.path
    assert sys.path.index(str(deps.deps_path(studio.packs_dir, "demo"))) > sys.path.index(site_packages())
```

- [ ] **Step 2: Run** `uv run pytest tests/palette/test_studio_packs.py -v` — Expected: new tests FAIL.
- [ ] **Step 3: Implement** the interface; tests clean the `sys.path` entries they add (fixture).
- [ ] **Step 4: Run** — Expected: PASS, and the whole `tests/palette` and `tests/studio` still pass.
- [ ] **Step 5: Commit** — `"Studio: a pack's package and dependencies are on the import path (server and worker)"`

### Task 4: dependencies in install, update and remove (`palette/git.py`)

**Files:**
- Modify: `backend/src/bluenode/palette/git.py`, `backend/src/bluenode/palette/routes.py`
- Test: `backend/tests/palette/test_git.py`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces (additions to the existing dicts):
  - Preview (`git` and `update`): `"requirements": list[str]`, `"package": str | None`; for `update`, `"requirements_changed": bool` and `"restart": bool` (= changed and the pack had deps loaded).
  - Install preview: after the clone, refuse symbolic links anywhere (`git ls-tree -r`), check `pack_package(clone)`; with requirements, `deps.install` into `<preview folder>/deps` (extra dirs: the other packs' deps folders); a `DepsError` becomes a problem `{"message": "dependencies: …", "line": None, "kind": "error"}` on a pseudo-file `"requirements.txt"` entry in `files` and `ok = False`; `DepsUnavailable` → 503. Files are validated with `paths=[clone, <preview>/deps]` + `studio.extra_paths()`.
  - Install: moves `<preview>/deps` to `deps_path(packs_dir, pack)`, calls `ignore_in_git(project_root, "nodes/packs/.deps/")` (from Task 6's `project.ignore_in_git`; if Task 6 is not done yet, add that function here and Task 6 reuses it).
  - Update preview: checks out `FETCH_HEAD` into a temporary worktree (`git worktree add --detach <tmp> FETCH_HEAD`, removed with `git worktree remove --force` in a `finally`) to validate with the package on disk; requirements changed → installs them into `<tmp>/deps` like the install preview.
  - The update preview keeps its temporary folder (worktree removed, `<tmp>/deps` kept) under `"dir"` like the git preview, so `discard` deletes it when the token expires, and `install_update` deletes it in a `finally`.
  - Update: `git reset --hard`; requirements changed → new deps moved to `deps_path(...)` + `".new"` when the old ones were loaded (state `"restart"`, response `"restart": true`), else straight into place and the pack reloads.
  - Remove: deletes the pack's deps folder too (missing is fine); response `{"ok": true, "restart": <deps were loaded>}`.
  - `list_packs` items gain `"requirements"`, `"deps"` (state), `"deps_error"`.
  - `DepsUnavailable` → 503 handler in `routes.py`.

- [ ] **Step 1: Write the failing tests** (reuse `upstream`, `publish`, `install_demo`, plus `wheelhouse`)

```python
def test_preview_lists_requirements_and_installs_them(client, tmp_path, upstream, wheelhouse):
    publish(work(upstream), {"requirements.txt": "demo-dep==1.0\n", "n.py": node_using("import demo_dep")})
    p = client.post(PREVIEW, json={"url": str(upstream)}).json()
    assert p["ok"] and p["requirements"] == ["demo-dep==1.0"]
    r = client.post(INSTALL, json={"token": p["token"]}).json()
    assert (project(tmp_path) / "nodes/packs/.deps/demo-pack" / deps.platform_tag() / "demo_dep").is_dir()
    assert "nodes/packs/.deps/" in (project(tmp_path) / ".gitignore").read_text()

def test_preview_with_bad_requirement_reports_problem(client, upstream, wheelhouse):
    publish(work(upstream), {"requirements.txt": "no-such-package-xyz\n", "n.py": node("n")})
    p = client.post(PREVIEW, json={"url": str(upstream)}).json()
    assert not p["ok"] and any("dependencies" in pr["message"] for f in p["files"] for pr in f["problems"])

def test_refused_requirement_line_is_400(client, upstream):
    publish(work(upstream), {"requirements.txt": "-e .\n", "n.py": node("n")})
    assert client.post(PREVIEW, json={"url": str(upstream)}).status_code == 400

def test_requirement_bluenode_has_keeps_bluenode_copy(client, upstream, wheelhouse_with_pydantic_pin):  # RF
    ...  # requirements "pydantic" → install ok; constraint pins BlueNode's version; `import pydantic` resolves to site-packages

def test_update_same_requirements_runs_no_installer(client, tmp_path, upstream, wheelhouse, monkeypatch):  # RF
    install_with_deps(...)
    monkeypatch.setattr(deps, "install", fail_if_called)
    publish(work(upstream), {"n.py": node_using("import demo_dep", label="v2")})
    p = client.post(f"{PACKS}/demo-pack/update/preview").json()
    assert not p["requirements_changed"] and not p["restart"]

def test_update_new_requirements_asks_restart(client, tmp_path, upstream, wheelhouse):
    install_with_deps(... "demo-dep==1.0")   # loaded
    publish(work(upstream), {"requirements.txt": "demo-dep==2.0\n"})
    p = client.post(f"{PACKS}/demo-pack/update/preview").json()
    assert p["requirements_changed"] and p["restart"]
    r = client.post(f"{PACKS}/demo-pack/update", json={"token": p["token"]}).json()
    assert r["restart"] and deps_path(..., ).with_name(tag + ".new").is_dir()

def test_update_preview_validates_new_package(client, upstream, ...):
    ...  # v2 adds demo_lib/ and a file importing it → preview ok

def test_symlink_anywhere_refused(client, upstream): ...
def test_remove_deletes_deps_and_says_restart(client, ...): ...
def test_remove_pack_whose_deps_failed(client, ...):  # RF — no deps folder, 200
    ...
```

- [ ] **Step 2: Run** `uv run pytest tests/palette/test_git.py -v` — Expected: new tests FAIL.
- [ ] **Step 3: Implement** the additions above.
- [ ] **Step 4: Run** `uv run pytest tests/palette -v` — Expected: PASS (old tests included).
- [ ] **Step 5: Commit** — `"Palette: a pack's requirements are previewed, installed, updated and removed with it"`

### Task 5: start-up — swap, reinstall for this machine, start the waiting nodes, Retry

**Files:**
- Modify: `backend/src/bluenode/palette/git.py` (or a new `palette/startup.py` if `git.py` passes ~450 lines), `backend/src/bluenode/palette/routes.py`, `backend/src/bluenode/server.py`
- Test: `backend/tests/palette/test_deps_startup.py`

**Interfaces:**
- Consumes: Tasks 1–4; `runtime.deploy(runtime.flows, runtime.subflows)` starts nodes not running yet (unknown types included); the `deploying` lock in `create_app`.
- Produces:
  - `swap_pending(studio: Studio) -> None` — at start, before `studio.load_all()`: for each pack, `<tag>.new` replaces `<tag>`
  - `async ensure_deps(studio: Studio, pack: str) -> bool` — installs the pack's requirements for this tag (state `installing` → `installed`, then `studio.load_pack(pack)`; on `DepsError` / `DepsUnavailable` state `failed` with the message, files' problems set to it). True when loaded.
  - In `create_app`'s lifespan, after the first deploy: one background task installs every pack in state `installing`, one after the other; after each success, under `deploying`, `await runtime.deploy(runtime.flows, runtime.subflows)`. The task is cancelled at shutdown.
  - `POST /api/palette/packs/{pack}/deps/retry` → runs `ensure_deps` (+ redeploy) and returns the pack's `list_packs` item; 409 if the state is not `failed`.

- [ ] **Step 1: Write the failing tests**

```python
def test_new_machine_installs_then_starts_nodes(tmp_path, wheelhouse):
    project = make_project_with_pack(tmp_path, requirements="demo-dep==1.0\n", flow_using="n")  # no .deps
    with TestClient(create_app(project)) as client:
        wait_until(lambda: status(client, "node-1") is None or "unknown" not in status(client, "node-1")["text"])
        assert (project / "nodes/packs/.deps/demo/" / deps.platform_tag()).is_dir()

def test_offline_start_fails_cleanly_and_retry_works(tmp_path, wheelhouse, monkeypatch):  # RF
    monkeypatch.setattr(deps, "EXTRA_ARGS", ["--no-index", "--find-links", str(tmp_path / "empty")])
    project = make_project_with_pack(tmp_path, requirements="demo-dep==1.0\n", flow_using="n")
    with TestClient(create_app(project)) as client:
        wait_until(lambda: pack_item(client)["deps"] == "failed")
        assert "unknown type" in status(client, "node-1")["text"]
        monkeypatch.setattr(deps, "EXTRA_ARGS", ["--no-index", "--find-links", str(wheelhouse)])
        assert client.post("/api/palette/packs/demo/deps/retry").json()["deps"] == "installed"

def test_pending_folder_swapped_at_start(tmp_path): ...
def test_retry_when_not_failed_is_409(...): ...
```

- [ ] **Step 2: Run** `uv run pytest tests/palette/test_deps_startup.py -v` — Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `uv run pytest tests/palette tests/test_runtime.py -v` — Expected: PASS.
- [ ] **Step 5: Commit** — `"Palette: a pack's dependencies are installed for a new machine at start-up, then its nodes start"`

### Task 6: `Node.data_dir`

**Files:**
- Modify: `backend/src/bluenode/project.py` (module function `ignore_in_git(root: Path, name: str) -> None`, `Project._ignore_in_git` delegates), `backend/src/bluenode/runtime.py`, `backend/src/bluenode/node.py`, `backend/src/bluenode/testing.py`, `backend/src/bluenode/server.py`
- Test: `backend/tests/test_data_dir.py`

**Interfaces:**
- Produces:
  - `Runtime.project_root: Path | None = None` (set in `create_app`); `Runtime.data_dir(name: str) -> Path` — `ValueError` unless `name` matches `^[a-z][a-z0-9_-]{0,63}$` and is not one of `nodes`, `flows`, `subflows` (plus any other top-level name `project.py` writes — check it); creates `<root>/<name>/`, calls `ignore_in_git(root, f"{name}/")`; `RuntimeError("no project folder")` when `project_root` is None
  - `Node.data_dir(self, name: str) -> Path` → `self._rt.data_dir(name)`
  - `FakeRuntime.data_dir(name)` → `<a per-harness temporary folder>/<name>`, created, same name check

- [ ] **Step 1: Write the failing tests**

```python
def test_data_dir_created_and_ignored(tmp_path):
    rt = Runtime(default_registry()); rt.project_root = tmp_path
    d = rt.data_dir("homekit")
    assert d == tmp_path / "homekit" and d.is_dir() and "homekit/" in (tmp_path / ".gitignore").read_text()
    rt.data_dir("homekit")
    assert (tmp_path / ".gitignore").read_text().count("homekit/") == 1

@pytest.mark.parametrize("bad", ["nodes", "flows", "../x", "A", "a/b", ""])
def test_data_dir_refuses(tmp_path, bad): ...

def test_harness_data_dir_is_temporary():
    h = NodeHarness(SomeNode); assert h.node.data_dir("x").is_dir()
```

- [ ] **Step 2: Run** `uv run pytest tests/test_data_dir.py -v` — FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `uv run pytest` (whole suite) — PASS.
- [ ] **Step 5: Commit** — `"Nodes: data_dir(), a folder of the project for a node's own files, kept out of git"`

### Task 7: the dialog, README

**Files:**
- Modify: `frontend/src/lib/editor/paletteactions.ts`, `frontend/src/lib/editor/ManagePalette.svelte`, `README.md` (Manage palette section; "Writing nodes": `data_dir`)
- Create: `frontend/src/lib/editor/packdeps.ts`, `frontend/src/lib/editor/packdeps.test.ts`

**Interfaces:**
- Consumes: the JSON of Tasks 4–5.
- Produces:
  - `Preview` gains `requirements?: string[]; package?: string | null; requirements_changed?: boolean; restart?: boolean`; `Pack` gains `requirements: string[]; deps: 'none' | 'installed' | 'installing' | 'failed' | 'restart'; deps_error: string | null`; `palette.retryDeps(pack)`; `update` / `removePack` results gain `restart?: boolean`
  - `depsLabel(p: Pick<Pack, 'deps' | 'deps_error' | 'requirements'>): { text: string; tone: 'ok' | 'busy' | 'error' | 'warn' } | null` in `packdeps.ts` — null for `none`; texts: `installed` → `"N dependencies installed"`, `installing` → `"Installing dependencies…"`, `failed` → `"Dependencies failed: <error>"`, `restart` → `"Restart BlueNode to finish the update"`
- UI: the preview shows a **Dependencies** block (one line per requirement, mono) above the files, under the existing warning, which gains "and the Python packages it lists"; the Packs tab shows `depsLabel`, a **Retry** button when `failed`, and polls `palette.packs()` every 2 s while any pack is `installing`; a `restart` result shows a toast "Restart BlueNode to finish" (warning, 6 s).

- [ ] **Step 1: Write the failing test** `packdeps.test.ts`: one case per state (texts above, `N` pluralised: `"1 dependency installed"`).
- [ ] **Step 2: Run** `cd frontend && npm test -- packdeps` — FAIL.
- [ ] **Step 3: Implement** `packdeps.ts`, then the types and the dialog.
- [ ] **Step 4: Run** `npm test && npm run check && npm run build` — PASS; then by hand: start `uv run bluenode run ../examples/home`, install a local test pack with a `requirements.txt` from the dialog, check the preview, the Packs tab, Remove.
- [ ] **Step 5: README**: in *Manage palette*, a paragraph: `requirements.txt` (named packages only, binaries only), where they go, reinstalled for a new machine at start-up, restart after an update that changes them, the shared package folder; in the node-writing section, `self.data_dir("name")`.
- [ ] **Step 6: Commit** — `"Palette: dependencies in the dialog (preview, state, retry); README"`
