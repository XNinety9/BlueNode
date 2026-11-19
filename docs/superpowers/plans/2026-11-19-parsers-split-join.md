# Parsers, Split and Join Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Seven new built-in nodes — `json`, `yaml`, `xml`, `csv`, `html`, `split`, `join` — that behave like Node-RED's for the common options, and an importer that converts Node-RED's to them.

**Architecture:** Built-in Python nodes in `backend/src/bluenode/nodes/`, written like the existing ones (pydantic `Config`, markdown docstring help, `NodeHarness` tests). Two shared helpers in `nodes/_seq.py`. One converter per type in `importers/nodered.py`. Two new palette categories.

**Tech Stack:** Python 3.13, pydantic v2, pytest + pytest-asyncio, uv; stdlib `json`, `csv`, `xml.etree.ElementTree`; `pyyaml` (already a dependency); `beautifulsoup4` (new); Svelte 5 frontend (categories only).

**Spec:** `docs/superpowers/specs/2026-11-19-parsers-split-join-design.md`

## Global Constraints

- Work on branch `feature/parsers-split-join`, cut from `develop`. Never commit `examples/home/bluenode.yaml`, `examples/home/dashboard.yaml` or `examples/home/flows/flow-mwm316140.yaml` (the user's work in progress): always `git add` explicit paths.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Every node's docstring follows `backend/tests/test_help.py`: a one-sentence summary ≤ 90 chars ending with `.`, then `### Inputs`, `### Outputs`, `### Configuration` (every field documented as `**<title>**`), optional `### Details`. No other headings, no tabs.
- Property fields default to `"msg.payload"` (the `msg.` prefix is optional) and go through `nodes/_props.py` (`get_prop`, `set_prop`, `has_prop`, `del_prop`).
- Unparseable input or a bad value raises an exception from `on_message` (the runtime reports it, a Catch node gets it); the message is not sent. No status on success.
- `msg.parts` is Node-RED's format: `{id, index, count, type, ch?, len?, key?, parts?}`, `index` from 0, `type` in `array | string | object | buffer`.
- Join keeps at most 1000 waiting messages in total (`MAX_WAITING = 1000`).
- Text config fields that hold separators interpret the escapes `\n`, `\r`, `\t` and `\\` (helper `unescape`).
- Backend tests: `cd backend && .venv/bin/pytest -q`. Frontend: `cd frontend && npx vitest run && npx svelte-check --threshold error`.

## Review Focus

1. **A part arriving twice, or a split of a split** — join must not double-count an `index` already received (keep the latest, count distinct indexes) and must restore the outer `parts` of a nested split. Test in Task 4: `test_join_auto_duplicate_index_counts_once`, `test_split_join_nested_restores_outer_parts`.
2. **Text with Windows line endings into csv / split** — `"a,b\r\n1,2\r\n"` must give clean values with no trailing `\r`. Test in Task 2: `test_csv_crlf_lines`.
3. **`bytes` payloads** (from file in, http request, mqtt) into json / yaml / xml / csv / html — decoded as UTF-8 like text. Tests in Task 1 (`test_json_bytes_are_text`) and Task 2 (`test_csv_bytes_are_text`).
4. **A join that never completes** (a part lost upstream) — waits are bounded (`MAX_WAITING`), `msg.reset` drops the group, a redeploy clears it. Test in Task 4: `test_join_bound_raises_overflow`, `test_join_reset_drops_group`.
5. **json `to text` on values json can't encode** (`bytes`, a `set`) — a clear error, not a crash of the node. Test in Task 1: `test_json_unencodable_raises`.

---

### Task 1: Categories, shared helpers, json / yaml / xml

**Files:**
- Modify: `backend/src/bluenode/node.py:41` (the `Category` literal)
- Modify: `backend/src/bluenode/nodes/__init__.py` (`_MODULES`)
- Create: `backend/src/bluenode/nodes/_seq.py`
- Create: `backend/src/bluenode/nodes/parser.py`
- Modify: `frontend/src/lib/catalog.svelte.ts` (`Category` type, `categories` list)
- Modify: `frontend/src/app.css` (`--cat-parser`, `--cat-sequence` wherever `--cat-logic` is defined, light and dark)
- Test: `backend/tests/nodes/test_seq.py`, `backend/tests/nodes/test_parser.py`

**Interfaces:**
- Produces:
  - `Category` gains `"parser"` and `"sequence"` (backend and frontend; frontend labels `Parser`, `Sequence`; placed after `network`).
  - `_MODULES` gains, after `"websocket"`: `"parser", "csvparse", "html", "sequence"` (missing modules are skipped by `load()`, so later tasks only create their file).
  - `nodes/_seq.py`: `unescape(text: str) -> str` and `new_parts(seq_id: str, index: int, count: int, type: str, **extra: Any) -> dict[str, Any]` (returns `{"id", "index", "count", "type", **extra}`).
  - `nodes/parser.py`: `as_text(value: Any) -> str | None` (`str` as is, `bytes` decoded UTF-8, anything else `None`); classes `Json`, `Yaml`, `Xml`; `NODES = [Json, Yaml, Xml]`.
  - Config (all three): `property: str = "msg.payload"` (title `Property`), `action: Literal["auto", "to object", "to text"] = "auto"` (title `Action`). Json adds `pretty: bool = False` (title `Pretty`). Xml adds `attr_key: str = "$"` (title `Attribute key`) and `text_key: str = "_"` (title `Text key`).
  - Types `json`, `yaml`, `xml`; labels `JSON`, `YAML`, `XML`; category `parser`; 1 input, 1 output.

- [ ] **Step 1: Write the failing tests** in `test_seq.py` and `test_parser.py` (use `NodeHarness`, see `backend/tests/nodes/test_logic.py` for the style):
  - `test_unescape`: `unescape(r"a\nb\tc\\n") == "a\nb\tc\\n"`; `unescape(",") == ","`.
  - `test_new_parts`: `new_parts("x", 0, 2, "string", ch="\n") == {"id": "x", "index": 0, "count": 2, "type": "string", "ch": "\n"}`.
  - `test_json_auto_both_ways`: payload `'{"a": [1, 2]}'` → `{"a": [1, 2]}`; payload `{"a": 1}` → `'{"a": 1}'` (compact, `json.dumps` default separators).
  - `test_json_pretty`: `pretty=True`, payload `{"a": 1}` → `'{\n  "a": 1\n}'`.
  - `test_json_actions_leave_the_right_kind_alone`: `to object` on `{"a": 1}` sends it unchanged; `to text` on `"x"` sends `"x"`.
  - `test_json_nested_property`: `property="msg.data.raw"`, msg `{"data": {"raw": "[1]"}}` → `msg["data"]["raw"] == [1]`, other keys kept.
  - `test_json_bytes_are_text`: payload `b'{"a": 1}'` → `{"a": 1}`.
  - `test_json_invalid_raises`: payload `"{oops"` → `pytest.raises(ValueError)`, nothing sent.
  - `test_json_unencodable_raises`: `to text` on `{"a": {1, 2}}` → `pytest.raises(TypeError)` or `ValueError`, nothing sent.
  - `test_yaml_auto_both_ways`: `"a: 1\nb: [x, y]\n"` → `{"a": 1, "b": ["x", "y"]}`; `{"b": 1, "a": "é"}` → `"b: 1\na: é\n"` (key order kept, unicode kept).
  - `test_yaml_invalid_raises`: `"a: [1"` → raises, nothing sent.
  - `test_xml_to_object_xml2js_shape`: `'<a x="1"><b>hi</b><b>yo</b><c/></a>'` → `{"a": {"$": {"x": "1"}, "b": ["hi", "yo"], "c": [""]}}`.
  - `test_xml_text_with_attributes`: `'<a x="1">t</a>'` → `{"a": {"$": {"x": "1"}, "_": "t"}}`; `'<a>t</a>'` → `{"a": "t"}`.
  - `test_xml_custom_keys`: `attr_key="@"`, `text_key="#"`, `'<a x="1">t</a>'` → `{"a": {"@": {"x": "1"}, "#": "t"}}`.
  - `test_xml_round_trip`: object from `test_xml_to_object_xml2js_shape` → text → object gives the same object; the text has no XML declaration.
  - `test_xml_object_needs_one_root`: `to text` on `{"a": 1, "b": 2}` → raises.
  - `test_xml_invalid_raises`: `"<a>"` → raises.

- [ ] **Step 2: Run them to verify they fail**

Run: `cd backend && .venv/bin/pytest tests/nodes/test_seq.py tests/nodes/test_parser.py -q`
Expected: FAIL (import errors).

- [ ] **Step 3: Implement** the categories (backend, frontend, CSS; pick two distinct colors not already used), `_seq.py`, and `parser.py`. YAML: `yaml.safe_load` / `yaml.safe_dump(value, allow_unicode=True, sort_keys=False)`. XML: `xml.etree.ElementTree.fromstring` / build with `ElementTree.Element` + `tostring(..., encoding="unicode")`; converting to text, a key holding a list makes one element per item, `attr_key` gives attributes, `text_key` the text, a scalar is the element's text. Help texts per the Global Constraints, with an example in `### Details`; Xml's Details describe the xml2js shape.

- [ ] **Step 4: Run the tests and the help/contract tests**

Run: `cd backend && .venv/bin/pytest tests/nodes/test_seq.py tests/nodes/test_parser.py tests/test_help.py tests/test_node_contract.py -q`
Expected: PASS. Then `cd frontend && npx svelte-check --threshold error` → 0 errors.

- [ ] **Step 5: Commit** the files above: `Nodes: JSON, YAML and XML parsers; Parser and Sequence palette categories`.

---

### Task 2: csv

**Files:**
- Create: `backend/src/bluenode/nodes/csvparse.py`
- Test: `backend/tests/nodes/test_csvparse.py`

**Interfaces:**
- Consumes: `as_text` (`nodes/parser.py`), `unescape`, `new_parts` (`nodes/_seq.py`), `new_msgid` (`bluenode.node`).
- Produces: class `Csv`, `NODES = [Csv]`; type `csv`, label `CSV`, category `parser`, icon `table`. Config:
  - `columns: str = ""` (title `Columns`)
  - `separator: str = ","` (title `Separator`; after `unescape` it must be exactly one character, else `ValueError` at message time)
  - `header_in: bool = True` (title `First row has the column names`)
  - `skip: int = 0`, `ge=0` (title `Skip first lines`)
  - `parse_numbers: bool = True` (title `Parse numbers`)
  - `keep_empty: bool = False` (title `Keep empty values`)
  - `output: Literal["one message per row", "a single array"] = "one message per row"` (title `Output`)
  - `header_out: Literal["never", "always", "first message only"] = "never"` (title `Header in text output`)

Behaviour: text (or bytes) → rows; a list (of dicts or of lists) or a dict → text. Rows are dicts keyed by **Columns** if set, else by the first row when `header_in`, else `col1`, `col2`…; a row with more fields than names names the extras `col<N>` (1-based position). Numbers match `^-?\d+(\.\d+)?([eE][-+]?\d+)?$`. Single-array output also sets `msg.columns` to the comma-joined names. Per-row output sends one deep copy per row with `msg.parts = new_parts(id, i, n, "array")` and `msg.columns`. Text output: columns = **Columns** if set, else the keys of the first dict in order; lists are written as is; every line ends with `\n`; `first message only` writes the header once until a message has `reset`. Uses stdlib `csv`, quote char `"`.

- [ ] **Step 1: Write the failing tests** in `test_csvparse.py`:
  - `test_csv_header_row_single_array`: `output="a single array"`, `"a,b\n1,x\n2,y\n"` → payload `[{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]`, `columns == "a,b"`.
  - `test_csv_one_message_per_row`: same text, default output → 2 messages; `parts["index"]` 0 and 1, `parts["count"] == 2`, same `parts["id"]`, `parts["type"] == "array"`.
  - `test_csv_columns_and_no_header`: `columns="x,y"`, `header_in=True`, `"1,2\n"` → `[{"x": 1, "y": 2}]` (the configured columns win; the first row is data).
  - `test_csv_extra_fields_named_colN`: `header_in=False`, `"1,2\n"` → `[{"col1": 1, "col2": 2}]`.
  - `test_csv_separator_and_quotes`: `separator=";"`, `'a;b\n"x;y";"he said ""hi"""\n'` → `[{"a": "x;y", "b": 'he said "hi"'}]`.
  - `test_csv_tab_separator`: `separator=r"\t"`, `"a\tb\n1\t2\n"` → `[{"a": 1, "b": 2}]`.
  - `test_csv_skip_lines`, `test_csv_no_number_parsing` (`"007"` stays `"007"` with `parse_numbers=False`, becomes `7` otherwise), `test_csv_empty_values` (`"a,b\n1,\n"` → `[{"a": 1}]`, with `keep_empty=True` → `[{"a": 1, "b": ""}]`).
  - `test_csv_crlf_lines`: `"a,b\r\n1,2\r\n"` → `[{"a": 1, "b": 2}]`.
  - `test_csv_bytes_are_text`: `b"a\n1\n"` → `[{"a": 1}]`.
  - `test_csv_rows_to_text`: `[{"a": 1, "b": "x,y"}]` → `'1,"x,y"\n'`; with `header_out="always"` → `'a,b\n1,"x,y"\n'`; a dict input is one row.
  - `test_csv_header_first_message_only`: two messages → header only in the first; a third message with `reset: True` → header again.
  - `test_csv_bad_separator_raises`: `separator=";;"` → raises.

- [ ] **Step 2: Run to verify they fail** — `cd backend && .venv/bin/pytest tests/nodes/test_csvparse.py -q` → FAIL.
- [ ] **Step 3: Implement** `csvparse.py` per the Interfaces block, help text included (Details: the column naming rule, `msg.columns`, `msg.parts`, `reset`).
- [ ] **Step 4: Run** `cd backend && .venv/bin/pytest tests/nodes/test_csvparse.py tests/test_help.py tests/test_node_contract.py -q` → PASS.
- [ ] **Step 5: Commit** `csvparse.py` and its test: `Nodes: CSV parser`.

---

### Task 3: html

**Files:**
- Modify: `backend/pyproject.toml`, `backend/uv.lock` (via `cd backend && uv add beautifulsoup4`)
- Create: `backend/src/bluenode/nodes/html.py`
- Test: `backend/tests/nodes/test_html.py`

**Interfaces:**
- Consumes: `as_text` (`nodes/parser.py`), `new_parts` (`nodes/_seq.py`), `new_msgid`.
- Produces: class `Html`, `NODES = [Html]`; type `html`, label `HTML`, category `parser`, icon `code-xml`. Config:
  - `property: str = "msg.payload"` (title `Property`)
  - `selector: str = ""` (title `Selector`)
  - `output: Literal["html", "text", "attributes"] = "html"` (title `Output`)
  - `send: Literal["a single array", "one message per element"] = "a single array"` (title `Send`)

Behaviour: parse with `BeautifulSoup(text, "html.parser")`, `soup.select(selector)`. `html` = the element's inner HTML (`"".join(str(c) for c in el.contents)`), `text` = `el.get_text()`, `attributes` = a dict, multi-valued attributes such as `class` joined with a space. The result always goes to `msg.payload`. Single array: one message, possibly `[]`. Per element: one deep copy per element with `msg.parts = new_parts(id, i, n, "array")`; no match sends nothing. An empty selector, an invalid selector (soupsieve's `SelectorSyntaxError`) or input that is not text raises.

