# Supplement: combined transition and selector acceptance

Review date: 2026-11-29. This supplements `REVIEW.md`; that original bounded
review remains unchanged at SHA-256
`cccf525c86a60bb4814f8703d53f977189c45a26e8a67e67eae3fbd411e6dea0`.

## Disposition and scope

No substantive mismatch was found in the combined transition report, source
lineage, Right-navigation acceptance, or A-confirmation acceptance reviewed
here. The combined candidate has positive evidence for reaching the selector,
moving one position right, and confirming the selected team with A before the
original timeout. Brief subsequent match continuation and package review remain
separate pending items at this supplement's issue.

This reviewer launched no emulator and performed no SDK build. The work reads
and rechecks preserved emulator output; it does not create a second execution
or establish physical Saturn/MODE timing.

Reviewed combined identities remain:

- BIN: `66d46cf3baf13e7c1397d2a7976631232a3c0b34f6f32b1a412cb2300e98fba6`
- KERNEL: `6cde91f25de8bbc3b0bccde8cb43703297745f712369d19581215aeba6424426`
- Manifest: `717aa80fbefce7a3616de6560e92b6fa6e80037c06fb56ec1aaf5d8538c3e13f`

## Transition report independently reproduced

The current analyzer was inspected, including its added cold-path receipt and
fresh-initialization checks. Its SHA-256 is
`0f77fcfc9125dde839c383646391c90570169486f7da05c49e6c29de47470948`.
Rerunning it against the original files produces
`combined_precontrols_reverified.json`: all 56 checks pass, with all substantive
fields equal to `combined_precontrols_verified.json` (source report SHA-256
`58435efcbdd418a0d7aa08edde939fe4652f16020bcf58a6041c272dbef682fd`).

| Recorded quantity | Frozen v6 | Cap/reset control | Combined |
| --- | ---: | ---: | ---: |
| Observed native periods, accepted START to selector input wait | 972 | 880 | 794 |
| Illustrative seconds at 60 Hz | 16.20 | 14.67 | 13.23 |
| Requested files | 11 | 11 | 11 |
| Logical requested bytes | 1,509,120 | 1,509,120 | 1,509,120 |
| Payload sectors | 744 | 744 | 744 |
| Metadata sectors, inferred from closed accounting | 32 | 32 | 20 |
| Total sectors read | 776 | 776 | 764 |
| Hardware batches | 72 | 58 | 46 |
| Commands | 1,064 | 1,008 | 948 |

The combined observation saves 178 native periods against v6: approximately
18.31%, or 2.97 seconds at an illustrative 60 Hz. Against the isolated cap/reset
control, it saves a further 86 periods. The exact same eleven ordered resource
requests, source-file identities, destination addresses, and ending `[0,15]`
team pair are established by the comparison. These values describe this
recorded workload and retain the non-atomic sampling limitation in the original
review; they are not precise physical event timestamps.

The combined first-observed acceptance row has main-loop count 480 and the
selector-wait row 513, whereas the baseline has 481 and 512. As stated by the
analyzer, this counter can be sampled before or after its within-frame
increment. The report does not require or prove identical raw main-counter
values; summaries should describe matching requested resources and team pair,
without claiming an exact main-481 alignment for the combined observation.

### Runtime FNV coverage

The combined report observes completed FNVs for 7 of 11 files. Every observed
value matches its source. `SE_06.BIN`, `SE_06.SEQ`, `MOTION.DAT`, and
`CUP_CEL.DAT` remain explicitly unobserved. This does not negate the independently
verified source-resource identity, but it must not be restated as 11 of 11
observed destination hashes or byte-for-byte destination verification.

## Cold initialization tradeoff and actual lineage

The independently rechecked cold observations are:

| Initialized-engine milestone | Frozen v6 | Combined |
| --- | ---: | ---: |
| `TITLE_W.BIN` completion first observed | 947 | 952 |
| Original title input wait first observed | 964, preceded by 963 | 970 |

