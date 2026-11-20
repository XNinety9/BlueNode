# Manage Palette Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The "Manage palette" dialog: install nodes from a `.py` file or a git repository (packs, with update and remove), duplicate any node to customise it, show / hide palette categories.

**Architecture:** A backend package `bluenode/palette/` (preview tokens, packs through the `git` command, file installs, duplication) on top of the Node Studio (`studio/service.py`), with its routes registered by `palette.routes.register(app, studio, registry)`. A Svelte dialog `ManagePalette.svelte` with four tabs, opened by the palette's button.

**Tech Stack:** Python 3.13, FastAPI, the Studio worker (validation in a separate process), `git` CLI; Svelte 5, Monaco (read-only previews), vitest.

**Spec:** `docs/superpowers/specs/2026-11-20-manage-palette-design.md`

## Global Constraints

- Branch `feature/manage-palette` from `develop`. Never commit `examples/*` changes made by running the app: `git add` explicit paths only.
- Errors to the user are `HTTPException` with a plain `detail` text; 400 bad input, 404 unknown, 409 clash / stale token, 422 validation, 503 `git` missing.
- `git` runs with `subprocess` / `asyncio.create_subprocess_exec` and an argument list, never a shell; `--` before the URL; a URL starting with `-` is refused; `GIT_TERMINAL_PROMPT=0` in the environment (never wait for a password); timeout 60 s.
- Preview tokens: `secrets.token_urlsafe(16)`, kept in memory 10 minutes, single use; the install / update installs exactly the files of the preview (kept in a temporary folder or in memory, not re-fetched).
- Pack names: from the last URL segment without `.git`, lower-cased, `[^a-z0-9_-]` → `-`, made unique with `-2`, `-3`…; must match the Studio's `NAME_RE`-like rule `^[a-z][a-z0-9_-]{0,63}$`.

## API (shared by all tasks)

```
Preview = {token, kind: "file"|"git"|"update", name: str, url?: str, ref?: str, commit?: str,
           changed?: [str],   # update only: files added / changed / removed
           files: [{file: str, code: str, ok: bool,
                    nodes: [{type: str, label: str, category: str}],
                    problems: [{message: str, line: int|null, kind: "error"|"warning"}]}],
           ok: bool,          # every file ok and no clash
           warning: str}      # "This code will run on the BlueNode server with its rights…"
POST /api/palette/install/file/preview   multipart "file"            -> Preview
POST /api/palette/install/file           {token}                     -> {name, types: [str]}
POST /api/palette/install/git/preview    {url, ref?: str}             -> Preview
POST /api/palette/install/git            {token}                     -> {pack, types: [str]}
GET  /api/palette/packs                                              -> [{pack, url, ref, commit, installed: float, files: [str], types: [str], problems: {file: [...]}}]
POST /api/palette/packs/{pack}/update/preview                        -> Preview
POST /api/palette/packs/{pack}/update   {token}                      -> {pack, commit, types}
DELETE /api/palette/packs/{pack}                                     -> {ok: true}
POST /api/palette/duplicate             {type, label}                -> {name, type, label}
```
`GET /api/node-types` entries gain `"pack": "<pack name>"` for pack nodes, and their `source` is `"pack"`.

## Review Focus

1. **A malicious or broken repository** (a file with a syntax error, a node clashing with a built-in, a `.py` that runs code at import) — validated in the worker only, nothing loaded in the server until the user installs; a clash refuses the install. Test in Task 2: `test_git_preview_reports_problems_and_installs_nothing`.
2. **An update that removes a node still used in a flow** — the update preview lists the removed types; installing it unloads them (the flows then show the unknown type as for a deleted Studio node). Test in Task 2: `test_update_preview_lists_removed_types`.
3. **A stale or reused token** — 409. Test in Task 1: `test_token_single_use_and_expiry`.
4. **Duplicating every built-in node** — each result validates and registers. Test in Task 3 (parametrized over the registry).
5. **Hidden categories and Ctrl+K** — a hidden category's nodes are not offered to add, but nodes already in flows keep their icon and colour. Test in Task 4 (`palettefilter.test.ts`).

---

### Task 1: Packs in the Studio, preview tokens, install from a file

**Files:** Create `backend/src/bluenode/palette/__init__.py`, `palette/tokens.py`, `palette/files.py`, `palette/routes.py`; Modify `backend/src/bluenode/studio/service.py` (pack loading), `backend/src/bluenode/server.py` (call `register`); Test `backend/tests/palette/test_files.py`, `backend/tests/palette/test_studio_packs.py`.

