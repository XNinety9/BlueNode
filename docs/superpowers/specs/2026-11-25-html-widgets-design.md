# Custom dashboard widgets (HTML widgets) — design

Date: 2026-11-25. Status: approved by the user in conversation (2026-11-25).

## Intent

Today a dashboard widget is one of eight Svelte components compiled into the app (Button, Switch, Slider,
Text, Light, Gauge, Chart, Flow view), chosen by node **type** (`ui-gauge` → `GaugeWidget`). The user wants
**widgets with their own look**, made by them in the Node Studio and by an AI through the MCP server. First
widget they want: **a plan of their house with clickable rooms**, each room showing its state (light on,
temperature…), a click on a room going into the flows.

A side finding: a Studio node may already declare `widget = "gauge"`; the dashboard lists it as placeable but
its card shows "Widget node deleted", because `WidgetCard.svelte` maps by node type, not by widget kind.

## Goals

- A widget is **one file**, `widgets/<name>.html` in the project (HTML, CSS, JS inline; an SVG pasted in; an
  image as a `data:` URL), like a node is one `.py` file. It follows the project when copied.
- It runs in the dashboard (and the Studio preview) in an **isolated iframe** and talks to BlueNode only
  through a small API: receive the value, read the node's config, send an interaction back, follow the theme.
- A built-in node **Custom widget** (`ui-html`), no Python needed: keeps the state it receives per topic,
  shows it in its widget, sends the widget's interactions out as messages. Enough for the house plan.
- A **Studio node** can have its own HTML widget (`widget = "html:<name>"`): its Python sends values
  (`self.ui.set`) and receives interactions (`on_widget`) as built-in dashboard nodes do.
- **Node Studio**: a *Widgets* section (create from a template, edit, delete, rename), a live preview in the
  same isolated iframe, the test bench driving it both ways.
- **MCP**: an AI lists, reads, writes and deletes widgets; it changes only the ones it created.
- Fix the side finding: the dashboard picks the component by **widget kind**, so a Studio node with
  `widget = "gauge"` shows a gauge.

## Non-goals

- An AI writing Python nodes through the MCP (a separate project, next: AI-proposed nodes approved by the
  user before they load).
- Widgets loading anything from the network (libraries from a CDN, fonts, fetch): the iframe has no network.
- Widget-specific settings forms (the Custom widget node has fixed settings; a Studio node has its own Config).
- Persisting widget state across restarts (as for the built-in widgets: in memory).
- Several files per widget, a widget asset store.

## Anti-goals

- Widget code able to read the user's session, call BlueNode's API, touch the app page or navigate it: a
  widget written by an AI or shipped by a pack must be harmless on every screen showing the dashboard.
- Breaking the eight built-in widgets or existing dashboard layouts.
- The AI changing or deleting a widget the user made.

## Approaches

- **A. Each widget in a sandboxed iframe, talking by `postMessage` — chosen.** `sandbox="allow-scripts"`
  without `allow-same-origin`: an opaque origin, no cookies, no storage, no access to the parent; a CSP with no
  network. Costs: theme and size handed over explicitly; one iframe per widget card.
- B. The widget loaded into the page as a web component / ES module: simpler, native styling, but its code has
  the user's full rights (edit and deploy flows). Rejected: AI-written and pack widgets.
- Svelte widgets compiled at run time: needs Node.js on the server (the desktop app has none). Rejected.
- A declarative widget (SVG with bindings, no JS): safe but too limited for interactions. Rejected.
- Widget as several files (a folder with assets): rejected by the user, one file like nodes; images inline.

## The widget file

- Path: `widgets/<name>.html` at the project root; name: lowercase letters, digits, `-`, `_`, starting with a
  letter, at most 64 characters (same spirit as node file names). A pack may ship `widgets/<name>.html` at its
  root: its name is then `<pack>/<name>` (read-only in the Studio, like pack nodes).
- **Resolving a name** (my call): a node of a pack that says `html:<name>` gets its own pack's widget first, then
  the project's (the pack's author cannot know the pack name chosen at install time, which may get `-2`). The
  server resolves it: node-types carry the resolved name (`html:<pack>/<name>` or `html:<name>`), so the
  frontend never guesses. The `ui-html` node's `widget` setting names project widgets or `<pack>/<name>`.
