# Observed player and session closure: run31_video → run32

The independent direct-byte verifier passes **23 of 23 checks** for the actual
run31_video baseline and its direct continuation, run32. The captured state
contains the source-defined effects of player close command `0x20` and session
close command `0x01`, followed by continued original resource loading. Both
captures retain the complete initialized resident kernel and the audited
original call instructions.

The machine-readable evidence is
[`runtime_run32_independent_closure.json`](runtime_run32_independent_closure.json).
Its generator, [`verify_run32_closure.py`](verify_run32_closure.py), reads the
MCA bytes, receipts, manifest, original EPR, supplied BIOS and canonical native
service source directly. It shares only the MCA decoding utility with earlier
inspectors; it does not import their assertions or consume their results.

## Exact inputs and continuity

| Artifact | SHA-256 |
| --- | --- |
| Executed BIN | `65a49777bb5012ba475318fac1f314c86d289f8469f52a9a380d7af95f5344cf` |
| Initialized resident kernel | `37156de7313be88cc4c46a7cd00377aa17152ff4a026bb27f503efae3431bf41` |
| Baseline run31_video MCA | `ee1844968dbd018435b0376485f4f05641356db924a173fa52d9f9dd9e1ae73a` |
| Final run32 MCA | `41bf3627962c6bcb4aeaf8da9ad182091852d0d3f1bf2d4aeeeb59e79b429dc2` |
| Selected payload manifest | `e71e7c7d97b5c2aaa534cf30819d86b0d7af50c85deabfa493642a88aae110d1` |

Run32's receipt identifies the exact baseline MCA above as its verified source.
Both completed receipts record emulator exit 0 and unchanged input files. Both
states match the selected frozen disc and every initialized kernel byte.
The full timing profile and temporary boot profile are enabled; report version
4 remains 208 bytes. No emulator run, state modification or new resident
instrumentation was performed for this review.

## Direct observations

All numbers below are decimal except addresses and explicitly hexadecimal
byte strings. Clock values remain native counter units.

| Field | run31_video | run32 |
| --- | ---: | ---: |
| Canonical clock, `0x06003380` | 28224 | 31827 |
| Native frames / successful pad samples | 28145 / 28145 | 31737 / 31737 |
| Busy pad samples | 0 | 0 |
| Completed file reads | 96 | 118 |
| P1 / P2 / session begin timestamps | 7506 / 0 / 7506 | 7506 / 0 / 7506 |
| Accepted P1 / P2 starts | 1 / 0 | 1 / 0 |
| Accepted P1 / P2 continues | 0 / 0 | 0 / 0 |
| Awarded / remaining credits | 1 / 0 | 1 / 0 |
| Private-state publications | 3 | 5 |
| Selected profile slot / dirty flag | 0 / 0 | 0 / 0 |
| Backup, input, frame and report errors | all 0 | all 0 |

The selected statistics record begins at `0x06003334`. Its exact 32 bytes are:

```text
before: 1a01000000000000000000000000000000000000000000000000000000000000
after:  1a010000000000000000000052bc000052bc000052bc000052c2000000000000
```

| Field; byte offset within record | Before | After |
| --- | ---: | ---: |
| Maximum player duration; +10 | 0 | 21180 (`0x52bc`) |
| Minimum player duration; +14 | 0 | 21180 (`0x52bc`) |
| Accumulated player duration; +18 | 0 | 21180 (`0x52bc`) |
| Accumulated session duration; +22 | 0 | 21186 (`0x52c2`) |
| Separate global elapsed total, `0x06003354` | 0 | 21186 (`0x52c2`) |

Only byte offsets 12, 13, 16, 17, 20, 21, 24 and 25 changed in that record.
Its ID, start count, continue count and padding are unchanged. The optional
cabinet start-tally hook is not linked, so the record's start count remains
zero despite the independently observed accepted P1 start. The verifier does
not populate that record from diagnostic counters.

## Distinct commands and their clocks

The original EPR call instructions and their immediate command operands match
the live bytes in both states:

| Command | Original call PC | Observed source contract |
| --- | --- | --- |
| `0x00` | `0x0600589c` | Store the session begin timestamp. |
| `0x20` | `0x06005d64` | Compute the P1 interval and update maximum, minimum and accumulated player duration. |
| `0x01` | `0x0600637c` | Compute the session interval and update selected and global session totals. |

The live private service slots point to the frozen full handler and canonical
clock getter. The source-derived effects of `0x00` are kept separate from the
two closing commands; an unchanged begin timestamp is not itself evidence of
elapsed time.

With the verified zero-duration baseline, unchanged timestamps and unchanged
start/continue ledger, the closing clocks reconstruct as follows:

```text
P1 close 0x20:      7506 + 21180 = 28686
session close 0x01: 7506 + 21186 = 28692
capture interval:  [28224, 31827]
```

Both reconstructed clocks fall inside the actual continuation. They are six
counter units apart and precede the final capture by 3141 and 3135 units,
respectively. **31827 is the final captured clock, not either call's clock.**
These are values inferred from the raw effects and unchanged timestamps, not
newly logged instruction timestamps.

The P2 timestamp remains zero. A single P2 interval of 21180 would place its
close before the baseline clock, so it cannot explain this bounded change.
Under the audited monotonic-counter/no-reset continuation, a positive P1 or
session close during the interval has duration at least `28224 - 7506 = 20718`.
Two such intervals would exceed either observed total. The small positive
values also do not invoke the source's overflow rule. This supports one
positive P1 interval and one positive session interval in this bounded
continuation; it is not an exhaustive instruction trace of every possible
reset or multi-session path.

The source's addition rule is retained exactly: after modulo-32-bit addition,
an old MSB of 1 changing to a result MSB of 0 saturates the result to
`0xffffffff`. It is not replaced with a different general saturation rule.
Successful closes set dirty; later publication can clear it. The observed
publication count advances from 3 to 5, so final dirty 0 is consistent with
completed publication and does not negate the duration writes.

## Separate original-game bookkeeping

The original game's 512-byte block **does change** during the continuation.
Those changes are not attributed to the timing service itself. After player
close, original code reads the canonical clock again, computes its own
interval and updates its game data through the backup adapter.

Dense game words at offsets 16 and 24, and the corresponding runtime words
at `0x060792c4` and `0x060792cc`, change from zero to 21183 (`0x52bf`). That
intermediate value is consistent with the original code ordering between the
two closing operations. It is supporting evidence, not a separately logged
call timestamp.

The verifier independently recomputes the original checksum: add the 106
big-endian words at offsets 0 through 420 to seed `0x1234`, modulo 32 bits,
then compare against the word at offset 424. Both states match:

| Game block | Stored and recomputed checksum | SHA-256 |
| --- | --- | --- |
| Baseline | `0x832a3d1e` | `16909b8f9308e00a50118d4179f7c4dab604e5b1417ca45053f72d874d663225` |
| Final | `0x832ae2a2` | `c9e50438d2bccfa8e10ea1eaa1072dbb978beaff49c3b6842bdf92eeb4e7c925` |

The JSON preserves every changed byte offset rather than presenting this
separate block as unchanged across the full continuation.

## Provenance, reproduction and scope

The verifier pins the supplied EPR SHA-256
`01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`,
the supplied Japan BIOS SHA-256
`ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b`,
and canonical `twc_native_backup.c` SHA-256
`41d18bfb78ddc9df46896c70d8c335742a55866078b567b84ef73739e53ba2ab`.
Individual source-span hashes and both live comparisons are included in the
JSON. The BIOS is audited in CPU byte order after swapping adjacent bytes of
each stored 16-bit word.

From the workspace root:

```bash
python3 native_cd_r03/boot_analysis/native_backup/timing_full_inspection/verify_run32_closure.py \
  /tmp/tecmo_port_artifacts/full_timing_evidence/run31_video \
  /tmp/tecmo_port_artifacts/full_timing_evidence/run32 \
  --output /tmp/run32-independent-closure.json
```

The result establishes the observed player/session closing path and later
native loading on this frozen emulator build. It does not assert every match
outcome, continue flow, persistent cabinet storage or physical Saturn hardware
validation. No native clock values are converted into assumed seconds.
