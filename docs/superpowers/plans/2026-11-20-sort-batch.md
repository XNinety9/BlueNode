# Sort and Batch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Built-in `sort` and `batch` nodes (Node-RED's common options, `msg.parts` sequences) and their import from Node-RED.

**Architecture:** One module per node, `nodes/sort.py` and `nodes/batch.py`, in the `sequence` category, reusing `_read_parts` (`nodes/sequence.py`) and `new_parts` (`nodes/_seq.py`). One converter per type in `importers/nodered.py`.

**Tech Stack:** Python 3.13, pydantic v2, pytest(-asyncio).

**Spec:** `docs/superpowers/specs/2026-11-20-sort-batch-design.md`

## Global Constraints

- Branch `feature/sort-batch` from `develop`. Never commit `examples/home/*` files: `git add` explicit paths only.
- `_MODULES` in `backend/src/bluenode/nodes/__init__.py` already lists `"sort"` and `"batch"` after `"sequence"` (done before the tasks start).
- Docstrings pass `backend/tests/test_help.py`; errors are `ValueError` / `OverflowError` only (the fuzz test `backend/tests/fuzz/test_fuzz_nodes.py` treats TypeError/KeyError/IndexError/AttributeError as bugs).
- `MAX_WAITING = 1000` per node; `msg.reset` drops what waits, sends nothing, is not itself kept.
- Timers with `self.create_task` + `asyncio.sleep`, cancelled when the group is sent or reset; state initialised in `on_start`.

## Review Focus

1. **Sorting mixed values** (`[3, "a", None, 1.5, {"x": 1}]`, as numbers or not) — never a TypeError: numbers, then text, then other values, missing keys last. Test in Task 1: `test_sort_mixed_types_never_raise`.
2. **A sequence part repeated or out of order** — counted once, the latest kept (as Join). Test in Task 1: `test_sort_sequence_duplicate_index`.
3. **Overlap ≥ count** — refused by the config (`overlap < count`), never an infinite group. Test in Task 2: `test_batch_overlap_must_be_smaller`.
4. **Interval with no message** — nothing sent, the timer starts again with the next message. Test in Task 2: `test_batch_interval_quiet_sends_nothing`.
5. **Sort → Join and Batch → Join** — the sequences they make are joined back by an automatic Join. Tests in Tasks 1 and 2.

---

### Task 1: Sort

**Files:** Create `backend/src/bluenode/nodes/sort.py`; Test `backend/tests/nodes/test_sort.py`.

**Interfaces:** class `Sort`, `NODES = [Sort]`; type `sort`, label `Sort`, category `sequence`, icon `arrow-down-wide-narrow`; 1 input, 1 output. Config:
- `target: Literal["a list in the message", "a sequence of messages"] = "a list in the message"` (title `Sort`)
- `property: str = "msg.payload"` (title `Property`, `show_if(target="a list in the message")`)
- `key: str = ""` (title `Key`): empty = the element itself (list) / `msg.payload` (sequence); else a property path of each element (list) or of each message (sequence, `msg.` prefix optional)
- `order: Literal["ascending", "descending"] = "ascending"` (title `Order`)
- `as_numbers: bool = False` (title `As numbers`)

Sort key function (module level, `_sort_key(value, as_numbers) -> tuple`): missing → last; with `as_numbers`, numbers and numeric text (`float(text)` finite) come first by value, then other text by text, then other values; without it, numbers first by value, then text, then booleans/others by `repr`. Descending reverses the order of present keys only (missing stay last); stable.

- [ ] **Step 1: Failing tests:** `test_sort_list_ascending_descending`, `test_sort_list_by_key` (`[{"t": 3}, {"t": 1}]` key `t`), `test_sort_as_numbers` (`["10", "9", "1"]` → `["1", "9", "10"]`; without → `["1", "10", "9"]`), `test_sort_missing_key_last` (both orders), `test_sort_mixed_types_never_raise`, `test_sort_property_not_a_list_raises` (ValueError), `test_sort_sequence` (three split parts with payloads 3, 1, 2 → sent 1, 2, 3 with indexes 0, 1, 2, same id, count 3), `test_sort_sequence_by_key` (`key="msg.topic"`), `test_sort_sequence_duplicate_index`, `test_sort_sequence_without_parts_raises`, `test_sort_reset_drops`, `test_sort_bound_raises_overflow`, `test_split_sort_join_round_trip` (split `[3,1,2]` → sort sequence → join automatic → `[1,2,3]`).
- [ ] **Step 2–4:** run (FAIL), implement, run `cd backend && .venv/bin/pytest -q tests/nodes/test_sort.py tests/test_help.py tests/test_node_contract.py tests/fuzz` → PASS.
- [ ] **Step 5:** commit `Nodes: Sort, a list in a message or a sequence of messages`.

