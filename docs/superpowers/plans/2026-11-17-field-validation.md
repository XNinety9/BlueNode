# Field Validation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Node authors declare what a config field accepts (`check=`, `regex=`, `hint=`). The
editor shows what is expected, checks values while typing and after a short server round-trip,
and deploy reports every config error field by field.

**Architecture:**
- **Shared rule module.** A backend module `bluenode/fields.py` owns the author-facing `Field`, the
  shortcut table, the regex portability check, the JSON-schema emission and
  `validate_config()`.
- **Same function everywhere.** The runtime (deploy), a new endpoint and the Node Studio all call
  `validate_config()`.
- **Browser side.** `fieldcheck.ts` implements the same rules from the schema alone.
- **Parity guaranteed by shared test vectors.** One JSON file of cases is run by both the Python and
  the TypeScript tests.

**Tech Stack:** Python 3.13, pydantic v2, FastAPI, pytest/hypothesis; Svelte 5, TypeScript, vitest
(new dev dependency).

**Spec:** `docs/superpowers/specs/2026-11-17-field-validation-design.md`

## Global Constraints

- UI text in **English only**. User-facing strings are centralized: backend in
  `bluenode/fields.py` (`TEXTS` dict), frontend in `frontend/src/lib/editor/fieldtexts.ts`
  (cahier des charges §11).
- **Regex semantics are ASCII and dot-all on both sides.**
  - The server uses `re.fullmatch` with `re.ASCII | re.DOTALL`.
  - The browser uses `new RegExp('^(?:…)$', 's')` (no `u` flag).
  - `.` then matches any character on both sides; without dot-all, Python and JS disagree on `\r`
    and ` `.
  - Never pydantic's Rust regex engine.
- **Refused regex constructs:**
  - `(?P<…>`, `(?P=…)`
  - `\A`, `\Z`, `\s`
  - inline flags `(?x)`, `(?i)`, `(?a)`…
  - lookbehind `(?<=`, `(?<!`
  - backreferences `\1`…`\9`
  - `{,n}`
- **Empty string `""`** passes every shortcut and regex, except `check="required"`. pydantic bounds
  (`min_length`…) still apply.
- **`${` placeholders.** A string value containing `${` is skipped by the browser and the validate
  endpoint, but never at deploy (deploy validates the expanded value).
- **Deploy behaviour unchanged.** An invalid node does not start, the others do, and the project is
  saved anyway.
- **No regressions.** A node using none of the new options behaves exactly as before, except for
  error wording.
- **Hidden fields.** Fields hidden by `x-show-if` are not checked in the browser; server errors on
  them are listed at the top of the form.

## Review Focus

1. **`${MQTT_HOST}` in a field with `check="hostname"`**: no error while editing (browser and
   endpoint), validated after expansion at deploy. Pinned in Task 2 (endpoint) and Task 5 (vectors
   with `placeholder: true`).
2. **Trailing newline or unicode** (`"abc\n"`, `"é"`, `"ａｂｃ"` with `check="lowercase"`): refused by
   both sides identically. Pinned in Task 1's shared vectors.
3. **Stale server answer**: typing fast must never show the error of an older value. Pinned in
   Task 6: a request is aborted when a newer one starts, and the answer is ignored when the value
   changed since.
4. **Projects saved before this change**: a built-in node that adopts a `check=` must still accept
   every value its old validators accepted, or the adoption is dropped. Pinned in Task 7: a test
   loads `examples/home` and deploys it with zero config errors.
5. **`check=` on a non-string field** (`int` with `check="digits"`): an error at class definition,
   naming the field, not a silent no-op. Pinned in Task 1.

---

### Task 1: `bluenode/fields.py` — Field, shortcuts, portability, schema, shared vectors

**Files:**
- Create: `backend/src/bluenode/fields.py`
- Create: `backend/tests/fixtures/field_checks.json` (shared vectors, also read by Task 5)
- Create: `backend/tests/test_fields.py`
- Modify: `backend/src/bluenode/node.py:31` (re-export: `from bluenode.fields import Field`, replacing the pydantic import used by the helpers; keep `__all__`/public name `Field`)

