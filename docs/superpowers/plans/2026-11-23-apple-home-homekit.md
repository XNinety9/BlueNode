# Apple Home pack — HomeKit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a git repository `~/Projects/bluenode-apple-home`, installable as a BlueNode pack, whose nodes make BlueNode a HomeKit bridge: a *HomeKit bridge* server node and ready-made accessory nodes that appear in the Home app (Apple TV hub).

**Architecture:** the pack ships one package `bluenode_apple_home/` (HAP glue, no BlueNode node in it) and two node files: `homekit_bridge.py` (the server node) and `homekit_accessories.py` (the accessory nodes, thin classes over one base). HAP-python's `AccessoryDriver` runs on BlueNode's event loop; its state and our own (setup code, accessory ids) live in `data_dir("homekit")`. BlueNode itself gets a `home` palette category and a Docker override for the host network.

**Tech Stack:** Python 3.13, HAP-python 5.2 (`pyhap`), BlueNode node API (`Node`, `Server`, `Field`, `NodeHarness`), pytest + pytest-asyncio.

**Spec:** `docs/superpowers/specs/2026-11-23-apple-home-design.md` (Part 1). Depends on Part 0 (branch `feature/pack-dependencies`): `requirements.txt`, the pack package, `Node.data_dir`.

## Global Constraints