### Task 2: Batch

**Files:** Create `backend/src/bluenode/nodes/batch.py`; Test `backend/tests/nodes/test_batch.py`.

**Interfaces:** class `Batch`, `NODES = [Batch]`; type `batch`, label `Batch`, category `sequence`, icon `layers`; 1 input, 1 output. Config:
- `mode: Literal["count", "interval"] = "count"` (title `Mode`)
- `count: int = 10`, `ge=1` (title `Messages per group`, `show_if(mode="count")`)
- `overlap: int = 0`, `ge=0` (title `Overlap`, `show_if(mode="count")`); a model validator refuses `overlap >= count` (ValueError: the config check shows it)
- `interval: float = 10`, `gt=0` (title `Interval (s)`, `show_if(mode="interval")`)

Each group is sent as one message per member, deep copies, `parts = new_parts(new_msgid(), i, n, "array")`. Count mode: on the N-th message send the group, keep its last `overlap` messages as the start of the next one. Interval mode: the first message of a group starts a timer of `interval` seconds; at the end the group is sent (nothing when empty). Status `waiting N` (blue) while messages wait.

- [ ] **Step 1: Failing tests:** `test_batch_count` (5 messages, count 2 → two groups of 2 sent, 1 waiting, status `waiting 1`), `test_batch_overlap` (count 3, overlap 1: messages 1..5 → [1,2,3], [3,4,5]), `test_batch_overlap_must_be_smaller` (config validation raises for overlap 3, count 3), `test_batch_interval` (interval 0.05: 3 messages → one group of 3 after ~0.08 s), `test_batch_interval_quiet_sends_nothing`, `test_batch_parts_replaced` (a message with parts in → new parts), `test_batch_reset_drops`, `test_batch_bound_raises_overflow` (interval mode, interval 60, 1001st message raises), `test_batch_join_round_trip` (count 3 → join automatic → payloads list).
- [ ] **Step 2–4:** run (FAIL), implement, run `cd backend && .venv/bin/pytest -q tests/nodes/test_batch.py tests/test_help.py tests/test_node_contract.py tests/fuzz` → PASS.
- [ ] **Step 5:** commit `Nodes: Batch, groups of messages by count or by time`.

### Task 3: Importer

**Files:** Modify `backend/src/bluenode/importers/nodered.py` (`_sort`, `_batch`, `HANDLERS`), `backend/tests/importers/test_nodered.py`.

Mappings (warn with `self.report.add("warning", m, …)` naming the option):
- `sort`: `targetType` `seq` → `target="a sequence of messages"`, key from `seqKey` (`seqKeyType` `msg` → `_prop(seqKey)`; `jsonata` → kept when it matches `^[A-Za-z_$][\w$]*(\.[A-Za-z_$][\w$]*)*$`, else `""` with a warning); else `target="a list in the message"`, `property=_prop(target)`, key from `msgKey` (`msgKeyType` `elem` → `""`; `jsonata` → as above, a leading `$.` stripped). `order` `ascending`/`descending`; `as_num` → `as_numbers`.
- `batch`: `mode` `count` → `count` (≥ 1), `overlap` (clamped to `count − 1` with a warning); `interval` → `interval` (seconds, > 0; `allowEmptySequence` true → warning); `concat` → `mode="count"` with a warning (`concatenate` not supported).
- [ ] Tests first (`test_sort_node_converts`, `test_batch_node_converts`, warning cases, junk values never raise), then implement; `cd backend && .venv/bin/pytest -q tests` → PASS; commit `Import: Node-RED's sort and batch become the new nodes`.

### Task 4: Whole-branch check

- [ ] All backend and frontend tests and svelte-check pass; the palette shows Sort and Batch under Sequence (icons render: add `arrow-down-wide-narrow` and `layers` to the static icon map in `frontend/src/lib/catalog.svelte.ts` if they fall back to a box); merge into develop after the user says so.
