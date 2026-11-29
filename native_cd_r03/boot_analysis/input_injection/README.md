# Input events for the supplied headless Mednafen session

The independent P2 profile and its current recovery checks are documented in
[P2_REVALIDATION_20261129.md](P2_REVALIDATION_20261129.md). That profile adds
F13–F21 without changing the historical P1 mappings below. The historical
sections retain the scope of their original captures.

The supplied Mednafen1.32.1 can receive the port's ordinary controller input
through SDL2 keyboard events while using the `dummy` video driver. This helper
preloads a host library that submits scheduled key presses and releases through
`SDL_PushEvent`. It neither accesses game RAM nor changes the port's input code.

The bundled SDL2 queue has been tested with four actual host events. The source
path has been traced in the official, hash-verified Mednafen1.32.1 archive.
No game is launched by this folder's tests. A later independent comparison of
the parent runner's actual captures proves a coin transaction, as recorded
below; an accepted START transaction and gameplay remain unproven there.

## Controls in the captured configuration

| Saturn control | Host key | SDL2 scancode | Port behavior |
| --- | --- | ---: | --- |
| L | Keypad7 | 95 | Coin input; release must be included |
| START | Return/Enter | 40 | Start request |
| A, B, C | Keypad1,2,3 | 89,90,91 | Original three action buttons |
| Up, down | W,S | 26,22 | Direction |
| Left, right | A,D | 4,7 | Direction |
| X,Y,Z | Keypad4,5,6 | 92,93,94 | No extra port action currently mapped |
| R | Keypad9 | 97 | No extra port action currently mapped |

These values are checked against the saved run08 configuration and the official
Saturn mapping documentation. They are scancodes, not ASCII values. The general
Mednafen F8 arcade-coin command is not the native CD port's L-button coin path.
Port2 has no default keyboard bindings in that captured configuration.

The port adapter's `twc_pad.c:system_bits()` maps Saturn L to the logical coin
line. `twc_native_input.c` queues its release edge. A held L without a release is
therefore an inadequate coin test.

## Build and host-only verification

```sh
python3 native_cd_r03/boot_analysis/input_injection/build_verify.py
```

`--appdir`, `--cc`, and `--output` override local paths. No dependencies are
installed. The narrow public SDL2 event ABI is declared locally and checked at
compile time; this implementation is for the supplied Linux x86_64 runtime.
The test uses its actual SDL2 library and bundled loader, creates a dummy32px
window, and receives L down/up and START down/up. It also checks that SDL's own
keyboard-state array remains untouched, as documented for pushed input events.

The test writes `verification.json`, including runtime/source/library hashes,
the compiler commands and actual event timestamps. Build products are host
intermediates and should not be distributed as source recovery artifacts.

## Invocation contract for a future game capture

Use absolute paths and a **new** event log filename. The harness deliberately
refuses to overwrite an existing log. For an existing Mednafen launch command,
add these child-process environment variables:

```text
SHARUN_ALLOW_LD_PRELOAD=1
LD_PRELOAD=/absolute/path/input_injection/build/libtwc_sdl_input.so
TWC_SDL_EVENT_SCRIPT=/absolute/path/input_injection/coin_start_4s.events
TWC_SDL_EVENT_LOG=/absolute/path/new_capture/input_events.jsonl
```

Keep the existing `SDL_VIDEODRIVER=dummy`, `SDL_AUDIODRIVER=dummy` and
`MEDNAFEN_HOME` values used by the capture runner. The supplied AppRun is a
sharun launcher: it removes `LD_PRELOAD` unless its documented
`SHARUN_ALLOW_LD_PRELOAD=1` switch is present. This was checked with the actual
launcher's help-only path; the dynamic loader logged the library being loaded
into Mednafen. The help command had no game argument.

Each non-comment schedule line is:

```text
milliseconds_since_first_SDL_PollEvent scancode down
```

`down` is1 for keydown and0 for keyup. The supplied four-second test schedule is:

```text
1000 95 1
1300 95 0
2200 40 1
2500 40 0
```

