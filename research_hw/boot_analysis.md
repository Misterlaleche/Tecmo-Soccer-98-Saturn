# Tecmo World Cup '98 — actual ROM and boot audit

This is **static analysis only** of the supplied files. No emulator, game or native Saturn executable was run. The original archives were read without modification.

## Archive result

The supplied `twcup98.zip` is 7,667,401 bytes and lacks a ZIP central directory and end-of-central-directory record. Four complete local records were independently decompressed and matched against the pinned MAME manifest by **size, CRC32 and SHA1**:

| File | Verified bytes | CRC32 |
|---|---:|---|
| epr20819.24 | 1,048,576 | d930dfc8 |
| mpr20821.12 | 4,194,304 | 2d930d23 |
| mpr20822.13 | 4,194,304 | 8b33a5e2 |
| mpr20823.14 | 4,194,304 | 6e6d4e95 |

That is **four verified ROMs / 13 MiB**, not a complete 17 MiB set.

The last record, `mpr20824.15`, declares 1,873,722 compressed bytes beginning at archive offset 5,839,430. Its payload should end at 7,713,152, beyond the supplied file. It is missing **45,751 compressed payload bytes**, plus the absent ZIP directory/footer. It was neither recovered as a valid ROM nor hash-verified. A complete archive or this exact 4 MiB chip is required.

The supplied `stvbios.zip` opens normally. This boot audit uses `epr-17952a.ic8` (USA), CRC32 `d1be2adf`, SHA1 `eaf1c3e5d602e1139d2090a78d7e19f04f916794`. Its adjacent bytes are swapped to construct the CPU view, matching MAME's BIOS load definition.

## Header and loader

The program contains `SEGA ST-V(TITAN)`, maker `(C)TECMO`, version `V1.000`, date `19980410`, media `CART-A`, region bytes `JTUE`, and three `WORLD CUP'98` title fields. Header offset 0xe0 contains 0x1000; offsets 0xe8 and 0xec contain master/slave stack values 0x060ffb00 and 0x060ff700.

The supplied USA BIOS stages those **4 KiB at 0x06004000** and installs initial entry **0x06004100**. At raw program offset 0x100, signature `9001002300090cfa` loads a relative displacement and branches to offset 0xe00. The region stubs each branch forward until offset 0xf00. The final stub passes a pointer to header offset 0xf10 and jumps through service slot **0x06000694**.

The BIOS initializes that slot to **0x00004500**. The loader indexes 16-byte descriptors using a selector at 0x06000656. The normal startup writes selector 1; a separate BIOS path writes selector 2.

| Descriptor | Raw offset | Source bus address | Destination | Longword count | Entry |
|---|---:|---:|---:|---:|---:|
| Normal game, index 1 | 0xf20 | 0x22008000 | 0x06004000 | 0x3e000 | 0x06004000 |
| Alternate/test, index 2 | 0xf30 | 0x221c0000 | 0x06004000 | 0x20000 | 0x06004000 |

**The counts are longwords, not bytes.** BIOS routine 0x4526 handles the odd-byte cartridge arrangement: its special path doubles the count and copies the low byte from each of two successive 16-bit bus reads per iteration.

For the normal descriptor, this establishes a **992 KiB / 0xf8000-byte copy**:

- Raw program bytes: **[0x00004000, 0x000fc000)**.
- Runtime RAM: **[0x06004000, 0x060fc000)**.
- Mapping within that segment: **runtime = raw file offset + 0x06000000**.
- Main entry: **0x06004000**.

The alternate descriptor crosses the initial odd-byte ROM aperture into its contiguous reload. It must not be treated as one simple contiguous raw-file copy. The normal startup map is the basis for the protection analysis.

## Main and slave startup

Main entry 0x06004000 clears **[0x060764d0, 0x06100000)**, then clears VDP1 addresses **[0x05c00000, 0x05cc0000)**. It calls through ST-V BIOS slot **0x06000628**, loads callback **0x06004108**, and jumps through **0x060540a4**. That trampoline loads master SP **0x060ffb00** from 0x06064e7c, sets GBR **0x060ffc00**, and jumps to the callback.

The upper portion of the loaded interval is deliberately cleared; the entire copied segment is not persistent initialized game data.

The actual slave startup is identified from code that installs it:

- Initializer: **0x06062b14**.
- Entry slot: **0x06000250**.
- Installed entry: **0x06062b34**, stored at instruction 0x06062b28.
- Slave SP: **0x060ff700**, loaded through 0x06064e80.
- Later worker: **0x06062b88**, dispatched through the slot at cached 0x06062b7c / uncached 0x26062b7c.

The supplied BIOS jumps through 0x06000250 on its slave path. These entry addresses come from actual stores and branches, not MAME DRC flush addresses.

## Reproduce

Run from the directory containing these helpers, with Python 3 and a C++17 compiler:

```sh
g++ -std=c++17 -O2 -Wall -Wextra -Wno-unused-parameter dasm/main.cpp dasm/sh_dasm.cpp -o dasm/sh2_dasm
python audit_rom.py audit --inputs /absolute/path/to/rom_inputs
python analyze_boot.py
```

The inputs directory must contain `twcup98.zip` and `stvbios.zip`. The audit writes only beneath its own directory. It accepts complete local ZIP records only after all expected hashes match; it does not repair or alter the source archive.

Required decoder sources: `dasm/emu.h`, `dasm/main.cpp`, `dasm/sh_dasm.cpp`, `dasm/sh_dasm.h`. The latter two are unmodified BSD-3-Clause MAME source pinned in `dasm/PROVENANCE.md`; the wrapper explicitly selects SH-2 mode.

Reports: `actual_rom_audit.json`, `boot_analysis.json`, and selected evidence in `boot_disassembly.txt`.

## Limits

No gameplay correctness or native boot is established. The missing fifth ROM blocks complete data coverage. ST-V BIOS services, interrupt/exception setup, cartridge/SCU/SH-2 DMA access patterns, timing and runtime working sets still require targeted investigation. Header fields at 0xc0–0xdf and 0xf0–0xff remain uninterpreted. File recovery artifacts and host binaries are local analysis intermediates, not content required in a shareable source-only report.