- **Pack install and update** (my call): the preview lists the pack's widgets with their size; a symbolic link
  under `widgets/`, a bad name or a file above 2 MB is a problem of the preview, as a bad `.py` is.
- **Duplicating a pack node** into the project (`palette/duplicate.py`) copies its widget to `widgets/` when
  that name is free; otherwise the copy keeps the name and the project's widget of that name is used (said in
  the dialog). My call.
- Content: an HTML fragment or a full document. Size: refused above **2 MB**; the Studio warns above **500 KB**.
- Ownership: a widget written by the AI starts with the line `<!-- bluenode: owner=ai -->` (added by the
  server on MCP writes). The MCP refuses to change or delete a widget without it. The user may edit any
  widget; removing that line takes it over (my call: same spirit as AI tabs, kept in the file itself so it
  survives a copy).

## The iframe and its API

- `<iframe sandbox="allow-scripts" srcdoc=…>`; no `allow-same-origin`, no forms, popups or top navigation.
- `srcdoc` is built by the frontend (one pure function, unit-tested) from the widget file:
  - a CSP `<meta>` first in `<head>`: `default-src 'none'; script-src 'unsafe-inline'; style-src
    'unsafe-inline'; img-src data: blob:; font-src data:; media-src data: blob:` (no `connect-src`: no network);
  - a `<style>` with the theme variables and `html,body{margin:0;height:100%;background:transparent}`;
  - the bootstrap `<script>` defining `window.bluenode` before the widget's own code;
  - then the widget's content (inserted in its `<head>`/`<body>` when it is a full document).
- `window.bluenode`:
  - `bluenode.value` — the current value (`undefined` until the first one);
  - `bluenode.onValue(fn)` — `fn(value)` now if there is one, then at every change;
  - `bluenode.send(value)` — an interaction, to the node's `on_widget`;
  - `bluenode.config` — the node's config (secrets left out: fields whose schema format is `password`);
  - `bluenode.theme` — `"light"` or `"dark"`, and `bluenode.onTheme(fn)`; the CSS variables `--bn-bg`,
    `--bn-surface`, `--bn-text`, `--bn-muted`, `--bn-border`, `--bn-accent`, `--bn-ok`, `--bn-warn`,
    `--bn-danger`, `--bn-font` are set on `:root` and updated live.
- Messages (parent ↔ iframe), all `{bluenode: 1, kind, …}`: parent → `init` (value, config, theme vars),
  `value`, `theme`, `config`; iframe → `ready`, `send` (value). The parent accepts messages only when
  `event.source` is that iframe's window, and caps `send` at 20 per second per widget (more are dropped).
- `send` goes through the existing `POST /api/widgets/{node_id}` (the parent posts it; the iframe cannot).
- In the dashboard's edit mode the card body is `inert` (as today): no interaction.
- **A widget navigating its own frame** (`location = …`): no sandbox flag or CSP blocks it. Measures (my call):
  - the parent watches the iframe's `load` events: any load after the first means the widget left its
    document; the parent puts the widget back and, at the third time, stops it with "this widget tried to
    leave its frame";
  - the server refuses `/api/*` and `/mcp` requests with `Sec-Fetch-Dest: iframe` (no part of the API is ever
    loaded as a frame), and no `GET` route changes anything (checked by a test listing the GET routes);
  - each frame gets a nonce that only the bootstrap holds (its script element removes itself); the parent
    accepts only messages carrying it, so a page the frame was sent to cannot talk to BlueNode. The bootstrap
    posts `gone` on `pagehide`: the parent stops posting at once and puts the widget back (this also covers a
    page that never finishes loading, which fires no `load`);
  - accepted residual risk, documented: navigating (`location = …`, `<meta http-equiv="refresh">`) cannot be
    blocked, so a widget can send what it sees (its value, its config without secrets) in that request to an
    outside address, at most three times before it is stopped. Only install widgets you trust, as for nodes.
- **Building the document** (found in review): our CSP, theme and bootstrap always come first, and the widget's
  text is appended as written, never searched: a `<html>` or `<head>` inside a comment or a string cannot move
  our part. The HTML parser merges a full-document widget's `<html>`/`<head>` into ours.

## The Custom widget node (`ui-html`, category dashboard)