This presses L for300ms, releases it, then presses START for300ms and ends
neutral. Times are host `CLOCK_MONOTONIC` observations, **not emulated-frame
numbers**. They start at the first intercepted event poll after the program
begins polling. A future capture should confirm that the resumed game is ready
before those events; a delay in the event loop can cause overdue events to be
delivered close together. The log records both scheduled and actual times.

The parser accepts only the captured controller scancodes, at most128 events,
strictly increasing times up to600,000ms, and balanced down/up transitions.
It validates the complete script before injecting anything. It cannot issue
reset, power, debugger or quit hotkeys. With no script variable, the wrapper
just forwards the existing SDL polling call. Existing queued events are handled
before a scheduled event is submitted.

Each `key_event` JSON record includes index, scheduled time, absolute monotonic
time, elapsed time, scancode, state, and the SDL push result. A successful
`script_complete` indicates that every scheduled release reached SDL's queue.
It does not certify that the game or its pad reader saw each transition. A
complete test must additionally inspect native pad samples, credit count,
accepted-start bookkeeping and the resulting original-program state.

## Why this reaches Mednafen's controller path

The official Mednafen1.32.1 source has this chain:

1. `src/drivers/main.cpp:PumpWrap` polls SDL events and forwards ordinary events
   to its game-thread FIFO. `GameThread_HandleEvents` calls `Input_Event`.
2. `src/drivers/input.cpp:Input_Event` forwards KEYDOWN/KEYUP to `KBMan::Event`.
3. `src/drivers/keyboard.cpp:Event` ignores repeating keydowns, indexes its own
   key flags by `event.key.keysym.scancode`, and records presses/releases.
4. `UpdateKeyboards` makes those flags available to the configurable gamepad
   button mapping. This path does not call `SDL_GetKeyboardState`.

SDL explicitly states that `SDL_PushEvent` does not update its device-state
array. That distinction is why the source inspection matters: Mednafen uses its
own event-fed state. The actual supplied binary imports `SDL_PollEvent` and
`SDL_PushEvent`, but not `SDL_GetKeyboardState`; this is consistent with the
inspected source. The supplied binary was not rebuilt here, so its version and
imports support the argument without proving byte-identical compilation.

The keyboard event path is not gated by `HaveFocus`; the focus/global-focus
check in `UpdatePhysicalDeviceState` controls joystick polling. Debugger,
netplay-text and cheat interfaces can mask keyboard state, so they should remain
inactive for a controller test.

## Actual controller capture: run09 to run09_controls

`verify_controller_delta.py` independently reads the original baseline and the
parent runner's four-second resumed capture. It performs no new execution and
does not edit either state. Its13 checks pass in
`runtime_run09_controls_verification.json`.

| Observation | Baseline | After input |
| --- | ---: | ---: |
| Native frame/poll count | 5,436 | 5,660 |
| Successful pad samples | 2,168 | 2,259 |
| Port1 processed coins | 0 | 1 |
| Credits awarded | 0 | 1 |
| Shared available credits | 0 | 1 |
| Accepted starts, both players | 0 | 0 |
| Native input error | 0 | 0 |

All four host events entered the SDL queue at the requested1000/1300/2200/2500ms;
both holds were300ms. The private published credit byte and cabinet coin shadow
also advanced by one. Both pads and all logical port values were neutral at
capture, and the live resident image still matched the frozen build.

This establishes an actual Saturn-pad-to-native-credit transaction. START was
queued, but no accepted original slot664 transaction is present: its accepted
start counters remain zero and the awarded credit remains available. The final
capture is inside another CD read (phase4, master PC`06001a62`). It does not
establish whether the original game observed the transient START edge while
that loading process was blocked, so this result alone is not an input failure.

Baseline state SHA256:
`ec4fcc672779868e2c32f0a99365c0c1290d369fee27dc64be04391a3f4d5d6f`.
After-input state SHA256:
`c3376601a0157781696b070c31010074a6ec4ca797287495790b0e3280cdc768`.
The JSON contains exact state, receipt, script and event-log provenance. These
results do not demonstrate audible sound, visual gameplay or real hardware.

## Accepted START and original team selection

The later frozen START-retention image accepted the real scheduled START in
run13: one awarded credit became one player1 start and zero remaining credits.
The original selected-player word became1, then execution stopped at the
previously unsupported688 service. `runtime_run13_start_acceptance.json`
records 18 integrity checks and eight explicit transaction/boundary checks.

