# Parsers, Split and Join — design

## Why

BlueNode's built-in palette is missing whole families of Node-RED's core nodes. The goal is to close
that gap little by little: a user can do in BlueNode what they do in Node-RED, and an imported
Node-RED flow runs without being rewritten. This first batch adds the **parser** nodes (json, yaml,
csv, xml, html) and the **split / join** sequence nodes. Later batches: link in/out/call, complete,
sort / batch, tcp / udp, more dashboard widgets.

## Goals

- Seven new built-in nodes: `json`, `yaml`, `csv`, `xml`, `html`, `split`, `join`.
- Each one behaves like its Node-RED counterpart for the **common options** (scope A, chosen by the
  user). Options left out are listed below.
- `split` and `join` use Node-RED's `msg.parts` format exactly, so a sequence made by one node is
  understood by the others, including the future `sort` / `batch`. The csv node's
  one-message-per-row output sets `msg.parts` too.
- The Node-RED importer converts these seven types to the new nodes. `json` is converted to a
  `json` node, no longer to a function node. Options that are not supported get a warning in the
  import report, like the other converters do.

## Non-goals

- Join's **reduce** mode (JSONata expressions in Node-RED).
- JSON schema validation, and the rarer options of the CSV and XML nodes: listed per node below.
- The other missing families (link, complete, sort, batch, tcp, udp, widgets): later batches.

## Anti-goals

- An imported flow that silently behaves differently. Anything not supported is either reported at
  import or raises a clear error at runtime.
- An unbounded memory use: join keeps at most a bounded number of waiting messages.

## Approaches

1. **Built-in Python nodes** (chosen: the only fit). `nodes/parser.py` (json, yaml, xml),
   `nodes/csvparse.py`, `nodes/html.py` and `nodes/sequence.py` (split, join) — csv and html in their
   own files so they can be built in parallel — written like the existing
   nodes (`Config` in pydantic, docstring help, `NodeHarness` tests), plus one converter per type in
   `importers/nodered.py`.
2. Example or Studio nodes, as `ping` is: rejected. They would not ship with BlueNode and the
   importer could not rely on them.
3. Converting to function nodes at import, as `json` is today: rejected. It doesn't give the user
   the nodes in the palette, which is the point.

## Shared conventions

- **Property**: every parser works on a configurable message property, `payload` by default
  (`msg.` prefix optional), through `_props.get_prop` / `set_prop`.
- **Action** (json, yaml, xml): `auto` (default: text → object, object → text), `to object`,
  `to text`. In `to object`, a value that is already an object is passed on unchanged; same for
  `to text` and text. `bytes` count as text (UTF-8).
- **Errors**: unparseable input raises an error (a Catch node gets it) with the parser's message, and
  the message is not sent. The status shows nothing on success.
- **Categories**: two new palette categories, `parser` (label "Parser") and `sequence` (label
  "Sequence"), in Node-RED's order after Network. Each needs: the backend `Category` literal, the
  frontend `Category` type and `categories` list, and a `--cat-parser` / `--cat-sequence` color in
  `app.css` (light and dark).
