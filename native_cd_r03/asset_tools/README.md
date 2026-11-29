# Original protected-resource export for the native CD port

These host tools decode the three original resources requested through the game's protected reader: `TECMO.DAT`, `TITLE_S.BIN`, and `TITLE_W.BIN`. The outputs retain the original clear headers and use the original reader's requested output lengths. They are actual decoded game data, not generated artwork or reconstructed approximations.

## Reproduce

From the project root:

```sh
python native_cd_r03/asset_tools/export_assets.py --all-files
python native_cd_r03/asset_tools/render_previews.py
python native_cd_r03/asset_tools/verify_exports.py
```

The exporter compiles the standalone C++17 decoder when absent or older than its sources. It requires a host C++ compiler and Python 3. The preview renderer additionally uses Pillow. The verification script builds an AddressSanitizer/UndefinedBehaviorSanitizer variant.

Inputs are the four full, hash-verified raw MPR chips under `intake_r02/recovered/`, plus the original-reader audit at `intake_r02/catalog/catalog.json`. No upstream captured firmware or prepared game image is required. No original ROM or earlier R00–R02 artifact is changed.

Outputs are separate under `native_cd_r03/assets/`:

- The three top-level original-format decoded resources, ready for CD packaging.
- `export_manifest.json`, containing identities, layout and actual source-read ranges.
- Raw decoded tail files and decoder read-statistics JSON, for reproducibility.
- `previews/`, with nine original texture planes and title contact/composite images.
- With `--all-files`, `filesystem/` contains all **234 bounded catalog resources**, totaling **15,012,360 bytes**, and a manifest. Only the three established protected resources are replaced by decoded output. The other 231 spans retain their original CPU-order bytes; their protection classification is explicitly unproven. The unsized final `DUMMY.DAT` record is not exported.

## Exact protection contract

The CPU-order filesystem is the concatenation of the four raw data chips after swapping bytes within each 16-bit word. The decoder uses game key `0x05200913` and this sequence for each independently constructed stream:

1. Set the low 16 bits of the source word address.
2. Set the high 16 bits of that address.
3. Set subkey `0x1212`.
4. Call `next()` for the original requested output count, serializing each 16-bit result **little endian**.

The input callback reads **LE16** from CPU-order filesystem offset:

```text
2 * source_word_address - 0x00400000
```

Every callback is checked against the full verified 16 MiB filesystem. A read beyond that window throws an error before accessing memory. The exporter records all read counts, the minimum and maximum source offsets, non-sequential reads, and reads outside the selected directory span. A directory-span crossing is reported separately from a full-ROM violation, because requested output length must not be mistaken for compressed source consumption.

The clear-prefix rule is exactly:

```text
12 + 32*N32 + 4 + 4*N4
```

The native requested tail length is `(next_directory_offset - encrypted_start_fs) & ~3`. All three observed tails are already multiples of four. Header sizes, source addresses, output lengths, and clear-prefix hashes are checked against the original-reader audit before decoding.

## Observed decode results

| Resource | Clear bytes | Decoded tail bytes | Source word | Encrypted bytes actually read | Source filesystem range, half-open |
|---|---:|---:|---|---:|---|
| `TECMO.DAT` | 532 | 56,448 | `0x00690ad2` | 15,206 | `[0x009215a4, 0x0092510a)` |
| `TITLE_S.BIN` | 544 | 315,392 | `0x00697a22` | 192,870 | `[0x0092f444, 0x0095e5aa)` |
| `TITLE_W.BIN` | 544 | 315,392 | `0x006be332` | 223,472 | `[0x0097c664, 0x009b2f54)` |

All reads were sequential and remained within their respective directory spans. The different input and output byte counts are measured facts; no assumption that they must match is used.

| Complete output | Bytes | FNV-1a-32 | CRC-32 | SHA-256 |
|---|---:|---|---|---|
| `TECMO.DAT` | 56,980 | `5797cf22` | `b117ec53` | `7eca2de9aaf565ff4e12af7a91c1256b2dc412e0e4dfdc76c0694edbec07d573` |
| `TITLE_S.BIN` | 315,936 | `0d8500c6` | `5b5062ec` | `f5133c2924769c6f332ffc544b643226753ea31def80e81a159bf2d706e6d67b` |
| `TITLE_W.BIN` | 315,936 | `70595bdd` | `972e8359` | `50c6d826b67a964ecc345cef8cdf9f299aba995de3c216461249a112c2396920` |