Run14 implements the source-derived688 begin subset and passes the same START
transaction with no terminal trap at capture. Its separate report
`runtime_run14_start_acceptance.json` passes 18 integrity checks and seven
transaction expectations. It records one coin, one award, one accepted P1
start, zero credits and original selected-player mask1. The sibling timing
component's report records global and P1 timestamps7710, canonical clock9654,
68 completed reads and a live resident matching the frozen build.

The read-only verifier accepts a restored run directory and the matching
frozen build. It prefers the run's local event log and schedule, verifies their
receipt hashes, and checks the historical injector binary when supplied or
locally available. If that binary is absent, the report explicitly limits its
identity evidence to the historical receipt. Use `--injector` to require an
exact binary recheck. A newer build must not be used to verify an older state.

`team_selection_audit.json` anchors the original confirmation logic to the
actual run14 task2 frame: entry `060085e6`, wait return `06051bb8`, input helper
`060518b8`. The helper consumes P1 pressed word `06077f6c` with mask `0e00`;
the independently audited A bit `0400` is included. A nonzero result returns0
and ends the original wait. Right navigation consumes the repeat word
`06077f74` with mask `8000`. Baseline cursor column1,row0 selects team index0;
one consumed right step would select index1. Source signatures and matching
live code excerpts are recorded rather than inferred from the screen labels.

## Held-input diagnostic: sampler remains busy

The subsequent resumed right tests did not change team0. This is not explained
as an input mapping failure: the captured native sampler accepted no new
samples. From the common `run14_video` baseline, the early, delayed and held
right captures added respectively71,117 and171 native frames; each added the
same number of busy results and zero successful samples. The sample counter
remained3681, with lastSF=`11`, lastSR=`cf`.

The intentional held diagnostic stopped before its scheduled release. Its
MCA SHA256 is
`718135c7111a6374cf0f79d7d1add69163c0984d1cb6527884e098ba802713aa`.
It preserves `input_injection.validated=false` and `script_complete=false`.
The captured layers are:

| Layer | Held diagnostic observation |
| --- | --- |
| SDL queue | Right keydown7 submitted; release remains scheduled after capture. |
| Emulated physical pad | P1 serialized buttons change from `ffcf` to `7fcf`; P2 stays `ffcf`. |
| Native direct sampler | Raw P1 remains `ffff`; no successful sample in171 additional frames. |
| Logical ports / JAMMA shadow | All logical ports0; shadow bytes all`ff`. |
| Original SGL digital records | ID02; current/pressed/released words remain`ffff`. |
| Original game snapshot | Held, pressed, previous pressed and repeat words remain0. |

SMPC is captured executing command10 with SF1 and subphase29. The exact official
Mednafen1.32.1 source maps that subphase to waiting for VBlank to end, after the
initial Continue acknowledgement. All these captures have vb1, PendingVB0,
IR0WA0 and next-continuation-bit0, consistent with that normal wait. An identical
subphase at frame boundaries is not evidence of a stuck acknowledgement.
The original command-issue ordering still needs review before a safe timing
change; these observations do not justify removing the busy guard.

`inspect_input_path.py` reproduces the layered snapshot inspection, including
explicitly incomplete captures. `runtime_run14_input_path.json` compares each
right capture with its verified common source state and confirms all four
resident code blocks match. It is a diagnostic report, not a successful-input
receipt, and performs no emulator operation or memory write.

Field-label correction: the schema1 diagnostic reports called game word
`06077f70` "released". Original instructions `06004418..0600442a` instead
copy the previous pressed word there. Schema2 uses `previous_pressed`.
Historical raw values and sampling conclusions are unchanged. SGL record+6
and the private input record+6 are separate, correctly identified release
fields. A game snapshot can remain stale during a synchronous CD read even
after the peripheral, native sampler and SGL records have returned neutral.

### Continuous execution comparison: run15

The fresh continuous run15 submitted all eight scheduled events before its
first autosave, including right and A after the coin/START sequence. It has no
resume source. Its original task2 is still entry `060085e6`, suspended at
`06051bb8`, with P1 team0. The native sample counter remains3681, while frames
reach9630 and busy results5949. The kernel is unchanged, and the final
SMPC continuation matches the same ordinary VBlank wait.

