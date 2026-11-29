# Read-only verification of a repeated P1 session

`verify_session_delta.py` checks a second or later P1 session on the same
running image. The historical `inspect_capture.py` and
`verify_start_acceptance.py` remain unchanged: their first-interval and
fresh-boot assumptions deliberately exclude this use.

Both modes require a final MCA whose receipt identifies the supplied baseline
MCA as its verified **direct** resume source. Each actual capture is separately
checked against the selected frozen disc, manifest, initialized kernel,
canonical timing and input sources, live service bindings, original EPR,
declared patches, and the complete original game core. A later descendant
cannot be substituted for a direct continuation without being rejected.

## Repeated start

```sh
python3 native_cd_r03/boot_analysis/native_backup/timing_full_inspection/verify_session_delta.py \
  start /path/to/after_second_start \
  --baseline-run /path/to/completed_first_session \
  --build-dir /path/to/frozen/original_boot \
  --epr /path/to/epr20819.24 \
  --output /tmp/second_start_delta.json
```

The supported transaction has exactly one new logical P1 coin, one awarded
credit, and one accepted P1 start. Credits remaining stay unchanged. P2 and
continue activity, dropped notifications, invalid credit publication, resets,
and a changed selected profile are rejected. This profile does not cover
spending an existing prepaid credit.

The baseline must retain positive timing statistics from a previously
completed P1 session. The new start must preserve those statistics and the
global accumulated session time. Both the session and P1 begin timestamps
must change into the observed clock interval, in source order (session first;
the same clock tick is allowed). A begin timestamp of zero is valid when the
clock wraps. P2's timestamp must remain unchanged.

The original selected-player mask is a big-endian word at `0x06097148`.
It may still be 1 during attract after a completed P1 session, so the mask
alone cannot prove a repeated start. This verifier requires the ledger and
new begin timestamps as well. SDL delivery receipts and visible scenes are
separate evidence; this verifier establishes the native transaction and
subsequent begin state.

## Second closure with retained history

Use a **late pre-close** capture within the second session, and its direct
continuation after both P1 and session closure:

```sh
python3 native_cd_r03/boot_analysis/native_backup/timing_full_inspection/verify_session_delta.py \
  close /path/to/after_second_close \
  --baseline-run /path/to/late_second_session_before_close \
  --build-dir /path/to/frozen/original_boot \
  --epr /path/to/epr20819.24 \
  --output /tmp/second_close_delta.json
```

Unlike the first-interval inspector, this mode requires nonzero prior history
and uses **differences** of cumulative totals. Starts, coins, credits,
continues, selected profile, and all begin timestamps must stay unchanged.
For a bounded, unsaturated interval it checks:

| Field | Required relationship |
| --- | --- |
| P1 interval | New accumulated player time minus old accumulated player time |
| Session interval | New selected session total minus old selected session total |
| Player maximum | Maximum of the old maximum and the new P1 interval |
| Player minimum | Minimum of the old nonzero minimum and the new P1 interval |
| Global session total | Exact original addition of the same session interval |
| Conditional closing clock | Unchanged begin timestamp plus the corresponding interval, modulo 2^32 |

Each reconstructed closing clock must lie between the two observed clocks.
The source calls P1 close before session close; equal clock ticks remain
possible. The final clock is recorded separately from both reconstructions.
The saved begins must also retain the original session-before-P1 ordering.
Because P1 and P2 share the player statistics record, both samples must retain
the P1-only selected profile and untouched zero P2 timestamp. An alternative
P2 closing clock that fits the same observed interval is rejected as ambiguous.
Thus a legitimate P1 begin of zero can pass start mode but may be unsuitable
for a uniquely attributed close when it coincides with the unused P2 stamp.

The pre-close baseline must be late enough that two positive closes cannot
fit the observed increment. Under the checked source model, each close after
that baseline would contribute at least the elapsed time already reached
there. The verifier therefore requires the observed increment to be less
than twice that lower bound. An early baseline is rejected, even if one
possible inferred clock would fit. A snapshot taken immediately after the
second start is generally unsuitable for this check.

Small canonical-clock wrap is supported using bounded half-range ordering.
Saturated or wrapped cumulative statistics, intervals at least `0x80000000`,
and ambiguous ordering are rejected. The arithmetic helper preserves the
original signed-boundary addition rule; it is not replaced with generic
unsigned saturation.

These are conditional interpretations of source-verified state changes.
There is no new runtime invocation log, and snapshots cannot supply an
instruction-by-instruction account of intervening execution. Dirty zero is
valid because the next native tick may already have published the change.
The unlinked cabinet start/continue statistics remain zero; they are not
backfilled from input diagnostics.

## Host tests and output

```sh
PYTHONDONTWRITEBYTECODE=1 python3 \
  native_cd_r03/boot_analysis/native_backup/timing_full_inspection/test_session_delta.py \
  --output /tmp/session_delta_host_tests.json
```

The 23 host test methods include nonzero prior history, shorter and longer
second intervals, absent and partial closes, an ambiguous two-close interval,
small clock wrap, valid zero begins, saturation, half-range ambiguity, wrong
parent/build identity, propagated source failures, unexpected P2/continues,
input-counter saturation, ambiguous P2 attribution, reversed begin order,
and reset or polling inconsistencies. These are synthetic host cases, separate
from applying the verifier to actual emulator captures.

The report includes both observed snapshots, differences, full per-capture
source checks, direct-parent identities, explicit failed conditions, and
verifier/manifest hashes. Exit status is 0 only when all requested checks
pass. `--output` must be a new file outside both frozen capture folders.
Neither mode runs an emulator, injects input, edits an MCA, rebuilds a disc,
or changes native code. Audio correctness, physical Saturn/MODE, persistence,
P2 sessions, and continued games remain outside this verifier's claims.
