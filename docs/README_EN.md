# Tecmo World Cup '98: ST-V to Sega Saturn

This is an in-progress native Sega Saturn port targeting CD loading and CD drive replacements such as MODE. It runs original SH-2 game code and replaces verified cartridge and arcade dependencies with bounded native services.

**There is no playable match yet.** The checked RTC adaptation now passes a 110-second original-engine run: 38 completed resource loads, 33 qualified rebases, intact resident code and no recorded error or service trap. The original continuity predicate remains present. A previously captured rejected branch proved the whole-RAM erase decision before its slave callback was submitted.

The fresh controller test `run13` records one coin, one accepted player-1 start and zero remaining credits. A bounded START latch retains native press edges across synchronous CD waits and replaces only the two START edge bits at the original input snapshot. The subsequent `run14` implements timing commands `0x688/0x00/0x10/0x11`: session and P1 timestamps both record 7,710, the clock advances to 9,654, and 68 resource reads complete without a trap or recorded error. A verified real video now displays the original TEAM SELECT screen, Brazil, the countdown and CREDIT 0. Captures use Mednafen with a retail Saturn BIOS and no expansion cartridge. Physical Saturn/MODE testing and audible sound remain outstanding.

Direction and A inputs are not yet effective in that menu. Both resumed captures and the uninterrupted fresh `run15` retain 3,681 successful native samples while busy results continue increasing. A deliberately partial held-input diagnostic proves that the key reaches the emulated controller but not the native sampler. Source and state show an asynchronous INTBACK command immediately before the native polling point; the SMPC's ordinary VBlank-end wait must not be mistaken for a stuck acknowledgement. A call-order adaptation is under review; it is not part of this checkpoint.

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

Resolve the demonstrated sampling-order conflict while retaining the SF busy guard, then verify team navigation, confirmation and a controllable match. Later timing-statistics commands `0x01/0x20/0x21` still require implementation; the existing full-module prototype exceeds the resident boundary and is deliberately rejected. Preserve retail BIOS functionality, the original program layout, the private ST-V state window, exact call conventions and memory bounds. Keep static analysis, host tests, successful linking and actual native execution as separate levels of evidence.

Read [current status](ESTADO.md), [memory architecture](ARQUITECTURA.md), and [third-party provenance](../THIRD_PARTY.md) before changing the resident bridge.
