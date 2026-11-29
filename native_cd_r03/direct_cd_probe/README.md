# R03 standalone CD reader probe

This is a separate Saturn CD project. The successful `../runtime` baseline is unchanged. The probe first uses that runtime to import and show the original logo and World Cup title, then transfers ownership of the CD selector to the standalone backend and reads the complete title file again. It tests native CD transport and ISO9660 lookup before an original-program handoff; it does not enter the original game loop.

## Build and run

From the workspace root:

```sh
python3 cd_environment/build_project.py native_cd_r03/direct_cd_probe
```

The result is `game.cue` with its single `game.bin` MODE1/2352 data track. The shared SDK object files are protected by the build wrapper's lock. This project's executable sources, copied backend, CD assets, and makefile are isolated from the baseline.

The automatic logo/title sequence is unchanged. After the title has held for 30 game callbacks, the probe runs once. It calls `twc_cd_init()`, then `twc_cd_find_root("TITLE_W.BIN", &file)`, accepts only the exact expected 315,936-byte length, allocates one bounded buffer, and calls `twc_cd_read_bytes()` for the whole file. It checks FNV-1a32 `0x70595bdd`, checks four guard words, releases the buffer, records the backend status, and keeps displaying the original title. The HUD displays standalone CD `PASS` or `FAIL`.

`B` toggles diagnostic text. `START` returns to the Saturn CD player. This variant has no `A` resource reload: there are no application Jo filesystem calls after native selector takeover. Jo remains responsible for the already loaded display, input, and temporary buffer allocation. The standalone backend itself does not depend on Jo, the BIOS, a runtime allocator, an interrupt callback, or libc. The normal authenticated Saturn boot precedes its use.

## Buffer and evidence

The allocation is 315,952 bytes: eight guard bytes, 315,936 payload bytes, and eight trailing guard bytes. The payload is aligned to four bytes. Its capacity passed to the backend is exactly 315,936, so even the first byte after the payload must remain untouched; no NUL terminator is requested. Guard values are:

| Position | Word |
|---|---|
| Before payload, first | `0x74637733` |
| Before payload, second | `0xa5c35a3c` |
| After payload, first | `0xa5c35a3c` |
| After payload, second | `0x74637733` |

The named `twc_cd_smoke` symbol is a fixed 176-byte structure: thirty native big-endian 32-bit words followed by the backend's fourteen-word report. Its exact fields are in `twc_cd_smoke.h`; `cd_smoke_schema.json` supplies offsets and predeclared pass criteria. In the initial linked image, `_twc_cd_smoke` is at `0x0600f410`. Resolve the symbol again if the executable is rebuilt.

The report retains allocation and payload addresses after freeing the buffer, along with the observed fingerprint and guard values. Those addresses are historical evidence, not live allocations. The current display still uses the independently verified palette and textures already in VDP memory. The SDK's four-file statistics are snapshotted at takeover and are not incremented by native reads. Backend `fifo_bytes` counts actual completed FIFO reads, whereas `bytes_copied` counts logical bytes copied; ISO metadata and the final partial sector make those totals different.

`started_frame` and `finished_frame` identify the single synchronous game callback. They are not an elapsed VBLANK measurement. Backend command/sector/batch counters record the actual I/O operations. A failed read can have written earlier successful chunks; the error and guards must be checked before interpreting the fingerprint.

## Provenance and checks

The original resource importer sources and blobs, resource files, and runtime evidence structures were copied unchanged from the successful baseline. Only the copied `main.c` and `makefile` differ; `twc_cd_smoke.c/.h` are new. `source_inputs.json` records the original copied file hashes. The standalone backend C and headers are copied unchanged from `../asset_tools/cd_backend`; its upstream MIT license is retained in `backend/upstream/LICENSE`.

`build_report.json` records a successful real SH-2 build with zero warnings. Initial image fingerprints:

| Artifact | SHA-256 |
|---|---|
| ELF | `84ccf06e1cfeee797ea73574845e6d55c9074daf64df49916f8e6d6a6ef3dcff` |
| BIN | `4ce34de6eb42e45e5632081468ad4f890c9ab4ec49d91fe25bb679461e9c5fa4` |
| ISO | `a6e071beb6d02e0ed47b200ee1fb44d65d2bb5a60bf2be22112db3836bb98c82` |

`disc_verification.json` passed all 385 data sectors' payload, EDC, ECC, IP, file-content, and static link-memory checks. These are build checks, not a claim of native transport success. The parent project runs the image and performs an independent savestate check. The existing `../tools/verify_runtime.py` can still check the original imports and current title VRAM against this project's ELF; the additional smoke structure must be checked separately.
