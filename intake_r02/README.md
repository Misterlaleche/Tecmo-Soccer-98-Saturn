# R02 complete-input verification

Both newly supplied Tecmo World Cup ’98 archives are complete and byte-identical:

- `project_sources/07-twcup98-2.zip`
- `project_sources/11-twcup98-4.zip`

Each is **7,713,481 bytes**, with SHA256 **`3d2eba0595de6df729cf965f9f17d23f8f4122359f91df7e37bdb6d08325a1da`**. All five members pass ZIP CRC checking and the pinned MAME manifest’s individual size, CRC32 and SHA1 checks. The four chips already verified in R00/R01 are byte-identical to the new copies.

The newly available chip is `mpr20824.15`:

| Check | Verified value |
|---|---|
| Size | 4,194,304 bytes |
| CRC32 | `4cf18a25` |
| SHA1 | `310961a5f114fea8938a3f514dffd5231e910a5a` |
| SHA256 | `81e8849739119bfb95c0018a3dc99251739a573bd03b86188f6520007a825dfa` |

There are now **17,825,792 verified unique ROM bytes (17 MiB)**: one 1 MiB program chip and four 4 MiB data chips. Only hash-verified chips were extracted into `intake_r02/recovered/`. Earlier inputs, recovered chips, reports and analysis sources were preserved.

## What the file comparison proves about truncation

The old `project_sources/06-twcup98.zip` is exactly the first **7,667,401 bytes** of the new complete archive. It lacks the final **46,080 bytes**:

- **45,751 bytes** of the compressed `mpr20824.15` payload.
- **329 bytes** containing the ZIP central directory and end records.

This is direct evidence of a missing tail, rather than a different game revision or a chip-hash discrepancy. The original file is now unnecessary as a reconstruction source because the complete input is available. The comparison does **not** identify the physical or software cause: it cannot establish whether the tail was lost before upload, during an upload, in storage, or in a later copy. No guessed bytes or archive repair were used.

## Catalog result

**Correction to the earlier availability wording:** R01 accepted only complete,
hash-verified chips. Its labels “missing” and “partially available” therefore
describe coverage from those accepted chips, not proof that all corresponding
bytes were physically absent from the truncated archive. New byte-for-byte
comparison shows that partial decompression of the old final entry recovers
3,080,772 bytes identical to the complete chip prefix. That prefix extends past
all 234 bounded catalog resources, including FBI.DAT. The new archive supplies
the missing tail and makes whole-chip validation possible. See
`forensics/forensic_report.json` for the exact cutoff and its limitations.

The unchanged `cd_analysis/catalog_audit.py` was run against the new verified chips, with outputs confined to `intake_r02/catalog/`.

| Catalog state | R01 | R02 |
|---|---:|---:|
| Complete bounded spans | 198 | **234** |
| Partially available spans | 1 | **0** |
| Spans excluded with the unverified chip | 35 | **0** |
| Final unsized directory record | 1 | 1 |

All 235 names and offsets are unchanged. All 198 previously complete resource SHA256 values are unchanged. The three previously established protected-reader transactions are unchanged.

**36 spans now have full verified coverage:** the previously partial `CEL_EN01.DAT`, 16 later `CEL_EN` spans, 18 `TEX_EN` spans, and `FBI.DAT`. The full list and hashes are in `catalog/catalog_verification.json`.

`FBI.DAT`, previously excluded because its parent chip was unverified, is now verified at filesystem `0x00e406b4..0x00e520c8`, **72,212 bytes**, CPU-order SHA256 **`213fe9a7893cf15f9f8c5ce562d4603a42d25d2ed3b9ee3b26660895ac8acef4`**. The new comparison also confirms that its full bytes were present in the old entry's recoverable prefix.

`DUMMY.DAT` remains the final unsized record. That is a directory-format limitation: it has no following offset from which to calculate a span. It is not an indication that the new archive remains incomplete.

The input-data blocker is resolved. This checkpoint does not establish that decryption, a complete native CD backend, game startup, or gameplay works. No game execution, game patch, or CD rebuild was performed in this intake.

## Reproduce

Run from the project root:

```sh
python intake_r02/verify_new_inputs.py
python cd_analysis/catalog_audit.py \
  --rom-dir intake_r02/recovered \
  --manifest research_hw/manifest.json \
  --decoder research_hw/dasm/sh2_dasm \
  --output-dir intake_r02/catalog
```

`chip_verification.json` records archive and per-chip evidence. `catalog/catalog_verification.json` records the successful comparison with R01. `catalog/catalog.json`, `catalog/reader_abi.json`, and `catalog/reader_disassembly.txt` are regenerated reports. The generator itself was not edited. Relative `research_hw` provenance references inside its metadata still refer to the original project-root `research_hw/` evidence.

Manifest provenance: [MAME ST-V driver, pinned commit](https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/stv.cpp#L2845-L2859), commit `dc524e15acfddf13d94455a0c59e7a8ae36ee228`, source blob `f0995a90e64139c93c03cde1e135cccd91730463`.
