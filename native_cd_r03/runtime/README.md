# R03 Saturn resource runtime

This component executes the original World Cup palette and texture import routines on the Saturn SH-2, with verified decoded original logo and title resources read from CD. It then draws those textures through Jo's VDP1 command system. This is a resource conversion milestone: it does not enter the original scheduler, menus, sound system, or match loop.

## Build integration

Use the prepared Jo SDK through `cd_environment/build_project.py`. The integrated project is this `runtime` directory; from the workspace root:

```sh
python3 cd_environment/build_project.py native_cd_r03/runtime
```

Its makefile includes these sources and settings:

```make
JO_MINIMAL = 1
JO_COMPILE_WITH_FS_MODULE = 1
JO_COMPILE_WITH_PRINTF_MODULE = 1
JO_COMPILE_WITH_DUAL_CPU_MODULE = 0
JO_COMPILE_WITH_RAM_CARD_MODULE = 0
JO_GLOBAL_MEMORY_SIZE_FOR_MALLOC = 393216
JO_SCREEN_WIDTH = 352
JO_SCREEN_HEIGHT = 224
SRCS = main.c twc_import.c
include $(COMPILER_DIR)/COMMON/jo_engine_makefile

OBJS += twc_import_shims.o
game.elf: twc_import_shims.o
twc_import_shims.o: twc_import_shims.s
	$(CC) -m2 -mb -c $< -o $@
main.o: twc_runtime.h twc_import.h import_blob_constants.h
twc_import.o: twc_import.h import_blob_constants.h
```

The CD root needs these four files, unchanged from their generated outputs:

| File | Bytes | Role |
|---|---:|---|
| `PALIMP.BIN` | 164 | Original palette importer and its literal pool |
| `TEXIMP.BIN` | 368 | Original texture importer and its literal pool |
| `TECMO.DAT` | 56,980 | Original logo palette, descriptor, decoded pixels |
| `TITLE_W.BIN` | 315,936 | Original World Cup title palette, descriptors, decoded pixels |

Recreate the importer files from the private verified original program with:

```sh
python3 native_cd_r03/runtime/prepare_importers.py /path/to/epr20819.24
```

The script accepts only the exact World Cup program SHA-256, checks each slice's SHA-256 and original literal values, and creates `runtime/cd/PALIMP.BIN`, `runtime/cd/TEXIMP.BIN`, the generated constants header, and `import_manifest.json`. The script never changes the program. Use the separately generated asset manifest for the real resource SHA-256 hashes and protection decode provenance. The World Soccer variant program is not used here.

## Original-code boundary

Palette: raw EPR `[0x9ce0, 0x9d84)`, entry corresponding to `0x06009ce0`. The reachable routine ends in a tail call at relative `0x22`; neighbouring unreachable bytes are retained only to keep the original literal pool at its original relative position. The original CRAM base literal remains `0x25f00000`. Only the absolute copy-function literal at `+0xa0` is rebound.

Texture: raw EPR `[0x9d84, 0x9ef4)`, entry corresponding to `0x06009d84`. The reachable routine returns at relative `0xd2`, with its delay slot at `0xd4`. Five absolute literals are rebound: table base, VRAM offset, arithmetic-shift helper, VRAM destination, and copy function. The original descriptor parser, loop, native width/height/size/address writes, byte-count arithmetic, and source stepping execute unchanged. Starting index is always zero; the alternate nonzero-index path is not used.

Both slices are read and fingerprinted before any original calls. Every resource is length-checked, fingerprinted, and layout-checked before resource allocation or execution. The runtime accepts the two known mode-2 resources only. FNV-1a32 is a fast runtime regression fingerprint; host manifests provide the full SHA-256 provenance. No claim of cryptographic authentication is made for FNV.

The copy bridge accepts only the exact source, destination, and size reserved for the next palette or texture copy. Its transfer primitive is Jo's synchronous DMA copy, preserving the original `R4=source, R5=destination, R6=bytes` ABI. The shift bridge preserves all other registers and implements arithmetic right shifts of 0–31 via `R0/R1`; all accepted descriptors use count one. This substitutes the original compiler-library dependency, not the import loop.

The assembler call wrapper records GBR, SP, and SR around each original call, then restores GBR and SR. The runtime checks equal GBR, equal SP, and equal SR interrupt-mask bits. Arithmetic flags are caller-clobbered and are not compared. Guard words surround each executable copy. Cache is purged after literal binding and before execution.

Jo reserves null-data sprites to establish ownership and picture metadata without copying pixel data. Before the original texture call, the reserved texture-definition rows are explicitly cleared. After return, the rows must match the expected dimensions, addresses, and native packed size. The runtime then reads back all 512 CRAM bytes and all texture bytes and compares their FNV fingerprints with the source data.

## Memory and display