**Interfaces:**
- `palette/tokens.py`: `class PreviewStore: put(kind: str, data: Any) -> str; take(token: str, kind: str) -> Any` (KeyError when unknown, expired after 600 s, or of another kind; removed on take).
- `Studio` gains: `packs_dir = dir / "packs"`; `pack_names() -> list[str]`; `pack_files(pack) -> list[str]` (root `*.py` stems matching the name rule); `load_packs()` (called at the end of `load_all`), `load_pack(pack)`, `unload_pack(pack)`; `pack_of(type_: str) -> str | None`. Pack modules: `bluenode_project.packs.<pack>.<file>`; registered with source `"pack"` (see how `_load` registers with source "project" and mirror it); `loaded` keys for pack files are `"packs/<pack>/<file>"`, so clash messages name them.
- `Registry.describe()` adds `"pack": studio.pack_of(type)` for pack nodes (pass it in however the registry already gets per-type metadata; read `registry.py`).
- `palette/files.py`: `async def preview_file(studio, filename: str, code: str) -> dict` (Preview shape, `kind="file"`, `name` = unique stem) and `async def install_file(studio, data) -> dict`.
- `palette/routes.py`: `def register(app, studio, registry) -> None` adding the file routes now (Task 2 adds the git / pack routes, Task 3 the duplicate route).

- [ ] Tests first: `test_token_single_use_and_expiry` (monkeypatch time), `test_file_preview_shows_nodes_and_code`, `test_file_preview_problems` (syntax error → ok false, line), `test_file_clash_with_builtin_refused` (type `debug`), `test_file_install_registers_and_saves` (TestClient on `create_app(tmp_path)`: preview → install → `GET /api/node-types` has the type, `nodes/<name>.py` exists), `test_file_name_made_unique`, `test_pack_files_load_with_source_pack_and_unload` (write a pack folder by hand in `tmp_path/nodes/packs/demo/`, `create_app` loads it; `unload_pack` removes the types).
- [ ] Implement; `cd backend && .venv/bin/pytest -q tests` → PASS; commit `Palette: packs in the Studio, preview tokens, install a node from a .py file`.

### Task 2: Install from git, update, remove

**Files:** Create `backend/src/bluenode/palette/git.py`; Modify `palette/routes.py`; Modify `Dockerfile` (install `git` in the runtime image: read how it installs packages; add `git` with `--no-install-recommends`); Test `backend/tests/palette/test_git.py`.

