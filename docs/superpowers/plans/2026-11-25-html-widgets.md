# Custom dashboard widgets (HTML widgets) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Widgets with their own look: one `widgets/<name>.html` file per widget, shown in a sandboxed iframe on the dashboard and in the Studio, driven by a built-in Custom widget node or a Studio node, writable by the user (Studio) and by an AI (MCP).

**Architecture:** A backend `WidgetStore` owns the files (project + packs, names, size, AI ownership) behind a small REST API and a WebSocket event. The frontend builds the iframe's `srcdoc` (CSP + bootstrap + widget) and bridges `postMessage` to the existing widget value / `POST /api/widgets/{id}` plumbing; `WidgetCard` picks components by widget kind. The Studio and the MCP server are two more clients of the store.

**Tech Stack:** Python 3.13, FastAPI, pydantic, pytest; Svelte 5, TypeScript, Monaco, vitest; Playwright for the by-hand check.

**Spec:** `docs/superpowers/specs/2026-11-25-html-widgets-design.md`

Branch: `feature/html-widgets` (from `develop`, created; spec committed).

## Global Constraints

- One file per widget: `widgets/<name>.html` at the project root; pack widgets `<pack root>/widgets/<name>.html`, named `<pack>/<name>`, read-only.
- Name: lowercase letters, digits, `-`, `_`, starting with a letter, at most 64 characters.
- Size: refused above 2 MB (2 * 1024 * 1024 bytes); the Studio warns above 500 KB.
- AI ownership marker: first line `<!-- bluenode: owner=ai -->`, added by the server on MCP writes; the MCP refuses to change or delete a widget without it.
- iframe: `sandbox="allow-scripts"` only; CSP first in `<head>`: `default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; media-src data: blob:`.
- Bridge messages `{bluenode: 1, kind, …}`: parent → `init` (value, config, theme), `value`, `theme`, `config`; iframe → `ready`, `send`. Accepted only from that iframe's window; `send` capped at 20 per second per widget.
- `bluenode` API: `value`, `onValue(fn)`, `send(value)`, `config` (no `password`-format fields), `theme`, `onTheme(fn)`; CSS variables `--bn-bg --bn-surface --bn-text --bn-muted --bn-border --bn-accent --bn-ok --bn-warn --bn-danger --bn-font`.
- A load of the iframe after its first means it navigated: restore it; at the third, stop it with "this widget tried to leave its frame".
- Server refuses `/api/*` and `/mcp` requests with `Sec-Fetch-Dest: iframe`; no GET route changes anything.
- Custom widget node `ui-html`: config `group` (page), `label`, `widget` (format `html-widget`); state per topic, no topic replaces, `msg.reset` clears; interaction with `topic` → `{topic, payload}`, else `{payload}`; one output; default size 4 × 3.
- Studio node: `widget = "html:<name>"`; in a pack, a bare name resolves to its own pack first, then the project; node-types carry the resolved name.
- UI text and code comments in English; messages to the user in French.

## Review Focus

1. **A widget whose HTML is a full document with its own `<head>` and CSP**: our CSP must still be the first one; a widget's own looser CSP must not loosen ours (CSPs combine by intersection, but a widget `<meta>` before ours would apply first). Test in Task 4 (`buildSrcdoc` with a full document and its own `<meta http-equiv>`).
2. **The same widget shown twice** (two nodes on one page, or dashboard + Studio preview): each iframe gets its own node's values and its `send`s go to its own node. Test in Task 4 (bridge keyed by frame).
3. **A widget file deleted or renamed while shown**: the card shows "widget <name> not found", never a blank frame or a crash; restoring the file brings it back without a reload. Test in Task 4 (HtmlWidget with a missing name) and Task 2 (WS event on delete).
4. **A `..`, absolute path, uppercase or `pack/name` in a write**: refused by name rules (`../x`, `A`, `p/x` written through PUT/MCP). Test in Task 1.
5. **Non-JSON-safe values sent to the widget** (NaN, bytes, datetime from a Python node): the bridge must not throw; values are the sanitized ones the runtime already sends. Test in Task 3 (`ui-html` with a float NaN payload ends as `null` in `widget_values` snapshot via `sanitize`).

