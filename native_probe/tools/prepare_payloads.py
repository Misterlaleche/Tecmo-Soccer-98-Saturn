#!/usr/bin/env python3
"""Extract only two verified, self-contained original SH-2 helper routines.

Accept epr20819.24 or a ZIP with its complete local record. This intentionally
does not certify the entire game archive, and never reconstructs missing data.
No output is written until the full program chip and both slices are verified.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import zlib

CHIP_NAME = "epr20819.24"
CHIP_SIZE = 0x100000
CHIP_CRC = 0xd930dfc8
CHIP_SHA1 = "f66cc955181720661a0334fe67fa5750ddf9758b"
SLICES = (
    ("MATINIT.BIN", 0x5a670, 156,
     "00f33f08523a487a4ef4b03d4e84500452c18d23ba6824e8ffe82fb8da55617a"),
    ("FLAGSET.BIN", 0x5ac54, 26,
     "e321c0d89319c62d7580b3a535a592183761f374af54ca8b769246e385169cf7"),
)


def program_from_local_records(archive):
    """Read bounded complete records without needing the absent ZIP directory."""
    offset = 0
    while archive[offset:offset + 4] == b"PK\x03\x04":
        if offset + 30 > len(archive):
            raise ValueError("incomplete ZIP local header")
        fields = struct.unpack_from("<4s5H3I2H", archive, offset)
        _, _, flags, method, _, _, crc, packed, size, name_len, extra_len = fields
        name_end = offset + 30 + name_len
        start = name_end + extra_len
        end = start + packed
        if start > len(archive):
            raise ValueError("incomplete ZIP entry metadata")
        name = archive[offset + 30:name_end].decode("utf-8", "replace")
        if flags & 0x09:
            raise ValueError("encrypted or descriptor-based ZIP records are unsupported")
        if end > len(archive):
            raise ValueError("incomplete ZIP entry payload before verified program")
        if name.replace("\\", "/").rsplit("/", 1)[-1] == CHIP_NAME:
            if size != CHIP_SIZE:
                raise ValueError("program size mismatch in ZIP record")
            packed_data = archive[start:end]
            if method == 0:
                data = packed_data
            elif method == 8:
                decoder = zlib.decompressobj(-15)
                data = decoder.decompress(packed_data, CHIP_SIZE + 1)
                if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                    raise ValueError("incomplete or overlong program deflate stream")
            else:
                raise ValueError("unsupported ZIP compression method")
            if len(data) != CHIP_SIZE:
                raise ValueError("program size mismatch after ZIP decompression")
            if zlib.crc32(data) != crc:
                raise ValueError("program identity mismatch: ZIP CRC")
            return data
        offset = end
    raise ValueError("verified program local record not found")


def validate_chip(data):
    if len(data) != CHIP_SIZE:
        raise ValueError(f"program size mismatch: expected {CHIP_SIZE}, got {len(data)}")
    if zlib.crc32(data) != CHIP_CRC or hashlib.sha1(data).hexdigest() != CHIP_SHA1:
        raise ValueError("program identity mismatch: expected twcup98 epr20819.24")


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temporary.write(data)
        name = temporary.name
    try:
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def prepare(source, output, manifest_path):
    raw = source.read_bytes()
    is_zip = raw.startswith(b"PK\x03\x04")
    data = program_from_local_records(raw) if is_zip else raw
    validate_chip(data)
    payloads = []
    for name, offset, length, expected_hash in SLICES:
        payload = data[offset:offset + length]
        if hashlib.sha256(payload).hexdigest() != expected_hash:
            raise ValueError(f"helper identity mismatch: {name}")
        payloads.append((name, payload, {
            "file": name, "source_offset": f"0x{offset:06x}",
            "original_entry": f"0x{0x06000000 + offset:08x}",
            "size": length, "sha256": expected_hash,
        }))
    record = {
        "schema": 1,
        "verified_scope": "program_chip_and_two_helpers_only",
        "full_game_verified": False,
        "source": {"file": source.name, "size": len(raw),
                   "sha256": hashlib.sha256(raw).hexdigest(),
                   "read_method": "complete_local_zip_record" if is_zip else "raw_chip"},
        "source_chip": {"name": CHIP_NAME, "size": len(data),
                        "crc32": f"{zlib.crc32(data):08x}", "sha1": CHIP_SHA1,
                        "sha256": hashlib.sha256(data).hexdigest()},
        "payloads": [entry for _, _, entry in payloads],
        "scope_note": "Original helper execution diagnostic; not a complete game or startup.",
    }
    for name, payload, _ in payloads:
        atomic_write(output / name, payload)
    atomic_write(manifest_path, (json.dumps(record, indent=2) + "\n").encode())
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="epr20819.24 or twcup98 ZIP")
    parser.add_argument("--output", type=Path, required=True, help="CD payload directory")
    parser.add_argument("--manifest", type=Path, required=True, help="audit JSON outside CD directory")
    args = parser.parse_args()
    try:
        record = prepare(args.source, args.output, args.manifest)
    except (OSError, ValueError, zlib.error) as error:
        print(f"Payload preparation failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps({"ok": True, "payloads": record["payloads"],
                      "full_game_verified": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
