# Native CD loading investigation — verified cartridge data

This is a static audit of the supplied Tecmo World Cup ’98 program and three complete data chips. It establishes a cartridge directory and two native reader contracts. No game patch, game execution, protection decryption, or Saturn CD execution was performed by this audit.

## Reproduce

From the analysis bundle’s parent directory:

```sh
python cd_analysis/catalog_audit.py \
  --rom-dir research_hw/recovered \
  --manifest research_hw/manifest.json \
  --decoder research_hw/dasm/sh2_dasm \
  --output-dir cd_analysis
```

The inputs must be original individual ROM chips. The helper validates size, CRC32 and SHA1 against the pinned manifest before analysis. A missing chip remains absent. A present chip with an incorrect hash aborts analysis. The optional `--segabill-archive` argument selects the supplied auxiliary archive. The helper saves metadata and selected disassembly, never asset blobs.

If the host SH-2 decoder has not been built, its reproducible build is:

```sh
g++ -std=c++17 -O2 -Wall -Wextra -Wno-unused-parameter \
  research_hw/dasm/main.cpp research_hw/dasm/sh_dasm.cpp \
  -o research_hw/dasm/sh2_dasm
```

The decoder source and local shim provenance are in `research_hw/dasm/PROVENANCE.md`. The decoder is a disassembler, not a CPU emulator. Without its binary, catalog generation still works; disassembly is omitted.

