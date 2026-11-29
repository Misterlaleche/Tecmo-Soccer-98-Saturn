# Tecmo World Cup '98: ST-V to Sega Saturn

## Current rebuilt v5 candidate

A/B/C/START edge retention is integrated. The current rebuilt BIN is
`c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f`.
KERNEL, TRANSFER and PROGRAM exactly match the first v5 payloads, while the
complete disc has a new identity. The initialized kernel is 9,096 bytes,
with 124 bytes left in the fixed resident reservation and report v5/208.

A workspace restart erased the original v5 MCA states, BIN and videos for
`run34`–`run48`. The published sources and compact reports remain in Git.
Those reports identify the old BIN
`0ebd82972df54ebcf48a21f9946a4f4a4dd64d8e031abca29f1c68d5bc743906`:
they recorded separate CD-loading tests for A, B and C, with 30 checks each
and three rejecting controls. A/C confirmed with a positive timer; B was
acknowledged without confirming. These are historical results, not new
captures of the rebuilt disc. Fresh captures now establish the results below.

The source checkpoint is published on `checkpoint/action-edge-v5-20261129`
at `1f466b1fed141b023e6e90802c8b564736d49f1c`, with the same tree as local
commit `866f81b5da304bb39b11beee129f9a283fdcc399`. See [the identities,
evidence and limits](RETENCION_ACCIONES.md). Physical Saturn/MODE execution
remains untested.

### Rebuild and new verification

The new 180-second `run50_fresh` execution accepts one coin and one P1 START,
leaving zero credits. Its completed JSON reports pass 13 resident checks,
13 RTC checks and 18 START checks with five expectations. They record an
intact kernel, active phase without error, 66 completed reads, 61 RTC rebases
and 9,624 samples in 9,624 frames with zero busy samples. The new state SHA-256
is `8930048989d15e49586b120ed107194822382a9503d75fd36be05fdfccf56217`.
The reports are `run50_fresh/run.json`, `independent_validation.json`,
`rtc_progress_verification.json` and the sibling `run50_start_check.json`
under `/dev/shm/tecmo_action_edges_evidence/`. New continuation captures use
`rebuilt/` and retain their own disc/state identities.

The repeated A/B/C CD tests are complete: `rebuilt_verification/A.json`,
`B.json` and `C.json` each pass 30 checks against BIN `c412…`. A/C confirm
with a positive timer; B is acknowledged without confirming. The summary
`rebuilt_verification/verification.json` passes all six cases: three positive
tests and three expected rejections for a wrong button, reversed chain and
missing delivery. The revised release gate decodes native/private/SGL
neutrality and separately compares the serializations of both peripheral
ports. It makes **no physical-neutrality claim**. The rebuilt match and
closing sequence is documented below.

Before the restart, source-guided reads of the old match states attributed
keeper command4 to A while its timer was positive, and found the exact
right-input heading4000 in a human actor versus e4df in a neutral branch.
The final review file was not confirmed saved, and those MCA states are
lost. These remain historical observations, without a claimed 30-check
verification report. No pass/shot label or distance estimate is assigned;
the keeper path read held input and did not itself test CD edge retention.

### Rebuilt match and closure

The new `run42_match_video` shows Japan–Korea at 0–0 with 78 on the clock.
The direct `run46_match_right` → `run48_match_end` continuation passes
20 integrity checks and six close expectations. It records P1/session
durations of 18,375/18,381 ticks, 102 reads, 97 RTC rebases, an intact
9,096-byte initialized kernel and no recorded error. The separate six-state
control review passes 19 integrity gates but cannot attribute a specific
football action or direction: it does not reproduce the earlier witnesses.
This inconclusive attribution is distinct from the passing A/B/C CD tests.

The final `run53_visible_video` shows **ENGLAND / SUPER COUNTER PASS / CREDIT0** after the close:179 reads,174 RTC rebases,active phase and no recorded error. The black intermediate frames coincide with original fades and loading; a separate visible capture establishes that the scene progresses. A temporary fade reader with wrong offsets/width is explicitly marked invalid and is not visibility evidence. The [32-capture index](evidence/action_v5_rebuilt_run_index.json) pins each state and medium to this disc.

## Earlier v4 checkpoint: full cycle and audio


This is an in-progress native Sega Saturn port targeting CD loading and CD drive replacements such as MODE. It runs original SH-2 game code and replaces verified cartridge and arcade dependencies with bounded native services.

**The original engine now completes the observed cycle from a fresh boot through a match and back to the demonstration scene.** The new `run26` boot accepts a coin and START, then confirms Brazil with A before the timeout. `run28_video` shows Brazil–Korea at 0–0 with 77 on the match clock; `run30_video` shows the 0–1 result. In `run32` the engine remains active, with 118 completed reads, 113 qualified RTC rebases, all 9,060 initialized kernel bytes intact, and no recorded error or trap. A later verified `run33_video` shows the demonstration pitch with **INSERT COIN(S), CREDIT 0**, 138 completed reads and 133 RTC rebases; closing statistics remain intact.

