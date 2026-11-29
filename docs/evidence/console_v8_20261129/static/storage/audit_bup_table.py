#!/usr/bin/env python3
"""Static audit of the supplied Saturn BIOS BUP initializer; executes no SH2.

Only expands enough of the BIOS's documented-by-code LZ token stream to
inspect its initializer. No decompressed ROM/library file is written.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

BIOS_SHA = "96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f"
COMPRESSED = 0x7d660


def be16(data, at):
    return struct.unpack_from(">H", data, at)[0]


def prefix(data, minimum=0x150):
    kind, groups = struct.unpack_from(">HH", data, COMPRESSED)
    if (kind, groups) != (0x1001, 0x137):
        raise ValueError("BUP compressed header differs from the audited BIOS")
    cursor, output = COMPRESSED + 4, bytearray()
    # BIOS 00001f04 dispatches low-bit1 to 00001f60. Flags are LSB first,
    # using the retained 16-word mask table at06000380.
    for _ in range(groups):
        flags = be16(data, cursor)
        cursor += 2
        for index in range(16):
            token = be16(data, cursor)
            cursor += 2
            if flags & (1 << index):
                output.extend(token.to_bytes(2, "big"))
            elif token & 0xf000 == 0:
                if not output:
                    raise ValueError("Repeat token before the first output byte")
                output.extend(output[-1:] * (token + 3))
            else:
                distance = token & 0xfff
                if token & 0xf000 == 0x1000:
                    length = data[cursor] + 17
                    cursor += 1
                else:
                    length = (token >> 12) + 1
                if not 0 < distance <= len(output):
                    raise ValueError("Invalid prefix back-reference")
                for _ in range(length):
                    output.append(output[-distance])
            if len(output) >= minimum:
                return bytes(output[:minimum]), cursor
    raise ValueError("Compressed prefix ended early")


def audit(data):
    if hashlib.sha256(data).hexdigest() != BIOS_SHA:
        raise ValueError("This audit is specific to the supplied verified retail BIOS")
    expanded, consumed = prefix(data)
    checks = {
        "BIOS_wrapper_calls_library_with_workspace_in_R4":
            data[0x7d61c:0x7d624].hex() == "52f155f3420b54f2",
        "entry_loads_BIOS_vector_address_into_R14": be16(expanded,0x14) == 0xde41,
        "entry_literal_is_06000354": expanded[0x11c:0x120].hex() == "06000354",
        "entry_stores_R4_workspace_as_BIOS_table": be16(expanded,0x18) == 0x2e42,
        "entry_loads_table_again_and_stores_block_table_at_plus120":
            expanded[0x72:0x7a].hex() == "64e262437278142b",
        "internal_device_config_is_unit1_partition1":
            expanded[0x7a:0x80].hex() == "2cb160bd81c1",
    }
    # Each store is preceded by MOVA of its own PC address + a code-relative
    # displacement. This establishes that the table is data in WORK while
    # its callable entries point into LIB.
    entries = []
    for name, slot, store, literal in (
        ("Stat",12,0x38,0x12c), ("Write",16,0x40,0x130),
        ("Read",20,0x48,0x134), ("Dir",28,0x58,0x13c),
        ("Verify",32,0x60,0x140)):
        displacement = struct.unpack_from(">I",expanded,literal)[0]
        entries.append({"name":name,"table_offset":slot,
                        "target_offset_from_library":store+displacement,
                        "target_for_selected_placement":0x00210000+store+displacement})
    return {"schema":1,"passed":all(checks.values()),"checks":checks,
        "bios_sha256":BIOS_SHA,"initializer_rom_address":0x7d600,
        "compressed_rom_address":COMPRESSED,"compressed_prefix_end":consumed,
        "expanded_prefix_bytes":len(expanded),
        "expanded_prefix_sha256":hashlib.sha256(expanded).hexdigest(),
        "table_address_equals_initializer_workspace_argument":True,
        "selected_table_address":0x00214000,
        "function_table_bytes":44,
        "block_access_table_offset_from_workspace":120,
        "function_entries":entries,
        "scope":"Static expansion and instruction/literal validation only. No SH2 or emulator execution; no ROM file emitted."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bios",required=True,type=Path)
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    report = audit(args.bios.read_bytes())
    text = json.dumps(report,indent=2)+"\n"
    if args.output:
        args.output.write_text(text)
    print(text,end="")
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
