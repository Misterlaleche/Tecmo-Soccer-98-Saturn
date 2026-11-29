# Tecmo World Cup '98: ST-V to Sega Saturn

This is an in-progress native Sega Saturn port targeting CD loading and CD drive replacements such as MODE. It runs original SH-2 game code and replaces verified cartridge and arcade dependencies with bounded native services.

**There is no playable match yet.** The checked RTC adaptation now passes a 110-second original-engine run: 38 completed resource loads, 33 qualified rebases, intact resident code and no recorded error or service trap. The original continuity predicate remains present. A previously captured rejected branch proved the whole-RAM erase decision before its slave callback was submitted.

A fresh SDL controller test (`run13`) now records one coin, one accepted player-1 start, zero remaining credits and the original player-selection mask set to one. A bounded START latch retains native press edges across synchronous CD waits and replaces only the two START edge bits at the original input snapshot. The next dependency is a controlled `0x688` timing-service trap with command `0x00`; the initialized resident and game code remain intact. Historical resumed captures are preserved separately and verify source-state continuity. Captures use Mednafen with a retail Saturn BIOS and no expansion cartridge. Physical Saturn/MODE testing and audible sound remain outstanding.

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

Implement the observed `0x688` timing operations with the shared frame clock, then follow the accepted start into team selection and a controllable match. The immediate chain requires session and player start timestamps; later elapsed-statistics operations still require implementation. Preserve retail BIOS functionality, the original program layout, the private ST-V state window, exact call conventions and memory bounds. Keep static analysis, host tests, successful linking and actual native execution as separate levels of evidence.

Read [current status](ESTADO.md), [memory architecture](ARQUITECTURA.md), and [third-party provenance](../THIRD_PARTY.md) before changing the resident bridge.
