#!/usr/bin/env python3
"""Read selected Saturn work-RAM bytes from a Mednafen 1.32.1 autosave (.mca).

The tested autosave contains no preview image. Section/field lengths are checked.
WorkRAML and WorkRAMH contain little-endian serialized uint16 words; swapping
adjacent bytes restores the Saturn's big-endian byte view.
"""
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import struct


def load_state(path):
    stored = path.read_bytes()
    data = gzip.decompress(stored) if stored.startswith(b"\x1f\x8b") else stored
    if data[:8] != b"MDFNSVST" or len(data) < 32:
        raise ValueError("Not the supported Mednafen autosave format")
    if struct.unpack_from("<I", data, 20)[0] != len(data):
        raise ValueError("State length header mismatch")
    if any(data[24:32]):
        raise ValueError("Preview-bearing manual save states are outside this autosave reader's scope")
    pos, fields, sections = 32, {}, []
    while pos < len(data):
        if pos + 36 > len(data):
            raise ValueError("Truncated section header")
        section = data[pos:pos + 32].split(b"\0", 1)[0].decode("ascii")
        size = struct.unpack_from("<I", data, pos + 32)[0]
        cursor, end = pos + 36, pos + 36 + size
        if end > len(data):
            raise ValueError("Truncated section")
        count = 0
        while cursor < end:
            n = data[cursor]
            cursor += 1
            name = data[cursor:cursor + n].decode("ascii")
            cursor += n
            field_size = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
            if cursor + field_size > end:
                raise ValueError("Truncated state field")
            fields[(section, name)] = (cursor, data[cursor:cursor + field_size])
            cursor += field_size
            count += 1
        sections.append({"name": section, "bytes": size, "fields": count})
        pos = end
    return stored, data, fields, sections


def memory_bytes(fields, name):
    field_offset, saved = fields[("MAIN", name)]
    if len(saved) != 1048576:
        raise ValueError("Unexpected Saturn work-RAM size")
    restored = bytearray(len(saved))
    restored[0::2], restored[1::2] = saved[1::2], saved[0::2]
    return field_offset, bytes(restored)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    parser.add_argument("--address", type=lambda x: int(x, 0), default=0x06004000)
    parser.add_argument("--size", type=lambda x: int(x, 0), default=64)
    parser.add_argument("--find-ascii")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    stored, data, fields, sections = load_state(args.state)
    physical = args.address & 0x1FFFFFFF
    if 0x06000000 <= physical < 0x06100000:
        name, base = "WorkRAMH", 0x06000000
    elif 0x00200000 <= physical < 0x00300000:
        name, base = "WorkRAML", 0x00200000
    else:
        raise ValueError("Address is outside Saturn work RAM")
    field_offset, memory = memory_bytes(fields, name)
    start = physical - base
    if args.size < 0 or start + args.size > len(memory):
        raise ValueError("Requested range exceeds work RAM")
    selected = memory[start:start + args.size]
    report = {"state": str(args.state.resolve()), "state_sha256": hashlib.sha256(stored).hexdigest(),
              "decompressed_bytes": len(data), "field": name, "field_raw_state_offset": hex(field_offset),
              "transform": "Swap bytes within each serialized 16-bit word to obtain big-endian Saturn memory",
              "requested_address": f"0x{args.address:08x}", "physical_address": f"0x{physical:08x}",
              "size_bytes": len(selected), "hex": selected.hex(),
              "big_endian_u32": [f"0x{int.from_bytes(selected[i:i + 4], 'big'):08x}" for i in range(0, len(selected) - 3, 4)],
              "range_sha256": hashlib.sha256(selected).hexdigest(), "sections": sections}
    if args.find_ascii:
        needle, found, cursor = args.find_ascii.encode("ascii"), [], 0
        while (cursor := memory.find(needle, cursor)) >= 0:
            found.append(f"0x{base + cursor:08x}")
            cursor += 1
        report["ascii_search"] = {"text": args.find_ascii, "addresses": found}
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
