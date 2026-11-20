# Link and Complete Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Four built-in nodes — `link-in`, `link-out`, `link-call`, `complete` — with links by channel name across tabs, the editor showing where links go, and the Node-RED importer converting its link and complete nodes to them.

**Architecture:** Completion is a runtime hook called after a node's `on_message` returns (or by the node itself when it defers), feeding Complete nodes like Catch is fed. Links are a runtime lookup of running link-in nodes by channel within a link scope (all top-level tabs, or one subflow instance); link call keeps pending calls keyed by an id carried in `msg._linkSource`. The editor computes link lines from the project's nodes with a pure function and draws them in a Svelte Flow viewport portal.

**Tech Stack:** Python 3.13, pydantic v2, pytest(-asyncio); Svelte 5, @xyflow/svelte 1.7 (`ViewportPortal`), vitest.

**Spec:** `docs/superpowers/specs/2026-11-19-link-complete-design.md`

## Global Constraints

- Branch `feature/link-complete` from `develop`. Never commit `examples/home/bluenode.yaml`, `examples/home/dashboard.yaml`, `examples/home/flows/flow-mwm316140.yaml`: always `git add` explicit paths.
- Node docstrings follow `backend/tests/test_help.py` (summary ≤ 90 chars ending with `.`; `### Inputs` only if `describe()["inputs"]` > 0, `### Outputs` only if outputs > 0, `### Configuration` with every field as `**<title>**`, optional `### Details`; no other headings).
- Errors raised by nodes are `ValueError`, `OverflowError` or `TimeoutError`, never TypeError/KeyError/IndexError/AttributeError (the fuzz test `backend/tests/fuzz/test_fuzz_nodes.py` treats those as bugs); malformed `msg._linkSource` / `msg.target` raise `ValueError`.
- Node types and config field names (shared by every task):
  - `link-in` (label `Link in`, 0 inputs shown, 1 output): `channel: str = ""` title `Channel`, schema format `link-channel`.
  - `link-out` (label `Link out`, 1 input, 0 outputs): `mode: Literal["send", "return"] = "send"` title `Mode`; `channel: str = ""` title `Channel`, format `link-channel`, `show_if(mode="send")`.
  - `link-call` (label `Link call`, 1 input, 1 output): `channel: str = ""` title `Channel`, format `link-channel`; `timeout: float = 30` (`gt=0`) title `Timeout (s)`.
  - `complete` (label `Complete`, 0 inputs shown, 1 output): `nodes: list[str] = node_list_field("Complete from")`.
  - All four: category `common`; icons `log-in`, `log-out`, `phone-outgoing`, `circle-check`.
- Channels are compared after `.strip()`, case-sensitive. An empty channel matches nothing (link call then reads `msg.target`).
- Link line / pulse id: `link:<from id>-><to id>`.
- Tests: `cd backend && .venv/bin/pytest -q`; `cd frontend && npx vitest run && npx svelte-check --threshold error`.

## Review Focus

1. **A link out and link in on two tabs, then the link in's tab is deleted and redeployed** — the link out shows `no link in` and drops, no error. Test in Task 2: `test_link_out_after_target_removed`.
2. **A link loop** (link out → link in → … → same link out) — messages keep flowing as with wires (no recursion: delivery is queued); the runtime must not stack-overflow. Test in Task 2: `test_link_loop_is_queued_not_recursive` (send 200 messages around a loop with a counter that stops it; no RecursionError).
3. **A link call whose answer arrives after the timeout, or twice** — dropped silently, no second output. Test in Task 2: `test_link_call_late_and_double_return_dropped`.
4. **Complete watching a node inside a subflow, or itself** — only nodes of its own flow scope, never itself. Test in Task 1: `test_complete_ignores_itself_and_other_flows`.
5. **A channel with surrounding spaces typed in the editor** (`" alerts"`) — matches `alerts` in runtime and in the editor lines. Tests in Task 2 (`test_channel_is_trimmed`) and Task 4 (`links.test.ts` "trims channels").

---

### Task 1: Completion plumbing and the Complete node

**Files:**
- Modify: `backend/src/bluenode/node.py` (class `Node`: `defers_completion`, `complete()`, `_run`)
- Modify: `backend/src/bluenode/runtime.py` (`Runtime.completed`)
- Modify: `backend/src/bluenode/testing.py` (`FakeRuntime.completed`)
- Modify: `backend/src/bluenode/nodes/common.py` (class `Complete`, `NODES`)
- Modify: `backend/src/bluenode/nodes/logic.py` (`Delay` defers completion)
- Test: `backend/tests/test_complete.py`