Only one CPU resource allocation is live at a time: 56,981 bytes for the logo or 315,937 bytes for the title, including Jo's trailing NUL. It is released after upload and readback validation. There is no game allocation in ordinary display frames. The 393,216-byte Jo heap leaves room for that one resource and engine allocations. Link bounds must still be checked by the integrated build.

The VDP1 user texture area starts at `0x25c10000` and ends before `0x25c7e4f8`. The title's 315,392 bytes end at `0x25c5d000`, leaving 136,440 bytes before that upper limit. Four complete blank frames are submitted after each fade before texture reuse. This prevents a previous scene from reading memory while the next resource replaces it.

The four 352×224 title planes are the top-left, top-right, bottom-left, and bottom-right quadrants of one 704×448 image. They are drawn at half scale to cover 352×224. The 504×112 logo is centered at the same half scale. Independent disassembly of the original drawing tables shows title bounds of 704×480 and logo bounds of 504×128: that path stretches their source pixels vertically. This runtime instead fits the decoded source dimensions to its 352×224 raster. Artwork and palette are original; the half-resolution placement, fades, diagnostic overlay, input handling, and sequencing are the conversion runtime's presentation, not a claim to have executed the original drawing scheduler.

The automatic sequence shows the logo for 180 display frames, fades, reads the World Cup title from CD, and holds it. `A` requests the next resource from CD; a repeated logo again advances automatically. `B` toggles diagnostic text, and `START` returns to the Saturn CD player. A small R03 conversion label remains visible over the original artwork. A fresh emulator run of 25–30 seconds should include the automatic title hold; inspect the recorded phase rather than assuming timing.

## Savestate evidence

All evidence fields are 32-bit words in native big-endian order. Public structures and field order are in `twc_runtime.h` and `twc_import.h`.

| Symbol | Expected size | Meaning |
|---|---:|---|
| `twc_runtime` | 120 bytes | Phase, controls, completed resources, CD statistics, logical payload totals, CPU resource residency |
| `twc_import_evidence` | 156 bytes | Original code fingerprints, total calls, bounded copy totals, latest call contexts and failure detail |
| `twc_resource_records` | 464 bytes | Two 232-byte records, preserving each resource's last verified file/palette/texture information |

Expected automatic title-hold values include runtime magic `0x54575233`, version 3, phase 4, resource ID 2, completion mask 3, resource completions 2, error 0, texture count 4, and zero resident CPU resource bytes. Both resource records should have one completed load, verify mask `0x1f`, two completed original calls, and matching source/VRAM or source/CRAM fingerprints. Global original palette calls and texture calls should each be two; bounded bridge copies should total seven, copying 372,864 bytes (512+56,448+512+315,392). Four CD files should have been read; logical bytes total 373,448. Jo's CD byte counter measures physical 2048-byte sector payloads, so it is distinct from logical file lengths.

`twc_import_evidence.palette_call` and `.texture_call` describe the latest title import, not all historical calls. Each call record has entry, source, arguments 5/6, GBR before/after, SP before/after, SR before/after, and result. The palette routine's return register has no defined meaning; the texture result must be four. Palette/texture call totals and resource records retain proof of the prior logo import.

`report_schema.json` provides machine-readable word offsets and sizes, plus predeclared automatic-run verification criteria. These expected values are not themselves execution evidence.

## Observed integrated execution

`compile_check/compile.json` records successful standalone SH-2 big-endian compilation of the two C files and assembler with zero diagnostics. The disposable object files were removed after the check. The parent project then linked and mastered the disc and ran Mednafen.

On 2026-11-29, `evidence/run02/verified_execution.json` passed the independent checks in `../tools/verify_runtime.py`. The frozen ELF SHA-256 was `ca4469897725fab44affc93077125ee3368426cdcd73123d6367475b0907b2f9`; the autosave SHA-256 was `cf95f793552cf1f147b6b2849a616278a724a8c293f910663828c03b990ab534`. The state contained the title hold at frame 900, four completed original import calls, seven bounded copies, and the complete expected palette/texture bytes. All four live VDP1 texture ranges matched the original title source bytes exactly, and all 512 live CRAM bytes matched its original palette. The active importer code differed from its unchanged source only at the documented dependency literals. The final frame was inspected and shows the complete joined World Cup title.

The run read four CD files, totaling 373,448 logical bytes; Jo reported 438,272 bytes in its sector-based read statistics and 51 read VBLANKs. The CPU resource allocation had been released. The earlier `run01` failed when the shared workspace volume filled during capture; its incomplete recording and failed autosave are not valid execution evidence. No source correction was needed for `run02`.

The independent final-state check can directly inspect the current title VRAM. The preceding logo's texture memory has been replaced, so the logo comparisons in that final state are recorded runtime evidence, supplemented by the visual recording. This distinction is retained in the verifier's evidence scope. Input-driven repeats and the separate original-entry boot probe are evaluated by the parent project; this component does not claim those unobserved results.