**Interfaces:**
- Produces:
  - `Field(default=..., *, check: str | list[str] | None = None, regex: str | None = None, hint: str | None = None, **pydantic_kwargs) -> FieldInfo`
  - `CHECKS: dict[str, tuple[str, str]]`: name → (pattern body, generated hint)
  - `portability_problem(regex: str) -> str | None`: `None` if portable, otherwise an English message naming the construct and its equivalent
  - `TEXTS: dict[str, str]`: every user-facing string
  - `class FieldRuleError(ValueError)`: raised at definition time (unknown check, non-portable or invalid regex, check/regex on a non-`str` annotation)

**Field contract:**
- At class-definition time, an unknown check, a bad regex or a non-str annotation raises
  `FieldRuleError`. The non-str check happens on first schema or validation build if the annotation
  isn't known at `Field()` time.
- Schema (one rule): `{"pattern": "^(?:BODY)?$", "x-check": ["lowercase"], "x-hint": "…"}`.
  - `required`: exactly `^(?:[\d\D]+)$`, with no `?`. `\d\D` means "any character" identically in
    Python ASCII mode and JS; `\s` is refused.
  - `regex=` gives `"x-regex": "<original>"`.
- Schema (several rules): `"allOf": [{"pattern": …}, …]` instead of a top-level `pattern`.
- Validation: an `AfterValidator` added to the FieldInfo's metadata. It runs
  `re.fullmatch(body, value, re.ASCII | re.DOTALL)` per rule, `""` exempt except `required`, and raises
  `ValueError(<hint for regex, else shortcut hint>)`.
- If pydantic ignores validators in `FieldInfo.metadata` for plain `x: str = Field(...)`, wrap via
  `Node.Config.__pydantic_init_subclass__`. That is the builder's call; the tests decide.

**Shortcut bodies** (exact):

| Name | Body | Hint |
| --- | --- | --- |
| `lowercase` | `[a-z]+` | `lowercase letters only` |
| `uppercase` | `[A-Z]+` | `capital letters only` |
| `letters` | `[A-Za-z]+` | `letters only` |
| `digits` | `[0-9]+` | `digits only` |
| `alphanumeric` | `[A-Za-z0-9]+` | `letters and digits only` |
| `slug` | `[a-z0-9]+(?:-[a-z0-9]+)*` | `lowercase letters, digits and dashes (my-name-2)` |
| `identifier` | `[A-Za-z_][A-Za-z0-9_]*` | `a name: letters, digits, _ — not starting with a digit` |
| `ipv4` | builder's portable regex, octets 0–255 | `an IPv4 address (192.168.1.10)` |
| `hostname` | builder's portable regex, RFC 1123 labels ≤ 63, total ≤ 253, or IPv4 | `a host name or IPv4 address` |
| `required` | see above | `required` |

- [ ] **Step 1: Write the shared vectors** `backend/tests/fixtures/field_checks.json`.

  Format: a list of objects
  `{"kwargs": {...Field kwargs except default...}, "schema": {...expected prop subset...}, "value": "...", "ok": true|false, "placeholder"?: true}`.

  At least these cases:
  - each shortcut × (one valid value, one invalid value, `""`);
  - `"abc\n"`, `"é"` and `"ａｂｃ"` with `lowercase` → false;
  - `regex="[A-Z]{2}-\\d{3}"` with `"AB-123"` → true, `"AB-123x"` → false, `"xAB-123"` → false;
  - `check=["lowercase","required"]` with `""` → false, `"abc"` → true;
  - `required` with `"a\nb"` → true;
  - `regex="a.b"` with `"a\rb"` and `"a\nb"` → true (dot-all on both sides);
  - `ipv4` with `"256.1.1.1"` → false;
  - `hostname` with a 64-character label → false;
  - `"${HOST}"` with `hostname` and `"placeholder": true`: `ok` describes the *editing* verdict
    (true), and the Python test checks that raw validation is false.