- [ ] **Step 1: Write the failing tests** in `test_html.py` with `PAGE = '<ul><li class="a b" id="1">One <b>1</b></li><li>Two</li></ul>'`:
  - `test_html_inner_html_array`: `selector="li"` → `["One <b>1</b>", "Two"]`.
  - `test_html_text`: `output="text"` → `["One 1", "Two"]`.
  - `test_html_attributes`: `output="attributes"` → `[{"class": "a b", "id": "1"}, {}]`.
  - `test_html_one_message_per_element`: two messages, parts index 0/1, count 2, type `array`.
  - `test_html_no_match`: `selector="p"` → one message with `[]`; per element → nothing sent.
  - `test_html_reads_property_writes_payload`: `property="msg.page"`, msg `{"page": PAGE}` → `payload == ["One <b>1</b>", "Two"]`.
  - `test_html_errors`: empty selector raises; `selector="li["` raises; payload `42` raises.
- [ ] **Step 2: Run to verify they fail** — `cd backend && .venv/bin/pytest tests/nodes/test_html.py -q` → FAIL.
- [ ] **Step 3: `uv add beautifulsoup4`** in `backend`, then **implement** `html.py` with its help text.
- [ ] **Step 4: Run** `cd backend && .venv/bin/pytest tests/nodes/test_html.py tests/test_help.py tests/test_node_contract.py -q` → PASS.
- [ ] **Step 5: Commit** `pyproject.toml`, `uv.lock`, `html.py`, the test: `Nodes: HTML parser (CSS selectors, beautifulsoup4)`.

