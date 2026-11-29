# P2 host recovery and revalidation — 2026-11-29

This note records checks performed after the execution environment returned.
The source was restored from the emergency P2 commit
`9bc3f494bbf87db46755112558207f043721e7ef` into the combined checkout.
[RECOVERY_P2_20261129.md](RECOVERY_P2_20261129.md) preserves the earlier outage
handoff. Its statements about then-unrun changes are historical; the results
below identify the checks that have since been repeated.

The former `/tmp/tecmo-p2-agent-runs` directory and its new P2 states did not
survive. Historical P2 observations in that handoff are not replacement binary
evidence. The frozen v5 image and its older 32 captures were restored separately
from their exact companion archive. No native code, kernel, game payload, or
disc was changed by this work.

## Current independent P2 profile

| Saturn control | Host key | SDL scancode |
|---|---|---:|
| L / coin | F13 | 104 |
| START | F14 | 105 |
| A | F15 | 106 |
| B | F16 | 107 |
| C | F17 | 108 |
| Up | F18 | 109 |
| Down | F19 | 110 |
| Left | F20 | 111 |
| Right | F21 | 112 |

Use `mednafen_two_pads.py` as the capture runner's `--mednafen` executable and
set `TWC_MEDNAFEN_REAL` to the supplied AppRun. A fresh destination also needs
`TWC_TWO_PAD_BASE_CONFIG` naming an explicit previously captured configuration.
The runner supplies a copied destination for resumes. The wrapper records an
exclusive `emulator_state/two_pad_launcher.json` and leaves the source capture
alone. P1 bindings are preserved. P2 X/Y/Z/R are unbound in this profile.

The exact resumed coin/START schedule is:

```text
1000 104 1
1300 104 0
2200 105 1
2500 105 0
```

`p2_a_4s.events` uses A106 down at 1000/up at 1300; `p2_right_4s.events` uses right112 at
the same times. These times start at the first intercepted SDL poll and use
host monotonic milliseconds. Host event delivery and original-game acceptance
are separate observations.

## Launcher review fixes and 27 passing host tests

The recovered 12-test suite first passed, including the previously RED
`-command.reset` regression. Independent source review then identified
additional concrete configuration precedence gaps in the supplied Mednafen
1.32.1. Targeted subprocess tests reproduced them before each fix:

- Both `-option` and `--option` are accepted by the runtime. The wrapper now
  normalizes those spellings before rejecting controller and command overrides.
- `-ovconfig` / `--ovconfig` can load an unchecked configuration. Both forms are
  rejected before launch or receipt creation.
- A forwarded game configuration directory must be absolute and resolve to
  the audited destination `MEDNAFEN_HOME/pgconfig`. The wrapper also pins this
  directory when no such argument is forwarded, overriding an old base path.
- Module and game configurations load at higher priority than CLI settings.
  Their P2 settings must match the fixed profile, including empty bindings for
  disabled buttons; they cannot disable P2, replace A106, clear A, or redirect
  the game configuration directory elsewhere.
- Configurations are checked by their loading role. A reference file also used
  as a module/game overlay is still checked as an overlay.
- Fresh references and all loaded configuration roles must use the same three
  standard capture filename templates as the runners. Later overlays cannot
  redirect state/save writes. This covers the fresh-reference path that is
  first read inside the wrapper, after the runner's resume checks.

Matching overlays and the capture runner's normal destination path have
positive controls. Existing P1 mappings, copied configuration bytes, exclusive
receipts, all nine P2 keys in the actual SDL queue, overlapping P1/P2 holds,
complete releases, and blocked non-controller keys remain covered.

```sh
TWC_TEST_MEDNAFEN_APPDIR=/workspace/scratch/9ccfcf27ee46/cd_environment/mednafen/AppDir \
  python3 native_cd_r03/boot_analysis/input_injection/test_second_pad.py -v
```