- [ ] **Step 2: Write `backend/tests/test_fields.py`**
  - `test_vectors_validate(case)`: parametrized over the JSON. Build `create_model("C", __base__=Node.Config, f=(str, Field("", **kwargs)))`, then `model_validate({"f": value})` passes iff `ok` (for `placeholder` cases: raw validation fails).
  - `test_vectors_schema(case)`: `model_json_schema()["properties"]["f"]` contains `case["schema"]` as a subset.
  - `test_unknown_check_lists_names`: `Field("", check="nope")` raises `FieldRuleError`, and the message contains `lowercase` and `slug`.
  - `test_non_portable_regex_refused`: for each of `(?P<a>x)`, `\Ax`, `x\Z`, `\s`, `(?i)x`, `(?<=a)b`, `(a)\1`, `a{,3}`: `portability_problem(r)` is not `None`, and `Field("", regex=r)` raises `FieldRuleError`.
  - `test_portable_regex_allowed`: `(?=a)a`, `a{2,}`, `\d+\.\d*`, `[^,]+?` → `None`.
  - `test_invalid_regex_refused`: `Field("", regex="(")` raises `FieldRuleError`.
  - `test_check_on_int_field_refused`: defining `class C(Node.Config): n: int = Field(0, check="digits")` raises `FieldRuleError`, and the message names `n`.
  - `test_pydantic_kwargs_pass_through`: `Field(3, ge=1, le=5, title="T")` gives `minimum`, `maximum` and `title` in the schema.

- [ ] **Step 3: Run** `cd backend && uv run pytest tests/test_fields.py -q`. Expected: FAIL (import error).

- [ ] **Step 4: Implement `fields.py`**, and re-export `Field` from `node.py`.

- [ ] **Step 5: Run** `uv run pytest tests/test_fields.py -q`, then `uv run pytest -q --ignore=tests/fuzz`. Expected: all pass. The existing suite is unchanged, since `node.py` helpers still work.

- [ ] **Step 6: Commit** `feat(fields): Field with check=, regex=, hint= and shared check vectors`.

---

### Task 2: `validate_config()` with readable messages, and the validate endpoint

**Files:**
- Modify: `backend/src/bluenode/fields.py` (add the function and the message rewriting)
- Modify: `backend/src/bluenode/server.py` (endpoint, next to `GET /api/node-types` at line 395)
- Test: `backend/tests/test_fields.py`, `backend/tests/test_robustness.py` (endpoint)

**Interfaces:**
- Consumes: Task 1 `Field`, `TEXTS`.
- Produces:
  - `class FieldError(TypedDict): field: str; message: str`. `field` is the dotted `loc`, or `""` for a model-level error.
  - `validate_config(cls: type[Node], config: dict[str, Any], *, skip_placeholders: bool = False) -> list[FieldError]`
  - `POST /api/node-types/{type}/validate`, body `{"config": {...}}`, answers `{"errors": [FieldError…]}`. An unknown type answers 404.

**Rules:**
- Return **all** errors, in pydantic order.
- Strip the `Value error, ` prefix.
- Rewrite the common pydantic types through `TEXTS`:

  | Pydantic error | Message |
  | --- | --- |
  | `greater_than_equal` | `must be at least {ge}` |
  | `less_than_equal` | `must be at most {le}` |
  | `greater_than` | `must be more than {gt}` |
  | `less_than` | `must be less than {lt}` |
  | `int_from_float`, `int_parsing` | `must be a whole number` |
  | `float_parsing` | `must be a number` |
  | `string_too_short` | `at least {min_length} characters` |
  | `string_too_long` | `at most {max_length} characters` |
  | `literal_error` / `enum` | `must be one of: a, b, c` |
  | anything else | pydantic's `msg` unchanged |

