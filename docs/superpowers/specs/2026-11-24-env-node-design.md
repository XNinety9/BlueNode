# Env node — variables at four scopes — design

Date: 2026-11-24. Status: approved by the user (2026-11-24); builder questions settled by Claude with the user's delegation.

## Intent

`${VAR}` already works in any node setting and `env["VAR"]` in Function code, but the values come only
from the BlueNode process environment (set before start: easy in Docker, awkward in the desktop app,
invisible in the editor) or from subflow parameters. The user wants **nodes that hold variables**, placed
in the editor, applying at the granularity the user chooses: **one node**, **a flow** (a group of nodes
wired together), **a page** (an editor tab) or **several pages**. Secret values must stay out of the flow
files, like server passwords.

## Goals

- A core node **Env** holding a list of variables (name, value, secret or not) and a **Scope**:
  1. *Wired nodes* — the nodes it is linked to by a service wire;
  2. *Their flow* — every node connected by message wires to a node it is linked to;
  3. *This page* — every node of its tab (no wire);
  4. *Pages* — every node of the chosen tabs, or of all tabs (no wire).
- The variables reach nodes exactly as subflow parameters do: `${NAME}` in any setting, `env["NAME"]` in
  Function code. No node type changes.
- A secret variable's value goes to `secrets.yaml`, never into a flow file.
- Changing a variable restarts only the nodes that see it.

## Non-goals

- Changing variables at run time (from a message). Run-time values stay in the `flow` / `global` context.
- Importing Node-RED's tab and group `env` properties (possible later: they map to *This page* and
  *Their flow*).
- Showing, on a node, the list of variables it sees (possible later, in its Help or settings panel).

## Anti-goals

- A secret value written in clear into `flows/*.yaml` or `subflows/*.yaml`.
- A node silently getting one of two conflicting values.
- Every node of every tab wearing a new port.

## Approaches

- **Resolve at deploy, in the subflow expansion — chosen** (the only sensible way). The expansion
  (`subflows.py`, `expand` / `_Level`) already gives each concrete node an `env` dict (subflow parameters)
  that `expand_env` uses for `${…}` and Function code for `env[…]`; the deploy already restarts a node whose
  `env` changed (`NodeDef.__eq__` compares it). Env nodes only add layers to that dict.
- *Env node queried at run time, like a server*: every node type, packs included, would have to ask it.
  Rejected.
- *Replace `${…}` in the editor before saving*: secret values would land in the flow files. Rejected.

## How it works

### The Env node (`backend/src/bluenode/nodes/env.py`)

