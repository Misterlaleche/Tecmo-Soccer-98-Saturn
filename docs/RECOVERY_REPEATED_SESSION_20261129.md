# Emergency repeated-session verifier handoff — 2026-11-29

## Recovery status

This emergency WIP branch preserves the repeated-P1-session verifier work after
the shared executor became unavailable. Its parent is
`4c136128d5ed91ef4e5acef27ca00cd59f4034bf`, tree
`5624f3e502d6b21bce4bab309e84437592565ed2`.

**The source text was reconstructed from this agent's recorded apply_patch
tool-call contents.** The existing README was fetched from that parent and its
recorded link insertion applied. The unavailable workspace could not be read
again. This is **not a claim of byte-exact equivalence** to the files previously
tested: compare bytes/hashes with the recovered workspace and rerun validation
when an executor is available. GitHub read-back can verify the persisted text,
but cannot substitute for that original-workspace comparison.

The original filesystem modifications had been limited to:

- `native_cd_r03/boot_analysis/native_backup/timing_full_inspection/verify_session_delta.py`
- `native_cd_r03/boot_analysis/native_backup/timing_full_inspection/test_session_delta.py`
- `native_cd_r03/boot_analysis/native_backup/timing_full_inspection/REPEATED_SESSIONS.md`
- `native_cd_r03/boot_analysis/native_backup/timing_full_inspection/README.md`

This note is the only additional recovery document. No native/runtime source,
game/BIOS binaries, disc, MCA, or historical inspector is added or modified.
Main is not updated. **docs/source_manifest.json is intentionally pending**:
regenerate it only after recovery, byte comparison, review and revalidation.

## Confirmed before executor loss

The following observations were returned by completed tools before the outage.
They describe the pre-outage workspace, not a new execution of this reconstructed
remote text.

1. The final host suite passed **23/23 test methods** after three independently
   reproduced verifier correctness gaps received regression tests and fixes:
   saturated input counters; ambiguous P2 attribution of the shared player
   timing record; and reversed session/P1 begin ordering.
2. The historical first-session inference suite passed **11/11** cases.
3. The first actual second-start verification, `run53_visible_video →
   run55_repeat_start`, passed 15 pair checks plus 21 source/integrity checks
   per MCA. An independent reviewer repeated that actual pair after the
   saturation guard and confirmed **16 pair checks plus 42 underlying checks**.
4. Four actual-capture negative controls correctly exited 1 without parsing
   errors: wrong immediate parent, neutral continuation mislabeled new start,
   absent second closure, and a one-byte-mismatched EPR. Those reports identify
   an earlier verifier revision.
5. The independent reviewer found no additional issue in the bounded close
   arithmetic, exact BIOS addition rule, direct-parent linkage, or source/image
   checks. The final two close-context fixes subsequently passed the completed
   23-test run.

Pre-outage report locations, whose availability must be checked after recovery:

- `/tmp/tecmo-session-runs/reports/session_delta_host_tests_reviewed.json`
- `/tmp/tecmo-session-runs/reports/first_session_inference_regression.json`
- `/tmp/tecmo-session-runs/reports/run55_repeat_start_delta.json`
- `/tmp/tecmo-session-runs/reports/session_delta_negative_controls.json`
- `/tmp/tecmo-session-runs/reports/session_delta_negative_*.json`

These JSON files are not reconstructed or included here because their complete
bytes were not reread after the outage.

## Actual second-start observations

The frozen image BIN hash was
`c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f`.
Frozen build:
`/tmp/tecmo_action_v5_restored/native_cd_r03/original_boot`.
EPR:
`/workspace/scratch/9ccfcf27ee46/intake_r02/recovered/epr20819.24`.

| Observation | run53 baseline | run55 after second start |
| --- | ---: | ---: |
| P1 coins / credits awarded / accepted P1 starts | 1 / 1 / 1 | 2 / 2 / 2 |
| P2 starts / P1 continues / P2 continues | 0 / 0 / 0 | 0 / 0 / 0 |
| Credits remaining | 0 | 0 |
| P1/session begin | 7575 / 7575 | 36312 / 36312 |
| P2 begin | 0 | 0 |
| Player max/min/accumulated | 18375 / 18375 / 18375 | unchanged |
| Selected/global session total | 18381 / 18381 | unchanged |