---

### Task 1: The widget store (backend)

**Files:**
- Create: `backend/src/bluenode/widgets.py`
- Test: `backend/tests/test_widgets_store.py`

**Interfaces:**
- Produces (`bluenode.widgets`):
  - `MAX_BYTES = 2 * 1024 * 1024`, `WARN_BYTES = 500 * 1024`, `AI_MARKER = "<!-- bluenode: owner=ai -->"`, `NAME_RE`
  - `class WidgetError(ValueError)` (bad name, too big, read-only, not owner → 400/403 by the routes), `class WidgetNotFound(KeyError)`
  - `@dataclass WidgetInfo(name: str, size: int, owner: str, pack: str | None)` — `owner` is `"ai"` or `""`
  - `class WidgetStore(root: Path, packs_dir: Path)`:
    - `list() -> list[WidgetInfo]` (project first, then packs, sorted)
    - `read(name: str) -> str` (project name or `pack/name`)
    - `write(name: str, html: str, *, as_ai: bool = False) -> WidgetInfo` (project only; atomic; `as_ai` adds the marker if missing and refuses when the existing file lacks it)
    - `delete(name: str, *, as_ai: bool = False) -> None`
    - `rename(old: str, new: str) -> WidgetInfo`
    - `resolve(name: str, pack: str | None) -> str | None` — the full name to use (`pack/name` when the pack has it, else `name` when the project has it, else None)
    - `owner_of(html: str) -> str`
  - Atomic write: reuse the project's atomic writer (find it in `bluenode/project.py`, e.g. the helper flows use) rather than a new one.

- [ ] **Step 1: Write the failing tests**

```python
def store(tmp_path): return WidgetStore(tmp_path, tmp_path / "nodes" / "packs")

def test_write_read_list(tmp_path):
    s = store(tmp_path)
    s.write("house-plan", "<svg/>")
    assert (tmp_path / "widgets" / "house-plan.html").read_text() == "<svg/>"
    assert s.read("house-plan") == "<svg/>"
    assert s.list() == [WidgetInfo("house-plan", 6, "", None)]

@pytest.mark.parametrize("name", ["../x", "/etc/x", "A", "1a", "p/x", "", "a" * 65, "a.b"])
def test_bad_names_refused(tmp_path, name):
    with pytest.raises(WidgetError):
        store(tmp_path).write(name, "x")

def test_too_big_refused(tmp_path):
    with pytest.raises(WidgetError, match="2 MB"):
        store(tmp_path).write("big", "x" * (MAX_BYTES + 1))

def test_ai_marker_added_and_ownership(tmp_path):
    s = store(tmp_path)
    assert s.write("mine", "<p>", as_ai=True).owner == "ai"
    assert s.read("mine").startswith(AI_MARKER + "\n")
    s.write("users", "<p>")
    with pytest.raises(WidgetError):
        s.write("users", "<b>", as_ai=True)
    with pytest.raises(WidgetError):
        s.delete("users", as_ai=True)
    s.write("mine", "<b>", as_ai=True)  # its own: fine, marker kept once
    assert s.read("mine").count(AI_MARKER) == 1

def test_pack_widgets_listed_read_only_and_resolved(tmp_path):
    w = tmp_path / "nodes" / "packs" / "voice" / "widgets"
    w.mkdir(parents=True)
    (w / "meter.html").write_text("<m>")
    s = store(tmp_path)
    assert WidgetInfo("voice/meter", 3, "", "voice") in s.list()
    assert s.read("voice/meter") == "<m>"
    with pytest.raises(WidgetError):
        s.write("voice/meter", "x")
    s.write("meter", "<p>")
    assert s.resolve("meter", "voice") == "voice/meter"
    assert s.resolve("meter", None) == "meter"
    assert s.resolve("nope", "voice") is None

def test_symlink_and_missing(tmp_path):
    s = store(tmp_path)
    (tmp_path / "widgets").mkdir()
    (tmp_path / "widgets" / "link.html").symlink_to(tmp_path / "secret.txt")
    with pytest.raises(WidgetNotFound):
        s.read("link")
    with pytest.raises(WidgetNotFound):
        s.read("nope")

def test_rename(tmp_path):
    s = store(tmp_path)
    s.write("a", "<p>")
    s.rename("a", "b")
    assert [i.name for i in s.list()] == ["b"]
```