`fresh_resume_sampling_comparison.json` records nine passing observation
checks, anchored to actual MCA SHA256
`6b9352a182d4d20a27babf90b997f048326369b07c754ac237fd87049abc3264`.
`runtime_run15_input_path.json` records the individual layers and exact events.
This establishes that resuming an autosave is not required to reproduce the
unresponsive menu and native sampling starvation. It does not establish that a
proposed call-order change is safe or effective; no such patch was applied in
this evidence set.

## Independent review of the proposed VBlank order

The isolated proposal changes the 60-byte span `0605e748..0605e784` so that
the existing native610 service runs before the optional SGL command work.
The SGL callback remains after that work; the alternate branch still skips
SGL, while calling native610 and the callback exactly once. The original
save/restore frame and SMPC busy guard are unchanged.

`review_vblank_order.py` reads the proposal bytes but imports none of its
constructor or checking code. Its bounded SH2 interpreter executes those
opcodes and the original outer save/restore frame. Adversarial call stubs
change R0–R7, arithmetic flags and MAC state while preserving the audited
callee-save and IRQ-mask contract. All512 cases pass across both conditional
paths, both returned T values, signed condition bytes, immediate/repeated FRT
reads and wrap cases. Three deliberately unsafe mutations are rejected.

The result in `vblank_order_independent_review.json` finds no live incoming
R0–R7/T dependency at the moved call point. The next MOV.B/TST reestablishes
the branch condition; the FRT loop initializes its working registers; each
call reloads its own target. The unchanged outer frame restores R0–R7, PR,
GBR, MACH, MACL and full SR. Existing native C helpers preserve R8–R14/SP/GBR
and the IRQ lock restores the incoming interrupt mask.

Candidate SHA256:
`bde8278aa80f071f0d572484c2f9c42d78a43f55bbb87490db6db44714004b0a`.
The proof is static and assumes the audited no-argument native/SGL services
and current RTS/NOP callback. It does not emulate their hardware transactions,
IRQ nesting or arbitrary future callback side effects, and makes no claim of
equal cycle timing or restored sampling. Reproduce it against the frozen
pre-change build using `--boot`; a build already containing the proposal is
intentionally rejected as a different baseline.

`verify_vblank_build.py` performs a separate check of the resulting image. It
reads the actual Mode1/2352 BIN sectors, parses the ISO root extents, and checks
the extracted PROGRAM and KERNEL against the manifest, prepared files and
verified original EPR. It also checks the exact reviewed block, its complete
manifest entry, unchanged literal cells and outer save/restore instructions,
and the fixed resident boundary. The new disc
`145c51c51db1e7d8bbafcd4c1343e3f9ae6b9c517192bf6efc08799abdc07d49`
passes all10 static checks in `vblank_build_verification.json`. That report
does not claim runtime controller recovery. Use `--run-dir` to additionally
verify the capture receipt, executed disc, actual RAM block and live kernel.

### Observed recovery and right navigation: run16

Actual fresh run16 verifies the reviewed block in live RAM and records
**9,631 successful samples in 9,631 native frames, with zero busy results**.
The previous fresh run14 recorded3,681 samples and5,946 busy results over9,627
frames. Both use the same completed coin/START schedule. Reconstruction from
the frozen previous manifest finds56 changed program bytes, all inside the
reviewed60-byte span; the resident kernel is identical.

`runtime_run16_sampling_comparison.json` passes ten observation checks.
The live block/disc verifier passes14 checks, the START transaction passes18
integrity plus seven expectation checks, and timing begins pass15 integrity
plus two expectation checks. The actual run16 MCA SHA256 is
`1da6b6d0af33ed808f820b5f6b68677cd2dbbee599df13d89ca6dbdfce5d2dbf`.

The subsequent real right test is independently verified in
`runtime_run16_right_verification.json`:12 checks pass. Its receipt links
directly to the visible-menu baseline; the D-only press/release completes;
the original team word changes0→1 and the cursor changes column1→2 on row0.
All117 added frames have successful samples, with unchanged credit/start
bookkeeping. Physical, native and SGL input return neutral after release.
The main game held snapshot remains stale while the resulting resource load
blocks the scheduler; this is recorded rather than mistaken for a held key.