**Interfaces:**
- Produces:
  - `Node.defers_completion: ClassVar[bool] = False`.
  - `Node.complete(self, msg: Msg) -> None` — tells the runtime this node is done with `msg` (calls `self._rt.completed(self, msg)`).
  - `Node._run`: after `on_message` returns without exception, if not `type(self).defers_completion`, calls `self._rt.completed(self, msg)`.
  - `Runtime.completed(self, node: Node, msg: Msg) -> None` — for each running `complete` node `c` with `c.flow_id == node.flow_id`, `c is not node` and `c.watches(node.id)`, `c._deliver(copy.deepcopy(msg))`.
  - `FakeRuntime.completed(self, node, msg)` appends `(node.id, msg)` to `FakeRuntime.completions: list[tuple[str, Msg]]`.
  - `Complete` (type `complete`) with `watches(node_id) -> bool` (`node_id in self.config.nodes`), `inputs = 1` internally and `describe()` reporting `inputs: 0`, as `Catch` does; it sends what it receives on output 0.
  - `Delay.defers_completion = True`; it calls `self.complete(msg)` right after sending each message (both modes).

- [ ] **Step 1: Write the failing tests** in `backend/tests/test_complete.py`, deploying real flows with `Runtime` (copy the setup used in `backend/tests/test_runtime.py`: `Runtime(...)`, `FlowDef`, `NodeDef`, `await rt.deploy([...])`, a function node or debug to observe; read that file for the exact helpers):
  - `test_complete_after_on_message_returns`: inject-like source → `change` (set payload 2) ; `complete` watching the change → a function node recording what it gets: receives one message with `payload == 2`.
  - `test_complete_not_on_error`: a `function` node that raises; complete watching it → nothing; a `catch` gets the error.
  - `test_complete_waits_for_delay`: `delay` 0.05 s watched → nothing right after input, one message after ~0.1 s.
  - `test_complete_only_watched_nodes`: two change nodes, complete watches one → one message.
  - `test_complete_ignores_itself_and_other_flows`: complete in tab A watching a node id of tab B → nothing; complete listing its own id → nothing.
  - `test_harness_records_completions`: `NodeHarness(Delay, {"seconds": 0})`, input, wait 0.02 → `h.rt.completions` has one entry.
- [ ] **Step 2: Run** `cd backend && .venv/bin/pytest -q tests/test_complete.py` → FAIL.
- [ ] **Step 3: Implement** per the Interfaces block. Complete's docstring: Outputs, Configuration (**Complete from**), Details (what "finished" means, Delay, errors go to Catch, Node-RED's `done()`).
- [ ] **Step 4: Run** `cd backend && .venv/bin/pytest -q` → all pass.
- [ ] **Step 5: Commit** the files above: `Nodes: Complete, fed when a watched node has finished with a message`.

---

### Task 2: Link in / out / call and the runtime link API

**Files:**
- Create: `backend/src/bluenode/nodes/link.py` (`LinkIn`, `LinkOut`, `LinkCall`, `NODES`)
- Modify: `backend/src/bluenode/nodes/__init__.py` (`_MODULES`: add `"link"` after `"common"`)
- Modify: `backend/src/bluenode/runtime.py` (link API)
- Modify: `backend/src/bluenode/testing.py` (`FakeRuntime` link API: no targets)
- Test: `backend/tests/test_link.py`

**Interfaces:**
- Consumes: Task 1 (`defers_completion`, `complete()`); the config fields of the Global Constraints.
- Produces (runtime):
  - `Runtime.link_targets(self, node: Node, channel: str) -> list[Node]` — running `link-in` nodes whose `config.channel.strip() == channel.strip() != ""` and whose link scope equals `node`'s. Link scope: `n.flow_id` if `n.flow_id in self.scope_parents` (a subflow instance), else `""` (all top-level tabs).
  - `Runtime.link_deliver(self, src: Node, target: Node, msg: Msg) -> None` — `target._deliver(msg)` and `self.bus.emit({"t": "wire", "edge": f"link:{src.id}->{target.id}", "msg": sanitize(msg)})` (`sanitize` as used in `_log`).
  - `Runtime.link_return(self, src: Node, msg: Msg) -> None` — pops the last entry of `msg["_linkSource"]` (must be a non-empty list of dicts `{"node": str, "id": str}`, else `ValueError`), removes the key when the stack is empty, finds that running node (must be a `link-call`, else `ValueError("the link call … is gone")`), emits the wire event `link:{src.id}->{call.id}`, and calls `call.answer(entry["id"], msg)`.
  - `FakeRuntime`: `link_targets` returns `[]`, `link_deliver` / `link_return` append to `FakeRuntime.links: list[tuple[str, str, Msg]]` (`("deliver"|"return", target or "", msg)`).
