# Console v8 input policy — Task 1

Scope: the four owned files in `native_cd_r03/original_boot/input`. No commit,
full kernel build, build/patch/runner edit or emulator execution was performed.
The baseline was frozen before edits from commit
`9f5922fdeb747fc736260fb351a4c00cffa9e6dd`; see `prechange_identity.json`.

## Behavior

`TWC_CONSOLE_MODE` defaults to 0 in `twc_native_input.h`. The default preserves
historical arcade-style behavior. With 1, both published player statuses are 2
(eligible), while credit/remainder counts remain 0. The factory source profile
and its validation are unchanged; no free-play config bit or fictitious credit
is introduced. A corrupted nonzero credit count is rejected as BAD_STATE.

Physical L on either Saturn pad is excluded before the JAMMA shadow is made.
The native poll additionally masks logical coin bits 0/1, so bypassing the pad
adapter cannot create a coin edge. The console credit tick validates the state
and acknowledges the poll sequence; it has no ring events, counters, coin
outputs or dirty accounting writes. Holding, releasing, two-pad L and busy
SMPC retention remain inert. Direction/action/START mapping is preserved.

Only a real slot664 transaction accepts a start. Polling START/A/B cannot start
anything. Each explicit valid player 0/1 call returns 1 at zero credits, records
one start and retains original continuation/statistics/timing-reset behavior.
The title/menu layer must call this only on accepted New Game; it owns
navigation and debounce. The signed -1 behavior is preserved exactly: return 0
if private byte13f !=2, otherwise BAD_PLAYER. Invalid profile, queue and SCSP
latch cases still fail explicitly.

Ruling: preserve the dirty marker for an actually accepted start; remove all
coin-caused dirty work. This follows the task wording about L and preserves
start statistics. If broader removal of start statistics is intended, it is a
separate decision for the caller/kernel, not a reason to synthesize credits.

The 88-byte input state layout is unchanged, with existing offsets checked in
the new test. Pad/frame sizes remain 32/48 bytes. No BSS was added.

## RED → GREEN evidence

The new test file was written and executed before production edits. Its SHA256
is unchanged between RED and GREEN. `red_result.json` records commands,
source hashes, test hash, stdout/stderr and exit codes.

| Run | Result |
|---|---|
| Console test against unchanged production, flag1 | Compile0, run1, 0/7 cases passed; 137 checks reached |
| Console test against modified production, flag1 | Compile0, run0, 7/7 cases passed; 1,276 checks |
| Historical native input test linked against modified production, no flag | 362 checks passed; state88B |
| Historical bridge test linked against modified production, no flag | 128 assertions passed |
| Historical hardware pad test linked against modified production, no flag | 12 scenarios passed |

All builds used C99/O2, Wall/Wextra/Wshadow/Werror. The exact source lists and
commands are in `host_results.json`; all tests link the production input files,
not just the older copies used by some historical source gates.

Seven console cases cover initialization/ABI, L on both pads, caller-authorized
start, retained controls, direct logical coin injection, profile/error/-1
validation and clock/800 gate behavior. Start holding and cancellation inputs
are checked without claiming this host test exercises the graphical title UI.

## SH-2 compile comparison

All eight objects compiled with the project's m2/mb/Os/freestanding/section
flags and warnings treated as errors. The supplied SDK has no dedicated
`sh-none-elf-size`, so `/usr/bin/size` read its ELF objects. The initial size-tool
lookup failed after compile, then the measurement was repeated successfully;
`sh2_results.json` contains the successful commands, sizes and hashes.

| Object | Before | After default0 | After explicit0 | Console1 |
|---|---:|---:|---:|---:|
| twc_native_input.c | 1,578 | 1,578 | 1,578 | 1,220 |
| twc_pad.c | 392 | 392 | 392 | 372 |
| Total text (including rodata) | 1,970 | 1,970 | 1,970 | 1,592 |

Data/BSS are zero in both objects in every profile. Console saves 378 bytes at
object level. The default and explicit0 objects are byte-for-byte identical to
the frozen pre-change objects. The linked kernel margin must still be measured
by the integrator because link-time alignment/section placement may differ.

## Integration

Pass `-DTWC_CONSOLE_MODE=1` to the console build's input and pad compilation.
Add `test_console_input.c` to the source gate using the source list in the
machine-readable contract and link common/twc_be.c. Keep historical tests
without the flag, and link them against production sources to verify the
preserved profile.

`twc_pad.h` remains unedited per file ownership and still describes L as the
historical coin switch; its comment can be qualified by the integrator. The
native input header contains the complete mode-specific contract. No changes
are required to the state inspectors' field offsets or sizes.

Evidence files: `input_policy.patch`, `input_policy_contract.json`,
`prechange_identity.json`, `after_identity.json`, `red_result.json`,
`host_results.json`, `sh2_results.json`, and individual logs. The research
folder contains frozen baseline sources and generated test/SH-2 binaries.