The six integration checks passed against the current verified four-chip input. They check hash rejection, directory geometry and sentinel handling, unavailable-byte rejection, protected transaction counts, and actual program opcodes/caller strings:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s cd_analysis -p 'test_*.py' -v
```

## Directory and address domains

The first data chip, after swapping each adjacent byte pair, contains the full directory. This transform follows the pinned MAME `ROM_LOAD16_WORD_SWAP` manifest. The program chip is not swapped.

| Field | Observed value |
|---|---|
| Filesystem signature | 14 bytes: `Run & Shoot   ` |
| Count | BE16 at filesystem `+0x0e`: 235 |
| First record | Filesystem `+0x10` |
| Record format | 12-byte filename, then BE32 start offset |
| Record stride | 16 bytes |
| End of table / first asset start | Filesystem `+0x0ec0` |
| Size field | Absent; both readers subtract consecutive start offsets |
| Protection flag | Absent |
| Last record | Index 234, `DUMMY.DAT`, offset `0x00e520c8` |

There are 234 spans with a provable following boundary. `DUMMY.DAT` has no following table record, so its length is unknown. Its role as a terminal marker is an inference. It must not be exported as a guessed file.

The filesystem base is cartridge-region offset `0x00400000`, cached CPU address `0x02400000`, or uncached CPU address `0x22400000`. Add a directory offset to the appropriate base; they are different address domains. Within a raw data chip, a CPU-order byte at offset `p` comes from raw byte `p XOR 1`.

The verified program load map from `research_hw/boot_analysis.json` is raw program offset `+0x06000000` for the routines discussed here. These runtime addresses derive from the BIOS copy descriptor, not emulator DRC flush addresses.

## Coverage and missing resources

The three verified data chips cover filesystem `[0x00000000, 0x00c00000)`. The final chip `mpr20824.15` is unavailable as a valid complete ROM. The new game archive is the same truncated input; this audit does not use a partial decompression of that chip.

| Category | Number of records |
|---|---:|
| Complete spans, entirely in verified chips | 198 |
| Span crossing into missing chip | 1 |
| Spans entirely within missing chip | 35 |
| Final unsized boundary record | 1 |

`CEL_EN01.DAT` crosses the boundary: filesystem `0x00bf7724..0x00c0358c`, length 48,744 bytes. Only its first 35,036 bytes are verified; 13,708 are missing. The 35 wholly missing spans start at `CEL_EN02.DAT` and include `FBI.DAT`.

`FBI.DAT` is not an abstract future asset: an observed ordinary-reader call at `0x06005236` requests it into `0x00200000`. Its span is filesystem `0x00e406b4..0x00e520c8`, 72,212 bytes, wholly missing. The caller’s place in the complete startup sequence has not been traced, so no claim is made that it executes on every boot.

`catalog.json` includes every record, exact span, per-chip fragments, availability, and a SHA256 for each complete CPU-order span. Those hashes identify on-cartridge bytes; the three known protected spans still contain encrypted data.

## Reader entry points and ABI

| Routine | Runtime entry | Contract observed in code |
|---|---|---|
| Filesystem initialization | `0x06009614` | Compare 14-byte signature; clear byte at `0x0607931c`; write/read back `0x1234` at protection register `0x04fffff8` |
| Filename comparator | `0x06009698` | R4 directory record, R5 requested name; returns zero for match, byte `0xff` for mismatch |
| Ordinary reader | `0x060096bc` | R4 filename, R5 destination; copy complete adjacent-offset span, then wait for DMA completion |
| Protected reader | `0x06009764` | R4 filename, R5 destination; copy clear prefix, then request exact output count from protection stream |
| Transfer helper | `0x0605d2a8` | R4 source, R5 destination, R6 byte count; configure SH-2 DMA channel 0 |
| Transfer completion helper | `0x0605d3cc` | Poll `(CHCR0 & 3) != 1`, then return |

The readers set byte `0x0607931c` to one and do not clear it before returning. Its wider meaning is not established. They preserve R10–R14 and PR using the stack; R8–R9 are not modified by the selected bodies. R4/R5/R6 are not preserved. No useful documented R0 return contract has been established.

Both readers overwrite the caller’s R6. It is not used as the requested transfer length or a checked capacity. The ordinary reader obtains its byte count by subtracting adjacent offsets. Its selected callers include `SG_DRV.DAT` into `0x0028c000` (23,920 bytes, available) and `FBI.DAT` into `0x00200000` (72,212 bytes, missing).

The comparator matches case-sensitive bytes. After each equal byte, it checks the next directory byte for NUL; it stops after at most 12 comparisons. Thus it does not independently require a NUL at the same position in the requested string. Known callers pass exact filenames. The lookup wraps to entry zero after the directory count and keeps searching; there is no not-found return in these bodies.

### Ordinary-reader completion and cache behavior

The helper writes source, destination, count and control to SH-2 on-chip DMA registers at `0xffffff80`, `0xffffff84`, `0xffffff88`, `0xffffff8c`, then enables transfer through `0xffffffb0`. It selects width according to alignment. These are SH-2 DMAC registers, not SCU DMA registers. The ordinary reader tail-calls the completion helper, making its transfer synchronous at return.

The helper also writes `0x10` to `GBR+0xb9`, clears a byte at `0xfffffe71`, and, for destination below `0x20000000`, writes `0x11` to cache-control register `0xfffffe92`. The cache-control bits correspond to purge plus enable in the cited SH7604 source. Those exact writes are observed; the wider meaning of `GBR+0xb9` was not traced. A replacement backend needs an explicit DMA/cache ownership design; silently calling the original cartridge-address transfer after removing the cartridge will not supply data.

## Protected-reader transaction

The protected reader copies the first 12 bytes directly. It treats the third BE32 as a count `N32`, copies `32*N32` more bytes, copies the next BE32 count `N4`, then copies `4*N4` bytes. Its clear prefix therefore has length:

`prefix_bytes = 12 + 32*N32 + 4 + 4*N4`

After the prefix, it computes the protection word address as:

`source_word = (0x00400000 + encrypted_start_fs) / 2`

This is equivalent to the observed mask/add/shift sequence on the uncached cartridge pointer. It then performs the following register transaction:

1. Write byte zero to `0x04fffff1`.
2. Write low 16 bits of the source word to `0x04fffff8`.
3. Write high 16 bits to `0x04fffffa`.
4. Write subkey `0x1212` to `0x04fffffc`.
5. Write byte one to `0x04fffff1`.
6. Read longwords from `0x24fffffc` and store sequentially after the clear prefix.
7. Write byte zero to `0x04fffff1`.

The longword count is **`(next_directory_offset - encrypted_start_fs) >> 2`**. Instructions at `0x06009816..0x0600981e` derive that count; `0x06009834..0x0600983c` consume it. All three known tails are divisible by four. This is direct evidence for the required output length; it is not an assumption that encrypted input length equals decompressed output length. The table has no separate compressed input length.

| Resource | Filesystem span | Clear prefix | Output tail | Source word | Caller / destination |
|---|---|---:|---:|---|---|
| `TECMO.DAT` | `0x00921390..0x0092f224` | 532 | 56,448 | `0x00690ad2` | `0x0600512c` / `0x00200000` |
| `TITLE_S.BIN` | `0x0092f224..0x0097c444` | 544 | 315,392 | `0x00697a22` | `0x060051f4` / `0x00200000` |
| `TITLE_W.BIN` | `0x0097c444..0x009c9664` | 544 | 315,392 | `0x006be332` | `0x060051f4` / `0x00200000` |

Each has N32=16. TECMO has N4=1; both titles have N4=4. TECMO’s caller puts `0x30000` in R6 and title callers put `0x60000`, but these values are overwritten. The title selection reads byte `0x0607652b`: zero selects `TITLE_W.BIN`; nonzero selects `TITLE_S.BIN`. The semantic meaning of that byte was not traced.

All three source spans lie in verified `mpr20823.14`. Only these known call targets are marked protected in the catalog. Other resources remain unclassified; the audit does not assert they are all plain or that other protection interactions do not exist.

### Standalone decoder integration, not yet validation

The local `research_prior/upstream_recomp/native-port/src/native_crypt5881.*` candidate exposes the required source-address setters, subkey setter and 16-bit output method. Its current implementation includes the World Cup-specific bit-buffer boundary condition. A bounded host export experiment is possible with the transaction above and game key `0x05200913`.

The MAME ST-V glue byte-swaps both the input callback word and each output word. With the already byte-pair-swapped CPU-order filesystem image:

- Input callback for protection word address `a`: read **little-endian uint16** at filesystem byte offset `2*a - 0x00400000`.
- Call `set_addr_low`, `set_addr_high`, `set_subkey(0x1212)` in that order.
- Store each `next()` result **little-endian** in the output byte array. Two successive results reproduce one native longword read.
- Copy the clear prefix unchanged and produce exactly the output count observed in the native routine.

The callback must reject unavailable source bytes and record the actual consumed source range. Source words consumed may differ from output words requested. Reading beyond the current directory span should be logged and investigated; the directory is not proof of the internal stream’s compressed length. A successful bounded decode alone does not establish visual correctness or compatibility with real hardware. This audit has not run that decoder.

## Consequences for a MODE/CD backend

A concrete CD implementation can use the complete catalog as the name-to-span map, preserving CPU-order bytes and exact native destination lengths. Ordinary reads must finish filling the destination before returning. Protected reads need the clear prefix plus the correctly decoded stream; simply serving the encrypted on-cartridge span would not reproduce the native reader’s output. A predecoded CD asset avoids needing the protection chip during those known reads, once its output is independently validated.

The initialization contract also needs deliberate replacement because it checks cartridge memory and a protection register before ordinary reading. Buffer allocation, CD sector padding, cache effects, DMA channel ownership, and low-RAM destination writes need verification in the separate native helper probe. This audit does not select patch addresses or claim a bootable game.

## `segabill.zip`

The uploaded `epr-18022.ic2` is exactly 65,536 bytes and matches MAME CRC32 `0ca70f80` / SHA1 `edf5ade72d9fa2f4d5f83f9f89e6cecfadd77f56`. The primary source identifies a Sega VERSUS CITY billboard control board with a Z80, display digits and winner LEDs. It is an external cabinet peripheral ROM and does not replace the missing `mpr20824.15` game chip. Its audit and pinned source blob SHA are saved separately.

## Primary provenance and evidence

- User-supplied chips, hash-gated by `research_hw/manifest.json`; individual hashes also recorded in `catalog.json`.
- Static program evidence: `reader_disassembly.txt`. Its runtime mapping is established in `research_hw/boot_analysis.json`.
- [MAME ST-V manifest](https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/stv.cpp#L2845-L2859), blob `f0995a90e64139c93c03cde1e135cccd91730463`.
- [MAME ST-V protection glue](https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/stv.cpp#L348-L399), same blob: source callback and longword output byte order.
- [MAME SH7604 register map](https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/devices/cpu/sh/sh7604.cpp#L302-L352), blob `7c29e62e54537046831cc8fe9cbb48d0ef5749d5`; cache-control semantics at lines 1404–1414.
- [MAME Sega Billboard](https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/segabill.cpp#L135-L164), blob `e3fc9034ccb5187ec13ceeb3ba2a9e64dd4d7dec`.

The MAME sources above are pinned to commit `dc524e15acfddf13d94455a0c59e7a8ae36ee228`. No large external source excerpts are bundled here.
