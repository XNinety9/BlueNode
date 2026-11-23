# Apple Home, Matter and Thread — design

## Why

The user has an Apple TV acting as the Apple Home hub (HomeKit, Matter, Thread border router). They want
BlueNode to work with HomeKit, Matter and Thread "as simply as possible", with ready-to-use nodes in the
spirit of NRCHKB (Node-RED's HomeKit bridge), shipped as a **separate git repository installed as a pack**
through *Manage palette*.

## What the three names mean here

- **HomeKit (HAP over IP)**: Apple Home's native protocol. BlueNode appears in the Home app as a bridge
  with accessories — the NRCHKB route. Python library: HAP-python (`pyhap`).
- **Matter**: a device already in Apple Home can be *shared* with a second controller (multi-admin: Home ›
  device › "Turn On Pairing Mode" gives a setup code). BlueNode then reads and drives it directly, through
  **matterjs-server** (`ghcr.io/matter-js/matterjs-server`, the successor of the archived
  python-matter-server, same WebSocket API on port 5580, `/ws`).
- **Thread**: only a radio under Matter. The Apple TV is the border router, so Matter-over-Thread devices
  are reached through Matter, with nothing Thread-specific in BlueNode.

## Goals

1. **Pack dependencies (BlueNode core)**: a pack can declare Python dependencies; they are shown in the
   install / update preview and installed into the project, not into BlueNode's environment.
2. **HomeKit (pack, part 1) — BlueNode → Home**: a *HomeKit bridge* server node and ready-made accessory
   nodes wired to it; values from flows update Home, changes made in Home (app, Siri, automations) come
   out of the nodes.
3. **Matter (pack, part 2) — Home → BlueNode**: a *Matter server* server node (client of matterjs-server),
   nodes to receive a device's changes, to send it commands, and to pair a device shared from Apple Home.

## Non-goals

- BlueNode as a Matter *device* or Matter bridge (no mature Python stack; would need the full Matter SDK
  or an external Node.js tool for what HomeKit already gives).
- A Thread radio or Thread-specific nodes; HomeKit-over-Thread (non-Matter) accessories — only Apple's
  hub reaches those.
- Controlling HomeKit (non-Matter) accessories paired to Apple Home (HAP allows one controller).
- Shipping matterjs-server inside BlueNode: it stays its own container.
- Dependencies for plain `.py` installs (only git packs get them) and for the frozen desktop build
  (it has no installer: the install says so plainly).
- Building packages from source during an install (see the security rule below).

## Anti-goals

- Code or packages installed without the user seeing them: the dependency list is part of the preview, under
  the same warning as the code.
- A pack's dependencies breaking BlueNode or another pack: they never go into BlueNode's environment and
  BlueNode's own packages always win on import.
- Re-pairing in Home after every restart or Docker rebuild: pairing state lives in the project.

## Approaches

**Pack dependencies** — chosen by the user: **1. packs declare dependencies, installed into the project**.
Rejected: **2. a `bluenode[homekit]` extra baked into the Docker image** (BlueNode would know about one
pack; outside Docker the user installs by hand); **3. nothing in core, the nodes say "HAP-python missing"**
(manual, lost on every image rebuild).

**Overall** — chosen by the user: **A. HomeKit bridge + Matter controller in one pack**, HomeKit first.
Rejected: **B. HomeKit only** (BlueNode never sees Matter / Thread devices, everything goes through
automations made by hand in Home); **BlueNode as a Matter device** (see non-goals).

## Part 0 — pack dependencies (BlueNode, branch `feature/pack-dependencies`)

- A pack may have a `requirements.txt` at the root of its repository (pip requirement lines; comments and
  blank lines allowed; options lines `-r`, `-e`, `--index-url`, `-f`… and URLs / paths are refused, so only
  named packages from PyPI with version specifiers are accepted).
- **Where**: `nodes/packs/.deps/<pack>/<tag>/`, where `<tag>` names the interpreter and platform
  (e.g. `cp313-linux_x86_64`, from `sys.implementation` + `sysconfig.get_platform()`); a marker file in it
  records the requirements' hash. `nodes/packs/.deps/` is added to the project's `.gitignore` (binaries).
- **How**: `uv pip install --target <dir> --python <sys.executable> --only-binary :all: -r requirements.txt`
  (uv is in the Docker image; fallback `python -m pip install --target … --only-binary=:all:` when uv is
  missing; neither → the install is refused with a plain message). `--only-binary` means no package's build
  code runs. Timeout (5 min), argument list, no shell, like git.
- **Preview**: the requirements are shown with the files. Install (and update, when `requirements.txt`
  changed) installs them into a temporary folder first, then validates the node files with that folder on
  the path; the preview reports install errors as problems. The final install moves the folder into place.
- **Loading**: before a pack's files load (server process and Studio worker), its deps folder for the
  current tag is **appended** to `sys.path` (BlueNode's own packages win). The worker gets it through its
  request (the list of extra paths).
- **Missing for this machine** (project copied to a Raspberry Pi, new Python): at start-up the pack's deps
  are installed for the new tag, in the background; until then the pack's files are reported "installing
  dependencies…", then loaded (catalogue event). A failure is the pack's problem, shown in the dialog, with
  a **Retry** button.
- **Remove**: the pack's deps folder goes with it. **Update**: deps reinstalled only if the hash changed;
  old folder replaced after the new one validates.
- **Version conflicts** (my call): the install is resolved with the versions already installed in
  BlueNode's environment as constraints (`-c`, generated from `importlib.metadata`), and with the other
  packs' installed dependencies too; a conflict is refused in the preview with the package named. One
  interpreter cannot hold two versions, so "first one wins" is never allowed silently.
- **Restart** (my call): an update that changes the dependencies, or a remove of a pack whose dependencies
  were imported, takes full effect at the next start: the dialog says "restart BlueNode to finish", the
  new folder is written beside the old one and swapped at start-up. Node files alone still reload live.
- **Nodes waiting for their pack** (my call): when a pack finishes loading after start-up (its dependencies
  were installed in the background), the runtime starts the deployed nodes whose type just appeared, so an
  unattended Raspberry Pi comes back by itself.
- **Shared code in a pack** (my call): besides the node files, a pack may hold one Python package (a folder
  with `__init__.py`, named like the repository with `_`, e.g. `bluenode_apple_home/`). The pack's root is
  appended to `sys.path` (server and worker), so node files import it
  (`from bluenode_apple_home.hap import …`); the worker validates a file from the checked-out folder, with
  that folder on the path. Packages, like node files, are shown in the preview.
- **A data folder for nodes** (my call): `Node.data_dir(name)` returns `<project>/<name>/` (created), added to
  the project's `.gitignore` (reusing `Project._ignore_in_git`); `NodeHarness` points it at a temporary folder.
- The Packs tab shows each pack's dependencies and their state (installed for this machine / installing /
  failed).

## Part 1 — HomeKit (pack repository)

Repository: `~/Projects/bluenode-apple-home` (my call), its own git repo, installed as pack
`bluenode-apple-home`. Node files at its root, `requirements.txt` with `HAP-python` (pinned major), a README
(pairing, Docker host network, troubleshooting), tests run against BlueNode's `NodeHarness`.

### HomeKit bridge (server node, `provides = "homekit"`)

- Config: name (shown in Home), port (default 51826), setup code (blank = generated once and kept),
  network interface / address to advertise on (blank = all).
- One HAP-python `AccessoryDriver` + `Bridge` per node, run on BlueNode's event loop.
- Pairing state (keys, setup code, accessory ids) in `data_dir("homekit")/<bridge node id>.json`, mode 600. Each accessory keeps a stable HAP id (from its node id) so Home keeps
  its room, name and automations across restarts and redeploys.
- Status: "not paired — code 123-45-678" / "paired" / errors (port taken, mDNS). The setup code and a QR
  code are shown in the node's info (help panel / status text — the builder picks what the editor allows).
- Accessories wired to it are added when they start. A stopped accessory is removed from Home only if it
  has not come back 10 s later (redeploys and bridge restarts restart it well within that), and never
  at shutdown; only then is HAP's configuration number bumped, so Home keeps rooms and automations
  (my call).

### Accessory nodes (category "Apple Home")

Ready-made nodes, each with one input and one output and a service port `bridge` (`homekit`):

| Node | HomeKit service | Simple payload |
| ---- | --------------- | -------------- |
| Switch | Switch | `true` / `false` |
| Outlet | Outlet | `true` / `false` |
| Light | Lightbulb (+ brightness, colour temperature, hue / saturation as options) | `true` / `false` or `{on, brightness, …}` |
| Button | Stateless programmable switch | `"single"` / `"double"` / `"long"` → Home automations |
| Temperature | TemperatureSensor | number (°C) |
| Humidity | HumiditySensor | number (%) |
| Light level | LightSensor | number (lux) |
| Motion | MotionSensor | `true` / `false` |
| Occupancy | OccupancySensor | `true` / `false` |
| Contact | ContactSensor | `true` (closed) / `false` (open) |
| Leak / Smoke | LeakSensor / SmokeSensor | `true` / `false` |
| Window covering | WindowCovering | position 0–100 |
| Thermostat | Thermostat | `{current, target, mode}` |
| Lock | LockMechanism | `true` (locked) / `false` |
| Garage door | GarageDoorOpener | `"open"` / `"closed"` |
| Fan | Fanv2 | `true` / `false` or `{on, speed}` |
| HomeKit accessory | any service, by name | `{Characteristic: value}` (NRCHKB style, for the rest) |

- **In**: the payload sets the values in Home. A dict sets several characteristics by name (HAP names, e.g.
  `{"On": true, "Brightness": 40}`) for every node, so the simple form is a convenience. Invalid values are
  node errors (Catch).
- **Out**: a change made from Home sends `{payload, characteristic, value, source: "homekit"}` (payload in
  the node's simple form). Values set by the flow are **not** echoed (no loops).
- Optional per node: battery level / low battery, "fault" status, manufacturer / model shown in Home.

## Part 2 — Matter (same pack)

- **Matter server** (server node, `provides = "matter"`): URL (default `ws://localhost:5580/ws`). One
  WebSocket per node, `start_listening`, reconnect with back-off, status "connected — N devices". Keeps the
  node list (from `start_listening` and `node_added` / `node_updated` / `node_removed`) and dispatches
  `attribute_updated` (`[node_id, "endpoint/cluster/attribute", value]`) to the nodes using it.
- **Matter in**: device (Matter node id), optional endpoint, what to follow — a ready choice (on/off,
  level, temperature, humidity, occupancy, contact, illuminance, battery) or a raw attribute path with
  wildcards. Sends a message per change, payload decoded (temperature / humidity divided by 100, booleans,
  level 0–254 → 0–100 %, raw value kept in `msg.matter`). Option: send the current value at start.
- **Matter out**: device + endpoint + action — ready choices (on, off, toggle, level %, colour temperature,
  open / close covering, lock / unlock) or a raw `device_command` (cluster, command, payload) /
  `write_attribute`; the message can override any of them. The result (or error) comes out of its output.
- **Matter pair**: input = the setup code shared from Apple Home (or set in its config); sends
  `commission_with_code` with `network_only: true` (the device is already on the network). Out: the new
  node id and its description, or the error.
- **Docker** (my call): the default compose file stays as it is. An opt-in `docker-compose.apple-home.yml`
  override puts BlueNode on the host network (mDNS for HomeKit, IPv6 for Matter), with matterjs-server
  (`--network=host`, its `/data` volume) and the broker reached at `localhost:1883`; the README explains it. The pack README lists the network requirements (IPv6, router advertisements, same
  LAN as the Apple TV), from matterjs-server's `os_requirements.md`.

## Tests

- Part 0: requirements parsing (refused lines), tag computation, install into a temporary folder with a
  local wheel (`--find-links` in tests only, no network), preview with a missing / bad package, load with
  the deps folder on the path (server and worker), reinstall for another tag, remove, update with changed
  requirements, uv missing → pip fallback, both missing → plain refusal.
- Part 1: each accessory node through `NodeHarness` with a real HAP-python `Bridge` but no network driver
  (or a driver bound to localhost with zeroconf mocked): payload → characteristic values; a write from a
  simulated controller → output message; no echo; state file reused (same ids).
- Part 2: a fake matterjs-server (a local WebSocket server replaying the documented messages):
  start_listening, attribute_updated dispatch and decoding, commands sent, reconnect, pair success / error.
- By hand (the user): pair the bridge in the Home app on the Apple TV; share a Matter device and pair it.

## Order

Part 0 in BlueNode (feature branch, merged into develop), then Part 1 in the new repository, then Part 2.
Each part gets its own plan.

## Left to the builder

- Exact texts, icons, the HomeKit category of each accessory, how the setup code / QR is shown.
- Which HAP-python version to pin; how its driver is driven on BlueNode's loop.
- Default values and ranges of each accessory's characteristics.
- How the Matter in / out nodes let the user find a device id (text field with help pointing at the
  matterjs-server dashboard on port 5580 is enough for now).
