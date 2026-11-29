# Tecmo World Cup '98: ST-V to Sega Saturn

This is an in-progress native Sega Saturn port targeting CD loading and CD drive replacements such as MODE. It runs original SH-2 game code and replaces verified cartridge and arcade dependencies with bounded native services.

**There is no playable match yet.** The consolidated original-engine run05 completes reset, native input and backup initialization, then loads the logo/title resources through original game call sites. Its 50-second capture ends during a later audio-file read without a recorded error. Captures use Mednafen with a retail Saturn BIOS and no expansion cartridge. Physical Saturn/MODE testing remains outstanding.

The independent graphics project has displayed the original logo and title through original SH-2 texture and palette importers. The original-engine launcher is a separate experiment; its current progress is established from captured machine state, not from that graphics screenshot.

The later 100-second run06 wipes work RAM and ends outside the expected game code. A subsequent 70-second capture, run07, confirms 17 completed resource loads and intact resident code. Its original RTC guard has saved BCD seconds `31` while the current value is `54`, a pending failing continuity condition that schedules the original whole-RAM erase routine. Adapting that assumption to blocking CD loads is the next task; no correction has been claimed or tested. Both the successful intermediate progress and the later failure are preserved with a reproducible diagnosis.

## Reproducibility

The checkout contains authored C/assembly/Python code, build recipes, source provenance, exact input hashes, historical investigations, and compact text evidence. Commercial ROMs, BIOS images, supplied SDK/emulator distributions, extracted game assets, discs, and emulator memory snapshots remain local inputs/outputs.

Run the source and host checks with Python 3.10+ and a host C compiler:

```sh
python3 tools/check_sources.py
```

See [the recovery guide](RECUPERAR.md) for exact preparation/build commands. `tools/prepare_local.py` verifies all five chips before writing or decoding anything. The guide includes a full command line; supply paths to your own audited inputs. It also documents optional ST-V firmware needed only to rerun firmware-derived contract audits.

Current source directories mirror the original workspace so existing relative build paths continue to work. Recorded absolute paths in historical evidence identify the original execution and are not prerequisites for a new checkout. New reports are written with the new checkout paths.

## Current engineering focus

Complete the original startup path with the bounded backup services, then follow each observed dependency into the original resource loading, sound driver and main loop. Preserve retail BIOS functionality, the original program layout, the private ST-V state window, exact call conventions and memory bounds. Keep static analysis, host tests, successful linking and actual native execution as separate levels of evidence.

Read [current status](ESTADO.md), [memory architecture](ARQUITECTURA.md), and [third-party provenance](../THIRD_PARTY.md) before changing the resident bridge.