- With `skip_placeholders=True`, drop the errors whose top-level field value is a `str` containing
  `${`.
- A validator raising a non-`ValidationError` exception (as `runtime.NODE_FAILURES` handles) gives
  one `FieldError(field="", message=str(exc))`.

- [ ] **Step 1: Write the failing tests**
  - `test_all_errors_returned`: a config breaking 3 fields gives 3 errors with their field names.
  - `test_messages_are_readable`: `ge=1` with value 0 → `"must be at least 1"`. An int field with 2.5 → `"must be a whole number"`. `check="lowercase"` with `"Ab"` → `"lowercase letters only"`. `regex` with a `hint` → the hint.
  - `test_placeholders_skipped_only_when_asked`: `{"host": "${H}"}` with `check="hostname"` → `[]` with `skip_placeholders=True`, and 1 error without.
  - `test_validator_crash_is_a_field_error`: a `field_validator` raising `KeyError` → one error with `field == ""`, no exception.
  - In `test_robustness.py`: `test_validate_endpoint` → 200 with `{"errors": [...]}` for the http-in node with `url="/api/x"`. The error `field == "url"` and its message contains `reserved`. An unknown type → 404. A `"${X}"` url → `{"errors": []}`.

- [ ] **Step 2: Run** `uv run pytest tests/test_fields.py tests/test_robustness.py -q -k "errors or messages or placeholders or crash or validate_endpoint"`. Expected: FAIL.

- [ ] **Step 3: Implement `validate_config`** and the endpoint. The endpoint runs it with `skip_placeholders=True`, inside `asyncio.to_thread` only if profiling shows the need; that is the builder's call.

- [ ] **Step 4: Run** the same command. Expected: PASS.

- [ ] **Step 5: Commit** `feat(fields): validate_config with readable messages; POST /api/node-types/{type}/validate`.

---

### Task 3: Deploy reports every config error, per node and field

**Files:**
- Modify: `backend/src/bluenode/runtime.py:113-118` (`DeployResult`), `:242-248` (`_start_node`)
- Modify: `backend/src/bluenode/server.py:420` (deploy response)
- Test: `backend/tests/test_runtime.py`

**Interfaces:**
- Consumes: `validate_config` (Task 2).
- Produces:
  - `DeployResult.field_errors: dict[str, list[FieldError]]`, keyed by **deployed** node id (subflow inner nodes are `<instance>~…~<inner>`).
  - `PUT /api/flows` response gains `"field_errors"`.
  - `DeployResult.errors: dict[str, str]` keeps its meaning (one summary string per node), so existing callers and tests are untouched.

**Summary string** (status text and `errors[id]`): `"<field>: <message>"` for the first error,
plus `" (+N more)"` when there are N more. The status reads `invalid config — <summary>`, as today.

- [ ] **Step 1: Write the failing tests** in `test_runtime.py`
  - `test_deploy_reports_all_config_errors`: deploy a node whose config breaks 2 fields. `res.field_errors[id]` has 2 entries, and `res.errors[id]` ends with `(+1 more)`.
  - `test_deploy_field_errors_inside_subflow`: an instance `i1` of a subflow whose inner node `n` has a bad config gives the key `"i1~n"` in `field_errors`.
  - `test_valid_nodes_still_start_and_project_saved`: one invalid node and one valid node. The valid one starts. Through the API, the flows file is written.

- [ ] **Step 2: Run** `uv run pytest tests/test_runtime.py -q -k "config_errors or field_errors or still_start"`. Expected: FAIL.

- [ ] **Step 3: Implement.** `_start_node` calls `validate_config(cls, expand_env(...))` and stores
  the list. When the list is empty it still calls `model_validate`, to get the instance. Keep the
  existing `NODE_FAILURES` branch. `_effective` (runtime.py:93-102) is unchanged.

- [ ] **Step 4: Run** `uv run pytest -q --ignore=tests/fuzz`. Expected: all pass, including the existing deploy and robustness tests.

