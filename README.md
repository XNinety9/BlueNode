# BlueNode

![BlueNode — visual flows, Python inside](docs/assets/bluenode-banner.svg)

A modern take on Node-RED: wire nodes together in a visual editor, in **Python**,
with a **native dashboard**. Specification (in French): [docs/cahier-des-charges.md](docs/cahier-des-charges.md).

## Run it with Docker

```bash
docker compose up --build      # BlueNode + a Mosquitto broker → http://localhost:1890
```

The project lives in the `bluenode-data` volume (seeded with the example on first start,
`BLUENODE_EXAMPLE=1`). To use your own folder instead, mount it on `/data`:

```bash
docker build -t bluenode .
docker run -p 1890:1890 -v "$PWD/my-project:/data" -e MQTT_BROKER=192.168.1.10:1883 bluenode
```

**Apple Home (HomeKit, Matter).** The Home app finds BlueNode through mDNS, which does not cross Docker's
bridge network: run BlueNode on the host network with the override file (the broker follows, at
`localhost:1883`):

```bash
docker compose -f docker-compose.yml -f docker-compose.apple-home.yml up --build
```

The nodes themselves come from the `bluenode-apple-home` pack (*Manage palette* › Install from git); they sit
in the palette's **Home** category.

Node configs can reference environment variables: `${MQTT_BROKER:-localhost:1883}`
(resolved when the node starts; the project keeps the placeholder).

## Run it without Docker