---

### Task 4: split and join

**Files:**
- Create: `backend/src/bluenode/nodes/sequence.py`
- Test: `backend/tests/nodes/test_sequence.py`

**Interfaces:**
- Consumes: `unescape`, `new_parts` (`nodes/_seq.py`), `new_msgid`, `_props`.
- Produces: classes `Split`, `Join`, `MAX_WAITING = 1000`, `NODES = [Split, Join]`; category `sequence`; icons `split`, `merge`.
  - `Split` (type `split`, label `Split`) Config:
    - `property: str = "msg.payload"` (title `Property`)
    - `text_by: Literal["separator", "length"] = "separator"` (title `Split text by`)
    - `separator: str = "\\n"` (title `Text separator`, `show_if(text_by="separator")`)
    - `text_length: int = 1`, `ge=1` (title `Text length`, `show_if(text_by="length")`)
    - `array_length: int = 1`, `ge=1` (title `Array chunk length`)
    - `bytes_length: int = 1`, `ge=1` (title `Bytes chunk length`)
    - `key_to: str = "msg.topic"` (title `Copy key to`; empty = none)
  - `Join` (type `join`, label `Join`) Config:
    - `mode: Literal["automatic", "manual"] = "automatic"` (title `Mode`)
    - `property: str = "msg.payload"` (title `Combine each`; empty = the whole message), manual only
    - `build: Literal["an array", "a text", "an object", "a merged object"] = "an array"` (title `To create`), manual only
    - `joiner: str = "\\n"` (title `Joiner`, `show_if(mode="manual", build="a text")`)
    - `count: int = 0`, `ge=0` (title `Send after N messages`), manual only
    - `timeout: float = 0`, `ge=0` (title `Send after a timeout (s)`), manual only

