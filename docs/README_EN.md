# Tecmo World Cup '98: ST-V to Sega Saturn

## Current v5 candidate

A/B/C/START edge retention is now integrated. Fresh v5 execution accepts coin/START, reaches Japan–Korea, and passes separate real CD-loading tests for A, B and C (30 checks each, plus three rejecting controls). A/C confirm while the timer remains positive; B is acknowledged without confirming. The initialized kernel is 9,096 bytes with 124 bytes left in the fixed resident reservation. The old v4 payloads remain reproducible. See [the current evidence and limits](RETENCION_ACCIONES.md). Physical Saturn/MODE execution remains untested. The sections below preserve earlier checkpoints.


This is an in-progress native Sega Saturn port targeting CD loading and CD drive replacements such as MODE. It runs original SH-2 game code and replaces verified cartridge and arcade dependencies with bounded native services.

**The original engine now completes the observed cycle from a fresh boot through a match and back to the demonstration scene.** The new `run26` boot accepts a coin and START, then confirms Brazil with A before the timeout. `run28_video` shows Brazil–Korea at 0–0 with 77 on the match clock; `run30_video` shows the 0–1 result. In `run32` the engine remains active, with 118 completed reads, 113 qualified RTC rebases, all 9,060 initialized kernel bytes intact, and no recorded error or trap. A later verified `run33_video` shows the demonstration pitch with **INSERT COIN(S), CREDIT 0**, 138 completed reads and 133 RTC rebases; closing statistics remain intact.

The previous image had deliberately stopped at `0x688/0x20` after its Japan–Scotland match. The new image integrates selectors `00/01/10/11/20/21`. To fit them, a 452-byte initialization body moves into the checked temporary TRANSFER page, leaving a 12-byte resident entry stub. TRANSFER is now 536 bytes, including the unchanged 84-byte transition. This reclaims 440 resident bytes; the complete profile ends at `0x06003c60` and leaves 160 bytes before the unchanged private window. A single ELF supplies separately checked resident and temporary exports.

The final integrated image passed 26 independent build checks and a separate 128-case model of the actual timing wrapper. A fresh boot establishes the new layout in execution; old-image save states are not used to validate it. The runtime close inspector passed 20 integrity checks and six requested observations on `run32`; a second independent direct-byte review passed another 23 checks. Earlier closure requests in `run30` and `run31` were premature: their integrity checks passed but four close expectations did not. Those negative results remain preserved. From an immediate zero-duration baseline with the same timestamps and exactly one accepted P1 start, it observes a player duration of 21,180 and session duration of 21,186. These imply sampled closing clocks of 28,686 and 28,692 from the saved start value of 7,506. **Those closing clocks are conditional reconstructions, not a hidden call log.** The captured final clock is later, at 31,827. P2 finish and repeated/continued sessions remain separate tests.

**A short real PCM capture is also available.** `run28_audio` contains 72,102 sample frames at 44,100 Hz, PCM16, two channels: 1.635 seconds. Both recorded durations agree, the signal varies, and the resumed state passes continuity and resident checks. A separate independent audio review passes 20 checks, including equality of every PCM byte between WAV and MOV after changing only endianness. The left and right channels are identical; stereo separation is not established. This demonstrates generated PCM in the emulator. Correct music, voices, effects, synchronization across a complete sound-enabled session, and physical Saturn output have not been evaluated.

Earlier work independently verified P1 direction and one original action in the Japan–Scotland match. A checked 60-byte VBlank reorder samples before SGL queues INTBACK, preserving the busy guard, both branches, FRT wait and later callback. The fresh `run16` recorded 9,631 successful samples in 9,631 interrupts with zero busy results. START retention also remains active. See [the detailed historical controller and match evidence](CONTROLES_Y_PARTIDO.md).

The executable still uses report version4/208 and retains START only. The isolated A/B/C/START retention prototype is not integrated or executed in this image. A complete A/B/C press during synchronous CD loading can therefore still be missed. Backup scores/configuration are volatile. No physical Saturn/MODE test, full two-player coverage, or complete game-mode certification is claimed.

## Reproducibility

The checkout contains authored C/assembly/Python code, build recipes, source provenance, exact input hashes, historical investigations, and compact text evidence. Commercial ROMs, BIOS images, supplied SDK/emulator distributions, extracted game assets, discs, and emulator memory snapshots remain local inputs/outputs.

Run the source and host checks with Python 3.10+ and a host C compiler:

```sh
python3 tools/check_sources.py
```

See [the recovery guide](RECUPERAR.md) for exact preparation and build commands. `tools/prepare_local.py` verifies all five World Cup chips before writing or decoding anything; the World Soccer program variant is not substituted. The current profile adds `--transient-boot --timing-full` and retains the existing RTC, START and input-order flags. The old `--timing-begin` profile remains available and was checked for binary compatibility.

Current source directories mirror the original workspace so existing relative build paths continue to work. Recorded absolute paths in historical evidence identify the original execution and are not prerequisites for a new checkout. New reports are written with the new checkout paths.

## Current engineering focus

Preserve the new full-cycle evidence and follow the next observed engine dependency. Test P2, continue/repeated sessions, action coverage and complete sound-enabled execution before broadening claims. Evaluate action-edge retention separately, with its explicit event-coalescing and context limitations. Keep the retail BIOS, program layout, private ST-V window, call conventions and memory bounds intact; unimplemented or invalid operations still terminate through a recorded trap.

Read [current status](ESTADO.md), [temporary boot, closing times and audio](CIERRE_Y_AUDIO.md), [memory architecture](ARQUITECTURA.md), and [third-party provenance](../THIRD_PARTY.md) before changing the resident bridge.