- Produces (nodes):
  - `LinkIn`: `inputs = 1` internally, `describe()` reports `inputs: 0`; sends what it receives.
  - `LinkOut`: send mode: targets = `link_targets(self, channel)`; none → `status("red", f'no link in "{channel}"')` and return; else clear status, `link_deliver` the original to the first target and a `copy.deepcopy` to the others. Return mode: `self._rt.link_return(self, msg)`.
  - `LinkCall`: `defers_completion = True`. Channel = config channel, or `msg["target"]` (must be text) when empty. Exactly one target, else `ValueError` (`no link in "x"` / `2 link in nodes named "x": a link call needs exactly one`). Pushes `{"node": self.id, "id": new_msgid()}` onto `msg["_linkSource"]` (creating the list), stores the pending call `{id: (original msg copy, timer task)}`, delivers. `answer(call_id: str, msg: Msg) -> None` (async-safe, called by the runtime): unknown/finished id → ignored; else cancel the timer, `create_task(self.send(msg))`, `self.complete(msg)`. Timer (`create_task` + `asyncio.sleep(timeout)`): drops the pending call and reports `TimeoutError(f"no answer from \"{channel}\" within {timeout:g} s")` with the original message through `self._rt.report_error(self, exc, original)`. Status `waiting N` (blue) while calls are pending.

- [ ] **Step 1: Write the failing tests** in `backend/tests/test_link.py` (real `Runtime`, as in Task 1):
  - `test_link_out_reaches_link_ins_on_two_tabs`: tab A: source → link-out `alerts`; tabs B and C: link-in `alerts` → recorder → each records one message; the second has a distinct object (deep copy).
  - `test_link_out_without_link_in`: status of the link out is red with `no link in "alerts"`; no error reported.
  - `test_link_out_after_target_removed`: deploy with the link in, then redeploy without its tab → status red on the next message, no error.
  - `test_channel_is_trimmed`: link-out `" alerts "` reaches link-in `"alerts"`.
  - `test_link_loop_is_queued_not_recursive`: link-in `loop` → function (`msg.n += 1`; send only while `n < 200`) → link-out `loop`; one message in → the function ran 200 times, no error.
  - `test_link_scope_inside_subflow_instance`: a subflow with link-in/out `x` inside, two instances on a tab and a top-level link-in `x`: a message entering instance 1 reaches only instance 1's link in (use `backend/tests/test_subflows.py` for how to define and deploy a subflow).
  - `test_link_call_round_trip`: link-call `svc` → recorder; tab B: link-in `svc` → change (payload ×… set `answer`) → link-out return → the recorder gets the changed message, without `_linkSource`.
  - `test_link_call_nested`: call `a` → (link-in a → link-call `b` → link-out return); (link-in b → change → link-out return) → the outer recorder gets one message; `_linkSource` absent.
  - `test_link_call_timeout`: no link-out return on the called side, `timeout=0.05` → after 0.1 s a Catch gets an error containing `no answer`, the recorder nothing.
  - `test_link_call_late_and_double_return_dropped`: the called side returns twice (two link-out return fed from a fan-out) → the recorder gets exactly one message; a return after the timeout → nothing more.
  - `test_link_call_needs_exactly_one_link_in`: zero and two link-ins named `svc` → a Catch gets an error each time.
  - `test_link_call_dynamic_target`: empty channel, `msg.target = "svc"` → round trip works; `msg.target` missing or `42` → error.
  - `test_link_out_return_without_call`: a message with no `_linkSource` into link-out return → error.
  - `test_link_call_completes_on_answer`: a complete watching the link call gets one message after the answer, none on timeout.
- [ ] **Step 2: Run** `cd backend && .venv/bin/pytest -q tests/test_link.py` → FAIL.
- [ ] **Step 3: Implement** the runtime API, `FakeRuntime` counterparts and `nodes/link.py`; docstrings per the Global Constraints (Details: channels across tabs, subflow scope, return path `msg._linkSource`, timeout, Node-RED equivalents).
- [ ] **Step 4: Run** `cd backend && .venv/bin/pytest -q` → all pass (help, contract and fuzz tests included).
- [ ] **Step 5: Commit**: `Nodes: Link in, Link out and Link call, by channel name across tabs`.