Split behaviour: the value at **Property** — `str` by separator (`parts` `type="string"`, `ch=sep`) or by length (`type="string"`, `ch=""`, `len=N`); `list` in chunks of **Array chunk length** (`type="array"`, `len=N`; with N=1 each part is the element itself, otherwise a sub-list); `dict` one part per key (`type="object"`, `key=k`, key copied to **Copy key to**); `bytes` in chunks (`type="buffer"`, `len=N`). Each part is a deep copy with the property replaced; an input `parts` is moved to `parts["parts"]`. Empty list / dict send nothing. Any other value is sent unchanged.

Join automatic: groups by `parts["id"]`, stores parts by `index` (a repeated index replaces the earlier one), sends when `count` distinct indexes are in. Rebuild by `type`: `string` → `ch.join(...)`, `array` → the elements (flattened by one level when `len` > 1), `object` → `{key: value}`, `buffer` → `b"".join(...)`. The rebuilt value goes to the property the parts carried (`msg.payload`), from the **last received** message; `parts` is replaced by `parts["parts"]` when present, else removed. A message without `parts` raises.

Join manual: one group. Each message adds its **Combine each** value (or the whole message, minus `parts`/`complete`/`reset`). `an object` uses `msg.topic` as key (missing topic → raises, the message is not added); `a merged object` needs dict values (else raises). Sends when **Send after N messages** is reached, when `timeout` seconds have passed since the group's first message (`create_task` + `asyncio.sleep`, cancelled when the group is sent), or on a message carrying `complete` (included when it has the property). The result goes to the property (or `msg.payload` in whole-message mode) of the last message; `complete` and `parts` are removed. `reset` drops the group without sending. The total of waiting messages, all groups together, beyond `MAX_WAITING` raises `OverflowError`. Status `waiting N` (blue) while messages wait, cleared otherwise.

