# Saturn CD/MODE v9.3 boot error 00000022

The reported `CODE 00000022`, `STAGE 00000032`, and `FLAGS 00000000` reach the successful `jo_fs_open` branch for the bootstrap program and then fail its exact logical-size check. The preceding kernel load and installation checks have returned successfully. The loader has yet to read or hash the decoded program, to load TRANSFER, or to set takeover flags. This isolates the failure stage. The physical mechanism remains unproven.

## Exact disc and executable

| Frozen image | Bootstrap entry | ISO bytes | First eight content bytes |
| --- | --- | ---: | --- |
| v9.3 AE CD/MODE `cad7f87c6b5b7abaa1ac6e604b328d482ed09e2851d5768b66a44a6a0e65f247` | `BOOTPG.BIN;1`, LBA 166, FAD 316 | 405,764 | `4a4f4c5a 000f8000` |
| v9.2 V CD/MODE `e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d` | `PROGRAM.BIN;1`, LBA 1883, FAD 2033 | 1,015,808 | `4f22d50e d60e3562` |

Read-only checks confirmed each retained BIN SHA-256 and confirmed that the header bytes are identical in the 2048-byte ISO payload, the corresponding 2352-byte BIN sector at offset 16, and the staged file. AE's generated header requires program size `0x000f8000` (1,015,808) and FNV `0xb1453e31`. The `BOOTPG.BIN` logical size agrees. AE's normal read-only disc audit records its successful full decode and source identity.

The main image's `_load_exact` starts at `0x06009fe8` in the exact AE ELF (SHA-256 `1b4b2ff8bdaae9f30089f461f73df2ac723dce4a480ff5281e6f696733e34545`). Before the program open it writes `0x8000` to Jo's temporary buffer-size setting at `0x0600a7b4`. The inlined `jo_fs_open_id` first copies the directory extent size at `0x0600a0fa`. The sector-read call is at `0x0600a130` and byte reads of the returned header begin at `0x0600a140`. The comparison with `0x4a4f4c5a` is at `0x0600a15e`. The four logical-size bytes are loaded at `0x0600a740` through `0x0600a754` and stored at `0x0600a75e`. The size comparison is at `0x0600a20a`, after the global Jo setting's restoration. This sequence rules out reading the header before the sector-read call in this exact executable.

## What the actual open result can distinguish

Pinned Jo Engine `jo_engine/fs.c` sets `file.size` to the ISO directory size. It reads the first buffer synchronously and returns a raw file if the first word differs from `JOLZ`. It allocates a decoder and sets `file.size` from the big-endian word at bytes 4–7 if magic matches. Initial data read failure or failure to allocate either buffer returns false and maps to launcher code `0x21`. A short logical read after the size check maps to `0x23`, and a full read with an FNV mismatch maps to `0x24`.

| Diagnostic observation | What it establishes |
| --- | --- |
| `SIZE 00063104` and `HEADER` differs from `4A4F4C5A` | With AE's correct directory metadata, Jo took the raw-file branch after seeing non-JOLZ bytes. |
| `HEADER 4A4F4C5A`, `WORD1` differs from `000F8000`, and `SIZE` matches `WORD1` | Jo recognized the header and obtained an unexpected logical size. |
| Another `SIZE` with `HEADER` differing from `4A4F4C5A` | Inspect the actual directory record/lookup and returned sector for the device. Jo did not derive `SIZE` from the second word. |
| Correct `HEADER`, `WORD1`, and `SIZE`, followed by `0x22` | The observation and expected operands contradict the checked code path and require a matched build receipt plus additional capture. |

Only the physical CODE/STAGE/FLAGS are presently known. Incorrect data returned by the first-buffer read, device-specific seek/read timing, incorrect metadata, or another data-path issue remain distinct possibilities.

## DMA and staging

The exact AE launcher invokes its SDK CD `GET_THEN_DELETE` path. The aligned DMA branch waits for transfer completion at `0x06006840..0x06006848` and calls the destination-cache purge at `0x0600684e`. The purge invalidates touched 16-byte lines for transfers below 4 KiB and uses the SH-2 CCR whole-cache purge for larger transfers. It purges before starting DMA as well. A missing post-DMA purge is therefore unsupported for this binary. The later launcher-wide purge is separate and runs after program verification.

The SDK would need the 32 KiB allocation plus its allocator header. The fixed AE heap at `0x0600f940..0x06017940` is exactly 32 KiB and the next free zone at `0x06019470..0x0601c000` is smaller. The requested buffer goes to the free HWRAM zone beginning at `0x06029690`. The loader's kernel staging `0x00280000` is in LWRAM, and the verified early kernel install is below `0x06004000`. No mapped region overlaps the open buffer. The later raw program staging range intentionally overlaps kernel staging only after the open and size gate. Jo's 32 KiB request can be split into several transport batches according to available sectors.

AE requests a backward seek from KERNEL at LBA 1131 to BOOTPG at LBA 166. The v9.2 V path requests a forward seek from KERNEL at LBA 932 to PROGRAM at LBA 1883. The position and direction changes are measurable differences, alongside batch size, allocation zone and JOLZ recognition. They are not established physical causes. The reported LOADING flicker is a separate observation and does not resolve them.

## Recovery choice and validation

Select raw `PROGRAM.BIN` for the next CD/MODE candidate, using Jo's ordinary first-buffer size and independently retaining the lossless native asset optimizations. This removes dependence on JOLZ header recognition to obtain the bootstrap program length and removes the 16-sector bootstrap-open override. Raw streaming still uses the SDK's transport, including aligned DMA for later full sectors. Keep the same exact length and FNV checks, and capture the outcome on the affected Saturn/MODE for the exact distributed BIN/CUE. A successful emulator boot would establish software behavior for that image.

For a focused diagnosis, record observed size, expected size and both first-buffer words before close. On a subsequent physical JOLZ test, a one-sector opening isolates the buffering/materialization change more directly than the raw recovery does, while the successful raw recovery alone would not prove a specific JOLZ failure mechanism. A forced bad first word in a controlled software image can test the error branch without reproducing the physical fault. Existing AE Mednafen evidence used Data only. Mednafen's explicit `-ss.dbg_cem full` setting can add cache-mode coverage, but still uses an emulated CD controller. This review did not start or build either target.

The v9.4 diagnostic source captures these words after a successful open and before close, with a pointer, buffer-size and short-file guard. The offsets `0xa0..0xac` are unused by the existing boot-report fields. All panel text stays within the 320 × 224 rectangle. `WORD1` displays the second word, which has size semantics when `HEADER` is `JOLZ`.