The final captured run passed **27 tests, exit 0, no skips**, in 3.842 seconds. It is
recorded in `/tmp/tecmo-recovered-runs/reports/p2_host_tests_capture_guard.json`, including
actual output and source hashes. The 22 launcher tests use a subprocess argv
observer; the five queue tests use the supplied SDL library. They do not run
the game.

| Source | SHA-256 in that run |
|---|---|
| `mednafen_two_pads.py` | `2de224968477828a9af36c9b0b94e3cb3f8a05fade95b15118f567ab7155e2ef` |
| `test_second_pad.py` | `edbdcc9e5d6bc49684b07af8e68de4e49a8a3d64ea038bf8f8d0321996f188fe` |

The existing four-event P1 SDL probe was also rebuilt and passed:

```sh
python3 native_cd_r03/boot_analysis/input_injection/build_verify.py \
  --appdir /workspace/scratch/9ccfcf27ee46/cd_environment/mednafen/AppDir \
  --output /tmp/tecmo-recovered-runs/reports/input_queue.json
```

Its shared library is under this source folder's `build/`; SHA-256 is
`3458efad45fb17b6a07a184fe13a9363d41f12568832b62431a0c831a7e59bd1`.
The historical `verification.json` was not overwritten.

## Retained actual P1 regression and expanded P2 source audit

The unchanged default player in `verify_team_confirm.py` was checked against
the original `run17_menu_ready` → `run17_a_early` pair. No new timed capture was
needed. The exact `TecmoWorldCup98_R03_Partido_20261129.zip` companion has SHA
`80621b49a271c0a293a9e115ae25b6b66de79edbc3ac7764373c4a37e07c6d47`;
all 194 member hashes passed. The selected states and kernel came from this
archive; receipts, original A log and manifest came from Git commit
`1499077a3e458c6f9c98c02300a608e6c7c987c7`.

| Retained input | SHA-256 |
|---|---|
| Menu MCA | `1dbc6e801ba9c263fabf7ea311bf98fd107bd55e956fc0fb711fac388976924f` |
| Confirmed MCA | `28d4de00fd76073307d38b3f8b472fa08622ec1f6118c078c1c6ee540d4594b2` |
| A-event log | `eb1a8f38bd666211a0d56400fb5e9c9a15af12bcc9ff4957fa6d42b3e7476f7b` |

The log matches its receipt and the surviving repository export. The exact
historical build is used for these states; this test is not attributed to the
v5 disc. The current verifier, invoked without `--player`, passed all 17 checks:
Japan/index 1, cursor [2,0], 119 added frames, 63 timer calls, 56 postconfirmation
frames, and a minimum 534 calls to timeout from the baseline.

The same real states rejected a `--player 2` claim on five player/event/frame
checks while matching the complete P2 input helper at raw`518b8..51a40` in both
states. Its source hash is
`1962e40a65c1940b48f8320e83a9793633f791c33fc963e88e30e884eecf67b5`.
A separate EPR copy with one changed byte at`518b8` failed both live-helper
comparisons and the EPR identity check. Original EPR and captured states were
not modified. This exercises the expanded span added after the earlier P2
five-case run; it does not turn the P1 states into P2 gameplay evidence.

Reports are in `/tmp/tecmo-recovered-runs/reports/`:
`p1_default_team_confirmation.json`, `p1_as_p2_source_audit.json`,
`p2_helper_entry_negative.json`, and `p2_source_regression.json`.
Restore accounting is `/tmp/tecmo-p2-validation/partido_restore.json`.

The newer Cierre_Audio archive also has a historical P1 confirmation, but omits
its raw A-event log. It was not used to manufacture a verifier positive; the
earlier retained run17 pair supplies that missing original evidence.

## Newly captured P2 evidence after recovery

The replacement P2 sequence ran serially from restored
`rebuilt/run53_visible_video`, using the frozen v5 BIN
`c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f`.
It did not rebuild the image. All five new captures exited0, resumed their
declared source, retained unchanged inputs, and passed 13 resident plus 13 RTC
checks. All original and new MCA files still match their capture receipts.
The source config remains
`fb509758d99631c3fd206c7c0bc08b60251c255b79c6b54455b0f0825a6e7133`.