- [ ] **Step 1: Write the failing tests** in `test_sequence.py` (helper: feed every message Split sent into a Join harness):
  - `test_split_text_by_separator`: `"a\nb\nc"` → payloads `a`, `b`, `c`, `parts == {"id": same, "index": i, "count": 3, "type": "string", "ch": "\n"}`.
  - `test_split_text_by_length`: `text_by="length"`, `text_length=2`, `"abcde"` → `ab`, `cd`, `e`, `len == 2`.
  - `test_split_array_chunks`: `[1,2,3]` → `1`, `2`, `3`; `array_length=2` → `[1,2]`, `[3]`.
  - `test_split_object_copies_key`: `{"a": 1, "b": 2}` → payloads 1, 2, `topic` `a`, `b`, `parts["key"]`; `key_to=""` leaves `topic` absent.
  - `test_split_bytes`: `b"abc"`, `bytes_length=2` → `b"ab"`, `b"c"`, type `buffer`.
  - `test_split_other_value_passes`: `42` → one message `42`, no `parts`; `[]` → nothing.
  - `test_split_join_round_trip` parametrized over the five inputs above (text separator, text length, array chunks of 2, object, bytes): the joined payload equals the input.
  - `test_split_join_nested_restores_outer_parts`: split `[["a","b"],["c"]]`, split each part again, join twice → `[["a","b"],["c"]]` and the final message has no `parts`.
  - `test_join_auto_out_of_order`: parts fed index 2, 0, 1 → same result.
  - `test_join_auto_duplicate_index_counts_once`: index 0 twice then 1 → one message, after index 1 only.
  - `test_join_auto_without_parts_raises`.
  - `test_join_manual_count_array`: `mode="manual"`, `count=3`, payloads 1,2,3,4 → one message `[1,2,3]` after the third; status `waiting 1` after the fourth.
  - `test_join_manual_text_joiner`: `build="a text"`, `joiner=", "`, `count=2`, `"a"`, `"b"` → `"a, b"`.
  - `test_join_manual_object_by_topic` and `test_join_manual_object_needs_topic`.
  - `test_join_manual_merged_object`: `{"a": 1}`, `{"b": 2}`, `count=2` → `{"a": 1, "b": 2}`; a non-dict value raises.
  - `test_join_manual_whole_message`: `property=""`, `count=2` → payload is a list of two message dicts without `parts`.
  - `test_join_manual_complete`: `count=0`, `1`, `2`, then `{"payload": 3, "complete": True}` → `[1,2,3]`, no `complete` in the sent message.
  - `test_join_manual_timeout`: `timeout=0.05`, `1`, `2`, `await h.wait(0.1)` → `[1,2]`.
  - `test_join_reset_drops_group`: `1`, then `{"reset": True}`, then `count=2` with `2`, `3` → `[2,3]`.
  - `test_join_bound_raises_overflow`: `mode="manual"`, `count=0`, 1000 messages accepted, the 1001st raises `OverflowError`.
