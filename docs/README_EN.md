# Tecmo World Cup '98: ST-V to Sega Saturn

This is an in-progress native Sega Saturn port targeting CD loading and CD drive replacements such as MODE. It runs original SH-2 game code and replaces verified cartridge and arcade dependencies with bounded native services.

**The original engine now reaches the Japan–Scotland match from CD, with player-1 direction and one action independently verified.** A fresh `run16` accepts one coin and START. Verified continuations navigate from Brazil to Japan, confirm with A while eight seconds remain, pass VIEW MODE and display the original pitch, players, 0–0 score and running clock. `run20_video` has 93 completed reads, 88 qualified RTC rebases, intact resident code and no recorded error or trap.

The sampling fault was isolated to the VBlank call order: SGL queued asynchronous INTBACK just before the native pad reader. A checked 60-byte program reorder samples before that request, preserving the busy guard, both branches, FRT wait and later callback. It adds no resident code. The fresh run records 9,631 successful samples in 9,631 interrupts, with zero busy results. The kernel still ends at `06003cd8`, leaving 40 bytes.

The team-confirmation verifier checks the actual coroutine and nonexpired countdown, including the exact 119-frame progression. A separate match comparison links the human actor to port0 and verifies the original table's exact 4000 direction plus its movement continuation. The neutral and right branches advanced 100 and 102 frames; the report does not attribute their entire position difference to one button. A separate 16-check verifier reconstructs the actual human action stack after A, retaining selector 1, actor 3 and the original call chain. A further 85-second continuation remains active, showing Japan 0–Scotland 1 and 16 seconds remaining. All actions, match completion, audible sound and physical Saturn/MODE remain unverified at this checkpoint.

The post-match continuation now exposes the next real dependency: `run25` stops deliberately at timing service `0x688/0x20`, called from `06005d64`, after103 completed reads. All9,180 initialized kernel bytes remain intact and15 expected-stop checks pass. The current image therefore does not complete the post-match transition. The full timing implementation exceeds the resident reservation by280 bytes and needs a measured space solution before integration.

A prototype retaining A/B/C/START across synchronous loading fits with four resident bytes left, but it is isolated, unexecuted, and requires a new report version because the pending representation changes. The current executable retains START only. See [the detailed controller and match evidence](CONTROLES_Y_PARTIDO.md).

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

Verify ball actions and the end-of-match path from the current working match, then handle the next observed dependency. Later timing-statistics commands `0x01/0x20/0x21` still require implementation; the existing full-module prototype exceeds the resident boundary and is deliberately rejected. Preserve retail BIOS functionality, the original program layout, the private ST-V state window, exact call conventions and memory bounds. Keep static analysis, host tests, successful linking and actual native execution as separate levels of evidence.

Read [current status](ESTADO.md), [memory architecture](ARQUITECTURA.md), and [third-party provenance](../THIRD_PARTY.md) before changing the resident bridge.