`runtime_run16_a_loading_analysis.json` separates the next A-only trial from
successful confirmation. Its five observation checks show process1 loading
`TEXTM1.DAT` and then `TEXHM17.DAT`, while the original selector remains
suspended at `06051bb8` and the main input snapshot is unchanged. Native
sampling remains healthy. A press during this synchronous load is not proof
of selector consumption; confirmation must be checked after loading and
before the original selection timeout can explain the transition.

### Observed team confirmation before timeout: run17

`verify_team_confirm.py` checks the actual `run17_menu_ready` →
`run17_a_early` continuation. All16 checks pass in
`runtime_run17_team_confirmation.json`. The only injected input was A
(scancode89, down1000ms/up1300ms). The original selector's saved return
advanced from `06051bb8` to its first postconfirmation wait at `06051c14`;
its result register R11 changed from−1 to0. The original countdown remained
positive, changing9→8, and the selected team stayed1.

The timer's source tests the old subcounter against60, so a decrement takes
62 calls from zero. The captured subcounter24→25 with one countdown decrement
accounts for63 selector calls. The subsequent original60-frame wait has four
frames left, accounting for another56 frames. Their sum119 equals the actual
native-frame advance. Timeout would have required at least534 timer calls
from the captured baseline. This distinguishes the accepted A from timeout.

The saved MCA SHA256 is
`28d4de00fd76073307d38b3f8b472fa08622ec1f6118c078c1c6ee540d4594b2`.
The verifier also compares the live timer, confirmation and exit instructions
with the hash-verified original EPR and verifies source-state linkage,
unchanged disc/kernel, normal samples and complete button release.

As a real negative case, `run17` → `run17_confirm_a` reaches countdown0.
`runtime_run17_timeout_negative.json` deliberately fails four acceptance
gates; that earlier capture remains ambiguous about A versus timeout.
No capture receipt or historical result was relabeled as successful.

```sh
python3 native_cd_r03/boot_analysis/input_injection/verify_team_confirm.py \
  native_cd_r03/original_boot/evidence/run17_menu_ready \
  native_cd_r03/original_boot/evidence/run17_a_early \
  --boot /tmp/tecmo_port_artifacts/input_order_frozen \
  --output /tmp/run17-team-confirmation.json
```

### Team parameter and observed Brazil confirmation: run26

The verifier now accepts `--expect-team` with an original team index from 0
through 15. Its default remains 1, preserving the historical Japan contract.
The expected cursor is derived from the original 6-column, 3-row table at raw
EPR `75b3c..75b4d`, rather than supplied independently or hardcoded. The tool
also verifies the original table pointer and every table byte in both live
states. All previous confirmation, timeout, input, chronology and ledger
gates remain in place; this table validation adds the seventeenth check.

| Verified case | Expected team | Derived cursor | Result |
| --- | ---: | --- | --- |
| Historical run17, Japan | 1 (default) | column2, row0 | 17/17 pass |
| run26_video → run26_confirm_a, Brazil | 0 | column1, row0 | 17/17 pass |
| Same Brazil captures with the default Japan expectation | 1 | column2, row0 | Correctly rejected by the team/cursor consistency gate |

The original sixteen-check rejection of Brazil under the fixed Japan
expectation is preserved byte-for-byte in
`runtime_run26_wrong_team_original_negative.json`, SHA256
`aa6b005eb1f3211e23ca2cd6e2488c4c158861d06fce4547ad6f86fc9e1a017d`.
The new expected negative is in
`runtime_run26_wrong_team_parameterized_negative.json`. Neither is relabeled
as a capture failure or overwritten with a successful result.

The Brazil acceptance result is in `runtime_run26_brazil_confirmation.json`.
The native selector advances through the same source-verified confirmation
path while the countdown remains positive. Its 63 selector calls plus 56
postconfirmation frames equal the actual 119-frame advance; timeout would
require at least 549 calls from this baseline. The team remains 0, cursor
remains `[1,0]`, and the credit ledger is unchanged. Actual final MCA SHA256:
`daa9ab1c8b4a7885ac91ad30a39152f925cba50495152a76916bf79d119e1fec`.