- Type `env`, label **Env**, category `servers` (my call: shared configuration nodes live there, and the
  palette's shortcuts to them too), icon `variable`, `inputs = 0`, `outputs = 0`, does nothing at run time;
  status `N variables`.
- Config:
  - `vars: list[EnvVar]`, `EnvVar = {name: str, value: str, secret: bool = False}`; `name` matches
    `^[A-Za-z_][A-Za-z0-9_]*$` (what `${…}` accepts), unique within the node; editor format `env-vars`.
  - `scope: Literal["wired", "flow", "page", "pages"]`, default `"page"` (titles: *Wired nodes*,
    *Their flow*, *This page*, *Pages*).
  - `pages: list[str]` (tab ids), editor format `flow-tab-list`, shown when `scope == "pages"`; empty means
    **all tabs**.
- A value may itself use `${OTHER}`: it is expanded against the wider layers (the process environment
  included), as `params_env` does for subflow parameters.

### Linking (scopes *Wired nodes* and *Their flow*)

- The Env node has a service output (bottom diamond, like a server). Dragging a wire from it shows an
  `env` service input (diamond, top edge) on **every** node of the tab while dragging; dropping on one
  links it. A linked node keeps its `env` diamond visible; others show none. A node may be linked to
  several Env nodes.
- Saved per node as `env_from: [<env node id>, …]` in the flow file (beside `uses`), loaded into a new
  `NodeDef.env_from: list[str]` / graph field; the editor draws them as service edges with handle
  `svc-env`.
- An Env node of another tab is used through a **shortcut** (`server-ref`, existing), listed like servers in
  the palette (Servers › the Env node's name); `resolve_server` already follows shortcuts.
- *Wired nodes* or *Their flow* with nothing linked: the Env node's status says `not linked`.
- *This page* / *Pages* Env nodes have no service output (wires to them are refused and dropped).

### Resolution at deploy (`subflows.py`)

- For each concrete node, the env is built from the widest layer to the narrowest; a narrower layer
  overrides a wider one:
  1. process environment (as today, fallback of `expand_env`);
  2. *Pages* Env nodes with an empty list (all tabs);
  3. *Pages* Env nodes whose list contains the node's tab (an explicit list beats "all tabs");
  4. *This page* Env nodes of the node's tab;
  5. *Their flow* Env nodes linked to any node of the node's group;
  6. *Wired nodes* Env nodes linked to the node.
- **Inside a subflow instance**, the inner nodes start from the instance's env (the layers above, as they
  apply to the instance node), then the subflow's own inner Env layers (4 to 6, inside the definition),
  then the **instance parameters on top: parameters always stay the narrowest** (the instance's user
  decides, the subflow author's Env nodes are defaults). Inner Env values expand `${…}` against the
  instance's env plus its parameters.
- **Group** (*Their flow*): the connected component of the linked node through message wires, within one
  level (a tab, or one subflow definition's nodes); Link nodes are not followed (my call); a subflow
  instance in the group counts as one node, and its inner nodes inherit the env through it.
- **Inside a subflow definition**: *This page* means the subflow's nodes; *Pages* is refused (validation
  error) there (my call).
- Linking an Env node to a subflow instance gives the variables to the instance's inner nodes, below the
  instance's parameters (parameters stay the narrowest).
- **Servers** (MQTT broker…): a server node gets variables from *Wired nodes* Env nodes linked to it and
  from the *This page* / *Pages* layers of **its own tab**. *Their flow* groups do not follow service wires
  (a server is shared: two groups could disagree), and a shortcut (`server-ref`) carries no env of the tab
  that uses it. To set a broker's address, link an Env node to the broker or use *This page* in its tab.
- **AI tabs** (`owner: ai`): an Env node in an AI tab reaches only AI tabs (*Pages* lists filtered, "all
  tabs" meaning all AI tabs); an Env node in a user tab reaches every tab. The AI cannot inject or override
  variables in the user's tabs (the MCP sandbox stays whole). The expansion reads each tab's `owner`.
- **Conflict**: two Env nodes of the same layer giving the same name to the same node → the expansion
  error `variable NAME is set by two Env nodes (<a>, <b>)` on that node (`ex.out.errors`), which then does
  not start and shows it. Different layers never conflict (narrower wins).
- `NodeDef.env` gets the merged dict; nothing else in the runtime changes.

### Secrets (`project.py`)

- When saving, each `vars` row with `secret: true` and a non-empty value that is not a pure `${VAR}`
  reference is written to the flow file without its value, and its value goes to `secrets.yaml` under
  `<node id>: {"vars.<NAME>": <value>}`; loading puts it back into the row. Renaming or removing a row
  drops its secret at the next save (the existing "nodes just saved" rule).
- This rides on the existing secret mechanism (pending secrets, `_commit_secrets`, mode 600, `.gitignore`).

### Editor (`frontend/`)

- `SchemaForm.svelte`: format `env-vars` (rows: name, value — masked when secret —, secret toggle, remove;
  add row; duplicate or invalid names flagged), format `flow-tab-list` (multi-select of tabs, like
  `node-list`, with an *All pages* hint when empty).
- `BlueNode.svelte` / `FlowCanvas.svelte`: the transient `env` handle while a wire is dragged from an Env
  node, the persistent one on linked nodes, `svc-env` service edges, save/load of `env_from`.
- The Env node's help explains the scopes, the order of precedence and the diamond.

### Everything that reads or writes flows

- MCP tools, the flow JSON API and the Node-RED importer carry `env_from` through (unknown to the
  importer: nothing to map).

## Testing

- Expansion: each scope alone; precedence across all layers (explicit *Pages* list over all tabs);
  parameters over inner Env nodes; a server gets its own tab's layers and wired Env, not a group's; an AI
  tab's *Pages* Env never reaches a user tab; conflict in one layer; group stops at Link
  nodes; Env linked to a subflow instance; *This page* inside a subflow; *Pages* with a list and empty;
  `${OTHER}` inside a value; redeploy restarts only nodes whose env changed.
- Project: a secret row goes to `secrets.yaml` and comes back; a pure `${VAR}` secret stays in the flow file;
  renamed row drops the old secret; `env_from` saved and loaded.
- Frontend: the two field formats; the transient handle; saving `env_from` (vitest).
- By hand: build the four scopes on two tabs, deploy, check values in a Function node's `env`.

## Left to the builder

- Wording, the exact visuals of the env-vars rows and the transient diamond.
- Where the shortcut entry for Env nodes appears in the palette, as long as it is beside the servers'.