Observed deltas: +711 canonical clock ticks, +707 native frames, +5 completed
reads. Both native continue flags were zero. The selected-player word was
already 1 at the attract baseline, so it was not used alone as start evidence.

Run53 MCA:
`cfe810a88d65a4a558db535c5879262048bff45d728c9a82cbcf06f07a11fe5c`.

Run55 MCA:
`4790c3184aa0af44fcec4053caa31abeb2f27a59ec02cfa2f58c4e5278ca49dd`.

Run53 directory:
`/dev/shm/tecmo_action_edges_evidence/rebuilt/run53_visible_video`.

Run55 directory:
`/tmp/tecmo-session-runs/run55_repeat_start`.

## Final closure is NOT verified by this handoff

The final hash-matched start rerun and `run61 → run62` close verification were
launched but returned no completion output before the executor disconnected.
Their process/session IDs are not proof of completion. The output files may or
may not have been written:

- `/tmp/tecmo-session-runs/reports/run55_repeat_start_delta_reviewed.json`
- `/tmp/tecmo-session-runs/reports/run62_repeat_close_delta.json`

The completed run62 execution receipt itself was read before the outage:
exit 0, verified resume, unchanged inputs, and one MCA of 1,466,584 bytes with
SHA-256
`36b310bb0cdad516474c93b04c0b13fa3839b84187bc0f7173d6c6c29589ddee`.
That receipt confirms execution/identity observations; it does not establish
the requested timing closure.

Root reported the late run61 baseline at clock 48639, native frames 48502,
P1/session begin 36312, with prior player total 18375 and selected/global
session total 18381. Its elapsed interval was 12327 ticks. These are baseline
observations, not predictions to inject into game state.

## Required recovery work

1. Restore or locate the workspace and exact frozen artifacts. Compare these
   reconstructed files against any recovered originals.
2. Run the 23-method host suite and the historical 11-case inference suite.
3. Reapply the actual negative controls with new report filenames. Keep old
   reports and their verifier identities intact.
4. Inspect the final reports if they completed; otherwise repeat the two
   actual-capture commands below with new output paths.
5. Review all recovered changes together and regenerate the source manifest.
   Do not present this WIP branch as a completed release or merge it as though
   final runtime closure had passed.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 \
  native_cd_r03/boot_analysis/native_backup/timing_full_inspection/test_session_delta.py \
  --output /tmp/session_delta_recovered_host_tests.json

PYTHONDONTWRITEBYTECODE=1 python3 \
  native_cd_r03/boot_analysis/native_backup/timing_full_inspection/verify_session_delta.py \
  start /tmp/tecmo-session-runs/run55_repeat_start \
  --baseline-run /dev/shm/tecmo_action_edges_evidence/rebuilt/run53_visible_video \
  --build-dir /tmp/tecmo_action_v5_restored/native_cd_r03/original_boot \
  --epr /workspace/scratch/9ccfcf27ee46/intake_r02/recovered/epr20819.24 \
  --output /tmp/run55_recovered_start_check.json

PYTHONDONTWRITEBYTECODE=1 python3 \
  native_cd_r03/boot_analysis/native_backup/timing_full_inspection/verify_session_delta.py \
  close /tmp/tecmo-session-runs/run62_repeat_close_audio \
  --baseline-run /tmp/tecmo-session-runs/run61_repeat_late_audio \
  --build-dir /tmp/tecmo_action_v5_restored/native_cd_r03/original_boot \
  --epr /workspace/scratch/9ccfcf27ee46/intake_r02/recovered/epr20819.24 \
  --output /tmp/run62_recovered_close_check.json
```

The close interpretation remains conditional on source behavior and paired
states. No invocation trace, physical Saturn/MODE result, persistent backup,
audio-quality assessment, or full controller coverage is established here.