- [ ] **Step 5: Commit** `feat(runtime): deploy reports every config error by field`.

---

### Task 4: Node Studio — definition checks, defaults, template

**Files:**
- Modify: `backend/src/bluenode/studio/worker.py:83-95` (`check_class`), plus the config error format at `:154-161`
- Modify: `backend/src/bluenode/studio/templates.py` ("transform" template)
- Modify: `backend/tests/test_node_contract.py` (built-in defaults respect their rules)
- Test: `backend/tests/studio/test_worker.py`

**Interfaces:**
- Consumes: `FieldRuleError`, `validate_config`.
- Produces: no new names.

**Behaviour:**
- **Definition errors.** A `FieldRuleError` raised while the module loads is reported as an
  `error` problem with the line of the `Field(...)` call. `load_module` already maps exceptions to
  lines; verify that it does for this one.
- **Defaults.** `check_class` adds an `error` problem
  `"<Class>.Config: default of '<field>' breaks its own rule — <message>"` for each
  `validate_config(cls, cls.Config().model_dump())` error. This matters because pydantic does not
  validate defaults.
- **Run config errors** (worker.py:154-161) come from `validate_config`, one problem per field,
  message `config.<field>: <message>`, still `kind="config"`.
- **Template.** The transform template gains `label: str = Field(default="x", title="Label", check="identifier", hint="Used as the output key")`. Keep the generated docstring's `### Configuration` in sync. The template must still pass `check_class` with no problems.

- [ ] **Step 1: Write the failing tests** in `tests/studio/test_worker.py`
  - `test_unknown_check_reported_with_line`: code with `Field("", check="nope")` on line N → one error problem with `line == N`, whose message lists `lowercase`.
  - `test_non_portable_regex_reported`: `regex=r"(?P<a>x)"` → error, and the message mentions `(?<a>`, or says named groups aren't allowed.
  - `test_default_breaking_rule_reported`: `Field("ABC", check="lowercase")` → error naming the field.
  - `test_run_reports_every_config_error`: a run with 2 bad fields gives 2 `config` problems.
  - `test_templates_are_clean`: every template passes `check_class` with no problems. Update this test if one exists.

  In `test_node_contract.py`: `test_builtin_defaults_respect_rules`. For every registered built-in
  class, `validate_config(cls, cls.Config().model_dump()) == []`.

- [ ] **Step 2: Run** `uv run pytest tests/studio tests/test_node_contract.py -q`. Expected: the new tests FAIL.

- [ ] **Step 3: Implement.**

- [ ] **Step 4: Run** `uv run pytest -q --ignore=tests/fuzz`. Expected: PASS.

- [ ] **Step 5: Commit** `feat(studio): report field rule problems, defaults breaking their rules; template uses check=`.

---

### Task 5: Browser checks — `fieldcheck.ts`, texts, vitest, shared vectors

**Files:**
- Create: `frontend/src/lib/editor/fieldcheck.ts`
- Create: `frontend/src/lib/editor/fieldtexts.ts`
- Create: `frontend/src/lib/editor/fieldcheck.test.ts`
- Modify: `frontend/src/lib/catalog.svelte.ts:65-85` (`JsonSchemaProp` gains `pattern?`, `minLength?`, `maxLength?`, `exclusiveMaximum?`, `allOf?: { pattern?: string }[]`, `'x-check'?: string[]`, `'x-regex'?: string`, `'x-hint'?: string`)
- Modify: `frontend/package.json` (devDependency `vitest`, script `"test": "vitest run"`)