FNV is provided for the native CD runtime's accidental-corruption check. The host export gates use complete ROM CRC/SHA-1 and record SHA-256.

## Resource format and native integration

The clear 32-byte records are **palette banks**, not draw commands. Inspection of the original importer at `0x06009ce0` confirms copying `N32 * 32` bytes to CRAM at `0x25f00000 + bank * 32`. All three resources have `N32 = 16`, giving a shared **256-entry BE16 RGB555 palette** at offset 12, occupying 512 bytes. Red is in bits 0–4, green in 5–9, blue in 10–14; the original high bits are preserved in the exported resources.

At offset 524 is a BE32 texture count. Each following four-byte descriptor contains:

| Field | Type |
|---|---|
| Width | BE16 |
| Height | U8 |
| Pixel mode | U8 |

The original importer at `0x06009d84` calculates byte count as `(width * height * 2) >> (mode - 1)`. The observed mode is 2, which means one byte per pixel. Pixel planes are contiguous, row-major indexed pixels using the resource palette.

| Resource | Descriptor bytes | Texture count | Geometry | First pixel offset |
|---|---|---:|---|---:|
| `TECMO.DAT` | `01 f8 70 02` | 1 | 504 × 112 | 532 |
| Both title resources | `01 60 e0 02`, repeated four times | 4 | 352 × 224 each | 544 |

The title planes visually form quadrants of a single **704 × 448** artwork, in descriptor order top-left, top-right, bottom-left, bottom-right. The unlabelled assembled previews preserve all original pixels. This visual reconstruction establishes continuous artwork, but does not by itself establish the original runtime's display mode or scaling. The four images are not treated as animation frames.

For the native CD runtime, retain original descriptor sizes, validate the whole-file identity, upload the original palette and indexed planes, and apply the chosen screen transform separately. In particular, a 352 × 224 output can display the title as four 176 × 112 scaled quadrants. That is an explicit display choice, not a claim about the original game's video mode.

## Validation and limits

The exporter ran twice with identical complete output hashes. A separately compiled ASan/UBSan decoder then reproduced every decoded-tail hash and every source-read statistic. The seven verification groups also reject an out-of-ROM callback before any read/output, detect a deliberately narrowed directory span, reject a full-size wrong chip, and reject malformed resource headers.

**Observed result: 7 verification groups passed, 0 failed.** LeakSanitizer could not operate under the workspace's ptrace process harness and was disabled specifically for that check; address and undefined-behavior instrumentation remained active.

Visual inspection of all three contact previews showed the recognizable original red/white TECMO logo, World Cup '98 title, and World Soccer '98 title with correct continuous imagery and readable text. This is strong structural and visual validation of the byte order and resource interpretation. It is not an original-ST-V hardware capture comparison or a complete game boot.

## Decoder provenance and licenses

`vendor/native_crypt5881.cpp` and `.hpp` are unmodified copies from [mapacheopi-blip/tecmo-world-cup-recomp-98](https://github.com/mapacheopi-blip/tecmo-world-cup-recomp-98/tree/317383cfd3efc4e1f094748629948fe392bafbf8), pinned at commit `317383cfd3efc4e1f094748629948fe392bafbf8`. That standalone adaptation derives from official MAME tag `mame0289`:

- [315-5881 implementation](https://github.com/mamedev/mame/blob/mame0289/src/mame/sega/315-5881_crypt.cpp)
- [315-5881 header](https://github.com/mamedev/mame/blob/mame0289/src/mame/sega/315-5881_crypt.h)
- [Pinned ST-V protection glue](https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/stv.cpp#L348-L399)

The decoder's BSD-3-Clause copyright headers, `vendor/LICENSE.txt`, and `vendor/NOTICE.md` are preserved. The upstream MIT license and scope notice are also retained. The vendor notice's original relative `src/` and `references/` descriptions refer to the source project's layout; the unchanged decoder sources are now directly in `vendor/`.

The original game resources and artwork retain their owners' rights. The software licenses do not relicense those assets. No game data is embedded in the tool sources.