Every new saved config has all 13 P1 bindings unchanged, the complete fixed P2
profile, both multitaps disabled, and state/save/backup/game-config directories
inside its own destination. Every launch receipt identifies the final wrapper
hash listed above. These are observations of actual captured configurations,
in addition to the host tests.

| Capture | Direct source | Host duration requested | Actual MCA SHA-256 |
|---|---|---:|---|
| `p2_coin_start` | archived `run53_visible_video` | 20s | `3bb68d47ddf18304d0d366c5796bbe895540cbc5f794f4d59222cd40bc9b6e0b` |
| `p2_load_continue` | `p2_coin_start` | 20s | `cd843918067b578888d9fbb2d562c8fb76ab145b706af1859bd5777d34a48c44` |
| `p2_team_select_visible` | `p2_load_continue` | 3s | `5318f2736a350f36477c5ce8b39fb47ed77ecc3ae3fbea129ae7cc28aa44be1a` |
| `p2_right` | `p2_team_select_visible` | 2s | `114fb80946c1ebc194ca8ee995b67b869e5aa9569a307328de3ed456d1d5dbb7` |
| `p2_a_confirm` | `p2_team_select_visible` | 2s | `062a4f50ae67d320cf6d6771671cd6e08e96f7d022c23d288cdcfa8e8bcf5db9` |

The coin/START branch delivered 104 down/up and 105 down/up. Native P2 coins and
starts each rose from 0 to 1; P1 remained at 1 for both. Credits awarded rose 1→2,
available credits remained 0, and the original selected-player word changed 1→2.
All 1,190 added frames had normal samples, busy 0 and error 0. This establishes a
resumed P2 start; the fresh-only START verifier is deliberately not applied.

The neutral continuation reached the original P2 selector with 193 reads. The
actual menu PNG was viewed: **TEAM SELECT 09**, a cyan **2P** marker on **ARG**,
**CREDIT 0**, and **INSERT COIN(S)**. Its PNG SHA is
`5b14b6f2b8f0f4cd455ec4a464f865b660b44bad68d81e19a097fb12f9a15021`;
the MP4 SHA is
`458d0119976a12c0332c680aa965d5c974b51fd8c6c857af5bf5d45d4d751529`.
They are under `p2_team_select_visible/` with the actual state and receipt.

The two input branches resume that same visible state. Right112 down/up changes
P2's team 3→0 and cursor [4,0]→[1,0], retains the original unconfirmed P2 wait,
and leaves P1 team 13, selected-player mask 2 and the credit ledger unchanged.
There are 111 added frames/samples and busy 0. This is original selector
navigation; it is not a football movement claim.

The A106 branch passes **all 19 checks** of the final `--player 2` verifier,
including the complete shared input-helper span. P2 remains on Argentina/index 3
and cursor [4,0]. Saved PR advances `06051d30`→`06051d8c`, R11 changes `ffffffff`→0,
and the countdown stays positive at 9→8. The observed 103 frames equal 63 timer
calls plus 40 frames in the original 60-frame postconfirmation wait; 20 remain.
Timeout required at least 532 calls from the baseline. Together with actual
A-only events and continuous native samples, this supports confirmation by A
before timeout rather than relying on host event submission alone.

The five-case harness passes: P2 A is accepted; wrong player, wrong team,
direction presented as confirmation, and reversed state chain are rejected.
Reports are under `/tmp/tecmo-recovered-runs/p2_confirmation_checks/`.
The current verifier SHA is
`ae4a0e4d6a3f9ea015d9ba71ec0289455262f885efc19c5833cbfffdeef5f51d`.

`/tmp/tecmo-recovered-runs/reports/p2_runtime_revalidation.json` collects the
new state, receipt, config and media hashes; configuration/path audit; lineage;
and confirmation chronology. `p2_coin_start_observation.json` and
`p2_right_observation.json` retain the full read-only snapshots for those
observations. No new movie or capture failed in this recovery sequence.