Requirements: Python ≥ 3.13 with [uv](https://docs.astral.sh/uv/), Node.js ≥ 20.

```bash
# 1. build the UI once (the runtime serves it)
cd frontend && npm install && npm run build && cd ..

# 2. start the runtime on the example project
cd backend && uv run bluenode run ../examples/home
# → http://localhost:1890
```

### Access and security

BlueNode has no login yet: whoever can reach its port can edit and run flows. Keep it on a
network you trust (or behind a reverse proxy that authenticates). Two protections are built in:

- requests to the API and its WebSocket that come from **another website** are refused (a page you
  visit cannot drive the BlueNode running on your machine). Behind a reverse proxy that changes
  the `Host` header, list the public address: `BLUENODE_ALLOWED_ORIGINS=https://home.example.org`;
- the same goes for the **MCP server** at `/mcp` (see below); set `BLUENODE_MCP_TOKEN` to also
  require a token from AI clients;
- endpoints you create with **HTTP in** and **WebSocket** nodes are yours and stay open to other sites.

Project files are written atomically (a power cut during a save leaves the previous version).

### Developing the UI

Run the runtime as above, then in another terminal:

```bash
cd frontend && npm run dev   # http://localhost:5173 — API calls are proxied to :1890
```

### Tests

Branches follow git flow: work happens on `feature/*` branches off `develop`, and `main` only moves
on releases (tagged `vX.Y.Z`).

CI (GitHub Actions) runs both on every push to `main` and `develop` and on pull requests, builds the
multi-arch Docker image (amd64 + arm64; pushed to `ghcr.io` only from `main` and `v*` tags) and runs a
deep fuzzing campaign every night.

```bash
cd backend && uv run pytest        # runtime + every node (see backend/tests/README.md)
cd frontend && npm run check       # type-check the UI
```

**The test project** `examples/tests` checks every node end to end, in real flows: about 190 checks,
one per behaviour, each a row "inject → node(s) under test → check → Light". Open it with
`cd backend && uv run python scripts/node_tests/run.py` (add `--build` to regenerate it first): it
starts a small MQTT broker on `localhost:1883` when none runs there, then the project. The
dashboard page **Tests** has one Light per check and a summary, the page **Widgets** the widgets under
test. `backend/tests/test_example_tests.py` serves it for real (with a small in-memory MQTT broker)
and requires every check to be green. The project is generated: add a case to
`backend/scripts/node_tests/cases.py`, then run `uv run python scripts/node_tests/build.py` in `backend`.

## Desktop app (experimental)

The same runtime and UI in a native window: no Docker, no browser. The server listens on
localhost only (port 1890, or the next free one) and stops cleanly when the window closes.

```bash
cd frontend && npm run build && cd ..
cd backend && uv sync --extra desktop
uv run bluenode-desktop                    # per-user project (~/.local/share/bluenode/project on Linux)
uv run bluenode-desktop ../examples/home   # or any project folder
uv run bluenode-desktop --lan              # also serve the network (dashboard on a phone)
```

A project can be open in one BlueNode at a time (`.bluenode.lock`). On Linux the window uses
Qt WebEngine (pip wheels, nothing to install system-wide); on Windows and macOS, the OS web view.

Closing the window keeps BlueNode running in the **system tray** (flows, shortcuts…): *Quit
BlueNode* in the tray menu stops it (`--no-tray` to quit with the window). On Linux the app adds
itself to the application launcher (`~/.local/share/applications/dev.bluenode.BlueNode.desktop`).

The palette gets a **Desktop** category, in the desktop app only:

| Node | What it does |
| ---- | ------------ |
| **Hotkey** | a global keyboard shortcut starts a flow (Linux: XDG GlobalShortcuts portal — KDE, GNOME 48+, Hyprland; macOS/Windows: pynput) |
| **Notification** | desktop notification, with up to 3 buttons whose clicks come back into the flow |
| **Clipboard** | write the payload to the clipboard, or read it |
| **Clipboard watch** | a message each time text is copied |
| **Ask** | asks a question in a small window (buttons, optional text field); the answer goes on in the flow |
| **Session** | screen locked / unlocked, computer going to sleep / waking up (logind on Linux) |
| **Open** | opens a URL, file or folder with its default application |
| **Keep awake** | prevents sleep (and optionally the screen saver) while on (`systemd-inhibit`, `caffeinate`) |
| **Active app** | the application in front changed (Hyprland, X11, macOS) |
| **Idle** | nobody used the computer for N minutes, then back (Wayland idle notifications, `xprintidle`, macOS) |
| **Power** | mains / battery and battery level (UPower, `pmset`) |
| **Media control** / **Now playing** | play, pause, next…; what is playing (MPRIS players on Linux) |

The example project (`examples/home`) has a **Desktop** tab that uses each of them: a shortcut that asks
for a note, a copied link offered to open, the music paused when the screen locks, the song shown as it
changes, the screen kept on while a video player is in front, a low battery warning…

On Hyprland, bind the shortcut yourself (the node's status shows the name), e.g.
`bind = CTRL ALT, B, global, dev.bluenode.BlueNode:ctrl-alt-b`. A flow using these nodes still
loads on a server, where they show *desktop app only*.

Two new core nodes work everywhere, server included: **Exec** (run a command: stdout, stderr and exit
code on three outputs; the payload is passed as one argument, never as shell code) and **Watch**
(a message when files change in a folder). Node-RED's `exec` and `watch` nodes now import as them.

Standalone build (one folder, no Python needed on the target):

```bash
uv run --project backend --extra desktop --with pyinstaller --with uv pyinstaller desktop/bluenode.spec
dist/BlueNode/BlueNode
```

## Server nodes

A connection shared by several nodes — an MQTT broker today — is a node of its own, in the
**Servers** category. It has no message ports, only a service port (a diamond, at the bottom);
nodes that need it (MQTT in, MQTT out) have a service port at the top, named after what they need
(`broker`). A dashed wire between the two says, on the canvas, which node uses which server; the
editor only lets you wire a server of the right kind, and one per port.

- One connection per server node, shared by every node wired to it; its status (connected,
  connecting…) shows under it. Changing it restarts it and the nodes using it, nothing else.
- Service wires stay within a tab: to use a server of another tab, drop its **shortcut** from the
  palette (Servers › the server's name) and wire the shortcut.
- Passwords are not written in the flow files: they go to `secrets.yaml` in the project folder
  (mode 600, added to the project's `.gitignore`). `${VAR}` reads them from the environment instead.
- Flows written before server nodes existed (MQTT nodes with a `broker` setting) are migrated when
  the project loads: one broker node per address, shortcuts in the other tabs, wires added.
  The Node-RED import does the same with Node-RED's `mqtt-broker` configuration nodes.

## Variables (Env node)

An **Env** node (palette › Servers) holds variables that other nodes read as `${NAME}` in any setting and
`env["NAME"]` in Function code. Its **Scope** says which nodes see them:

- **Wired nodes** — drag a wire from its diamond: an **env** diamond shows on every node while you drag;
  drop it on the nodes that need the variables (a node may take several Env nodes).
- **Their flow** — the nodes connected by message wires to a node it is linked to (Link nodes end the group).
- **This page** — every node of its tab, no wire (inside a subflow: the subflow's nodes).
- **Pages** — every node of the chosen tabs, or of all tabs when none is chosen, no wire.

The narrowest scope wins: Wired nodes, Their flow, This page, Pages (a list of tabs before "all tabs"),
then the environment BlueNode runs in. Inside a subflow, the instance's parameters win over everything. Two
Env nodes of the same scope giving one node the same variable stop that node with an error. A value may
use `${OTHER}` from a wider scope; changing a value restarts only the nodes that see it.

- **Secret** variables go to `secrets.yaml`, not to the flow files (`${VAR}` as a value reads it from the
  environment instead).
- A **server** (MQTT broker…) gets the variables of the Env nodes linked to it and of This page / Pages of
  its own tab, not those of a flow's group. An Env node of another tab is used through its **shortcut**.
- An Env node in a tab made by an **AI client** reaches only the AI's tabs. Your secret variables never reach
  the AI's tabs, and an AI client reading your tabs (MCP `get_flow`) sees secrets and passwords empty.

## Dashboard

Dashboard nodes (Button, Switch, Slider, Text, Light, Gauge, Chart…) each own a widget; place them on a page
in edit mode. The **Flow view** widget shows a flow tab, live, in a cell: statuses, messages pulsing
on the wires. Tapping an Inject node injects, a Button presses it, a Switch toggles it; tapping
another node shows its status and last message.

**Chart** draws every kind of chart from one node: pick its **Type**, and the node reads what that type
needs (the editor shows only the settings that apply).

| Types | Each message |
|---|---|
| Area, Line, Steps, Stacked areas, Bars over time, Points over time | adds a point: `payload` a number, in the series `msg.topic`; or `{"temp": 21, "hum": 40}`, a point per series |
| Bars, Horizontal bars, Grouped bars, Stacked bars, Pie, Donut, Radar | replaces the chart: `{"Living room": 21, "Kitchen": 19}`, or series `{"2025": {"Jan": 3}, "2026": {"Jan": 5}}`; a number with `msg.topic` sets that label |
| Histogram, Box plot | adds a number, as over time; the chart counts them in **Bins** ranges, or draws min, quartiles and max per series |
| Candlesticks | adds a number; each **Period** is a candle: first, highest, lowest and last value |
| Funnel, Treemap | replaces the chart, as by category (one series) |
| Scatter, Bubbles, X/Y line | adds a point `{x, y}` (and `size` for bubbles) to the series `msg.topic`; `[[x, y], …]` replaces it |
| Heatmap | sets a cell `{"x": "08:00", "y": "Mon", "value": 3}`; a list of cells replaces them all |
| Calendar | sets days `{"2026-11-26": 12.4}`, one square per day; or `msg.topic` a date and a number |
| Sankey | flows between names: `[{"from": "Solar", "to": "House", "value": 3}, …]` replaces them; one link sets that pair |

Over time, a chart keeps a number of points or a window (the last hour…), and can aggregate per period
(average, min, max or sum per minute…). Every chart takes a unit, Y bounds, a legend, and Node-RED's chart
data; `msg.reset` clears it. With **Keep after restart**, the data is kept in the project's `charts/` folder (out
of git) and comes back after a restart or a redeploy. Charts are drawn by ECharts, fetched the first time a page shows one; the
page **Charts** of `examples/tests` has one of each.

**Light** is a status light: `true`, `ok`, `on` or `1` shows the OK color, `false`, `ko`, `off` or `0`
the KO color, and any CSS color is shown as is; `msg.label` overrides its text, and **Property** picks
which message property is read (e.g. `ok`).

**Ready-made widgets** — **Clock** (hands or digits; a click switches), **Timer** (a countdown with preset
buttons, run by the server: its **done** output fires even with no dashboard open), **Calendar** (a month,
your events — `{"2026-12-24": "Christmas Eve"}` — and optionally France's public holidays; a click on a day
sends it out) and **Alerts** (a list to acknowledge: a text, `{level, text, source}` or a Catch node's
message adds one; wire a Link in to collect alerts from every tab). They are HTML widgets shipped with
BlueNode (`bluenode/clock`…, read-only); the Widgets tab of `examples/home` uses all four.

**Custom widgets** — a widget with its own look: one file `widgets/<name>.html` in the project (HTML, CSS and
JavaScript inline; an SVG pasted in, images as `data:` URLs; 2 MB at most), made in the Node Studio or by an
AI. Show it with a **Custom widget** node: it keeps one value per message topic (`topic` `salon`, `payload`
`{"on": true}`) and hands the widget an object `{"salon": {"on": true}, …}`; a message without topic replaces
it all, `msg.reset` clears it. What the user does on the widget comes out of the node. A node of yours can
have its own widget too: `widget = "html:<name>"` in its class, then `self.ui.set(…)` and `on_widget`.

In the widget, `bluenode.onValue(fn)` receives the value, `bluenode.send(value)` sends an event out of the node
(a click for the flow to act on), `bluenode.set(topic, value)` changes the widget's own state (a mode, a choice:
the node keeps it, every screen shows it, nothing goes out; `bluenode.set(value)` replaces it all),
`bluenode.config` holds the node's settings (never its passwords), and the CSS variables `--bn-bg`,
`--bn-surface`, `--bn-text`, `--bn-muted`, `--bn-border`, `--bn-accent`, `--bn-ok`, `--bn-warn`, `--bn-danger`
and `--bn-font` follow the light or dark theme. A widget runs in an **isolated frame**: it cannot read your
session, call BlueNode's API, touch the page or load anything from the network; one that tries to leave its
frame is stopped. It can still, once, send what it shows to another address by trying to leave: install
widgets you trust, as for nodes. A pack may ship widgets in its own `widgets/` folder (named `<pack>/<name>`,
read-only), listed in the install preview.

**Kiosk mode** — for a wall or rack screen: `http://<host>:1890/#/dashboard?page=<Page>&kiosk` shows
that page full screen, without the app bar or toolbar, its rows stretched to fill the screen height
exactly (e.g. a 1280×400 rack display). The ⛶ button of the dashboard opens it; Escape leaves it.

## Subflows

A subflow packages a group of nodes as one reusable node. Select nodes and press **Ctrl+Shift+G**
(or the toolbar's group button) — wires entering the selection become its input, each wire leaving
it an output — or click **New subflow** in the palette. Double-click an instance to edit the
subflow; changes apply to every instance.

- **Ports**: an `input` node (at most one input) and `output` nodes, each feeding output *port* n.
- **Parameters** (text, number, yes/no) appear in every instance's form. Inside, use them as
  `${name}` in any text field and as `env["name"]` in Function code; `${VAR}` in a parameter value
  refers to the parent's parameters or the environment.
- **Scope**: each instance has its own `flow` context; Catch/Status nodes inside see only that
  instance; errors not caught inside go to the parent flow's Catch nodes (watching the instance).
- **Description** (Markdown) is the instance's help in the editor.
- Saved as `subflows/<id>.yaml` in the project. At deploy, instances are expanded into their inner
  nodes (ids `<instance>~<node>`), so subflows cost nothing at run time.

## Manage palette

The **Manage palette** button under the palette opens a dialog to get more nodes and shape the palette.

- **Install a node from a `.py` file** (a Node Studio file shared by someone): it goes to the project's
  `nodes/` folder, like the nodes you write in the Studio.
- **Install a pack from a git repository** (an `https://` or `ssh://` URL, optionally a branch or tag):
  the node files at the root of the repository go to `nodes/packs/<pack>/`. **Update** fetches the new
  commit and shows what changes, including the node types it removes; **Remove** takes the pack away.
  The server needs `git` (the Docker image has it).
- **Duplicate a node** (right-click it in the palette, or its Help panel): any node, built-in included,
  becomes a project node with a new name, opened in the Node Studio to be changed. The original stays
  as it is.
- **Show or hide categories** of the palette (remembered by your browser). Nodes of a hidden category
  keep working in your flows.

**A pack's Python dependencies.** A pack may list the Python packages it needs in a `requirements.txt` at the
root of its repository: named packages with versions only (`HAP-python>=4.9,<5`; no `-r`, `-e`, options, URLs or
paths), installed as ready-made binaries only (nothing of a package runs while it is installed). They are shown
in the preview and installed into the project, in `nodes/packs/.deps/<pack>/<machine>/` (left out of git), never
into BlueNode's own environment, whose packages always win. A package that would clash with the version
BlueNode or another pack uses is refused in the preview. The server needs `uv` or `pip` (the Docker image has
`uv`).

- **In the standalone desktop app**, BlueNode uses the `uv` it ships. The first time a pack needs dependencies,
  uv downloads a Python 3.13 into the app's data folder (about 30 MB, 105 MB on disk; the network is needed
  once), unless the machine already has a Python 3.13 for the same architecture, which is used as is. Nothing
  is downloaded at start-up, nor for a pack without dependencies. Not on musl Linux (Alpine): run BlueNode with
  Python or Docker there. A known limit: the app holds only the parts of its own packages it uses itself; a
  pack's dependency that needs one of those packages gets the app's copy, and fails with an `ImportError` if it
  uses a part the app left out — such a pack needs BlueNode run with Python or Docker.

- **Another machine** (a project copied to a Raspberry Pi, a new Python): BlueNode installs the dependencies for
  it in the background at start-up, then starts the nodes waiting for them. Without network, the Packs tab says
  why, with a **Retry** button.
- An **update** that changes the dependencies of a pack whose packages are in use, or the **removal** of such a
  pack, finishes at the next restart of BlueNode (the dialog says so).
- A pack may also ship **one Python package** (a folder with `__init__.py` at its root, e.g. `my_pack_lib/`): its
  node files import it (`from my_pack_lib import …`). Its name must not be one an installed module already uses.

Installed nodes live in the project: copy the project and they follow. Before any install or update you
see the code and the nodes it holds: **that code runs on the BlueNode server with the server's rights**,
so install only what you trust.

Packs to try: [Apple Home](https://github.com/XNinety9/bluenode-apple-home) (HomeKit); [Voice](https://github.com/XNinety9/bluenode-voice)
(microphone, speech to text, text to speech, voice activity).

## Ask an AI to build flows (MCP)

BlueNode serves an [MCP](https://modelcontextprotocol.io) server at `/mcp`. Connect an AI client to it
and ask, in your words: *"make me a flow that reads the living room temperature from MQTT and warns me
above 26 °C"*. The AI reads the node help, builds the flow, deploys it, sends it a test message and
reads the Debug output to fix what does not work.

```bash
# Claude Code
claude mcp add --transport http bluenode http://<host>:1890/mcp
# with BLUENODE_MCP_TOKEN set on the server
claude mcp add --transport http bluenode http://<host>:1890/mcp --header "Authorization: Bearer <token>"
```

- **The AI works in its own tabs**, marked **AI** in the editor. It can read all your tabs (to reuse
  your MQTT broker, for instance, through a shortcut node), but it cannot change, delete or trigger
  anything in them.
- **Every AI change can be undone**: the editor shows a notification with **Undo**. Undo goes back one
  change at a time, and is refused when you edited the tab since (your edits are kept).
- **Right-click an AI tab → Keep as my flow** to take it over: the AI can no longer change it.
- **Dashboard widgets**: the AI can also write [custom widgets](#dashboard) (`list_widgets`, `get_widget`,
  `write_widget`, `delete_widget`) and show them with a Custom widget node in its tabs. It changes only the
  widgets it made (they start with `<!-- bluenode: owner=ai -->`; remove that line to take one over).
- An AI change never overwrites what you are editing: with nothing edited, the editor reloads at once;
  otherwise it tells you the flows changed, as for a deploy from another window.

## Importing from Node-RED

In Node-RED, **Menu → Export → JSON**; in BlueNode, the import button next to the flow tabs (or
**Ctrl+K → Import Node-RED flows…**): paste or pick the file, read the report, add to the project,
then Deploy.

- Core nodes (inject, debug, switch, change, range, delay, trigger, filter, template, MQTT, HTTP,
  WebSocket, file, catch/status, dashboard widgets) become their BlueNode equivalent.
- Switch / Change nodes with several rules become a Function node with readable Python code
  implementing the same rules.
- **Function nodes keep their JavaScript as a comment**: port it to Python. Until then they drop
  messages and show a yellow status.
- Link in / link out / link call become BlueNode's Link nodes, joined by a channel name, across tabs.
  Junctions disappear: their wires are connected directly.
- Node-RED subflows become BlueNode subflows (ports, parameters, instances).
- Anything without an equivalent becomes a placeholder Function node keeping its original settings
  as a comment. Every approximation is listed in the report.

## Writing a node

### In the app: the Node Studio

Open **Studio** in the top bar: create a node from a template, edit it in Monaco (with BlueNode
completions), see its palette look and generated config form live, and run it on a test bench
(messages, waits, widget values → outputs per port, statuses, logs, errors with line numbers).
Runs happen in a separate process with a timeout, so broken code can't affect your flows.

Valid nodes are saved to the project's `nodes/` folder and appear in the palette immediately.
**Widgets** (under the node files): create a dashboard widget from a template (**Clickable plan**, **Blank**),
edit it with a live preview in the current theme, drive it with a sample value and see what it sends. Drop an
image on the editor to put it in the file (SVG as markup, PNG/JPEG/GIF/WebP inline). A node with
`widget = "html:<name>"` shows its widget in the preview: the test bench's values feed it, and a click on it
adds a *Widget value* step. Exporting such a node as a plugin puts its widget in the zip, to copy into a project.

A good result can be saved as a test case (`nodes/<name>.tests.yaml`); BlueNode generates
`nodes/tests/test_<name>.py`, runnable with `pytest nodes/tests`. **Export as plugin** downloads
a pip-installable package.

### By hand

```python
from pydantic import Field
from bluenode.node import Node

class Multiply(Node):
    """Multiplies the payload."""
    type = "multiply"
    label = "Multiply"
    category = "logic"
    icon = "x"                      # any lucide icon name

    class Config(Node.Config):      # → the editor's form is generated from this
        factor: float = Field(default=2.0, title="Factor")

    async def on_message(self, msg, send):
        msg["payload"] *= self.config.factor
        await send(msg)
```

Package it with an entry point and `pip install` it — the runtime discovers it:

```toml
[project.entry-points."bluenode.nodes"]
my_nodes = "my_nodes"   # a module exposing NODES = [Multiply]
```

**Files of a node.** `self.data_dir("homekit")` returns the project folder `homekit/` (created, and added to the
project's `.gitignore`): the place for what a node must keep across restarts, such as pairing keys. Names are
lowercase letters, digits, `-` and `_`; in tests (`NodeHarness`) it is a temporary folder.

**Field rules.** A `str` field can say what it accepts. `check=` takes a shortcut name or a list of
them, `regex=` a regular expression the whole value must match, and `hint=` the help shown under the
field (with `regex=`, also the error message when it fails). The runtime checks them at deploy, the
editor while you type, and `${VAR}` values once expanded. `check=` and `regex=` need a plain `str`
field, not `str | None`.

```python
from bluenode.node import Field, Node

class Config(Node.Config):
    name: str = Field("main", title="Name", check="lowercase", min_length=3, max_length=20)
    port: int = Field(1883, title="Port", ge=1, le=65535)
    code: str = Field("AB-123", title="Code", regex=r"[A-Z]{2}-\d{3}",
                      hint="Two capitals, a dash, three digits (AB-123)")
```

The shortcuts are `lowercase`, `uppercase`, `letters`, `digits`, `alphanumeric`, `slug`, `identifier`,
`ipv4`, `hostname` and `required`. The empty string passes every shortcut and regex except `required`;
the numeric and length bounds (`ge`, `min_length`…) still apply. A regex must be portable, so that
Python and the browser agree: no named groups, lookbehind, back-references, inline flags, `\s`, `\S`,
`\A` or `\Z`.

## Layout

| Path | Content |
| --- | --- |
| `backend/src/bluenode/` | Runtime: `node.py` (Node API), `runtime.py` (routing, deploy), `subflows.py` (subflow expansion), `server.py` (REST + WebSocket), `project.py` (YAML project folder), `nodes/` (built-in nodes) |
| `backend/tests/` | Tests — every node is tested against the checklist in `tests/README.md` |
| `frontend/` | Editor + dashboard (Svelte 5, Svelte Flow) |
| `examples/home/` | Example project (flows as YAML, function code as `.py`) |
| `examples/tests/` | Test project, generated by `backend/scripts/node_tests/`: one self-checking flow per node behaviour, all green on its **Tests** dashboard page (`backend/tests/test_example_tests.py` runs it) |
| `docs/` | Specification |