The previous image had deliberately stopped at `0x688/0x20` after its Japan–Scotland match. The new image integrates selectors `00/01/10/11/20/21`. To fit them, a 452-byte initialization body moves into the checked temporary TRANSFER page, leaving a 12-byte resident entry stub. TRANSFER is now 536 bytes, including the unchanged 84-byte transition. This reclaims 440 resident bytes; the complete profile ends at `0x06003c60` and leaves 160 bytes before the unchanged private window. A single ELF supplies separately checked resident and temporary exports.

The final integrated image passed 26 independent build checks and a separate 128-case model of the actual timing wrapper. A fresh boot establishes the new layout in execution; old-image save states are not used to validate it. The runtime close inspector passed 20 integrity checks and six requested observations on `run32`; a second independent direct-byte review passed another 23 checks. Earlier closure requests in `run30` and `run31` were premature: their integrity checks passed but four close expectations did not. Those negative results remain preserved. From an immediate zero-duration baseline with the same timestamps and exactly one accepted P1 start, it observes a player duration of 21,180 and session duration of 21,186. These imply sampled closing clocks of 28,686 and 28,692 from the saved start value of 7,506. **Those closing clocks are conditional reconstructions, not a hidden call log.** The captured final clock is later, at 31,827. P2 finish and repeated/continued sessions remain separate tests.

**A short real PCM capture is also available.** `run28_audio` contains 72,102 sample frames at 44,100 Hz, PCM16, two channels: 1.635 seconds. Both recorded durations agree, the signal varies, and the resumed state passes continuity and resident checks. A separate independent audio review passes 20 checks, including equality of every PCM byte between WAV and MOV after changing only endianness. The left and right channels are identical; stereo separation is not established. This demonstrates generated PCM in the emulator. Correct music, voices, effects, synchronization across a complete sound-enabled session, and physical Saturn output have not been evaluated.

Earlier work independently verified P1 direction and one original action in the Japan–Scotland match. A checked 60-byte VBlank reorder samples before SGL queues INTBACK, preserving the busy guard, both branches, FRT wait and later callback. The fresh `run16` recorded 9,631 successful samples in 9,631 interrupts with zero busy results. START retention also remains active. See [the detailed historical controller and match evidence](CONTROLES_Y_PARTIDO.md).

That v4 executable uses report version4/208 and retains START only. A/B/C/START retention was not integrated in that historical image, so it could miss a complete A/B/C press during synchronous CD loading. The current v5 candidate includes the action latch. Backup scores/configuration remain volatile. No physical Saturn/MODE test, full two-player coverage, or complete game-mode certification is claimed.

## Reproducibility

The checkout contains authored C/assembly/Python code, build recipes, source provenance, exact input hashes, historical investigations, and compact text evidence. Commercial ROMs, BIOS images, supplied SDK/emulator distributions, extracted game assets, discs, and emulator memory snapshots remain local inputs/outputs.

Run the source and host checks with Python 3.10+ and a host C compiler:

```sh
python3 tools/check_sources.py
```

See [the recovery guide](RECUPERAR.md) for exact preparation and build commands. `tools/prepare_local.py` verifies all five World Cup chips before writing or decoding anything; the World Soccer program variant is not substituted. The current profile uses `--action-edge-latch --start-edge-latch --transient-boot --timing-full` with the existing RTC and input-order flags. The old `--timing-begin` profile remains available and was checked for binary compatibility. Captures must match their exact disc and receipt; matching payload hashes alone does not turn an old state into evidence for a rebuilt disc.

Current source directories mirror the original workspace so existing relative build paths continue to work. Recorded absolute paths in historical evidence identify the original execution and are not prerequisites for a new checkout. New reports are written with the new checkout paths.

## Current engineering focus

Archive the rebuilt disc together with its new states, receipts and videos, including the repeated CD-action checks, and preserve the passing new P1/session close checks. Preserve the older compact reports as historical evidence with their original identities. Test P2, continue/repeated sessions, action coverage and complete sound-enabled execution before broadening claims. Extend the coverage of the integrated action latch with its explicit event-coalescing and context limitations. Keep the retail BIOS, program layout, private ST-V window, call conventions and memory bounds intact; unimplemented or invalid operations still terminate through a recorded trap.

Read [current status](ESTADO.md), [temporary boot, closing times and audio](CIERRE_Y_AUDIO.md), [memory architecture](ARQUITECTURA.md), and [third-party provenance](../THIRD_PARTY.md) before changing the resident bridge.