- [ ] **Step 2:** Run `cd backend && uv run pytest tests/test_widgets_store.py -q` — Expected: FAIL (module missing).
- [ ] **Step 3:** Implement `bluenode/widgets.py` as the Interfaces say. Symbolic links are never read or listed. A pack folder name follows the palette's pack name rule (`PACK_NAME_RE` in `studio/service.py`).
- [ ] **Step 4:** Run the same command — Expected: PASS.
- [ ] **Step 5:** Commit `Widgets: a store of HTML widget files, project and packs`.

### Task 2: The widget API, the frame guard, the resolved kind in node types

**Files:**
- Modify: `backend/src/bluenode/server.py` (routes near the Studio routes ~line 600; middleware; `node_types` ~line 441)
- Test: `backend/tests/test_widgets_api.py`

**Interfaces:**
- Consumes: `WidgetStore` (Task 1), created in `create_app` with the project root and `studio.packs_dir`, kept as `app.state.widgets`.
- Produces:
  - `GET /api/html-widgets` → `[{"name","size","owner","pack"}]`; `GET /api/html-widgets/{name:path}` → `{"name","html","owner","pack"}`; `PUT /api/html-widgets/{name}` body `{"html"}`; `DELETE /api/html-widgets/{name}`; `POST /api/html-widgets/{name}/rename` body `{"to"}`. `WidgetError` → 400, `WidgetNotFound` → 404.
  - Each change emits `runtime.bus.emit({"t": "widget-file", "name": <name>})` (rename: one for each name).
  - `/api/node-types`: a type whose `widget` starts with `html:` gets it resolved with `widgets.resolve(name, registry.pack(type))` → `html:<full name>`; unresolved stays as written.
  - A middleware: requests to `/api/` or `/mcp` with header `sec-fetch-dest: iframe` → 403.

- [ ] **Step 1: Write the failing tests** (TestClient on `create_app` with a tmp project, as other server tests do)

```python
def test_crud_and_events(client): ...
    # PUT house-plan → 200; GET list has it; GET content; rename to plan; DELETE plan → 404 after
    # the bus received {"t": "widget-file", "name": ...} for each change (subscribe to runtime.bus first)
def test_bad_name_400_and_missing_404(client): ...  # PUT /api/html-widgets/A → 400; GET /api/html-widgets/nope → 404
def test_frame_requests_refused(client):
    assert client.get("/api/flows", headers={"sec-fetch-dest": "iframe"}).status_code == 403
    assert client.get("/api/flows").status_code == 200
def test_no_get_route_changes_anything(app):
    # every GET route path of app.routes is in an allow-list kept in this test (reviewed by hand);
    # a new GET route fails the test until someone reads it and adds it
def test_node_types_resolve_html_widget(client_with_pack_node):
    # a pack node with widget = "html:meter" and the pack shipping widgets/meter.html → "html:<pack>/meter"
```

- [ ] **Step 2:** Run `cd backend && uv run pytest tests/test_widgets_api.py -q` — Expected: FAIL.
- [ ] **Step 3:** Implement as the Interfaces say. For the GET allow-list, read each GET route once and confirm it changes nothing; if one does, stop and ledger it.
- [ ] **Step 4:** Run the test file, then `uv run pytest -q -x` — Expected: all pass.
- [ ] **Step 5:** Commit `Widgets: API, frame guard, resolved widget kind in node types`.

### Task 3: The Custom widget node (`ui-html`)

