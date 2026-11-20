# MCP server — design

## Why

The user wants to ask an AI assistant "make me a flow that does X, then Y" and get a working flow in
BlueNode. For now the request is typed in the user's own AI client (Claude Code, Claude Desktop, any
MCP client), which connects to BlueNode through MCP; a chat inside BlueNode may come later and would
reuse the same tools.

## Goals

- BlueNode serves an MCP server. An AI client connected to it can learn the available nodes, read the
  project, build flows, deploy them, run them and read what they output, so it can fix its own mistakes.
- **The AI works in its own tabs** (chosen by the user, option A): it creates tabs marked as AI tabs,
  deploys and tests them freely, and cannot change the user's tabs. It can read every tab (to reuse a
  broker, see how things are done).
- Every change the AI makes can be undone in one click in the editor.

## Non-goals

- A chat panel inside BlueNode.
- The AI editing subflows, the dashboard layout or Studio nodes (it can use existing subflows and
  nodes in its flows).
- Authentication of the REST API (unchanged: it has none today).

## Anti-goals

- The AI changing what runs in the user's tabs, or triggering their nodes (an inject that switches a
  real light).
- A user's undeployed edits in the editor lost because the AI deployed meanwhile.

## Approaches

Chosen by the user: **A — the AI's own tabs**. Rejected: B (the AI edits every tab, with a history: a
mistake hits the real home automation), C (drafts the user deploys: the AI cannot test what it builds).

Transport (my call): **streamable HTTP, served by BlueNode itself at `/mcp`**, with the official `mcp`
Python SDK. It works wherever BlueNode runs (Docker on the server, desktop app) with no extra process,
and clients connect with a URL (`claude mcp add --transport http bluenode http://<host>:1890/mcp`).
Rejected: a stdio command (`bluenode mcp`) proxying the REST API — one more process to install on the
client's machine; it can be added later on top of the same tools.

## AI tabs

- A tab has an `owner`: `""` (the user's, default) or `"ai"`. Stored in the flow file (`owner: ai`,
  omitted for the user's tabs), carried by the API (`ApiTab.owner`) and kept by the editor through its
  own deploys.
- The editor shows a small **AI** badge on these tabs. The user can edit them like any tab. The tab's
  context menu gets **Keep as my flow** (owner back to `""`: the AI can no longer change it).
- The AI may only create, change, delete, trigger (inject / send a message) nodes of AI tabs. Reading is
  allowed everywhere.

## Tools

Names and arguments (JSON), each with a description written for the AI:

- `list_node_types()` → every node type: `type`, `label`, `category`, `description`, `inputs`, `outputs`.
- `get_node_type(type)` → the help (markdown) and the config JSON schema of one type.
- `list_flows()` → every tab: `id`, `label`, `owner`, node count; plus the subflows usable as nodes.
- `get_flow(tab_id)` → the tab's nodes in the project-file shape:
  `{id, type, x, y, config, wires: [[ids per output]]}`, plus service wires.
- `validate_node(type, config)` → the config errors (the editor's live check: `/validate`).
- `create_flow(label, nodes)` → creates an AI tab with those nodes (same shape as `get_flow`; `x`/`y`
  optional: missing positions are laid out left to right by wire depth), deploys it, returns the tab id,
  the config errors and the deploy errors per node.
- `update_flow(tab_id, nodes, label?)` → replaces the whole content of an AI tab, deploys, same result.
- `delete_flow(tab_id)` → removes an AI tab, deploys.
- `inject(node_id, payload?)` → triggers an inject node, or sends `{payload}` to any node, of an AI tab.
- `read_debug(tab_id?, limit=50, since?)` → the latest console entries (debug output, errors), optionally
  of one tab, with their `id` so the next call can pass `since`; and the current status of each node of
  that tab.

The server's MCP `instructions` explain the model briefly: messages are dicts with `payload`, wires per
output, ids must be unique in the project, test with `inject` + `read_debug`, servers (MQTT broker…) are
reused through a `server-ref` node pointing to the user's server node.

## How a change is applied

- Built from what is deployed (`runtime.flows`), never from the editor: the user's tabs are passed on
  unchanged, only the AI tab is replaced. The same lock as `PUT /api/flows`; the revision moves on, so an
  editor with undeployed edits gets the existing "deployed from another editor" conflict on its next
  deploy instead of overwriting.
- Node ids that already exist in another tab are refused with a clear error (the AI picks others).
- Each change is recorded in an in-memory history (last 50): `{id, time, tab_id, label, before}` where
  `before` is the tab as it was (`None` when the AI created it). The runtime emits a bus event
  `{"t": "ai-change", "id", "tab", "label", "action": "created|updated|deleted"}`.

## Undo in the editor

- On `ai-change` the editor shows a toast: `AI updated “<label>”` with an **Undo** button (and reloads the
  flows as it does for any deploy from elsewhere).
- Undo calls `POST /api/ai/undo/<id>`: restores `before` (recreates a deleted tab, removes a created one)
  and deploys. Refused (409) when the tab is no longer an AI tab or was changed since by someone else.
- Only the latest change of a tab can be undone (undoing goes back one step at a time).

## Security

- `/mcp` is on by default, like the REST API, on the same port.
- `BLUENODE_MCP_TOKEN`: when set, `/mcp` requires `Authorization: Bearer <token>`; the README says to
  set it when BlueNode is reachable from untrusted machines.

## Tests

- The tools called in-process through the SDK's client (memory transport) against a real `Runtime`:
  each tool; the AI tab rules (refused on a user tab: update, delete, inject); a created flow runs
  (inject → debug readable through `read_debug`); id collisions; layout of nodes without positions.
- History and undo: create / update / delete then undo; undo refused after "Keep as my flow".
- `owner` round trip: project file, API, editor deploy (vitest on the conversion helpers).
- The HTTP mount: `/mcp` answers an MCP `initialize`; the token is enforced when set.

## Left to the builder

- Exact tool descriptions and instructions text (short, concrete, with one example flow).
- Toast look (reuse the existing toast / notification style).
