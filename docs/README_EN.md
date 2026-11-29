# Tecmo World Cup '98: ST-V to Sega Saturn

This is an in-progress native Sega Saturn port targeting CD loading and CD drive replacements such as MODE. It runs original SH-2 game code and replaces verified cartridge and arcade dependencies with bounded native services.

**There is no playable match yet.** The checked RTC adaptation now passes a 110-second original-engine run: 38 completed resource loads, 33 qualified rebases, intact resident code and no recorded error or service trap. The original continuity predicate remains present. A previously captured rejected branch proved the whole-RAM erase decision before its slave callback was submitted.

A resumed SDL controller test records one real coin release and one available credit in native and published state. START events reached SDL, but the original game has not accepted a start transaction in that capture; it was still loading. Brief video and state-only continuations are explicitly distinguished from fresh boots and verify source-state continuity. Captures use Mednafen with a retail Saturn BIOS and no expansion cartridge. Physical Saturn/MODE testing and audible sound remain outstanding.

The independent graphics project previously displayed the original logo/title with original texture and palette importers. Separately, the original-engine diagnostic stop displayed “S. AMERICA” and “CREDIT 0”; a later verified resumed capture displays the original trophy/Paris intro, “PRESS START BUTTON” and “CREDIT 1”. Intermediate black frames match the source script’s fade-out/loading sequence; VDP2 display remains enabled. These are separate, bounded results.

## Reproducibility

The checkout contains authored C/assembly/Python code, build recipes, source provenance, exact input hashes, historical investigations, and compact text evidence. Commercial ROMs, BIOS images, supplied SDK/emulator distributions, extracted game assets, discs, and emulator memory snapshots remain local inputs/outputs.

Run the source and host checks with Python 3.10+ and a host C compiler:

```sh
python3 tools/check_sources.py
```

See [the recovery guide](RECUPERAR.md) for exact preparation/build commands. `tools/prepare_local.py` verifies all five chips before writing or decoding anything. The guide includes a full command line; supply paths to your own audited inputs. It also documents optional ST-V firmware needed only to rerun firmware-derived contract audits.

Current source directories mirror the original workspace so existing relative build paths continue to work. Recorded absolute paths in historical evidence identify the original execution and are not prerequisites for a new checkout. New reports are written with the new checkout paths.

## Current engineering focus

Finish the observed asset-loading path, obtain an accepted original START transaction with the retained credit, and follow the engine into team selection and a controllable match. Preserve retail BIOS functionality, the original program layout, the private ST-V state window, exact call conventions and memory bounds. Keep static analysis, host tests, successful linking and actual native execution as separate levels of evidence.

Read [current status](ESTADO.md), [memory architecture](ARQUITECTURA.md), and [third-party provenance](../THIRD_PARTY.md) before changing the resident bridge.
