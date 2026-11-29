# R02 World Soccer archive audit

`archive_audit.json` contains the full metadata, CRC32, SHA-1, and SHA-256 of every
member. `audit_twsoc.py` reproduces the audit without writing decompressed ROMs
to disk. It uses Py7zr's memory writer factory and Python's ZIP reader.

## Reproduce

```bash
python -m pip install --target ./python_deps py7zr==1.1.4
python audit_twsoc.py \
  --sevenzip-one /path/to/08-twsoc98.7z \
  --sevenzip-two /path/to/10-twsoc98-2.7z \
  --program-zip /path/to/09-twsoc98.zip \
  --manifest /path/to/research_hw/manifest.json \
  --output archive_audit.json
```

The executed command exited 0, and the report has `passed: true`.

## Findings

- Both 7z containers are exactly 5,516,227 bytes and were compared byte for byte.
  Their common SHA-256 is
  `9d51cfc4d12a85ed57265e47de3ab917ac5f28ec52e43ccb83e130b8906140df`.
- The first archive was fully decompressed into memory. Its identical duplicate
  inherits that member validation; it was not redundantly decompressed.
- The archives use **LZMA**, **solid compression**, and **one block**. Their start
  and next header CRCs match, and the next header ends exactly at EOF.
- All 20 members passed declared-size and stored-CRC checks. Their combined raw
  size is **25,231,360 bytes**.
- The five game chips total **17,825,792 bytes**: the 1 MiB World Soccer program
  plus four 4 MiB MPR banks. All five match the pinned MAME sizes, CRC32s and SHA-1s.
- The remaining 15 members are fourteen 512 KiB ROMs and the 64 KiB
  `epr-18022.ic2`. Their full hashes are recorded; they are outside the five
  game-chip comparison and were not combined into a game image.
- The 289,936-byte ZIP is a valid program-only archive. Its sole member is the
  same verified `epr-20820.ic24` found in the 7z.

## Variant boundary

The pinned reference is MAME commit
`dc524e15acfddf13d94455a0c59e7a8ae36ee228`, `stv.cpp` blob
`f0995a90e64139c93c03cde1e135cccd91730463`.

`epr-20820.ic24` is **World Soccer**, CRC32 `b10451f9`, SHA-1
`180b5071eaa5d6e9903da3fe4845ee2b6a93ef22`. It must not replace World Cup's
`epr20819.24`. The four raw MPR data files match the shared banks exactly.

All hashes apply to original unswapped chip bytes. This task made no CD rebuild,
ROM modifications, game-image assembly, or ROM web downloads. Package the script,
this README, and the JSON only; the local dependency directory is reproducible.