- [ ] **Step 2: Run to verify they fail** — `cd backend && .venv/bin/pytest tests/nodes/test_sequence.py -q` → FAIL.
- [ ] **Step 3: Implement** `sequence.py` per the Interfaces block, help texts included (Details: `msg.parts`, what automatic mode rebuilds, `complete` / `reset`, the 1000-message bound, loss on redeploy).
- [ ] **Step 4: Run** `cd backend && .venv/bin/pytest tests/nodes/test_sequence.py tests/test_help.py tests/test_node_contract.py -q` → PASS.
- [ ] **Step 5: Commit** `sequence.py` and its test: `Nodes: Split and Join (Node-RED's msg.parts)`.

---

### Task 5: Node-RED importer

**Files:**
- Modify: `backend/src/bluenode/importers/nodered.py` (`_json` and `HANDLERS`, new `_yaml`, `_xml`, `_csv`, `_html`, `_split`, `_join`)
- Modify: `backend/tests/importers/test_nodered.py` (replace the two json-as-function tests, add one test per type; adjust any fixture expectation that counted json as a function)

**Interfaces:**
- Consumes: the config fields of Tasks 1–4 exactly as named there; `_prop(m.get("property"))` for Node-RED paths (it returns a path without `msg.`, which the nodes accept).
- Produces: `HANDLERS` maps `json`, `yaml`, `xml`, `csv`, `html`, `split`, `join` to the new converters. Each returns `(type, config)`; every config passes `valid()` in the tests.

