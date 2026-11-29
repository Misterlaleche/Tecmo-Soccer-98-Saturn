# ZIP truncation: exact cause established at file level

The old `06-twcup98.zip` is **exactly the first 7,667,401 bytes** of the complete replacement. Every byte that exists in the old file matches the new one. The two replacements, `07-twcup98-2.zip` and `11-twcup98-4.zip`, are byte-identical and validate successfully.

This proves **a missing suffix**, rather than a different ROM revision, a byte-order problem, or damaged bytes scattered through the retained portion. It does not identify which upload, download, copy, archive-production, synchronization, or storage step lost that suffix. The files alone cannot identify the underlying event or establish that a network interruption caused it.

## What was absent

| Archive | Bytes | SHA-256 |
|---|---:|---|
| Old `06-twcup98.zip` | 7,667,401 | `a187af597c2a5a294565a84c5f1e3a6e0f212b38305eab6eadc210be408ba939` |
| New `07-twcup98-2.zip` | 7,713,481 | `3d2eba0595de6df729cf965f9f17d23f8f4122359f91df7e37bdb6d08325a1da` |
| New `11-twcup98-4.zip` | 7,713,481 | `3d2eba0595de6df729cf965f9f17d23f8f4122359f91df7e37bdb6d08325a1da` |

The exact difference is **46,080 bytes**:

| Missing part | Bytes |
|---|---:|
| End of the fifth member's compressed Deflate stream | 45,751 |
| ZIP central directory, five records | 285 |
| ZIP end-of-central-directory fixed record | 22 |
| Archive comment | 22 |
| **Total** | **46,080** |

The fifth member is `mpr20824.15`. Its local header starts at archive offset **5,839,389**, its compressed data starts at **5,839,430**, and its declared compressed length is **1,873,722 bytes**. The complete stream ends at **7,713,152**, where the central directory begins. The old archive stops inside that stream.

The first four old members are complete and pass their declared CRCs. The old fifth member does not reach Deflate EOF, and the old file has no complete ZIP end record. The new copies reach Deflate EOF for every member and pass ZIP CRC validation for all five.

## Does the lost tail contain catalog assets?

We decompressed only the available old fifth-member input, **without calling flush, filling missing bytes, or accepting the result as a complete ROM**. That produces **3,080,772 bytes**. With the new complete ROM available, we can now prove this partial output is an exact prefix of it.

The full fifth ROM contains **4,194,304 bytes**, so **1,113,532 decoded bytes** were unavailable from that incomplete stream:

| Coordinate system | Missing half-open range |
|---|---|
| Raw fifth-chip bytes | `[0x002f0244, 0x00400000)` |
| Game filesystem bytes | `[0x00ef0244, 0x01000000)` |

The mapping is `filesystem_offset = 0x00c00000 + (raw_chip_offset XOR 1)`. Both range endpoints are even, so the byte-pair swap preserves these interval boundaries.

We reparsed the directory directly from the new archive's first data chip. It contains **235 records and 234 bounded spans**. The last record, `DUMMY.DAT`, starts at **`0x00e520c8`**. It has no following record and therefore no independently known length.

**None of the 234 bounded catalog spans overlaps the absent decoded suffix.** The old partial output already extends **647,548 bytes beyond** that final directory boundary.

The missing decoded content is not entirely uniform:

- **64,956 mixed bytes** precede the final uniform run.
- The final **1,048,576 bytes** are all `0xff`, at raw chip offsets `[0x00300000, 0x00400000)`.
- Across the whole missing decoded suffix there are **255 distinct byte values** and **49,765 runs** of identical bytes.

This supports the narrow conclusion that no **bounded directory asset** was cut off. It does not prove that every byte beyond the directory boundary is unused, that `DUMMY.DAT` cannot be referenced, or that the game never performs a direct read or integrity check outside those spans. The terminal-marker interpretation of `DUMMY.DAT` remains an inference.

This is also a retrospective verification: the old archive alone could not establish the complete fifth-ROM CRC/SHA-1 or provide the absent bytes. The new complete archive lets us cross-check its previously recovered prefix.

## Is truncation beneficial?

There is **no demonstrated benefit to this truncation**. It removes the end of an active compressed stream and the archive's indexing records, preventing ordinary whole-archive extraction and full ROM verification. ZIP compression itself is valid and lossless when the complete stream is present; the demonstrated defect was missing bytes.

Recovering the first four complete local records was useful. Recovering the available fifth-ROM prefix is also useful now that it can be compared against a complete, validated replacement. Neither operation reconstructs the absent suffix from the damaged file.

A deliberate smaller CD asset package could omit material only after a separate, validated extraction and access analysis. Simply shortening the ZIP is not that process. The replacement's practical benefit is a complete, verifiable fifth chip and a normal usable archive. The second identical replacement adds no different game content.

## Full fifth-chip identity

| Field | Value |
|---|---|
| Name | `mpr20824.15` |
| Uncompressed bytes | 4,194,304 |
| CRC-32 | `4cf18a25` |
| SHA-1 | `310961a5f114fea8938a3f514dffd5231e910a5a` |
| SHA-256 | `81e8849739119bfb95c0018a3dc99251739a573bd03b86188f6520007a825dfa` |

## Reproduce

From the project root:

```sh
python intake_r02/forensics/analyze_archive_tail.py
```

Optional `--old`, `--new`, `--duplicate`, and `--output` arguments accept alternate paths. The script reads archive bytes, parses local ZIP records, checks Deflate EOF and CRCs, compares the files and decoded prefix, and reparses the game directory to check interval overlap. It writes only `forensic_report.json`; it does not extract, modify, repair, or synthesize ROMs or archives.

Observed validation: exact-prefix comparison passed; replacement duplicate comparison passed; all five CRCs passed in both new archives; all five replacement raw Deflate streams reached EOF; missing-byte accounting balanced; no bounded asset overlap was found. No game emulation or native port changes were performed by this audit.
