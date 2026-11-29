# Read-only inspection of the full timing service

For a second or later P1 session with retained timing statistics, use the
separate [repeated-session delta verifier](REPEATED_SESSIONS.md). The
first-interval rules described below remain unchanged.

This tool inspects the `--transient-boot --timing-full` build. It
does not change the frozen earlier run25 contract in the sibling
`timing_close_contract/` folder, start an emulator, add runtime diagnostics or
write game memory.

The new build keeps report version4/208 and the existing private-state sizes.
The inspector resolves all moving resident addresses through the selected
payload manifest. It checks the actual MCA and disc against the capture
receipt, the initialized kernel against the live state, the full688/640
bindings, canonical clock/error addresses, unchanged original close-call
instructions, every surviving declared game patch, current error state and
credit ledger. Only the full timing profile is accepted.

## Clock evidence

The final `TwcStvFrameState.clock_counter` is observed directly. The original
688 function sampled that same clock earlier, once per invocation. A later
capture therefore must not require the final clock to equal the closing clock.

Without adding trace state, the inspector can reconstruct a **conditional**
first closing clock from:

```text
inferred closing clock = saved begin timestamp + stored duration (modulo2^32)
```

For player1 it requires one accepted P1 START, no P2 start or continue, and a
positive duration equal to both maximum and minimum. The duration must fit
between the saved timestamp and the captured final clock within the bounded
half-range comparison. A saturated, repeated or ambiguous large interval is
not forced into this reconstruction. A zero begin timestamp itself is valid.

For session close01, selected session duration and global elapsed total must
agree. The same bounded timestamp reasoning applies. Both results retain
their own inferred closing clock and the number of native clock ticks between
that inferred instant and the final capture.

These are consistency conditions, not a hidden log of how many calls ran. A
stronger check supplies an immediate **pre-close** baseline whose duration
fields are all zero. The tool then verifies that the final state is a declared,
verified direct resume of that exact MCA, uses the same frozen image, retains
the same timestamps/profile, and places the inferred closing clock between
the baseline and final clocks. It rejects a mismatched build or stale baseline.

Dirty0 remains valid after a close because a subsequent native tick may
publish and clear it. Error must be zero. Start/continue statistics are not
invented from the input diagnostic counts. Clock units are not converted into
assumed seconds.

## Commands

From the workspace root, inspect an existing capture without claiming a close:

```bash
python3 native_cd_r03/boot_analysis/native_backup/timing_full_inspection/inspect_capture.py \
  /path/to/actual/run \
  --require-active \
  --output /tmp/twc-full-timing-observation.json
```

Require observed player1 and session closing state after a direct continuation:

```bash
python3 native_cd_r03/boot_analysis/native_backup/timing_full_inspection/inspect_capture.py \
  /path/to/actual/after_close \
  --baseline-run /path/to/actual/before_close \
  --require-active --require-player1-close --require-session-close \
  --output /tmp/twc-full-timing-close.json
```

The session requirement is optional: use it only when the original program has
reached selector01 at its native call. Player close20 and session close01 are
separate operations. The inspector reports original CPU PC/PR, selected-player
state, file count, native frame count and both statistics records so progress
can be assessed alongside the scene and coroutine evidence.

Use `--build-dir` and `--epr` with restored artifacts. A separate ISO file is
not required; the executed local BIN is hashed directly. Receipt paths are not
used to locate the MCA or game BIN.

## Validation status

`test_inference.py` exercises11 host cases for honest clock reconstruction,
including a later final clock, a legitimate zero timestamp, small counter
wrap, zero duration, an interval beyond the capture, missing context,
saturation and ambiguous clock ordering. All11 pass in
`inference_verification.json`.

The legacy run25 capture is an expected negative control with the new build.
Its old image/kernel/layout and unexecuted close must be rejected. That result
is saved in `negative_legacy_run25.json`; it is not a failed new emulator run.
Actual player and session closure is now verified in run32, as detailed below.
The older pre-close and negative observations retain their original scope.

## Observed pre-close continuation: run29

`runtime_run29_observation.json` records the completed 100-second direct
continuation from run28_video. All 20 integrity/baseline checks and the active
engine expectation pass. The actual MCA hash is
`049ecd78e71f12781f0b8c8699156b2f44f3fdc001cb2d389af741106e562904`;
the exact baseline is
`e413760a327ee30065b1393f77d96440cbc1470d27ac971d8181232b201906a0`.

The final clock advances from 14,652 to 20,634 and native frames advance by
5,965. The engine remains in phase5 with 89 completed reads. Player1 and
session timestamps remain 7,506, and all duration fields remain zero. This
proves a healthy continuation with the full handler installed; it does not
yet prove that close20 or close01 ran. Both closing-clock inferences correctly
remain unavailable. The next continuation can use this intact state, or a
subsequent intact video capture, as its immediate pre-close baseline.

## Observed player and session closure: run32

The direct continuation from run31_video to run32 passes the general inspector's
20 integrity/baseline checks and requested closing expectations. A separate
direct-byte verifier also passes **23 of 23 checks** without importing the
general inspector or its results. See [RUN32_CLOSURE.md](RUN32_CLOSURE.md) and
[`runtime_run32_independent_closure.json`](runtime_run32_independent_closure.json)
for identities, raw statistics, source call operands and reproducible command.

Player duration becomes 21,180 and session duration 21,186 from a zero-duration
baseline. Unchanged begin timestamps of 7,506 reconstruct closing clocks 28,686
and 28,692 inside the observed clock interval 28,224–31,827. The ledger still
contains one accepted P1 start and no continues; all observed errors remain
zero. The final clock is kept separate from the reconstructed call clocks.
Completed reads advance from 96 to 118, with the original engine beyond both
closing calls.

The separate 512-byte original game block also changes through its own
bookkeeping. Its checksum is independently valid before and after; it is not
misclassified as an unchanged timing-service field. No additional runtime
diagnostics, emulation or memory modification was used for this review.