- BlueNode changes go on branch `feature/apple-home` (stacked on `feature/pack-dependencies`); the pack is its own repo, branch `main`, commits with the usual co-author line.
- Pack layout (what the installer reads): root `requirements.txt` = `HAP-python>=5.2,<6`; one package `bluenode_apple_home/`; node files `homekit_bridge.py`, `homekit_accessories.py`; no symbolic link. `tests/` has **no** `__init__.py` (it must not count as a second package). `pyproject.toml` at the root is for development only (pytest config, dev deps: an editable `bluenode` from `../BlueNode/backend`, `HAP-python`, `pytest`, `pytest-asyncio`).
- Category of every node: `home` (label "Home" in the palette).
- Bridge: `type = "homekit-bridge"`, `provides = "homekit"`; accessories: `uses = {"bridge": "homekit"}`, types prefixed `homekit-`.
- Files in `self.data_dir("homekit")`: `<bridge node id>.state` (HAP-python's), `<bridge node id>.json` (ours: `pincode`, `aids`), both mode `0o600` after every write.
- Accessory ids (`aid`) are stable: allocated once per accessory node id (from 2, the bridge is 1), kept in `<id>.json`.
- The HAP server starts once every accessory known from last time is back, or 10 s after the bridge started (whichever first). A stopped accessory is removed from the bridge only if it has not come back 10 s later, and never at shutdown; only then `driver.config_changed()` and its `aid` forgotten.
- Values set by a flow use `Characteristic.set_value` (no echo); writes from Home arrive through `setter_callback` and produce one output message `{payload, characteristic, value, source: "homekit", topic: <node name>}`.

## Review Focus

- Deploy twice in a row (accessories stop and start): the accessory stays in Home with the same `aid`, `config_changed` is not called.
- Bridge restarted alone (config change): accessories restart with it (BlueNode restarts users) and keep their `aid`s.
- Port already taken (two bridges on 51826): red status "port 51826 in use", no crash, other nodes unaffected.
- A payload of the wrong shape (string to a Temperature, unknown characteristic name in a dict): a node error (Catch), nothing sent to Home.
- An accessory with no bridge wired: red status "connect a HomeKit bridge", messages are ignored with that error.

---

### Task 1: BlueNode — `home` category, Docker host network

**Files:**
- Modify: `backend/src/bluenode/node.py` (`Category` gains `"home"`), `frontend/src/lib/catalog.svelte.ts` (`Category` type and `categories`: `{ id: 'home', label: 'Home' }` after `network`), `frontend/src/app.css` (`--cat-home`, light and dark like the others)
- Create: `docker-compose.apple-home.yml` (override: `bluenode` with `network_mode: host`, `ports: !reset []`, `MQTT_BROKER: localhost:1883`; `mosquitto` with `network_mode: host`, `ports: !reset []`), README section "Apple Home" (how to run with the override)
- Test: `backend/tests/test_node_contract.py` (or the test that checks categories), `frontend/src/lib/...` existing category test if any

- [ ] **Step 1:** find the test that pins the category list (`grep -rn "desktop" backend/tests frontend/src --include=*.test.ts`); add `home` to its expectation — run, FAIL.
- [ ] **Step 2:** add the category (backend Literal, frontend list + colour) — run backend + frontend tests, `npm run check` — PASS.
- [ ] **Step 3:** `docker compose -f docker-compose.yml -f docker-compose.apple-home.yml config` prints `network_mode: host` for both services and no `ports` — PASS.
- [ ] **Step 4: Commit** — `"Palette: a Home category; Docker override for Apple Home (host network)"`

### Task 2: the pack repository and the HAP glue (`bluenode_apple_home/hap.py`)

**Files:**
- Create in `~/Projects/bluenode-apple-home/`: `README.md` (stub), `requirements.txt`, `pyproject.toml`, `.gitignore`, `bluenode_apple_home/__init__.py`, `bluenode_apple_home/hap.py`, `tests/conftest.py`, `tests/test_hap.py`

**Interfaces:**
- Produces in `hap.py`:
  - `class BridgeHost` — `__init__(self, name: str, folder: Path, key: str, port: int, pincode: str | None, address: str | None = None, advertise: bool = True, on_status: Callable[[str, str], None] | None = None, settle: float = 10.0, linger: float = 10.0)`; `pincode` `None` / `""` → the stored one, else generated (`pyhap.util.generate_pincode()`) and stored; `"123-45-678"` format otherwise (ValueError).
  - `async start() -> None` (creates the driver with `loop=asyncio.get_running_loop()`, the `Bridge`, `persist_file=folder/f"{key}.state"`; schedules the HAP server start per the settle rule), `async stop() -> None` (stops the driver if started; no removal, no `config_changed`).
  - `driver: AccessoryDriver`, `pincode: str`, `paired: bool` (property), `setup_uri: str` (property, `bridge.xhm_uri()`).
  - `attach(node_id: str, accessory_factory: Callable[[AccessoryDriver, int], Accessory]) -> Accessory` — reuses or allocates the `aid`, cancels a pending removal of that node id, adds to the bridge (or keeps the existing object when re-attached within `linger`: the factory is not called again and the same Accessory is returned), `config_changed()` only if the aid is new and the server already runs.
  - `detach(node_id: str) -> None` — schedules removal after `linger` s (bridge `accessories` dict entry removed, aid forgotten, `config_changed()`, ids file saved).
  - status callback texts: `("yellow", "starting…")`, `("yellow", "not paired — code 123-45-678")`, `("green", "paired — N accessories")`, `("red", "port 51826 in use")`, `("red", "<error>")`.
- Driver subclass `_Driver(AccessoryDriver)` overrides `persist()` / `async_persist()` to `os.chmod(persist_file, 0o600)` after the parent call.

- [ ] **Step 1: scaffold** the repo (`git init -b main`), `pyproject.toml`, `uv sync`; `tests/conftest.py` with a `host` fixture: `BridgeHost("Test", tmp_path, "b1", port=0, pincode=None, advertise=False, settle=0.2, linger=0.2)`.
- [ ] **Step 2: Write the failing tests** (`tests/test_hap.py`):

```python
async def test_pincode_generated_once_and_kept(tmp_path):
    a = BridgeHost("T", tmp_path, "b1", 0, None, advertise=False); await a.start(); await a.stop()
    b = BridgeHost("T", tmp_path, "b1", 0, None, advertise=False); await b.start(); await b.stop()
    assert re.fullmatch(r"\d{3}-\d{2}-\d{3}", a.pincode) and a.pincode == b.pincode
    assert stat.S_IMODE((tmp_path / "b1.json").stat().st_mode) == 0o600

async def test_aid_stable_across_restart(tmp_path): ...       # attach "n1","n2" → aids 2,3; new host → same aids, n2 first
async def test_server_waits_for_known_accessories(host): ...  # known ["n1"]: server not started until attach("n1") (or settle)
async def test_reattach_within_linger_keeps_accessory(host): ...  # detach + attach in < linger → same object, config_changed not called
async def test_detach_removes_after_linger(host): ...         # aid forgotten, config_changed called once
async def test_stop_removes_nothing(host): ...                # stop with attached accessories → aids still in b1.json
async def test_port_in_use_status(tmp_path): ...              # two hosts on the same fixed free port → second reports ("red", "port N in use")
async def test_bad_pincode(tmp_path): ...                     # "12345678" → ValueError
```

- [ ] **Step 3: Run** `uv run pytest tests/test_hap.py -q` — FAIL (module missing).
- [ ] **Step 4: Implement** `hap.py`; `config_changed` is spied in tests with `monkeypatch.setattr(host.driver, "config_changed", spy)`.
- [ ] **Step 5: Run** — PASS. **Commit** — `"HAP: a bridge host on BlueNode's loop (setup code, stable ids, settle and linger)"`

### Task 3: the HomeKit bridge node (`homekit_bridge.py`)

**Files:**
- Create: `homekit_bridge.py`, `tests/test_bridge_node.py`

**Interfaces:**
- Consumes: `BridgeHost` (Task 2).
- Produces: `class HomeKitBridge(Server)` — `type = "homekit-bridge"`, `label = "HomeKit bridge"`, `icon = "house"`, `category = "home"`, `provides = "homekit"`; `Config`: `name` (default "BlueNode", shown in Home), `port: int = 51826` (1024–65535), `setup_code: str = ""` (regex `\d{3}-\d{2}-\d{3}` or empty; hint "blank: generated once and kept"); `address: str = ""` (the IP address to advertise in mDNS, `check="ipv4"`; blank = HAP-python's choice — passed to `BridgeHost(address=…)` → `AccessoryDriver(address=…)`); `ADVERTISE: ClassVar[bool] = True` (tests set False); `host: BridgeHost | None`; `on_start` builds the host with `self.data_dir("homekit")` and `key=self.id`, status forwarded to `self.status`; `on_stop` stops it. Docstring = help (pairing steps in the Home app: Add accessory → More options → the bridge → the code under the node).

- [ ] **Step 1: Failing tests** — through `NodeHarness(HomeKitBridge, {"port": 0})` with `HomeKitBridge.ADVERTISE = False`: start → status text starts with `"not paired — code "`; the code equals the one in `data_dir/homekit/<id>.json`; a fixed `setup_code` is used; a bad one fails config validation; stop → `host.driver` stopped.
- [ ] **Step 2: Run** — FAIL. **Step 3: Implement.** **Step 4: Run** — PASS.
- [ ] **Step 5: Commit** — `"Nodes: HomeKit bridge"`

### Task 4: the accessory base and the simple accessories (`homekit_accessories.py`)

**Files:**
- Create: `bluenode_apple_home/accessory.py` (base logic), `homekit_accessories.py`, `tests/test_accessories.py`

**Interfaces:**
- Consumes: `HomeKitBridge.host.attach/detach` (Tasks 2–3).
- Produces in `accessory.py`:
  - `class AccessoryNode(Node)` (no `type`: a helper class) — `category = "home"`, `uses = {"bridge": "homekit"}`; class attributes `service: ClassVar[str]` (HAP service name), `characteristics: ClassVar[list[str]]` (optional ones to add), `hap_category: ClassVar[int]` (`pyhap.const.CATEGORY_*`); `Config` adds `manufacturer: str = "BlueNode"`, `model: str = ""`, `battery: bool = False` (adds `BatteryService` with `BatteryLevel`, `StatusLowBattery`).
  - Hooks subclasses override: `def to_chars(self, payload: Any) -> dict[str, Any]` (the simple form → characteristic values; ValueError with a plain message on a bad shape), `def to_payload(self, char: str, value: Any) -> Any` (a Home write → the simple form), `def setup(self, service: Service) -> None` (properties such as `minValue`).
  - `on_message`: a dict payload whose keys are all HAP characteristic names of the service (or `BatteryLevel` / `StatusLowBattery` when `battery`) sets them directly; otherwise `to_chars(payload)`. Unknown name → ValueError naming it. Values go through `set_value`.
  - No bridge wired → status `("red", "connect a HomeKit bridge")` and `on_message` raises `RuntimeError` with that text.
- Produces in `homekit_accessories.py` (each a few lines: `type`, `label`, `icon`, `service`, hooks, docstring help with the payload forms):

| Class | type | service | simple in → chars | out (Home write) |
| --- | --- | --- | --- | --- |
| Switch | `homekit-switch` | Switch | bool → On | On → bool |
| Outlet | `homekit-outlet` | Outlet | bool → On (OutletInUse = On) | On → bool |
| Temperature | `homekit-temperature` | TemperatureSensor | number → CurrentTemperature (min −50, max 100, step 0.1) | — |
| Humidity | `homekit-humidity` | HumiditySensor | number → CurrentRelativeHumidity | — |
| LightLevel | `homekit-light-level` | LightSensor | number → CurrentAmbientLightLevel (≥ 0.0001) | — |
| Motion | `homekit-motion` | MotionSensor | bool → MotionDetected | — |
| Occupancy | `homekit-occupancy` | OccupancySensor | bool → OccupancyDetected 1/0 | — |
| Contact | `homekit-contact` | ContactSensor | `true` closed → ContactSensorState 0, `false` → 1 | — |
| Leak | `homekit-leak` | LeakSensor | bool → LeakDetected 1/0 | — |
| Smoke | `homekit-smoke` | SmokeSensor | bool → SmokeDetected 1/0 | — |
| Button | `homekit-button` | StatelessProgrammableSwitch | `"single"`/`"double"`/`"long"` → ProgrammableSwitchEvent 0/1/2 | — |

Booleans accept `true/false`, `1/0`, `"on"/"off"` (case-insensitive) — one `as_bool(value) -> bool` helper in `accessory.py`, ValueError otherwise.

- [ ] **Step 1: Failing tests** — a fixture wires a started `HomeKitBridge` (advertise off, port 0) into each accessory harness (`h.node.servers["bridge"] = bridge.node`). Parametrised over the table: simple input → characteristic value read back from the HAP service; `client_update_value` on a writable char → one output with the spec's message shape; a flow input never produces an output (no echo); a bad shape → `on_message` raises ValueError; dict with an unknown name → ValueError naming it; battery option → `BatteryLevel` settable; no bridge → red status + RuntimeError.
- [ ] **Step 2: Run** — FAIL. **Step 3: Implement.** **Step 4: Run** — PASS.
- [ ] **Step 5: Commit** — `"Nodes: HomeKit switch, outlet, sensors and button"`

### Task 5: the stateful accessories and the generic one

**Files:**
- Modify: `homekit_accessories.py`, `tests/test_accessories.py`

**Interfaces:**
- Consumes: `AccessoryNode` (Task 4).
- Produces:

| Class | type | service + chars | simple in | out (Home write) |
| --- | --- | --- | --- | --- |
| Light | `homekit-light` | Lightbulb + config flags `brightness`, `color_temperature`, `color` (Hue, Saturation) | bool, or `{on, brightness, color_temperature, hue, saturation}` | `{on, brightness, …}` with only the changed key + `characteristic` |
| WindowCovering | `homekit-window-covering` | WindowCovering | 0–100 → CurrentPosition (+ TargetPosition, PositionState stopped) | TargetPosition → number |
| Thermostat | `homekit-thermostat` | Thermostat | `{current, target, mode}` (`mode`: `"off"/"heat"/"cool"/"auto"`) | `{target}` or `{mode}` |
| Lock | `homekit-lock` | LockMechanism | `true` locked / `false` → LockCurrentState (+ Target) | LockTargetState → bool |
| GarageDoor | `homekit-garage-door` | GarageDoorOpener | `"open"/"closed"/"opening"/"closing"/"stopped"` → CurrentDoorState (+ Target for open/closed), ObstructionDetected false | TargetDoorState → `"open"`/`"closed"` |
| Fan | `homekit-fan` | Fanv2 + RotationSpeed | bool or `{on, speed}` | `{on}` / `{speed}` |
| Generic | `homekit-accessory` | config `service: str` (any HAP service name, checked against `pyhap.loader.get_loader()` at start), `characteristics: str` (comma-separated optional ones) | dict of characteristic names only | `{characteristic: value}` |

- [ ] **Step 1: Failing tests** — same pattern as Task 4, one parametrised case per row and direction; Light with only `brightness` enabled refuses `hue`; Generic with an unknown service name → red status at start and messages refused.
- [ ] **Step 2: Run** — FAIL. **Step 3: Implement.** **Step 4: Run** — PASS.
- [ ] **Step 5: Commit** — `"Nodes: HomeKit light, covering, thermostat, lock, garage door, fan and any accessory"`

### Task 6: install it as a pack, README, try it with the Apple TV

**Files:**
- Modify: `README.md` of the pack (what it does, install from *Manage palette* with the repository's address, Docker override, pairing in the Home app, the node list with payloads, troubleshooting: same LAN, mDNS, port, re-pair after deleting `homekit/`)
- Test: `tests/test_as_pack.py`

- [ ] **Step 1: Failing test** — `test_installs_as_a_pack`: with BlueNode's `create_app` on a temporary project, preview + install the repository (its local path as URL) through `/api/palette/install/git/…`, assert `ok`, `requirements == ["HAP-python<6,>=5.2"]`, `package == "bluenode_apple_home"`, and every `homekit-*` type in `/api/node-types` with category `home`. Uses the real PyPI (marked `network`; skipped when `BLUENODE_OFFLINE=1`).
- [ ] **Step 2: Run** — FAIL until the repo has a commit with everything. **Step 3:** commit, run — PASS.
- [ ] **Step 4: README.** **Commit** — `"README: install, pairing, nodes"`
- [ ] **Step 5: By hand (the user):** run BlueNode from `feature/apple-home` with this pack installed, add a bridge + a Switch + a Temperature, Deploy; in the Home app, add the bridge with the code under the node; toggle the switch from the iPhone (an output in Debug) and inject a temperature (seen in Home). Then restart BlueNode: the accessories stay in their rooms.
