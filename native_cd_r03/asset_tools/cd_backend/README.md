# Freestanding Saturn CD reader

This component provides direct, synchronous CD-block reads with no Jo Engine, allocator, BIOS function call, SAROO MCU/FPGA, or target-libc dependency. It adapts the MIT-licensed [`runtime/cd_io.c`](https://github.com/romjapan/saroo-stv/blob/511b601aa40937c49671a27eb7eef3ab28e96ab7/runtime/cd_io.c) and header from commit `511b601aa40937c49671a27eb7eef3ab28e96ab7`. The source copies and original license are retained under `upstream/`.

## Integration

Compile `twc_cd_reader.c` and `twc_cd_hw.c`, and include `twc_cd.h`:

```c
TwcCdFile file;
if (twc_cd_init() == 0 && twc_cd_find_root("TECMO.DAT", &file) == 0) {
    int result = twc_cd_read_bytes(file.lba, file.size, destination, capacity);
    /* result == 0: exact file bytes copied; inspect twc_cd_status on failure. */
}
```

The CD must already be ready/authenticated by the ordinary Saturn disc boot. This backend takes exclusive ownership of the selector/transfer path. Call it after the last SDK CD read; do not issue SDK/background CD commands concurrently or reuse their assumed selector state afterward.

The source uses one linker-owned, four-byte-aligned 2048-byte scratch buffer. This replaces the upstream diagnostic's hardcoded `0x20200000` scratch, which would alias the game's ordinary `0x00200000` asset destination. The component is synchronous and non-reentrant; use it from the master CPU.

`twc_cd_read_at()` supports subranges. `twc_cd_read_bytes()` copies exactly the specified file length, without adding a NUL or writing sector padding. Zero-length transfers perform no hardware I/O. Capacity, file-range, LBA-range, destination-address overflow and direct scratch-overlap checks occur before the first transfer. The caller must provide actual writable RAM and preserve the component's entire code/data region, including uncached aliases; this is not a general memory-map validator.

An I/O error can occur after earlier chunks have been copied. Treat a nonzero result as a failed resource load. `bytes_copied` counts fully successful logical chunks, while `fifo_bytes` counts completed FIFO reads even if the final transfer-end command later fails.

## Root directory lookup

`twc_cd_find_root()` reads the ISO9660 primary volume descriptor at LBA16 and scans its root-directory extent using the same 2048-byte buffer. It accepts a case-sensitive game filename of up to12 bytes and matches ordinary ISO `;1` names or unsuffixed names. It checks little/big-endian extent/size agreement, record bounds, and a root-directory size limit of64KiB.

Directories, extended-attribute extents, interleaved files and multi-extent files are rejected. No recursive directories, Joliet or Rock Ridge interpretation is provided. A missing name returns a bounded error instead of looping indefinitely.

`twc_cd_find()` optionally searches a caller-owned table of at most234 entries, each20 bytes. No such table is embedded or required; the root parser avoids its4680-byte resident cost.

## CD and video dependencies

The command sequence is retained from the pinned source:

- HIRQ at `0x25890008`; command registers at `0x25890018`, `1c`, `20`, `24`.
- FIFO at `0x25818000`, read as aligned32-bit words.
- Initialization command words: `0x3000`, `0x4400`, `0x4603` with second word `0x00ff`, and `0x6000`.
- Per batch: `0x4800`, play with `0x1080 | FAD_high`, repeated `0x5100` sector-count queries, `0x6300` transfer, then `0x0600` transfer end.
- `FAD = ISO LBA +150`; at most32 sectors per batch.
- CMOK, DRDY, ESEL and EHST are explicitly polled. Sector-count polling is paced and capped.

Command pacing reads VDP2 TVMD/TVSTAT. With display enabled, it waits for the next VBlank edge. With display disabled, the inherited implementation waits313 HBlank periods and accepts only TVMD horizontal-mode bits0/1. Unsupported display-off modes return `0x903`; HBlank/VBlank wait failures use `0x901..0x905`. Wait limits are loop-iteration limits, not a calibrated time guarantee.

No interrupt handler is required by this implementation, but the VDP2 scan timing must be running. Actual CD command timing and coexistence with the surrounding program require a runtime test; host tests cannot establish them.

## Status

`twc_cd_status` records the error code, last LBA/command, HIRQ/response snapshots, commands written, FIFO sectors/bytes, completed batches, successfully copied logical bytes, display-off pacing count, read-call count and last requested capacity/size.

Frontend errors are named in `twc_cd.h` (`0xa00..0xa05`, `0xc00..0xc04`). Hardware errors preserve the upstream command-stage encoding: `0x10000 | command` through `0x50000 | command`, sector-count mismatches `0x62000/0x64000 | count`, and transfer waits `0x70000/0x80000`.

## Build and footprint

The component compiled and linked with the supplied SH-2 GCC8.2.0 using:

```text
-m2 -mb -Os -std=c99 -ffreestanding -fno-builtin -fno-common
-fno-tree-loop-distribute-patterns -fno-unwind-tables
-fno-asynchronous-unwind-tables -Wall -Wextra -Werror -nostdlib
```

The standalone ELF is big-endian SH-2 and has no undefined symbols or remaining relocations. `footprint.ld` is a **candidate-address size check only**, beginning at `0x06000d00`:

| Section | Bytes | Range |
|---|---:|---|
| Text and constants | 2364 | `[0x06000d00,0x0600163c)` |
| BSS | 2106 | `[0x0600163c,0x06001e76)` |
| Aligned component reservation | **4472** | `[0x06000d00,0x06001e78)` |

That leaves8584 bytes before `0x06004000`. BSS includes the2048-byte scratch,56-byte status, and2-byte command result. The linker file does not establish that the candidate memory is free or install the component there. The linked code has address-specific references to its state; moving a linked binary requires relinking. Stack space and the remaining BIOS/game services require a separate memory plan.

## Verification

`test_cd_reader.c` exercises the production reader/parser with a bounded host sector provider. It covers exact final-byte handling, unaligned reads,32-sector batching, range/capacity/overflow rejection before I/O, scratch overlap, transport errors, root-sector padding,12-byte names, case sensitivity, missing files, malformed records and unsupported layouts.

Observed result: **24 checks,0 failures**. Compile and run from this directory:

```sh
cc -std=c99 -O2 -Wall -Wextra -Werror test_cd_reader.c twc_cd_reader.c -o build/test_cd_reader
build/test_cd_reader
```

This verifies byte-copy and ISO logic, not hardware command behavior. The parent task owns the actual CD smoke test and any later resident relocation or original-game ABI bridge. No replacement of the original game's R4/R5/R6 reader ABI is installed by these sources.
