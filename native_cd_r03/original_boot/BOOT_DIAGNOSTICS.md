# Visible boot diagnostics

The diagnostic records the last launcher operation directly in the existing
Jo Engine text map. It is intended to localize a Saturn that remains on the
launcher: photograph the complete screen, including `STAGE`, `FLAGS`, `ERR`,
`RESET`, the seven BIOS words, and `FRAMES`.

All numbers on the diagnostic panel are **hexadecimal**. A stage is written
**before** its operation, so a stage remaining on screen means that operation
was entered; it does not prove completion. `FRAMES 00000078` means that the
existing 120-callback delay ended. Neither `ERR 00000000` nor `RESET 00000000`
proves a successful boot.

## Stages

| STAGE | Operation entered |
| --- | --- |
| `00000001` | SDK initialization returned; observe BIOS words |
| `00000002` | Wait for the existing 120 launcher callbacks |
| `00000010` | Check low-RAM boundary and initialize the existing loader report |
| `00000020` / `30` / `40` | Open KERNEL / PROGRAM / TRANSFER with Jo FS |
| `00000021` / `31` / `41` | Read the exact payload length |
| `00000022` / `32` / `42` | Close the opened payload, including the size-mismatch path |
| `00000023` / `33` / `43` | Verify the loaded payload FNV |
| `00000024` | Install KERNEL and verify its copy and preserved BIOS region |
| `00000050` | Enter takeover |
| `00000051` | Wait for the current SMPC operation |
| `00000052` | Break an INTBACK continuation, if one exists |
| `00000053` | Request and verify slave CPU off |
| `00000054` | Settle VDP1 drawing/framebuffer changes |
| `00000055` | Drain SCU DMA |
| `00000056` | Drain and disable SH-2 DMA |
| `00000057` | Enter the unchanged TRANSFER trampoline |

The payload filename accompanies its stage. The panel uses direct stores during
the callback, so an unfinished Jo FS call does not need to return or present a
new Jo frame before its entry stage becomes visible.

`57` alone does not distinguish the trampoline, transient kernel boot, original
startup, or a later halt before video setup. A known early reset failure adds
its raw code to the `RESET` field. There is no general game-time trap renderer.

The panel appears only **after** `jo_core_init` returns. A literal Jo Engine
error/splash without this panel remains an SDK-initialization observation, not
a diagnosed KERNEL/PROGRAM/TRANSFER load failure. Retain the exact SDK message
in the photograph; this change does not instrument inside SDK initialization.

## Errors and takeover progress

`ERR` preserves the existing loader and takeover codes. Loader failures remain
on the original `LOAD FAILED` path; takeover failures still record the original
RAM report and stop. No error is converted into success.

| ERR | Existing failure |
| --- | --- |
| `00000001` | Unexpected Jo low-RAM boundary |
| `00000041`..`44` | KERNEL open / size / read-length / FNV failure |
| `00000045` | Installed KERNEL or preserved BIOS checksum mismatch |
| `00000021`..`24` | PROGRAM open / size / read-length / FNV failure |
| `00000031`..`34` | TRANSFER open / size / read-length / FNV failure |
| `00000010`, `17` | SMPC idle / INTBACK-break timeout |
| `00000011`, `12` | Slave-off timeout / unexpected response |
| `00000018`, `19` | VDP1 settlement wait failed |
| `00000013` | SCU DMA did not become idle |
| `00000014`, `15` | SH-2 DMA channel 0 / 1 did not become idle |
| `00000016` | TRANSFER unexpectedly returned |

`FLAGS` mirrors the existing report word at `0x002fe01c`: bit `01` marks CPU
interrupt masking, `02` the slave-off acknowledgement, `04` VDP1 settlement,
`08` SCU DMA idle, and `30` the completed SH-2 DMA shutdown. The final takeover
value is `0000003F`. A partial value records only completed steps.

The resident renderer writes `RESET` only when `reset_calls == 1` and the
returned error is one of these three values:

| RESET | Existing reset failure before VDP2 display disable |
| --- | --- |
| `00062801` | A required ROM vector or live BIOS API pointer differs |
| `00062802` | SMPC sound-off failed |
| `00062803` | VBlank wait before disabling VDP2 timed out |

The original kernel report and terminal stop still execute. Later resets and
unrelated errors never use this display path, because game video setup may have
reused the font/map.

## BIOS observations

These are actual words read after SDK initialization, before any payload load.
They are observations only: they do not skip, weaken, or move the existing
resident reset guard. They describe the preflight instant, not a second snapshot
taken at the guard; a subsequent overwrite can still make the guard fail.

| Display label | Uncached read address | Value required by existing reset guard |
| --- | --- | --- |
| `ROM00` | `20000000` | `20000200` |
| `ROM04` | `20000004` | `06002000` |
| `ROM600` | `20000600` | `0600094A` |
| `A00` | `20000A00` | `0600094A` |
| `API280` | `26000280` | `06000810` |
| `300` | `26000300` | `06000794` |
| `API340` | `26000340` | `060007B0` |

## Fixed display contract

`boot_status.h` uses the supplied Jo Engine 2026.7 NBG0 console unchanged:

- Map: `0x25e76000..0x25e78000`, 64 by 64 one-word cells, 128-byte row stride.
- Font: `0x25e60000..0x25e62000`, 256 cells, 8 by 8 pixels at 4 bits per pixel.
- Character mode: `PNCN0 = 0xc00c`, 12-bit character number, one-word pattern
  name, bank bits supplied by PNCN0; the map cell itself is the ASCII value.
- Palette zero, existing white glyph color 1. No palette, display-register,
  font, scroll, interrupt, DMA, or filesystem initialization is performed.
- Diagnostic rows 16..25; dynamic stage text is bounded to columns 16..37.
  Numeric fields write exactly eight volatile 16-bit cells.

`main.c` checks the SDK font/map offset and font-size macros at compile time.
Static panel labels are printed before `jo_core_run`, when the supplied SDK
writes them immediately. Dynamic fields bypass the frame text queue. The
original startup clears HWRAM and VDP1 but preserves these VDP2 assets until its
first reset; the three guarded errors return before that reset disables VDP2.
This is a deliberately narrow contract, not a portable console implementation.

## Verification boundary

Run this command from the repository root:

```sh
python3 -m unittest discover -s native_cd_r03/original_boot/tests -p test_boot_status.py -v
```

The host C harness executes the real header helpers: full eight-digit output including leading zeros, neighbor
sentinels, bounded/padded labels, all three allowed reset errors, and no writes
for later resets or unrelated results. These checks do not validate VDP2 output.

The isolated SH-2 comparison with the current full-timing profile adds **64
bytes** to `reset_service` (60 to 124 bytes) with unchanged kernel-object BSS
(896 bytes). The final combined link/map remains the authority for the resident
reservation; no memory boundary or TRANSFER layout is enlarged here.

For a visible negative control, use a separately identified fixture build that
changes one expected BIOS word in the reset guard so it returns `62801`. Keep
that source mutation, generated payloads, and disc distinct from the release
candidate. A photograph/screenshot should show `RESET 00062801`, and the saved
kernel report should still contain the same error and terminal phase. The
production source has no fault-injection switch. Normal-boot and forced-failure
emulator checks, and any actual Saturn observation, must be reported separately
from these host/compile checks.