Thus the title input wait is observed about six periods later, approximately
0.10 seconds at 60 Hz. This counter starts inside the initialized engine and
excludes BIOS and Jo launcher time. It is not a whole power-on timing result.

`combined_lineage_verification.json` adds 36 independent checks, all passing.
It verifies actual MCA hashes, successful unchanged-disc receipts, the exact
combined BIN, increasing native counters, observer source identities, and
continuation linkage along:

`combined_fresh35` → `combined_title_ready_video` →
`combined_aligned_to_selector12` → `combined_aligned_to_selector_finish5` →
`combined_selector_right_video` → `combined_confirm_a1`.

The checked cold-boundary observation is a separate neutral continuation,
`combined_fresh35` → `combined_title_boundary2_checked`. It shares the actual
fresh parent with the main branch; it is not relabelled as the main branch's
parent. Fresh/title sources show no prior coin or START acceptance.

The source for the current combined observer logs is `observe_live.py` with
SHA-256 `5ce62d740f0fab08871b9a0254de8d1903e6b589e6c291096a8b57f1ccf5a5a9`.
That exact source must remain in the evidence package alongside older frozen
observer versions. The old cap96 analyzer remains preserved separately as
`analyze_transition_v1_frozen.py`, matching its original recorded SHA-256.

## Positive selector controls

### Right

Running the existing, unchanged Right verifier on the actual linked states
produces `combined_right_reverified.json`, exactly equal to
`combined_right_acceptance.json`; all 12 checks pass. The cursor moves from
column 1 to column 2 on row 0, and the original table resolves team 0 → team 1.
The task remains in the original selector wait, credit/START bookkeeping stays
consistent, and the single normal SDL press/release finishes released. The
window advances 168 native periods and 168 native samples with no busy samples
or reported input error.

This establishes one rightward navigation step. It does not generalize to all
directions, P2, or match controls.

### A confirmation before timeout

Running `verify_team_confirm_20.py` on the actual linked states produces
`combined_confirm_reverified.json`, exactly equal to
`combined_confirm_acceptance.json`; all 18 checks pass. The derived verifier's
diff preserves the historical verifier, extends only the upper countdown bound
from 10 to the original initializer's 20, checks that initializer explicitly,
and makes the repository argument portable. Its recorded derivation identity
matches the original source.

The review also checked 271 relevant disassembly opcode words against the
hash-verified EPR. The initializer loads `0x14` into R3, resolves the countdown
address, and stores the word. The timer checks the old subcounter value against
60 before decrementing the countdown, giving 62 calls per full decrement. The
confirmation helper tests the original action mask, returns zero on acceptance,
and the caller stores that result in R11 before entering the 60-period yield.

The actual before/after evidence is:

| Observation | Before A | After A |
| --- | --- | --- |
| Saved PR | `0x06051bb8` | `0x06051c14` |
| Saved R11 | `0xffffffff` | `0x00000000` |
| Countdown | 16 | 16 |
| Subcounter | 7 | 16 |
| Remaining original wait | 1 | 18 |
| Selected team and cursor | team 1, `[2,0]` | team 1, `[2,0]` |

An independent stepwise timer simulation gives 985 calls to timeout from the
captured starting count/subcounter. The actual interval is 51 native periods:
9 timer calls plus 42 elapsed periods of the 60-period postconfirmation wait.
The countdown remains positive, the source-verified task advances from the
unconfirmed to the postconfirmation wait, and only a completed A press/release
is present in this continuation. This supports one actual A confirmation before
timeout. It is not an instruction-by-instruction trace, a claim about all A
actions, or a complete-match result.

## Files in this supplement

- `combined_precontrols_reverified.json`: independently reproduced 56-check transition report.
- `combined_right_reverified.json`: independently reproduced 12-check Right report.
- `combined_confirm_reverified.json`: independently reproduced 18-check A report.
- `combined_lineage_verification.json`: 36 additional lineage, source, and arithmetic checks.
- `combined_review_manifest.json`: identities of this supplement and its new verification outputs.

Production sources, frozen builds, emulator captures, and historical reports
remain unchanged by this review.