**Interfaces:**
- Consumes: the schema emitted by Task 1, and `backend/tests/fixtures/field_checks.json`.
- Produces:
  - `fieldHint(p: JsonSchemaProp): string`: `x-hint` or `description`, then the rules joined with ` · `. Examples: `lowercase letters only · 3–20 characters`, `1–65535`, `a whole number`. The rule phrases come from `fieldtexts.ts`, and the shortcut phrases are keyed by `x-check` name with the same wording as the backend `CHECKS` hints.
  - `checkField(p: JsonSchemaProp, value: unknown): FieldCheck`, where `type FieldCheck = { ok: true; placeholder?: boolean } | { ok: false; message: string }`.
    - A string containing `${` → `{ ok: true, placeholder: true }`.
    - Every `pattern` (top-level and `allOf`) is checked with `new RegExp(pattern, 's')` (no `u` flag). The message is `x-hint`, then the shortcut phrase, then `fieldtexts.invalidFormat`.
    - Also `minLength`/`maxLength`, `minimum`/`maximum`/`exclusive*`, and `integer` → whole number. Messages are identical to the backend `TEXTS`.

- [ ] **Step 1: Add vitest.** `cd frontend && npm install -D vitest`, and add the `test` script.

- [ ] **Step 2: Write `fieldcheck.test.ts`**
  - `vectors agree with the backend`: import the JSON with a relative path. For each case, `checkField(case.schema-as-prop, case.value).ok === case.ok`. For `placeholder` cases, also check `.placeholder === true`.
  - `messages`: `{type:'integer', minimum:1}` with 0 → `must be at least 1`; with 2.5 → `must be a whole number`.
  - `hint text`: `{type:'string', 'x-check':['lowercase'], minLength:3, maxLength:20, pattern:'…'}` → `lowercase letters only · 3–20 characters`. `{type:'integer', minimum:1, maximum:65535}` → `1–65535`.

- [ ] **Step 3: Run** `npm test`. Expected: FAIL (module missing).

- [ ] **Step 4: Implement** `fieldcheck.ts` and `fieldtexts.ts`, and extend `JsonSchemaProp`.

- [ ] **Step 5: Run** `npm test && npm run check`. Expected: PASS, 0 type errors.

- [ ] **Step 6: Commit** `feat(editor): browser-side field checks sharing the backend's test vectors`.

---

### Task 6: SchemaForm, Inspector, store — hints, live errors, server errors

**Files:**
- Modify: `frontend/src/lib/editor/SchemaForm.svelte`
- Modify: `frontend/src/lib/editor/Inspector.svelte:75-82`
- Modify: `frontend/src/lib/stores/flows.svelte.ts:239-262` (deploy result type, error storage)
- Modify: `frontend/src/App.svelte:31-35` (deploy toast)
- Modify: `frontend/src/lib/studio/Preview.svelte` (only if it needs the new optional prop; it gets live checks for free)

**Interfaces:**
- Consumes:
  - `fieldHint` and `checkField` (Task 5);
  - `POST /api/node-types/{type}/validate` (Task 2);
  - `field_errors` in the deploy response (Task 3).
- Produces:
  - `SchemaForm` gets a new optional prop `serverErrors?: FieldError[]`. `FieldError = { field: string; message: string; instances?: string[] }` is exported from `catalog.svelte.ts`.
  - `flows.configErrors: Record<string, FieldError[]>`, keyed by **editor** node id.
    - From a deploy: key `a~…~n` → the inner id `n` (last segment). Errors are de-duplicated by `field + message`, and `instances` collects the first segment `a`.
    - From validation: the selected node's id.
    - A deploy replaces every deploy-sourced entry.
  - `flows.validateSelected(): void`, debounced 400 ms. It aborts the previous request with an `AbortController`, and drops the answer if the node's config changed since the request was sent (compare `JSON.stringify` of the config).

**Form behaviour (spec §5):**
- **Under every field, booleans included**: the error message in red if there is one, otherwise
  `fieldHint(p)`.
- **Placeholder values** (`${…}`) show `fieldtexts.checkedAtStart`.
- **Visible fields with an error** get an `invalid` class: a red outline, using the existing
  danger color token.
- **Server errors** on a visible field are merged with the browser errors; the browser error wins
  for the same field.
