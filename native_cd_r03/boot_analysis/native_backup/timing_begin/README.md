# Guarded beginning timestamps for service 688

Run13 accepted a real player1 START: one credit was awarded, one start was
recorded, the credit became zero, and the original selected-player word became
one. It then reached the controlled service688 stop at original call
`0600589c`, return `060058a0`, with selector R4=`00`.

This component implements the immediately required timestamp-begin subset.
It uses the canonical native clock, preserves the existing fresh-slot0 and
backup-error rules, and keeps unsupported operations as explicit traps.

## Source contract

The supplied Japan BIOS `epr-20091.ic8`, raw SHA256
`ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b`, is
decoded after swapping the two bytes of each16-bit word. BIOS addresses below
are CPU-order ROM offsets; game addresses are runtime SH2 addresses.

| Command | BIOS path | Exact implemented state effect |
| --- | --- | --- |
| `00` | `387e..388a` | Read service640 clock once; store at original L840, private window+`240`. |
| `10` | `391c..392a`, player0 | Read the same clock once; store at original L830, private window+`230`. |
| `11` | `391c..392a`, player1 | Read the same clock once; store at original L834, private window+`234`. |

All three paths finish through service648. Its audited resident body at
`06001190` sets B`06000653` to1. The adapter performs the corresponding private
window+`53` dirty write. It does not convert the counter into seconds or create
a second clock. Each destination and the source counter are aligned32-bit
words. The original688 outer function does not mask interrupts; this subset
uses one atomic aligned clock read and one timestamp store, then sets dirty.

The bounded backup contract additionally requires window+`50` (selected slot)
to be zero. The component explicitly matches the current-operation effect of
`twc_backup_base`: invalid slot sets existing backup.last_error to `63c1` before
trapping; valid slot clears last_error to0 before selector dispatch. This is
implemented directly, not inferred from a previously clean error word.

Selectors `01`, `20`, `21` require elapsed statistics and remain unimplemented.
Any selector outside the three supported begins tail-jumps to the existing
688 trap after validating slot0. The original command in R4 and caller PR/SP
remain available to that trap. No timestamp or dirty byte is modified on
these unsupported paths. A zero backup error in this case is not a successful
return: execution is stopped explicitly by the service trap.

## Immediate original call chain

Original function `06005894` calls688 with00 at `0600589c`, then reads
W`06097148`. Run13's actual value is1. That branch immediately calls688 with10
through the shared tail jump at `060058c2`; selector11 is the equivalent path
for player2, and selected mask3 calls both begins. Supporting00 alone would
therefore stop again at the next call.

The function then returns to `06005aea`; the main startup path calls
`06007a0e`, initializes the player fields, and reaches `06006810` at `06005b86`.
Those scene/input routines are separate from timing688. This component does
not force a team selection or inject another button.

## Integration

Install `_twc_timing_begin` directly in private slot window+`88` and retain
`_twc_trap_688` as the unsupported-command fallback. Define linker aliases:

```text
_twc_timing_clock = _twc_native_frame_state + 36
_twc_timing_backup_error = _twc_native_backup_state + 548
```

The first alias is `TwcStvFrameState.clock_counter`; the second is the existing
`TwcNativeBackup.last_error` field. Both structure offsets were independently
compiled and checked. The private window remains fixed at `06003d00..06004000`.
No additional state, low-RAM reservation or original-program boundary is used.

The function follows the normal SH C ABI. In the measured GCC output it uses
R1–R3 as scratch, preserves R4 on every unsupported tail jump, and writes no
PR/SP/GBR or R8–R14 register. The audited callers do not require an R0 result
or output T flag from this timing operation.

## Observed native execution: run14

The existing 180-second capture `original_boot/evidence/run14` executed this
bounded service after a real SDL coin/START schedule. Independent inspection
passed 15 code, binding, alias and state checks plus two explicit timestamp
expectations. A separate START-acceptance verifier passed 18 integrity checks
and seven transaction expectations. The actual state contains:

| Field | Captured value |
| --- | ---: |
| Global begin00, private+240 | 7710 |
| Player1 begin10, private+230 | 7710 |
| Player2 begin11, private+234 | 0 |
| Canonical clock | 9654 |
| Native frames | 9627 |
| Awarded credits / accepted P1 starts / remaining credits | 1 / 1 / 0 |
| Original selected-player mask | 1 |
| Completed file reads | 68 |
| Selected slot / dirty / backup error | 0 / 0 / 0 |
| Report phase / error / terminal trap | 5 / 0 / none |

Dirty zero is consistent with the native tick having published the changes;
it is not evidence of a missing dirty write. Three private-state publications
are recorded. Timestamp differences remain raw counter values, with no
assumed conversion to seconds.

The whole initialized resident code, all surviving declared game patches,
live private slot688 and both canonical aliases match the frozen build.
The resident ends at `06003cd8`, leaving 40 bytes before the private window.
This result establishes progress beyond the earlier688 stop. It does not
establish team confirmation, elapsed-statistics selectors01/20/21, completed
match gameplay, audible audio, or physical Saturn execution.

Exact identities:

- Executed disc SHA256: `c18ce57330d462b44870abf3971b67f8c1f112648d5c4869286955b07d982c08`
- Actual MCA SHA256: `f497dedba854cb17119463e62c9e77b0a667c2b6263cdf6f04dd7f53e4c27875`
- Initialized kernel SHA256: `78ed6d24bf4f8175a36fb96a79da35c4a3dc293c82706bf1e703c36697445493`

`runtime_run14_verification.json` contains the observations and checks.
`../../input_injection/runtime_run14_start_acceptance.json` is the separate
credit/start transaction report.

### Read-only capture inspection

From the workspace root, against the frozen build used by the capture:

```bash
python3 native_cd_r03/boot_analysis/native_backup/timing_begin/inspect_capture.py \
  native_cd_r03/original_boot/evidence/run14 \
  --require-begins 00 10 \
  --output /tmp/twc-run14-timing.json
```

Use `--build-dir` when restoring a historical build in another directory.
The inspector uses the restored capture's own MCA and the selected build's
local disc and kernel; it hashes them against the receipt and manifest. It
does not follow stale absolute receipt paths to find the state or disc.
It cannot report success before a completed `run.json` and exactly one MCA
exist. The optional begin expectations require nonzero timestamps for this
checkpoint; a begin at clock zero would be valid service behavior but would
not satisfy that extra observation requirement.

Two negative controls were executed: run13 with the newer run14 build was
rejected for disc/code/profile mismatch, and requiring an unobserved player2
begin in run14 failed only that expectation. The inspector performs no
emulator operation, controller injection or emulated-memory write.

## Reproducible validation and footprint

From this directory:

```bash
python3 build_verify.py
```

Intermediates default to `/tmp/twc-timing-begin`; `--build-dir`, `--cc`,
`--sh-cc`, `--bios`, `--epr`, and `--output` can be overridden. The verifier
reconstructs no game image and launches no emulator.

The frozen component is **92 bytes of SH2 code/literals and zero BSS**, before
the integration's slot-binding code. All156 host assertions pass:15 supported
timestamp cases compare the entire private window against the existing audited
full timing implementation, nine unsupported command cases check no writes,
and six invalid-slot cases check failure before timestamps/dirty are touched.
The tests also exercise clearing a previously nonzero backup error.

`verification.json` records native commands, source hashes, fully resolved test
link, BIOS/game signatures and the exact offsets. `source_provenance.json`
records the supplied-source identities. An independent review is saved at
`../../rtc_guard/timing_begin_review.json`; it repeated the tests and native
compile and checked the emitted fallback/return ABI.

This validation precedes actual execution of the new handler. The later
capture inspector records the live binding, both aliases, timestamps, current
clock, dirty/error fields and original player state. A cleared dirty byte can
mean the next610 tick already committed it; it must not be interpreted as proof
that the timing handler did not run.