**Interfaces:** `palette/git.py`: `async def git(*args, cwd: Path | None = None, timeout=60) -> str` (raises `GitMissing` when the executable is absent, `GitError(message)` on a non-zero exit with stderr's last lines); `def pack_name(url: str, taken: set[str]) -> str`; `async def preview_git(studio, store_dir, url, ref) -> dict`; `async def install_git(studio, data) -> dict`; `async def preview_update(studio, pack) -> dict`; `async def install_update(studio, data) -> dict`; `def remove_pack(studio, pack) -> None`; `packs.yaml` read / written with `write_file` (atomic, see `project.py`).
- Preview git: clone `--depth 1 [--branch ref] -- url <tmp>` into `tempfile.mkdtemp()`; commit = `git rev-parse HEAD`; validate each root `*.py` with the Studio worker (`studio.validate(name, code)` with a pack-qualified name so clashes with the pack itself are not reported); `ok` false if any file fails or clashes. Keep the temporary folder path in the token data; install moves it to `nodes/packs/<pack>/` (`shutil.move`), records it in `packs.yaml`, `studio.load_pack(pack)`. Expired previews' folders are deleted when the store is next used.
- Update preview: `git fetch --depth 1 origin [ref]` in the pack, compare the files of `FETCH_HEAD` (`git show FETCH_HEAD:<file>`, `git ls-tree --name-only FETCH_HEAD`) with the current ones: `changed` lists added / changed / removed files; validate the new contents. Install update: `git reset --hard FETCH_HEAD`, reload the pack, update `packs.yaml`.
- [ ] Tests first (a bare repository built in `tmp_path` with `git init --bare` + a working clone that commits node files; the URL is its path): `test_git_preview_and_install`, `test_git_preview_reports_problems_and_installs_nothing`, `test_git_ref_branch`, `test_update_preview_and_install` (a second commit changes a node), `test_update_preview_lists_removed_types`, `test_remove_pack`, `test_bad_url_and_dash_url`, `test_git_missing` (monkeypatch `PATH` to an empty dir → 503 through the route), `test_pack_name_rules`.
- [ ] Implement; full backend tests PASS; commit `Palette: install nodes from a git repository, update and remove packs`.

### Task 3: Duplicate a node

**Files:** Create `backend/src/bluenode/palette/duplicate.py`; Test `backend/tests/palette/test_duplicate.py`. (The route is wired in Task 5's integration step.)

**Interfaces:** `def duplicate_source(registry, studio, type_: str, label: str) -> tuple[str, str, str]` → `(file name, new type, code)`; raises `ValueError` (unknown type, a subflow, an empty label). New type: `re.sub("[^a-z0-9]+", "-", label.lower()).strip("-")` prefixed `my-` when it equals an existing type, then `-2`, `-3`… until free; file name = new type with `-` → `_`, unique in `nodes/`.
- Built-in / plugin class: `inspect.getsource(cls)` (dedented); in it replace the `type = "…"` and `label = "…"` class attributes (first occurrence of each at class level, via `ast` positions) with the new values; header: a docstring line `"""Duplicated from the built-in <label> node (<module>), to customise."""`, `from __future__ import annotations`, the module's top-level `import` / `from … import …` statements rewritten absolute (`from ..x import` → `from bluenode.x import`, `from .x import` → `from bluenode.nodes.x import`), and `from bluenode.nodes.<module> import <names>` for every name the class source uses (`ast.Name` / `ast.Attribute` roots) that is defined at the module's top level (functions, classes, assignments) and not the class itself.
- Project / pack node: the file's source; other node classes of the file removed (by `ast` line ranges); the duplicated class's `type` / `label` replaced.
- [ ] Tests first: `test_every_builtin_node_duplicates` (parametrized over `default_registry().describe()` with source builtin; write the file with `studio.save` on a `tmp_path` Studio and check `report["ok"]` and the new type registered), `test_new_type_and_name_rules`, `test_duplicate_project_node_keeps_only_that_class`, `test_unknown_and_subflow_refused`.
- [ ] Implement; tests PASS; commit `Palette: duplicate any node into a project node, to customise it`.

### Task 4: The dialog and hidden categories

**Files:** Create `frontend/src/lib/editor/ManagePalette.svelte`, `frontend/src/lib/editor/palettefilter.ts`, `frontend/src/lib/editor/palettefilter.test.ts`; Modify `frontend/src/lib/editor/Palette.svelte` (button opens the dialog; right-click a node → **Duplicate to customise…**; hidden categories), `frontend/src/lib/editor/CommandPalette.svelte` (Add node skips hidden categories), `frontend/src/lib/stores/ui.svelte.ts` (`hiddenCategories: string[]`, remembered like `paletteShown`), `frontend/src/lib/help/HelpPanel.svelte` (a **Duplicate to customise** button), `frontend/src/lib/catalog.svelte.ts` (`source` gains `'pack'`, `pack?: string`).

**Interfaces:** `palettefilter.ts`: `visibleTypes(types: NodeType[], hidden: string[]): NodeType[]`. The dialog uses the API above; Duplicate asks for the label (default `"My " + label`), calls `POST /api/palette/duplicate`, then opens the Studio on the new file (read how the Studio view is opened: `ui.setView('studio')` and the studio store's selection). Previews show the warning text, each file's nodes and problems, and its code in a read-only `CodeEditor` (add a `readonly` prop to `CodeEditor` if missing).
- [ ] Tests first (`palettefilter.test.ts`), then implement; `cd frontend && npx vitest run && npx svelte-check --threshold error` → PASS; commit `Editor: the Manage palette dialog (install, packs, duplicate, categories)`.

### Task 5: Integration

- [ ] Wire `POST /api/palette/duplicate` (route in `palette/routes.py` calling `duplicate_source` then `studio.save`; 422 with the problems when the result does not validate).
- [ ] README: a "Manage palette" section (install a file, packs from git with update, duplicate, categories; the warning about code running on the server).
- [ ] In the browser on a copy of the test project: install a `.py`, install a pack from a local bare repository, update it after a new commit, remove it, duplicate CSV and see it in the Studio, hide a category. All backend / frontend tests pass. Commit.