- **Server errors on hidden fields or `field == ""`** are listed at the top of the form, as
  `<title>: <message>`. A hidden field's line adds `(shown when <key> = <value>)`, built from its
  `x-show-if`.
- **`instances`**, when present, are listed under the field: `in: Living ▸ Sensor A, …`, using
  instance names when known, otherwise ids.
- **Number inputs**: `2.5` in an integer field is stored as typed and shown as an error (no
  silent rounding). Out-of-range values are stored and flagged.
- **Inspector**: passes `serverErrors={flows.configErrors[node.id]}` and calls
  `flows.validateSelected()` from `onchange`.
- **App toast**: `Deployed — N node(s) with config errors` (count of keys), and the first node's
  name and summary as today.

- [ ] **Step 1: Run** `cd frontend && npm run check` (baseline: 0 errors).

- [ ] **Step 2: Implement** the store (`configErrors`, `validateSelected`, deploy mapping) and its types.

- [ ] **Step 3: Implement** the SchemaForm and Inspector changes, and the App toast.

- [ ] **Step 4: Run** `npm run check && npm test && npm run build`. Expected: 0 errors, tests pass, build succeeds.

- [ ] **Step 5: Manual check in the running app.** `cd backend && uv run bluenode run ../examples/home`, then open http://localhost:1890 and confirm:
  1. HTTP in, URL `/api/x` → a red error appears about 0.4 s after typing stops.
  2. A number field below its minimum → an instant error.
  3. Type quickly `/api/x`, then `/hook` → no error remains (stale answer dropped).
  4. Deploy with one bad node → the toast gives the count, and the Inspector shows the field error after selecting it.
  5. A subflow inner node with a bad parameter → the error is on the inner node, with its instances listed.
  6. The Studio preview of the Transform template → the hint shows under **Label**, and typing `1x` shows an error.

- [ ] **Step 6: Commit** `feat(editor): field hints, live checks and server errors in the config form`.

---

### Task 7: Adoption in built-in nodes, fuzzing, documentation

**Files:**
- Modify: a few built-in nodes where a rule is obvious. Builder's choice, for example a server name or an MQTT topic part. Never tighten what existing flows may contain.
- Modify: `backend/tests/fuzz/test_fuzz_nodes.py:91-120` (`prop_strategy`)
- Modify: `README.md` ("Writing a node › By hand"), `backend/tests/README.md` (checklist item 2)
- Test: `backend/tests/test_fields.py` (example project), the fuzz suite

**Interfaces:**
- Consumes: everything above. Produces: nothing new.

- [ ] **Step 1: Write the failing test** `test_example_project_has_no_config_errors`. Load `examples/home` with `project` (as the server does), deploy it into a `Runtime`, and assert `res.field_errors == {}`. It should pass now and guard the adoption.

- [ ] **Step 2: Fuzzing.** In `prop_strategy`, when the prop has `pattern` or `allOf` patterns, use `st.from_regex(..., fullmatch=True)` restricted to ASCII. With several patterns, filter the draws of the first by the others; fall back to the default if none matches within the health limits. Honor `minLength` and `maxLength`.

- [ ] **Step 3: Adopt** `check=` / `hint=` in the chosen built-in nodes, updating each node's docstring `### Configuration` and its node test (checklist item 2: invalid values rejected, edge values accepted).

- [ ] **Step 4: Docs.**
  - README: a short "Field rules" paragraph with the spec's example and the shortcut list.
  - `backend/tests/README.md`, item 2: add "`check=`/`regex=` rules: one valid value, one invalid value and `""` per rule".

- [ ] **Step 5: Run**
  - `cd backend && uv run pytest -q`, fuzz included. If that is too long locally, `FUZZ_EXAMPLES=50 uv run pytest tests/fuzz -q`.
  - `cd frontend && npm run check && npm test`.

  Expected: all pass, with no Hypothesis `FailedHealthCheck`.

- [ ] **Step 6: Commit** `feat(nodes): adopt field rules in built-in nodes; fuzzing honors patterns; docs`.