Mappings (Node-RED field → BlueNode), warning via `self.report.add("warning", m, …)` for each listed unsupported case:
- `json`: `property`; `action` `""`→`auto`, `obj`→`to object`, `str`→`to text`; `pretty`. Warning: `schema` set.
- `yaml`: `property`; action `auto`.
- `xml`: `property`; `attr` (empty → `$`) → `attr_key`; `chr` (empty → `_`) → `text_key`.
- `csv`: `temp` → `columns`; `sep` → `separator` (a real tab becomes `\t`); `hdrin` → `header_in`; `skip` → `skip`; `strings` → `parse_numbers`; `include_empty_strings` → `keep_empty`; `multi` `one`→`one message per row`, `mult`→`a single array`; `hdrout` `none`/`all`/`once` → `never`/`always`/`first message only`. Warnings: `quo` not `"`, `ret` not `\n`, `include_null_values`, `strict`.
- `html`: `property`; `tag` → `selector`; `ret` `html`/`text`/`attr` → `html`/`text`/`attributes`; `as` `single`/`multi` → `a single array`/`one message per element`. Warning: `outproperty` other than `payload`.
- `split`: `spltType` `str` → `text_by="separator"`, `separator=splt`; `len` → `text_by="length"`, `text_length=int(splt)`; `arraySplt` → `array_length`; `addname` → `key_to` (empty → `""`). Warnings: `stream` true, `spltType` `bin`.
- `join`: `mode` `auto` → `automatic`; `custom` → `manual` with `build` `array`/`string`/`object`/`merged` → `an array`/`a text`/`an object`/`a merged object`, `propertyType` `full` → `property=""`, else `_prop(property)`; `joiner`; `count` (empty → 0); `timeout` (empty → 0). `reduce` → manual array with a warning. Warnings: `build` `buffer` (becomes `an array`), `key` other than `topic`, `accumulate` true.

- [ ] **Step 1: Write the failing tests**: one `test_<type>_node_converts` per type checking the mapped config with `one(N(...))`, and one test per warning group (`warnings(convert_nodes(N(...)))` contains a message mentioning the option). Replace `test_json_node_becomes_a_function_that_parses_and_stringifies` and `test_json_node_obj_and_str_actions` with `test_json_node_converts` covering the three actions and `pretty`.
- [ ] **Step 2: Run to verify they fail** — `cd backend && .venv/bin/pytest tests/importers -q` → FAIL on the new tests.
- [ ] **Step 3: Implement** the converters and the `HANDLERS` entries.
- [ ] **Step 4: Run** `cd backend && .venv/bin/pytest tests/importers -q` → PASS (fixture tests included).
- [ ] **Step 5: Commit**: `Import: Node-RED's json, yaml, xml, csv, html, split and join become the new nodes`.

---

### Task 6: Whole-branch check

**Files:** none new (fixes only).

- [ ] **Step 1:** `cd backend && .venv/bin/pytest -q` → all pass, including fuzz and desktop tests.
- [ ] **Step 2:** `cd frontend && npx vitest run && npx svelte-check --threshold error` → all pass, 0 errors.
- [ ] **Step 3:** With the dev servers running (backend restarts on its own), open the editor: the palette shows **Parser** (CSV, HTML, JSON, XML, YAML) and **Sequence** (Join, Split) after Network, with their colors in light and dark themes, and each node's help panel renders.
- [ ] **Step 4:** Commit any fix with a message naming it.
