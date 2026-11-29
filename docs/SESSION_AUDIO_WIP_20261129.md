# Session/audio work checkpoint — 29 November 2026

## Status

This is an emergency work branch, not a new native disc release. The execution
environment became unavailable before final integration, review and packaging.
The three host-tool changes and two test files were recovered by replaying the
recorded patches onto exact GitHub base
4c136128d5ed91ef4e5acef27ca00cd59f4034bf. Their pre-outage local files cannot
currently be compared byte for byte. Re-run tests before integrating.

The native game, kernel and disc were unchanged during this increment. The
frozen BIN remains:
c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f

## Available v5 deliverables

Both original v5 deliverables were completely verified and successfully saved
before the outage. They are separate from the new, incompletely archived runs.

| File | Bytes | SHA-256 |
|---|---:|---|
| TecmoWorldCup98_Saturn_MODE_Candidato_v5_20261129.zip | 9569453 | 47a5827d66c8f4213ab15d396ef28f25135c5e7faf1f820d3635cc892d939aaa |
| TecmoWorldCup98_v5_Evidencia_20261129.tar.xz | 67984028 | 7373b78529a1ece712c0b5a737b48248be9f72d2e86e5c594f33e8278ae2aba1 |

The ZIP contains the MODE BIN/CUE. The companion contains the original32 verified
captures, exact payloads/build metadata and source checkpoint identity. All4 ZIP
manifest entries and all339 companion manifest entries matched. The companion
checkpoint source commit is4c136128d5ed91ef4e5acef27ca00cd59f4034bf.

## Host changes recovered here

- Extended state runner: opt-in --audio records PCM without a large MOV.
- PCM results keep format/activity separate from musical correctness.
- Execution receipts are retained before WAV analysis; a recording failure is
  not silently reported as success.
- A fixed128MiB analysis ceiling limits resources independently of host time.
- Explicit writable-state paths prevent a copied configuration from redirecting
  new state files into an earlier audio/video capture.
- Inherited SDL injection variables are cleared by the extended runner.
- New output directories cannot exist or lie inside the source run.
- Source hash is captured before execution rather than after it.

Default sound-disabled behavior remains available. Twelve focused extended-audio
tests and the video-destination test passed before the outage. An earlier broad
28-test original-boot run passed after restoring the three excluded historical
split-ELF fixtures. Those counts describe completed local runs, not a rerun of
this remotely reconstructed branch.

## Observations completed before the outage

The structured transcription is
[evidence/session_coverage_observations_20261129.json](evidence/session_coverage_observations_20261129.json).
It is a handoff derived from tool outputs, not a substitute for original MCA,
WAV, run.json or verifier reports.

### Repeated P1 session

From the original run53 visible demonstration, run55 accepted another P1 coin
and START: coins0, awards and starts0 became2; credits remained0 and P2/continues
remained0. The prior player/session totals18375/18381 were retained, and both
new begin timestamps became36312. A separate delta verifier checked the exact
direct-parent transition.

run57 visibly showed TEAM SELECT. run58 video showed VIEW MODE. A short verified
audio/video continuation from run59 showed BRA–SCO,0–0, timer27 and the P1 marker.
run59 had216 completed reads,211 RTC adjustments, phase5 and no recorded error.
run61 recorded47.06371882086168seconds of varying PCM and retained the earlier
statistics, with clock48639 and begin36312.

run62 completed emulator execution with exit0, verified resume and unchanged
inputs. Its final timing-close verifier did not return a confirmed result before
the executor disappeared. Do not claim the second closure passed.

### P2

Fresh run60 used sound-enabled execution and the separate two-pad host profile.
The fresh START verifier passed18 integrity checks plus7 explicit expectations:
coins[0,1], starts[0,1], one awarded credit, zero remaining credits, selected
players2. Resident and RTC verifiers passed13 each:77 reads,72 adjustments,
phase5, zero error.

A separate P2 branch observed coin/START, a visible cyan2P selector, direction
navigation and A confirmation before timeout. Its owner is preserving the
details on a separate P2 work branch. This does not establish simultaneous
two-player match completion or all P2 football actions.

## Negative and incomplete results

The initial audio validator mistakenly limited emulated PCM duration using host
wall seconds. SDL dummy execution produced longer emulated intervals. Original
run58,run59 andrun60 receipts kept that failed analysis; the unmodified WAV files
were independently reanalysed into separate reports. Their durations were
39.52278911564626,95.09498866213151 and198.58721088435374seconds, all varying PCM.
No old receipt was rewritten to hide the error. The current code uses a resource
ceiling rather than asserting equivalence between host and emulated time.

run60_p2_menu_audio_video and the P2 agent's last match video exited-9. These are
failed captures, not visual success. Source states were checked unchanged.
Their cause was not established before the outage.

The P2 launcher review found that forwarded -command.* options could bypass its
configuration collision check. A red regression existed; its guard fix had not
been executed locally before the outage. Actual recorded commands did not use
that override. The P2 work branch must state the status of its recovered fix.

The whole-increment independent reviewer could not access the checkout after the
outage. No final merge verdict exists.

## Resume safely

1. Recover the proven v5 companion and exact source base. Do not rebuild the
   disc before resuming its original states.
2. Compare this reconstructed branch with any surviving pre-outage checkout.
3. Recover the separate P2 and repeated-session work branches; apply/review their
   pending changes and regenerate one integrated source manifest.
4. Run the focused tests below and the complete source contracts.
5. Locate surviving /tmp/tecmo-session-runs and /tmp/tecmo-p2-agent-runs. Validate
   each MCA against its own receipt before using it. The old machine paths may
   no longer exist. The new raw evidence was not confirmed durably archived.
6. Re-run the final repeated closure check using the exact run61→run62 pair if
   it survives. Otherwise repeat that chain from the saved v5 run53.
7. Finish P2 visual match/action coverage and archive the new evidence before
   publishing an integrated release.

Commands for this branch:

    python3 -m unittest discover -s native_cd_r03/original_boot/tests -p test_extended_audio.py
    python3 -m unittest discover -s native_cd_r03/tests -p test_capture_paths.py
    python3 tools/check_sources.py

The source manifest here covers the recovered files. It establishes content
identity only, not completion of execution or final review.

## Remaining port work

Physical Saturn/MODE, persistent Saturn backup, continue-mode coverage,
simultaneous P1/P2 gameplay, complete football action/mode coverage and soundtrack
comparison still require their own evidence. A varying WAV is not proof of
correct music, voices, effects, audiovisual synchronization or physical sound.