- Config: `group` (Dashboard page, `page_field()`), `label`, `widget` (the widget name; a select listing
  project and pack widgets — schema format `html-widget`).
- Input: `msg.topic` set → `state[topic] = msg.payload`; no topic → `state = msg.payload` (replaces all);
  `msg.reset` true → `state = {}`. After each, `self.ui.set(state)`. The message is not passed on.
- Interaction: `value` an object with `topic` → output `{"topic": value["topic"], "payload": value.get("payload")}`;
  else `{"payload": value}`. One output.
- Status: the number of topics held; a widget name that does not exist → red status "widget <name> not found".
- Default size on a page: 4 × 3 cells.

## Studio nodes with an HTML widget

- `widget = "html:<name>"` (or `html:<pack>/<name>`). Everything else as today (`self.ui.set`, `on_widget`).
- `widget = "<kind>"` of a built-in widget (gauge…) works too after the side fix.
- Export as plugin (my call): an installed pip plugin is not a source of widgets in this project; the zip
  carries the widget file under `widgets/` and its README says to copy it into the project. A plugin source of
  widgets can come later.

## Dashboard and frontend

- `WidgetCard` picks the component from the **widget kind** of the node type (`findType(type).widget`): built-in
  kinds → the existing components; `html:<name>` → a new `HtmlWidget` (iframe + bridge).
- The widget files come from the API and are cached per name; a change (Studio save, MCP write) is pushed on
  the WebSocket (`{"kind": "widget_file", "name": …}`) and the iframes of that widget reload.
- Default size for `html:` widgets: 4 × 3.

## Server

- Widget files: `GET /api/html-widgets` (names, size, owner, pack or not), `GET /api/html-widgets/{name}`
  (content), `PUT` (create or replace; size and name checks), `DELETE`, `POST …/{name}/rename` (allowed even when
  nodes use it: they then show "not found" — my call, kept simple). Pack names
  (`pack/name`) are read-only. Same same-origin protection as the rest of the API.
- Writes are atomic, as for flows.

## Node Studio

- File list: a *Widgets* section under *Nodes* (`+` creates from a template: **Clickable plan** — an inline
  SVG of a few rooms, each colored from `value[room].on` and sending `{topic: room, payload: "click"}` — or
  **Blank**). Selecting a widget opens it in the editor (Monaco, HTML).
- Dropping an image file on the editor inserts it at the cursor: SVG as markup, PNG/JPG/GIF/WebP as an
  `<img src="data:…">`. Long `data:` lines are folded.
- Preview panel: the widget live (same `HtmlWidget`), refreshed on save, in the current theme.
  - Editing a node with `widget = "html:…"`: the test bench run feeds the preview with the values the node
    set (the run's `widget` events); a `send` from the preview adds a *Widget value* step to the bench.
  - Editing a widget file alone: a *Sample value* JSON field drives the preview; `send`s are shown in a small
    log under it.

## MCP (AI)

- `list_widgets()` → names, size, owner; `get_widget(name)` → content; `write_widget(name, html)` → create or
  replace (adds the owner line; refused for a user's or a pack's widget); `delete_widget(name)` (own only).
- The tool descriptions explain the API (`bluenode.onValue`, `send`, `config`, theme variables), the 2 MB limit,
  no network, and the Custom widget node's state-per-topic convention, so the AI can wire a `ui-html` node in
  its tabs.

## Testing

- Backend: name and size rules, atomic write, ownership marker, pack widgets read-only, the `ui-html` node
  (state per topic, reset, interaction to message, missing widget status), MCP tools (own vs user's), export
  includes the widget, the side fix's data (`widget` kind in node-types unchanged).
- Frontend (vitest): the `srcdoc` builder (CSP first, bootstrap before the widget's code, fragment vs full
  document), the bridge (ignores messages from other sources, rate cap), `WidgetCard` choosing by kind.
- By hand (Playwright, both themes): the house plan template on a dashboard page, a click going out of the
  node; the Studio preview both ways; an AI-written widget through the MCP.

## Left to the builder

- Exact Studio wording, icons, the template's SVG.
- Monaco folding of `data:` lines (best effort).
- Whether the `srcdoc` builder parses with `DOMParser` or string insertion, as long as the CSP comes first.