### Reproduce this short sequence

These commands use the restored paths from this recovery and a new destination.
Run the emulator commands serially. If the destination already exists, choose
another new path. Host timings are the successful observed recipe; inspect the
menu/countdown before attributing any future input to a particular scene.

```bash
TWC_REPLAY_REPO=/tmp/tecmo-continue-recovered
TWC_REPLAY_BUILD=/tmp/tecmo-recovery-v5/restored/native_cd_r03/original_boot
TWC_REPLAY_SOURCE=/tmp/tecmo-recovery-v5/restored/local_runs/action_v5/rebuilt/run53_visible_video
TWC_REPLAY_OUT=/tmp/tecmo-p2-replay-20261129
TWC_REPLAY_BIOS=/workspace/scratch/9ccfcf27ee46/project_sources/02-mpr-17933-2-.bin
TWC_REPLAY_INPUT="$TWC_REPLAY_REPO/native_cd_r03/boot_analysis/input_injection"
export TWC_MEDNAFEN_REAL=/workspace/scratch/9ccfcf27ee46/cd_environment/mednafen/AppDir/AppRun

twc_p2_state() {
  python3 "$TWC_REPLAY_REPO/native_cd_r03/original_boot/run_state_extended.py" \
    "$TWC_REPLAY_BUILD/game.cue" --bios "$TWC_REPLAY_BIOS" \
    --mednafen "$TWC_REPLAY_INPUT/mednafen_two_pads.py" "$@"
}

twc_p2_state --resume-run "$TWC_REPLAY_SOURCE" \
  --out-dir "$TWC_REPLAY_OUT/p2_coin_start" --seconds 20 \
  --input-preload "$TWC_REPLAY_INPUT/build/libtwc_sdl_input.so" \
  --input-script "$TWC_REPLAY_INPUT/p2_coin_start_4s.events"

twc_p2_state --resume-run "$TWC_REPLAY_OUT/p2_coin_start" \
  --out-dir "$TWC_REPLAY_OUT/p2_load_continue" --seconds 20

python3 "$TWC_REPLAY_REPO/native_cd_r03/tools/capture_resume.py" \
  "$TWC_REPLAY_OUT/p2_load_continue" "$TWC_REPLAY_BUILD/game.cue" \
  --out-dir "$TWC_REPLAY_OUT/p2_team_select_visible" --seconds 3 \
  --bios "$TWC_REPLAY_BIOS" --mednafen "$TWC_REPLAY_INPUT/mednafen_two_pads.py" \
  --movie-dir /tmp

twc_p2_state --resume-run "$TWC_REPLAY_OUT/p2_team_select_visible" \
  --out-dir "$TWC_REPLAY_OUT/p2_right" --seconds 2 \
  --input-preload "$TWC_REPLAY_INPUT/build/libtwc_sdl_input.so" \
  --input-script "$TWC_REPLAY_INPUT/p2_right_4s.events"

twc_p2_state --resume-run "$TWC_REPLAY_OUT/p2_team_select_visible" \
  --out-dir "$TWC_REPLAY_OUT/p2_a_confirm" --seconds 2 \
  --input-preload "$TWC_REPLAY_INPUT/build/libtwc_sdl_input.so" \
  --input-script "$TWC_REPLAY_INPUT/p2_a_4s.events"

python3 "$TWC_REPLAY_INPUT/test_p2_confirmation.py" \
  --evidence "$TWC_REPLAY_OUT" --boot "$TWC_REPLAY_BUILD" \
  --epr /workspace/scratch/9ccfcf27ee46/intake_r02/recovered/epr20819.24 \
  --output-dir "${TWC_REPLAY_OUT}_confirmation_checks"
```

This recovery does not establish a new P2 boot, P2 match completion, scoring
actions, P2 B/C game acceptance, audio, or physical Saturn/MODE behavior. The
new states end at original team selection/confirmation. The lost earlier P2
match observation remains explicitly historical in the emergency handoff.