The historical rerun uses the frozen `input_order_frozen` build and is saved
separately in `runtime_run17_team_confirmation_parameterized.json`; the
original run17 report remains unchanged. Current outputs use schema2 to
record the expected team, derived cursor and source-table provenance.

```sh
python3 native_cd_r03/boot_analysis/input_injection/verify_team_confirm.py \
  /tmp/tecmo_port_artifacts/full_timing_evidence/run26_video \
  /tmp/tecmo_port_artifacts/full_timing_evidence/run26_confirm_a \
  --expect-team 0 \
  --output /tmp/run26-brazil-confirmation.json
```

### Observed original match controls: run21

The `run21_neutral`, `run21_right` and `run21_action_a` captures are separate
verified continuations of the same actual `run20_video` state, SHA256
`2f2939b19b928739bce59ec2f416496d159f28c16409090b138ccdcfd265c33f`.
They use the unchanged `145c51c5…07d49` disc. These tests use ordinary SDL
controller events and the original human-player routines; no game-memory
edits are used to force movement or actions.

`compare_match_direction.py` passes19 checks in
`runtime_run21_match_direction.json`. The original P1 binding identifies
actor2 at `060770a8`, with human flag0004 and input port0. The D branch stores
requested heading4000, exactly the original direction table's result for
right8000 with camera rotation0. Its current heading also reaches4000.
The neutral branch keeps requested headingc186. The formerly controlled
actor3 also changes its requested headinga1f6→4000 only in the D branch.
The captured human coroutine changes from idle return `0601b09c` to the
moving/decelerating return `0601b148`.

The neutral branch advances100 native frames and the D branch102; every
added frame has a successful native sample. Final raw coordinate components
for actor2 differ by450868,0,0. That difference is reported with the unequal
frame counts and is not presented as a matched-frame measure of motion
caused by D. The source-derived heading and original human-state transition,
not screenshot differences alone, establish the direction response.

`verify_match_action_a.py` passes16 checks in
`runtime_run21_action_a_verification.json`. The A branch advances83 frames
with83 successful samples and no busy result. The original actor3 coroutine
is suspended at `06027340`. Unwinding the actual stack using the original
function prologues finds caller return `0601b5c6`, saved action selector1,
actor index3, actor pointer `06077158`, and the earlier human caller return
`0601ae2c` with input port0. Selector1 comes from the original A0400 action
decode and dispatches to `06027268`.

The ball's state and vertical field also change, but they are supporting
observations rather than the acceptance test. The action is called
**original action A** here; no shot/pass label is inferred from appearance.
The actual A-state SHA256 is
`9b651e57bfc95be90fc145028f680ad6fb0074067c4ac24ba3611fd892295c52`.

Both verifiers accept explicit capture directories, including captures
outside the project tree. They check the source spans against live RAM,
actual state and receipt hashes, common resume origin, unchanged resident,
ordinary input completion and released endpoint state. These observations
verify match control in this supplied emulator configuration; a completed
match and physical Saturn execution are separate validation steps.

## Primary-source provenance

- [Official1.32.1 release source](https://mednafen.github.io/releases/files/mednafen-1.32.1.tar.xz),
  SHA256 `de7eb94ab66212ae7758376524368a8ab208234b33796625ca630547dbc83832`,
  matched to the hash published on the [official site](https://mednafen.github.io/).
- [Official Saturn default mappings](https://mednafen.github.io/documentation/ss.html#Section_default_keys).
- [SDL2 PushEvent semantics](https://wiki.libsdl.org/SDL2/SDL_PushEvent).
- [SDL2 keyboard-event ABI](https://wiki.libsdl.org/SDL2/SDL_KeyboardEvent).
- [SDL2 scancode constants](https://wiki.libsdl.org/SDL2/SDL_Scancode).

`source_provenance.json` records the selectively inspected files and hashes.
`reference/` contains upstream GPL2-or-later research copies and their COPYING
file; omit that directory from the authored-source export unless carrying those
license obligations intentionally. The event injector and host probe contain
no copied Mednafen implementation or game payload.