**Files:**
- Modify: `backend/src/bluenode/nodes/dashboard.py` (new class `UiHtml`, added to the module's node list)
- Test: `backend/tests/nodes/test_ui_html.py` (follow the checklist style of `tests/README.md` and the other dashboard node tests)

**Interfaces:**
- Consumes: the runtime's `set_widget_value`; a new `Runtime.widget_exists: Callable[[str], bool]` attribute (default `lambda _name: True`), set by `create_app` to "the store can read this name", used for the status.
- Produces: type `ui-html`, label `Custom widget`, category `dashboard`, icon `layout-template`, `widget = "html"` (a marker kind: the frontend reads the name from the node's config), Config `group = page_field()`, `label: str = ""`, `widget: str` (`format: "html-widget"`, default `""`).

- [ ] **Step 1: Write the failing tests**

```python
async def test_state_per_topic(harness):
    h = harness({"widget": "house-plan"})
    await h.start()
    await h.input({"topic": "salon", "payload": {"on": True}})
    await h.input({"topic": "cuisine", "payload": {"on": False}})
    assert h.widget_value() == {"salon": {"on": True}, "cuisine": {"on": False}}
    assert h.sent == []  # not passed on

async def test_no_topic_replaces_and_reset_clears(harness): ...
    # {"payload": {"a": 1}} → {"a": 1}; {"reset": True} → {}

async def test_interaction_to_message(harness): ...
    # on_widget({"topic": "salon", "payload": "click"}) → sent {"topic": "salon", "payload": "click"}
    # on_widget(42) → sent {"payload": 42}

async def test_missing_widget_status(harness): ...  # widget_exists → False: red status "widget nope not found"

async def test_nan_payload_is_json_safe(harness): ...  # payload float("nan") → runtime snapshot value is null
```

(Use the dashboard nodes' existing test harness helpers; add `widget_value()` there if missing.)

- [ ] **Step 2:** Run `cd backend && uv run pytest tests/nodes/test_ui_html.py -q` — Expected: FAIL.
- [ ] **Step 3:** Implement `UiHtml`. Status: green `"<n> topics"` after each update. Docstring help in the style of the other dashboard nodes (inputs, outputs, configuration, details with the house-plan example).
- [ ] **Step 4:** Run the file, then `uv run pytest tests/nodes -q` — Expected: pass (node contract tests included).
- [ ] **Step 5:** Commit `Dashboard: the Custom widget node`.

### Task 4: The iframe, its bridge, and widgets chosen by kind (frontend)

**Files:**
- Create: `frontend/src/lib/dashboard/htmlwidget.ts` (pure: `buildSrcdoc`, `themeVars`, `Bridge`)
- Create: `frontend/src/lib/dashboard/htmlwidget.test.ts`
- Create: `frontend/src/lib/dashboard/widgets/HtmlWidget.svelte`
- Create: `frontend/src/lib/stores/htmlwidgets.svelte.ts` (file cache)
- Modify: `frontend/src/lib/dashboard/WidgetCard.svelte`, `frontend/src/lib/stores/dashboard.svelte.ts` (`DEFAULT_SIZE`), `frontend/src/lib/stores/live.svelte.ts` (`widget-file` event), `frontend/src/lib/catalog.svelte.ts` (format `html-widget`), `frontend/src/lib/editor/SchemaForm.svelte` (select for `html-widget`)

**Interfaces:**
- Produces:
  - `buildSrcdoc(html: string, theme: Record<string, string>, mode: 'light' | 'dark'): string` — CSP meta first in `<head>`, then style with vars, then the bootstrap script, then the widget (full document: our head parts go first inside its `<head>`; fragment: inside `<body>`).
  - `themeVars(): Record<string, string>` — reads the app's computed CSS variables into the `--bn-*` names.
  - `class Bridge { constructor(frame: () => Window | null, post: (value: unknown) => void, now = () => Date.now()); handle(e: MessageEvent): void; init(value, config, theme): void; value(v): void; theme(vars, mode): void; config(c): void }` — ignores events whose `source` is not `frame()`, forwards `send` to `post` at most 20 per rolling second.
  - `htmlWidgets` store: `get(name): Promise<string | null>` cached, invalidated by the `widget-file` event (`version(name)` reactive counter so frames reload).
  - `widgetKind(type): string | null` and `htmlWidgetName(node): string | null` (for `ui-html`: `config.widget`; for `html:<name>` kinds: the name).
- `WidgetCard`: built-in components keyed by **kind** (`button`, `switch`, `slider`, `text`, `gauge`, `chart`, `flow`, `light`); `html` / `html:*` → `HtmlWidget`.
- `HtmlWidget` props `{ nodeId, config }`: iframe `sandbox="allow-scripts"`, `srcdoc`, bridge wired to `live.values` and `live.widgetInput`; config without `password`-format fields; navigation guard (load count); "widget <name> not found" when the store has no such file.

- [ ] **Step 1: Write the failing tests** (vitest)

```ts
test('csp comes first in a fragment', () => {
  const doc = buildSrcdoc('<p>hi</p>', {}, 'light');
  expect(doc.indexOf('Content-Security-Policy')).toBeLessThan(doc.indexOf('<script'));
  expect(doc).toContain("default-src 'none'");
  expect(doc.indexOf('window.bluenode')).toBeLessThan(doc.indexOf('<p>hi</p>'));
});
test('csp comes first in a full document with its own csp', () => {
  const doc = buildSrcdoc('<!doctype html><html><head><meta http-equiv="Content-Security-Policy" content="default-src *"></head><body>x</body></html>', {}, 'dark');
  expect(doc.indexOf("default-src 'none'")).toBeLessThan(doc.indexOf('default-src *'));
});
test('bridge ignores other sources and caps send', () => {
  const frame = {} as Window; const sent: unknown[] = []; let t = 0;
  const b = new Bridge(() => frame, (v) => sent.push(v), () => t);
  b.handle({ source: {} as Window, data: { bluenode: 1, kind: 'send', value: 1 } } as MessageEvent);
  for (let i = 0; i < 25; i++) b.handle({ source: frame, data: { bluenode: 1, kind: 'send', value: i } } as MessageEvent);
  expect(sent.length).toBe(20);
  t = 1001; b.handle({ source: frame, data: { bluenode: 1, kind: 'send', value: 'x' } } as MessageEvent);
  expect(sent.at(-1)).toBe('x');
});
test('two bridges keep their own frames', () => { /* two Bridge instances, each forwards only its frame's sends */ });
test('widget kinds', () => { /* widgetKind for ui-gauge is 'gauge'; a Studio type with widget 'gauge' is 'gauge'; html:x → 'html:x' */ });
```

- [ ] **Step 2:** Run `cd frontend && npx vitest run src/lib/dashboard/htmlwidget.test.ts` — Expected: FAIL.
- [ ] **Step 3:** Implement the files. The bootstrap script is a string constant in `htmlwidget.ts` (defines `window.bluenode`, posts `ready`, listens for `init`/`value`/`theme`/`config`, sets the CSS variables on `:root`).
- [ ] **Step 4:** Run `npx vitest run` and `npx svelte-check` — Expected: all pass, 0 errors.
- [ ] **Step 5:** Commit `Dashboard: HTML widgets in a sandboxed frame; widgets chosen by kind`.

### Task 5: The Studio — widgets section, editor, preview, test bench

**Files:**
- Modify: `backend/src/bluenode/studio/templates.py` (widget templates: `WIDGET_TEMPLATES` with `clickable-plan` and `blank`, `render_widget(template_id) -> str`), `backend/src/bluenode/server.py` (`GET /api/studio/widget-templates`; `PUT /api/html-widgets/{name}` accepts `{"template": id}` to create from one)
- Modify: `frontend/src/lib/stores/studio.svelte.ts`, `frontend/src/lib/studio/FileList.svelte`, `frontend/src/lib/studio/Studio.svelte`, `frontend/src/lib/studio/Preview.svelte`, `frontend/src/lib/studio/TestBench.svelte`, `frontend/src/lib/editor/CodeEditor.svelte` (language prop `html`, drop handler)
- Create: `frontend/src/lib/studio/imagedrop.ts` + `imagedrop.test.ts`
- Test: `backend/tests/studio/test_widget_templates.py`

**Interfaces:**
- Consumes: Task 2 API, Task 4 `HtmlWidget`/`Bridge`.
- Produces:
  - Studio store: `studio.kind: 'node' | 'widget'`, `studio.currentWidget: string | null`, `openWidget(name)`, `createWidget(name, template)`, `saveWidget()`, `removeWidget()`, `renameWidget(to)`, `sampleValue` (JSON text), `widgetSends: unknown[]`.
  - `imageToSnippet(file: File): Promise<string>` — SVG → its markup; PNG/JPEG/GIF/WebP → `<img src="data:<mime>;base64,…" alt="<file name>">`; other types → throws.
  - Preview: for a node whose type's widget kind is `html:<name>`, the frame is fed by the last run's `widget` events; a `send` adds a `widget` step to the bench. For a widget file: a *Sample value* JSON field feeds it, `send`s are listed under it.
  - Size warning in the toolbar above 500 KB (`WARN_BYTES`).

- [ ] **Step 1: Write the failing tests**

```python
def test_widget_templates_listed_and_rendered():
    ids = [t["id"] for t in WIDGET_TEMPLATES]
    assert ids == ["clickable-plan", "blank"]
    html = render_widget("clickable-plan")
    assert "bluenode.onValue" in html and "bluenode.send" in html and "<svg" in html
```

```ts
test('svg dropped as markup, png as data url', async () => {
  const svg = new File(['<svg id="p"/>'], 'plan.svg', { type: 'image/svg+xml' });
  expect(await imageToSnippet(svg)).toBe('<svg id="p"/>');
  const png = new File([new Uint8Array([137, 80, 78, 71])], 'a.png', { type: 'image/png' });
  expect(await imageToSnippet(png)).toBe('<img src="data:image/png;base64,iVBORw==" alt="a.png">');
  await expect(imageToSnippet(new File(['x'], 'a.txt', { type: 'text/plain' }))).rejects.toThrow();
});
```

- [ ] **Step 2:** Run both — Expected: FAIL.
- [ ] **Step 3:** Implement. The Clickable plan template: an inline SVG of four rooms (`salon`, `cuisine`, `chambre`, `sdb`) as `<rect data-room=…>` with labels; `bluenode.onValue` colors a room with `--bn-accent` when `value[room]?.on`, shows `value[room]?.temp` if present; a click sends `{topic: room, payload: 'click'}`. The Studio file list gets a *Widgets* section under *Nodes* (create with `+`, a template picker like the node one; delete/rename from the toolbar). Monaco folds `data:` lines best effort.
- [ ] **Step 4:** Run the tests, `npx vitest run`, `npx svelte-check`, `cd backend && uv run pytest tests/studio -q` — Expected: pass.
- [ ] **Step 5:** Commit `Studio: widgets — templates, editor with image drop, live preview, test bench both ways`.

### Task 6: Packs — preview, duplicate, export

**Files:**
- Modify: `backend/src/bluenode/palette/git.py` (preview and update preview list `widgets` and their problems), `backend/src/bluenode/palette/duplicate.py`, `backend/src/bluenode/studio/service.py` (`export_plugin`), the palette preview UI component that lists files (find it under `frontend/src/lib/palette/`)
- Test: `backend/tests/palette/test_git_widgets.py`, `backend/tests/palette/test_duplicate.py` (extend), `backend/tests/studio/test_export.py` (extend or create)

**Interfaces:**
- Consumes: `WidgetStore` name and size rules (`NAME_RE`, `MAX_BYTES`).
- Produces: preview JSON gains `"widgets": [{"name", "size"}]`; a symlink, bad name or oversize file under `widgets/` becomes a preview problem (`widgets/<file>`) that blocks the install as a bad `.py` does. Duplicate: copies `<pack>/widgets/<name>.html` to `widgets/<name>.html` when free, else leaves it and returns a note shown in the dialog. Export: the zip has `widgets/<name>.html` and a README line "copy widgets/<name>.html into your project's widgets/ folder".

- [ ] **Step 1: Write the failing tests** — `test_preview_lists_widgets`, `test_symlinked_widget_is_a_problem`, `test_oversize_widget_is_a_problem`, `test_duplicate_copies_widget_when_free`, `test_duplicate_keeps_project_widget_when_taken`, `test_export_includes_widget` (each: build a pack/git repo the way the neighbouring tests do; assert the JSON fields, the problem keys, the copied file, the zip member names).
- [ ] **Step 2:** Run `cd backend && uv run pytest tests/palette tests/studio -q -k "widget"` — Expected: FAIL.
- [ ] **Step 3:** Implement; show the widgets list in the install/update preview UI (name and size, with the problems as for files).
- [ ] **Step 4:** Run `uv run pytest tests/palette tests/studio -q` and `npx svelte-check` — Expected: pass.
- [ ] **Step 5:** Commit `Packs: widgets shown and checked in the preview, copied by duplicate, carried by export`.

### Task 7: MCP tools

**Files:**
- Modify: `backend/src/bluenode/ai/mcp_server.py` (`build_mcp` gets `widgets: WidgetStore`; four tools; `INSTRUCTIONS` mention widgets), `backend/src/bluenode/server.py` (pass the store)
- Test: `backend/tests/ai/test_mcp_widgets.py` (call tools the way the other MCP tests do)

**Interfaces:**
- Produces tools: `list_widgets() -> list[dict]`, `get_widget(name: str) -> dict` (`{"name","html","owner","pack"}`), `write_widget(name: str, html: str) -> dict` (`as_ai=True`; returns info plus `"warning"` above `WARN_BYTES`), `delete_widget(name: str) -> dict`. Errors returned as `{"error": "..."}` like the other tools. Each change emits the `widget-file` event. Tool descriptions document the `bluenode` API, the CSS variables, the 2 MB limit, no network, and the `ui-html` convention (state per topic, `send({topic, payload})`).

- [ ] **Step 1: Write the failing tests** — `test_ai_writes_and_reads_its_widget` (marker present, owner ai), `test_ai_cannot_change_users_widget`, `test_ai_cannot_delete_users_widget`, `test_ai_cannot_write_pack_widget`, `test_list_shows_owner`.
- [ ] **Step 2:** Run `cd backend && uv run pytest tests/ai/test_mcp_widgets.py -q` — Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `uv run pytest tests/ai -q` — Expected: pass.
- [ ] **Step 5:** Commit `MCP: an AI writes dashboard widgets (its own only)`.

### Task 8: Docs and the by-hand check

**Files:**
- Modify: `README.md` (Dashboard section: custom widgets, the `bluenode` API, the Custom widget node, the residual risk line; MCP section: the widget tools; Node Studio section: widgets)

- [ ] **Step 1:** README, then commit `README: custom dashboard widgets`.
- [ ] **Step 2:** Full checks: `cd backend && uv run pytest -q`, `cd frontend && npx vitest run && npx svelte-check && npm run build` — Expected: all pass.
- [ ] **Step 3:** By hand with Playwright against a scratch project (never `examples/home`): create the Clickable plan widget in the Studio, a `ui-html` node using it on a page, inject `{"topic":"salon","payload":{"on":true,"temp":21.5}}`, see the room lit in both themes (screenshots), click a room and see the message in a debug node; a Studio node with `widget = "html:<name>"` driven by its test bench and a preview click adding a step; an MCP client (`mcp` SDK over HTTP) writing a widget, then the AI refused on the user's widget. A widget doing `location = "https://example.org"` is stopped with the message.
- [ ] **Step 4:** Ledger the results.
