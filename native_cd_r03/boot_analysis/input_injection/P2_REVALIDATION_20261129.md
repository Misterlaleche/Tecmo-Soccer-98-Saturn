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

`p2_a_4s.events` uses A106 down1000/up1300; `p2_right_4s.events` uses right112 at
the same times. These times start at the first intercepted SDL poll and use
host monotonic milliseconds. Host event delivery and original-game acceptance
are separate observations.

## Launcher review fixes and 24 passing host tests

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

Matching overlays and the capture runner's normal destination path have
positive controls. Existing P1 mappings, copied configuration bytes, exclusive
receipts, all nine P2 keys in the actual SDL queue, overlapping P1/P2 holds,
complete releases, and blocked non-controller keys remain covered.

```sh
TWC_TEST_MEDNAFEN_APPDIR=/workspace/scratch/9ccfcf27ee46/cd_environment/mednafen/AppDir \
  python3 native_cd_r03/boot_analysis/input_injection/test_second_pad.py -v
```

The final captured run passed **24 tests, exit0, no skips**, in3.736s. It is
recorded in `/tmp/tecmo-recovered-runs/reports/p2_host_tests_final.json`, including
actual output and source hashes. The 19 launcher tests use a subprocess argv
observer; the five queue tests use the supplied SDL library. They do not run
the game.

| Source | SHA-256 in that run |
|---|---|
| `mednafen_two_pads.py` | `e0be97f20c8b26a8acb129d3726c82301fc841f1ba5aab2331b2845bcdc0b0f7` |
| `test_second_pad.py` | `6ae422349c60b9b6816d4007bed0c78f3d48978804be93c912c45e4e68af65c5` |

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
all194 member hashes passed. The selected states and kernel came from this
archive; receipts, original A log and manifest came from Git commit
`1499077a3e458c6f9c98c02300a608e6c7c987c7`.

| Retained input | SHA-256 |
|---|---|
| Menu MCA | `1dbc6e801ba9c263fabf7ea311bf98fd107bd55e956fc0fb711fac388976924f` |
| Confirmed MCA | `28d4de00fd76073307d38b3f8b472fa08622ec1f6118c078c1c6ee540d4594b2` |
| A-event log | `eb1a8f38bd666211a0d56400fb5e9c9a15af12bcc9ff4957fa6d42b3e7476f7b` |

The log matches its receipt and the surviving repository export. The exact
historical build is used for these states; this test is not attributed to the
v5 disc. The current verifier, invoked without `--player`, passed all17 checks:
Japan/index1, cursor[2,0],119 added frames,63 timer calls,56 postconfirmation
frames, and a minimum534 calls to timeout from the baseline.

The same real states rejected a `--player2` claim on five player/event/frame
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