---

### Task 3: Node-RED importer

**Files:**
- Modify: `backend/src/bluenode/importers/nodered.py` (`DISSOLVED`, `resolve()`, new `_link_in`, `_link_out`, `_link_call`, `_complete`, `HANDLERS`, the module docstring line about links)
- Modify: `backend/tests/importers/test_nodered.py` (link tests; fixture expectations: `test_fixture_link_between_tabs_is_dropped_with_a_warning` becomes a test that the link is kept as link nodes)

**Interfaces:**
- Consumes: the node types and config fields of the Global Constraints (only names: the nodes need not exist for the converter code, but `valid()` in the tests checks configs against the registry, so run the tests after Tasks 1–2 are merged, or base the worktree on them).
- Produces:
  - `DISSOLVED = {"junction"}`; `resolve()` no longer follows `link in` / `link out` and no longer drops cross-tab targets (a target on another tab is simply that node's new id).
  - A pre-pass computing `self.link_channels: dict[str, str]` (Node-RED link in id → channel), in export order: the link in's `name` (stripped) when no other link in has it; for duplicates the first keeps the name and the next ones get `name-2`, `name-3`…; unnamed ones get `link-1`, `link-2`… (skipping names already taken).
  - `link in` → `("link-in", {"channel": <its channel>})`, its `wires` converted as usual.
  - `link out`, `mode` absent or `"link"`: targets = its `links` that are known link ins (unknown / disabled ones get a warning). One target → `("link-out", {"mode": "send", "channel": ch})`. Several → the first keeps the node id, each extra becomes another `link-out` node with id `<new id>-<n>` (n from 2), at the same position + 30·(n−1) px down, wired from every source that wires to the original (an `info` report line: `"link out" to N link in nodes: one Link out per target`). No target → channel `""` with a warning.
  - `link out`, `mode == "return"` → `("link-out", {"mode": "return"})`.
  - `link call` → `("link-call", {"channel": ch, "timeout": t})`: `linkType == "dynamic"` → `ch = ""`; else the channel of its first known target (several → warning). `timeout` via the existing numeric helper (`_amount`/`_number_field`), default 30, ≤ 0 → 30 with a warning.
  - `complete` → `("complete", {"nodes": [new ids of its "scope" list that exist]})`; an empty or missing scope → a warning (`watches nothing`).

- [ ] **Step 1: Write the failing tests** (helpers `N`, `one`, `convert_nodes`, `warnings`, `targets` already in the test file):
  - `test_link_in_and_out_same_tab_become_link_nodes`: `N("link in", "li", name="alerts", wires=[["dbg"]])`, `N("link out", "lo", links=["li"])`, source wired to `lo` → nodes of types `link-in` (channel `alerts`) and `link-out` (channel `alerts`); the source wires to the link out; no warning.
  - `test_link_between_tabs_is_kept`: link out on tab 1, link in on tab 2 → both converted, same channel, no warning.
  - `test_link_channel_names_unique_and_generated`: three link ins named `a`, `a`, `""` → channels `a`, `a-2`, `link-1`.
  - `test_link_out_to_several_link_ins`: link out to two link ins → two `link-out` nodes, each wired from the source, channels of each target; an info line.
  - `test_link_out_return_mode`, `test_link_call_static_dynamic_and_timeout` (`timeout: "5"` → 5.0; `""` → 30; `"-1"` → 30 + warning), `test_complete_converts_scope` (ids mapped; empty scope → warning).
  - Update the fixture test named above, and any fixture count that assumed links were dissolved.
- [ ] **Step 2: Run** `cd backend && .venv/bin/pytest -q tests/importers` → FAIL on the new tests.
- [ ] **Step 3: Implement** per the Interfaces block.
- [ ] **Step 4: Run** `cd backend && .venv/bin/pytest -q` → all pass.
- [ ] **Step 5: Commit**: `Import: Node-RED's link in / out / call and complete become the new nodes`.

---

### Task 4: Editor — link lines, remote-tab label, channel field, icons

**Files:**
- Create: `frontend/src/lib/editor/links.ts`, `frontend/src/lib/editor/links.test.ts`
- Create: `frontend/src/lib/editor/LinkLines.svelte`
- Modify: `frontend/src/lib/editor/FlowCanvas.svelte` (mount `<LinkLines />` inside `<SvelteFlow>`)
- Modify: `frontend/src/lib/editor/BlueNode.svelte` (remote label / orphan mark; a hidden target handle is not needed: lines are drawn by `LinkLines`, not as edges)
- Modify: `frontend/src/lib/editor/SchemaForm.svelte` (format `link-channel`)
- Modify: `frontend/src/lib/catalog.svelte.ts` (icons `log-in`, `log-out`, `phone-outgoing`, `circle-check` in the static map, as for `braces`)

**Interfaces:**
- Consumes: node types / config fields of the Global Constraints; `flows.tabs` (flow tabs and their `nodes`), `flows.subflows`, `flows.active`, `flows.activeId`; `live.pulses` (Map id → timestamp, see `PulseEdge.svelte`).
- Produces, in `links.ts`:
  ```ts
  export interface LinkNode { id: string; data: { type: string; config: Record<string, unknown> } }
  export interface LinkGroup { id: string; label: string; shared: boolean; nodes: LinkNode[] }  // shared: a flow tab (one namespace for all of them); false: a subflow definition (its own)
  export interface LinkLine { id: string; from: string; to: string }                              // id = `link:${from}->${to}`
  export interface LinkMap {
    lines: Record<string, LinkLine[]>;                    // per group id: senders → link ins of the same group
    remote: Record<string, { id: string; label: string }[]>; // per sender id: the other groups holding a matching link in
    orphans: Set<string>;                                 // senders with a non-empty channel and no link in anywhere in their namespace
  }
  export function linkMap(groups: LinkGroup[]): LinkMap;
  ```
  Senders: `link-out` in `send` mode (mode missing = send) and `link-call`. Channels trimmed; empty never matches and is never an orphan.
- `LinkLines.svelte`: inside `<SvelteFlow>`, a `<ViewportPortal target="back">` holding one absolutely positioned SVG; for each line of the active group, a dashed path (Bézier like `getBezierPath`) from the sender's right edge middle to the link in's left edge middle, using `flows.active.nodes` positions and `measured` sizes (fallback 170×48). Not interactive (`pointer-events: none`). A line pulses (stroke accent for ~400 ms) when `live.pulses.get(line.id)` changes, as `PulseEdge` does.
- `BlueNode.svelte`: for a sender with `remote[id]`, a small button under the name: `→ <label>` (one tab) or `→ N tabs`; clicking sets `flows.activeId` to the first remote tab. For an orphan: `no link in` in the warning color instead.
- `SchemaForm.svelte`: `p.format === 'link-channel'` → a text input with a `<datalist>` of every channel used by link nodes in `flows.tabs` and `flows.subflows`, sorted, unique.

- [ ] **Step 1: Write the failing tests** in `links.test.ts`:
  - "joins a link out to the link ins of its channel on the same tab" → `lines.t1 == [{id: 'link:o->i', from: 'o', to: 'i'}]`.
  - "lists the other tabs of a channel" → `remote.o == [{id: 't2', label: 'Two'}]`, no line on t1.
  - "keeps subflows to themselves": a link in `x` in a subflow group and a link out `x` on a tab → not joined; the link out is an orphan.
  - "ignores return-mode link outs and empty channels" → no line, not orphans.
  - "joins link calls too", "trims channels" (`' a '` ↔ `'a'`), "an orphan has no link in anywhere".
- [ ] **Step 2: Run** `cd frontend && npx vitest run src/lib/editor/links.test.ts` → FAIL.
- [ ] **Step 3: Implement** `links.ts`, then `LinkLines.svelte`, the `BlueNode.svelte` label, the `link-channel` field and the icons. Build the groups in one `$derived` in the store-facing code (`flows.tabs` with `kind === 'flow'` → shared; `flows.subflows` → not shared).
- [ ] **Step 4: Run** `cd frontend && npx vitest run && npx svelte-check --threshold error` → all pass, 0 errors.
- [ ] **Step 5: Commit**: `Editor: link lines between link nodes, a label for links to other tabs, channel suggestions`.

---

### Task 5: Whole-branch check

- [ ] **Step 1:** `cd backend && .venv/bin/pytest -q` and `cd frontend && npx vitest run && npx svelte-check --threshold error` → all pass.
- [ ] **Step 2:** In the browser (dev servers running): on a test tab, a link out and a link in `demo` → a dashed line, which pulses when an inject fires through it; a link in `demo` on another tab → `→ <tab>` on the link out, clicking it opens that tab; a link out `nowhere` → `no link in`; a complete watching a change node receives messages (Debug). Light and dark themes. Do not save or deploy changes to the user's tabs: use a new tab and delete it afterwards without deploying, or check through the API on a copy of the project.
- [ ] **Step 3:** Commit any fix with a message naming it.