- **msg.parts** (Node-RED's format): `{id, index, count, type, ch?, len?, key?, parts?}`. `id` is the
  same for every message of a sequence; `type` is `array`, `string`, `object` or `buffer`; `ch` is the
  string separator, `len` the chunk length, `key` the object key. A message that already has `parts`
  when it is split keeps them nested under `parts.parts` (join restores them).

## The nodes

### json

- Config: Property, Action, **Pretty** (indented text when converting to text, default off).
- Left out: schema validation.

### yaml

- Config: Property, Action. Parsing uses `yaml.safe_load`; dumping uses `yaml.safe_dump` (keys kept in
  order, unicode allowed). `pyyaml` is already a dependency.

### csv

- Text → rows, and rows → text, chosen automatically by the input type.
- Config:
  - **Columns**: comma-separated column names; empty = use the first row as the header.
  - **Separator**: `,` by default; `;`, tab, `|` or space are the usual ones (free text, one char).
  - **First row has the column names** (on by default; ignored when Columns are given).
  - **Skip first N lines** (0).
  - **Parse numbers** (on): `"12"` → `12`, `"1.5"` → `1.5`.
  - **Keep empty values** (off): an empty field is left out of the row object unless on.
  - **Output**: `one message per row` (sets `msg.parts`, type `array`) or `a single array`.
  - **Header in text output**: `never`, `always`, `first message only` (Node-RED's "once", reset by
    `msg.reset`).
- The quote char is `"`, per RFC 4180 (stdlib `csv`). Lines end with `\n` in text output.
- Left out: other quote chars, line-ending choice, "parse null values", strict mode, the
  "columns from msg.columns" input.

### xml

- Text ↔ object in the **xml2js** shape Node-RED uses, so imported flows read the same paths:
  attributes under `$`, the text under `_` when there are attributes or children, child elements
  always as arrays, the root element as the single key.
- Config: Property, Action, **Attribute key** (`$`), **Text key** (`_`).
- Parser: stdlib `xml.etree.ElementTree` (no external entities; recent expat refuses entity
  expansion attacks).
- Left out: the other xml2js options (explicit array off, merged attributes, …).

### html

- Extracts elements from an HTML text with a **CSS selector** (Node-RED's cheerio).
- Config: **Property** (input, `payload`), **Selector**, **Output**: `html` of each element (inner
  HTML), `text`, or `attributes` (an object); **Send**: `one message per element` (sets
  `msg.parts`) or `a single array` (default). Output goes to `msg.payload`.
- New dependency: `beautifulsoup4` (pure Python, with `soupsieve` for selectors), parser
  `html.parser`: no compiled code, so the Raspberry Pi images and the desktop build are unaffected.
- Left out: Node-RED's "select from msg.select".

### split

- Config:
  - **Property** (`payload`).
  - **Text separator** (`\n`), or a **fixed length** for text instead (mutually exclusive: a "Split
    text by" choice: `separator` / `length`).
  - **Array chunk length** (1: one element per message).
  - **Bytes chunk length** (1).
  - **Copy key to** (objects): a property to receive each key, `topic` by default, empty for none.
- Each part is a deep copy of the input with the property replaced and `msg.parts` set. A value
  that is none of text/array/object/bytes is passed on unchanged.
- Left out: Node-RED's "handle as a stream of messages" option.

### join

- **Mode**:
  - `automatic` (default): rebuilds what split split, using `msg.parts` (`array`, `string` with `ch`,
    `object` with `key`, `buffer`), and restores outer `parts`. A message without `parts` raises an
    error.
  - `manual`: groups any messages.
- Manual config:
  - **Combine each**: a property (`payload`), or the **whole message**.
  - **To create**: `an array`, `a text` (with **Joiner**, `\n` default), `an object`
    (key = `msg.topic`, value = the property), or `a merged object` (the property's keys merged
    into one object).
  - **Send after N messages** (0 = no count limit).
  - **Send after a timeout of N seconds** after the first message of the group (0 = none).
  - A message carrying `msg.complete` closes the group and is included in it when it has the
    combined property, as in Node-RED. `msg.reset` drops the group without sending.
- Groups: automatic mode keeps one group per `msg.parts.id`, so several sequences can be rebuilt at
  the same time; manual mode has a single group, as in Node-RED.
- The sent message is the last message of the group with the property replaced, `parts` restored
  (automatic) or removed (manual), and `complete` removed.
- At most 1000 messages wait in memory, all groups together; a message beyond that raises an error.
  Waiting messages are lost on redeploy (like Delay). The status shows `waiting N`.
- Left out: reduce mode; "fixed number of messages with timeout restarting"; accumulate across
  sends; join by `msg.parts` in manual mode.

## Importer

One converter per type in `importers/nodered.py`, registered in `HANDLERS`. Each maps the options of
the common subset and adds a warning for each option that is set and not supported (for example a
join in reduce mode becomes a manual join with a warning, a csv quote char `'` keeps `"` with a
warning). Fixtures and tests follow `tests/importers/`.

## Tests

- One test file per module in `tests/nodes/` with `NodeHarness`: each option, the errors, the
  round trips (json, yaml, csv, xml text → object → text), split → join for every type, nested
  splits, the timeout and count limits, `complete`, `reset`, the memory bound.
- The contract and help tests already cover every node class (docstring sections, config fields).
- Importer tests: one per type, plus the warnings.

## Left to the builder

- The exact wording of the help texts, statuses and error messages (match existing nodes).
- Icons (Lucide names, e.g. `braces`, `file-code`, `table`, `code-xml`, `globe`, `split`, `merge`).
- The two category colors.
