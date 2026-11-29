# File lookup review: title to team selector

## Finding

The smallest useful lookup change measured here is an array of eight relative root-sector hints indexed by `(name[0] ^ name[1]) & 7`. It adds **28 resident bytes**, including four BSS bytes, and fits the unchanged kernel reservation with **12 bytes left**. It does not cache root contents or file extents. Every lookup still validates fresh ISO directory records and finds the exact name. No original game RAM range is borrowed.

The clean transition has **32 directory batches and 40 payload batches** at the original cap of 32 sectors. The new hints reduce directory batches to 20. Hints alone predict 72 → 60 batches. Combined with cap 96 they predict 72 → 46 batches, a **36.1% reduction in transaction count**. These are deterministic host counts, not measured Saturn or MODE timings. The protocol/batch agent owns the CD-block change and the emulator owner measures timing.

## Evidence and identity

- Source checkout at task start: `b41a8fb0fd2452af26d38d7762b091bd742d9044`.
- Frozen executed B BIN: `fabd1bc77da8c3883618a3815b25e87b80a7ba3e4cbb460dfb060f3df2ed8608`.
- Frozen B kernel: 9,168 initialized bytes; SHA-256 `1be4fc0dd3259211d282c57aecefce9625766e2dace8bb02ebb42b9cad01170c`; end `0x06003cd8`; 40 bytes left.
- The isolated baseline relink matches that kernel hash exactly. This task ran no full shared SDK build or emulator.
- The clean source traces supplied by the emulator owner are `/tmp/tecmo-title-select/fresh_title35_live.jsonl` and `/tmp/tecmo-title-select/title_to_selector_b20_live.jsonl`. The latter 20-second branch initially hit a receipt heuristic. Its live trace is provisional observational input until that owner closes the shorter valid chain.
- `iso_replay.json` records actual C replay through the frozen B ISO, with source byte comparisons and exact-range guards. The baseline reproduces the observed counters exactly.

## Disc layout and file adapters

B's root is at **LBA 23**, occupies **12,288 bytes**, and spans **six sectors**. Directory-record counts are 44 / 44 / 43 / 44 / 43 / 25, including dot and dotdot. There are 241 files: 234 assets plus seven boot/support files. Root sectors group alphabetically: sector 0 ends at `CEL_EN18`, sector 1 at `MOJI31`, sector 2 at `REPLAY26`, sector 3 at `TEXHM17`, sector 4 at `TEX_EN13`, and sector 5 at `T_FLAG18`. PyCdlib also places payloads in deterministic name order after `0.BIN`. Each lookup freshly reads directory sectors into the resident 2 KiB scratch buffer.

`read_file` resolves each resource with `twc_cd_find_root`, checks destination capacity, copies the exact file size, computes its FNV, and completes the checked RTC observation. The ACCT/CAPA adapters independently resolve `PROGRAM.BIN`, verify the full program-file size, read their fixed span into `0x00200000`, verify its FNV, and call the original decoder. Initial CAPA reads 32,768 bytes at PROGRAM offset `0xbc000` before the first ordinary resource. The hint change preserves these checks and lifetimes.

Only **three of 234 native resources** have sector-multiple file lengths: `MSG_VS.DAT`, `REPLAY20.DAT`, and `REPLAY36.DAT`. `PROGRAM.BIN` is also aligned, but is a boot/support file. **All 11 transition assets have partial-sector tails.** A persistent scratch-content cache would therefore be invalid after every transition file. The exact-copy contract forbids writing a rounded-up last sector beyond the requested file merely to preserve scratch contents.

## Clean transition accounting

The completed title state is `TITLE_W.BIN`, sequence 6. The transition ends at `POL_CUP.DAT`, sequence 17. The 18 actual reader loads replayed here comprise one CAPA span, six initial assets, and 11 transition assets. The baseline transition matches **1,509,120 copied bytes, 776 FIFO sectors, and 72 hardware batches**: 744 payload sectors plus 32 directory sectors. There is no additional table load in this transition.

| File | Bytes | Payload LBA | Relative root sector | B directory batches | Family-hint directory batches | B payload batches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| MSG_OUT.DAT | 12,640 | 2062 | 2 | 4 | 2 | 2 |
| SG_DRV.DAT | 23,920 | 5238 | 3 | 2 | 1 | 2 |
| SE_06.BIN | 418,364 | 4811 | 3 | 1 | 2 | 8 |
| SE_06.SEQ | 688 | 5016 | 3 | 1 | 1 | 1 |
| CEL_OUT.DAT | 82,140 | 771 | 1 | 5 | 5 | 3 |
| TEXGM.DAT | 281,216 | 5412 | 3 | 3 | 1 | 6 |
| TEXTM0.DAT | 55,668 | 6108 | 4 | 2 | 2 | 2 |
| TEXTM15.DAT | 55,668 | 6304 | 4 | 1 | 1 | 2 |
| MOTION.DAT | 547,512 | 1716 | 2 | 5 | 1 | 10 |
| CUP_CEL.DAT | 25,392 | 953 | 1 | 6 | 1 | 2 |
| POL_CUP.DAT | 5,912 | 2105 | 2 | 2 | 3 | 2 |

The source trace places `SE_00.SEQ` and `SE_06.SEQ` at addresses aligned to two bytes but not four. The replay preserves that alignment. This affects the byte-copy path, though `SE_06.SEQ` consumes only one sector.

