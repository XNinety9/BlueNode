# Link in / Link out / Link call and Complete — design

## Why

Second batch of the Node-RED parity work (after parsers, split and join). Node-RED's link nodes let a
flow send messages to another part of the project without a wire, across tabs, and call a shared part
like a function. They are the nodes imported Node-RED flows meet most often without a translation:
today the importer turns a link inside one tab into a direct wire, drops a link to another tab with a
warning, and does not support link call. Complete lets a flow react when a node has finished with a
message.

## Goals

- Four new built-in nodes in the `common` category: `link-in`, `link-out`, `link-call`, `complete`.
- Links between tabs work, and link call returns the answer of the part it calls.
- The editor shows where a link goes.
- The Node-RED importer converts link in / out / call to these nodes (no more dissolving or dropping),
  and complete to `complete`.

## Non-goals

- Linking into or out of a subflow instance from outside it.
- A visual picker of target nodes (Node-RED's checkbox tree): links are by name.

## Anti-goals

- A link that silently goes nowhere. A link out or link call whose channel has no link in shows it
  (status) and the editor marks it.
- A link call that waits forever: it has a timeout.

## Approaches

Chosen by the user: **A — links by name (a channel)**. A link out named `alerts` sends to every link in
named `alerts`, on any tab. Rejected: **B — links by selection** (Node-RED's way: the link out lists the
link in nodes it targets); it needs a cross-tab picker and leaves broken references when a link in is
deleted.

How the runtime finds the targets (my call, the only fit): the runtime keeps, per scope, the running
link in nodes by channel, rebuilt at each deploy; link out and link call ask it. The alternative, each
node scanning the others at each message, is slower and duplicates the scope rules.

## The nodes

### Channel

Link in, link out and link call have a **Channel** field: free text, trimmed, case-sensitive. The editor
suggests the channels already used in the project. Scope: top-level tabs share one namespace (links
cross tabs); inside a subflow instance, links only reach link nodes of the same instance.

### link in (`link-in`)

- No input wire, 1 output. Config: **Channel**.
- Sends on every message a link out or link call delivers to it.

### link out (`link-out`)

- 1 input, no output. Config: **Mode** `send` (default) or `return`; **Channel** (send mode only).
- `send`: delivers a copy of the message to every link in of the channel (the first one gets the
  original, like a wire fan-out). No link in: status red `no link in "alerts"`, the message is dropped
  (no error: a missing listener is not a failure of the message).
- `return`: sends the message back to the link call that started it (see below). A message that did
  not come through a link call is an error (Catch).

### link call (`link-call`)

- 1 input, 1 output. Config: **Channel** (empty = take it from `msg.target`, Node-RED's dynamic mode),
  **Timeout (s)** (default 30, > 0).
- Delivers the message to the link in of the channel, and sends on its output the message that a link
  out in `return` mode gives back. The channel must have exactly one link in: none or several is an
  error.
- The return path is a stack in the message, `msg._linkSource` (Node-RED's name): each call pushes
  `{node, id}`; return pops it. Nested calls work.
- No return within **Timeout**: an error (Catch) with the original message; a late return is dropped.

### complete (`complete`)

- No input wire, 1 output, fed by the runtime like Catch and Status. Config: **Complete from**: a
  node list (same flow), like Catch's "selected nodes"; no "all nodes" option (as in Node-RED).
- Sends a copy of a message when a watched node has finished with it: its handler returned without
  error. An error goes to Catch, not to complete.
- Nodes that keep a message for later report completion when they are done with it, not on return:
  Delay (when the message is sent on), link call (when the answer is sent, or on timeout: no completion
  then). Other nodes complete on return; for Join that is when the message is collected, as in
  Node-RED.
- The mechanism: the base class completes on return unless the node class sets `defers_completion =
  True`; such a node calls `self.complete(msg)` itself.

## Editor

- A dashed line, not selectable or editable, between a link out (send) or link call and each link in of
  its channel on the same tab. It pulses like a wire when a message goes through (the runtime emits a
  `wire` event with the id `link:<from>-><to>`).
- When a target is on another tab, the node shows a small label `→ <tab name>` (several tabs: `→ 2
  tabs`); clicking it opens that tab.
- A link out (send) or link call whose channel has no link in anywhere gets the same warning mark as a
  node with a config problem.
- The Channel field is a text input with suggestions (a new field format `link-channel`).

## Importer

- Node-RED link in → `link-in`. Its channel is its name when the name is unique among link ins, else
  the name plus a short suffix (`alerts-2`), else (no name) `link-<n>`.
- Node-RED link out (link mode) targets link ins by id. Targeting one: `link-out` with that channel.
  Targeting several: one `link-out` per target, each wired from the same sources (the import report
  says so with an info line).
- Link out in return mode → `link-out` mode `return`.
- Link call → `link-call` with the channel of its first target; `linkType: "dynamic"` → empty channel;
  `timeout` kept (default 30). Several targets: the first one, with a warning.
- Complete → `complete` with the converted ids of its `scope` list. An empty scope: a warning (the node
  then watches nothing).
- Junctions are still dissolved into wires.

## Tests

- Runtime-level tests (the links involve several nodes): a link out reaching link ins on two tabs; no
  link in; return mode without a call; link call round trip, nested calls, timeout, late return, zero
  or several link ins; dynamic `msg.target`; scope inside a subflow instance; redeploy after a channel
  rename.
- Complete: on return, not on error, after Delay sends, after link call answers, not for unwatched
  nodes.
- Importer: each mapping, the channel naming rules, a link out to several link ins, the warnings; the
  existing fixture tests updated (links are no longer dissolved).
- Frontend: the dashed edges and the tab label from a pure function (channels → virtual edges, remote
  tabs), unit-tested.

## Left to the builder

- Icons, exact status and error texts, help wording.
- The look of the dashed line and of the `→ tab` label (match the existing edge and status styles).
