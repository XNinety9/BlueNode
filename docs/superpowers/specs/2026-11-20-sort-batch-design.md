# Sort and Batch — design (short)

**Why:** third batch of the Node-RED parity work (after parsers / split / join and link / complete).
Same rule as before (scope A, chosen by the user): Node-RED's common options, imported flows keep
working, unsupported options reported by the importer.

**Approaches:** built-in Python nodes in the `sequence` category, next to Split and Join, reusing their
`msg.parts` handling (`nodes/sequence.py`, `nodes/_seq.py`). The only fit: the alternatives (Function
nodes generated at import, Studio nodes) were rejected for the earlier batches for the same reasons.
Node-RED's JSONata sort keys are replaced by property paths (as Join's reduce mode was left out).

**Sort (`sort`)**
- Target: a list in the message (**Property**, `msg.payload`) or a sequence of messages (`msg.parts`).
  Sequence mode waits for the whole sequence (same id, `count` distinct indexes), then sends the
  messages sorted, with the same `parts.id` and new indexes.
- Key: the element itself, or a property path of each element (list) / of each message (sequence).
- Order ascending / descending; **As numbers** compares numerically (text that is not a number sorts
  after the numbers). A missing key sorts last, whatever the order. Stable.
- At most 1000 waiting messages (all sequences), `msg.reset` drops what waits.

**Batch (`batch`)**
- **Count** mode: every N messages make a sequence (`msg.parts` with a new id, `index`, `count = N`,
  `type: "array"`); **Overlap** M (< N) repeats the last M messages at the start of the next group.
- **Interval** mode: every T seconds (from the first message of the group), the messages received make
  a sequence; nothing is sent when none came.
- Messages keep their content; their own `parts` is replaced (Node-RED does the same).
- At most 1000 waiting messages, `msg.reset` drops the group.

**Left out:** Node-RED's "concatenate sequences" mode, "allow empty sequence", JSONata keys (a key that
is a plain path is kept; anything else is reported at import).

**Importer:** `sort` (`target`, `targetType` msg/seq, `msgKey` / `seqKey` with `…Type` elem / jsonata,
`order`, `as_num`) and `batch` (`mode` count/interval/concat, `count`, `overlap`, `interval`,
`allowEmptySequence`, `topics`).