The older `boot60` → `selector21` interval is not a clean title baseline. `boot60` was inside `MOJI24.BIN`, sequence 26, with 25 completed reads. It reaches 41 completions after only 15 newly started ordinary calls. Its delta is 96 batches, 884 FIFO sectors, and 1,694,716 copied bytes; this must not be described as 16 new title-screen file loads.

## Tradeoffs and footprint

| Reader/cap | Resident growth | Free bytes | Native boot-to-title batches | Transition batches | Transition directory batches |
| --- | ---: | ---: | ---: | ---: | ---: |
| baseline,cap32 | 0 | 40 | 44 | 72 | 32 |
| byte4,cap32 | 12 | 28 | 45 | 68 | 28 |
| byte8,cap32 | 20 | 20 | 47 | 64 | 24 |
| byte8_xor,cap32 | 28 | 12 | 53 | 60 | 20 |
| baseline,cap96 | 0 | 40 | 35 | 58 | 32 |
| byte8_xor,cap96 | 28 | 12 | 44 | 46 | 20 |

Hints begin cold. Relative to cap 96 alone, `byte8_xor` adds **nine boot directory batches** and saves **12 transition directory batches**. Across native initialization through selector, it saves three batches beyond cap 96 alone. Relative to delivered B, the native boot-to-title portion has the same 44 batches and 46 transition batches versus 72. Equal boot batch counts do not establish equal boot time: the new boot transfers nine additional root sectors, so timing must still be measured.

The variants expose a useful tradeoff. Four byte hints use the original four hint bytes and add 12 code bytes. Eight first-character hints add 16 code bytes and four BSS bytes. XOR of two characters adds 24 code bytes and four BSS bytes. The nibble-packed variant was rejected: variable SH-2 shifts emit libgcc helpers and the link exceeds the fixed limit. The prior retained-CD-partition prototype is not reused.

`byte8_xor` keeps `cached_root` and `cached_bytes` as 32-bit values and replaces the single 32-bit hint with an eight-byte union. Its two 32-bit words exist solely to zero all eight relative hints at reset. The validated directory size is at most 65,536 bytes, so relative indices 0–31 fit in a byte. Absolute root LBAs 300 and 400 work unchanged. Roots with 256 or more sectors remain forbidden by the existing size check. No zero-filled or unreferenced original RAM is presumed free.

## Correctness and failure behavior

- `family_hint_host_test.json`: 64 checks pass with frozen B headers and a batch cap of 32, using AddressSanitizer and UndefinedBehaviorSanitizer.
- `family_hint_cap96_host_test.json`: the same 64 checks pass with frozen cap-96 headers.
- These are correctness checks, not all independent scenarios and not sufficient on their own to prove independent hint retention. The original global-hint reader also passes them. Root is adding a TE → FI → TE → FI counterexample: each of the two final lookups must read one directory sector, and the original reader should fail those assertions.
- Original wrap assertions remain. Fixture names change from LAST to FINAL and MISSING to FICT, so FIRST, FINAL, and FICT deliberately collide on the FI key. The original 35-case coverage is retained.
- Additional checks cover a one-byte empty input, a two-byte single-character string, an exact 12-byte nonterminated name, collisions, all eight buckets trained to relative sector 31, reset to a smaller root, absolute roots 300 and 400, corrected metadata after failure, and bounded full scans on misses.
- `reader_contract_host_test.json`: the previous 24-case payload/lookup contract passes with frozen B headers and explicit reset between test mounts. This does not claim that the old hardcoded 32-sector test describes cap 96. An earlier compile picked up the concurrently changed cap-96 header and failed its hardcoded batch-size assertion; `host_regression_header_note.txt` records that mismatch. The batch owner's 115-case suite covers the cap-96 boundary separately.
- `iso_replay.json`: eight replays, comprising four hint variants at caps 32 and 96, each pass 108 checks. Each compares all 18 requested source spans and preserves before/after guards. Counts differ exactly as reported above.
- LeakSanitizer was disabled because this environment runs under ptrace. AddressSanitizer and UndefinedBehaviorSanitizer remained enabled.

No PVD, directory-record, endian, filename, unsupported-file, root-size, LBA-span, capacity, destination-wrap, scratch-overlap, FNV, or RTC check is removed. The key is calculated only after a nonempty name is validated, so `name[1]` exists even for a one-character C string. A collision merely chooses another legal starting sector: records are still matched and validated normally. Failed searches never update a hint. Root metadata remains scoped to the mounted disc, and `twc_cd_reader_reset` remains required on remount.

## Integration handoff

`byte8_xor_integration.patch` contains the proposed reader and the native 64-case directory test. Root has taken it for integration and adds the independent-retention counterexample separately. `compile_comparison.json` records resident sizes and kernel identities; `iso_replay.json` supplies the numeric accounting. Isolated sources, objects, rejected nibble map, replay harness, and copied headers remain in this directory. Frozen B, original evidence, shared SDK objects, and all emulator states were preserved by this task.

Build-time direct indices or payload reordering would require additional index storage with a proven lifetime or broader changes to disc mastering and original file contracts. The cartridge catalogue resides in data-ROM space, outside the copied EPR. There is no demonstrated free resident catalogue to overwrite. Those changes are less bounded than the measured 12/20/28-byte hint choices and are not recommended for this iteration.
