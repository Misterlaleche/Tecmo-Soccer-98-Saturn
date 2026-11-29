"""Read-only cross-check of upstream boot claims against user-supplied input.

This checks only the complete first local ZIP entry (the original program ROM)
and a valid BIOS ZIP. It neither repairs the truncated game archive nor emits
ROM/BIOS bytes. The output is metadata and hashes only.
"""
import argparse
import binascii
import hashlib
import json
from pathlib import Path
import struct
import zipfile
import zlib

EPR_SHA1 = "f66cc955181720661a0334fe67fa5750ddf9758b"
BIOS_SHA1 = "eff0f54c70bce05ff3a289bf30b1027e1c8cd117"
SWAPPED_BIOS_SHA256 = "9163bd0f1727b390c9859dc033454f1ffd56528578d89f27381a3b9421bd8fd1"

def read_first_local_entry(path):
    with path.open("rb") as stream:
        header = stream.read(30)
        if len(header) != 30:
            raise ValueError("Truncated first ZIP header")
        signature, version, flags, method, tm, dt, crc, packed_size, size, name_size, extra_size = struct.unpack("<IHHHHHIIIHH", header)
        if signature != 0x04034b50 or flags & (1 | 8) or method != 8:
            raise ValueError("Expected an unencrypted first deflate member with explicit sizes")
        name = stream.read(name_size).decode("utf-8", errors="replace")
        stream.read(extra_size)
        data_offset = stream.tell()
        packed = stream.read(packed_size)
    decoder = zlib.decompressobj(-15)
    raw = decoder.decompress(packed) + decoder.flush()
    if len(packed) != packed_size or not decoder.eof or len(raw) != size:
        raise ValueError("First ZIP entry is incomplete")
    if binascii.crc32(raw) & 0xffffffff != crc:
        raise ValueError("First ZIP entry CRC mismatch")
    if hashlib.sha1(raw).hexdigest() != EPR_SHA1:
        raise ValueError("First local ZIP member is not the verified game EPROM")
    return name, data_offset, packed_size, raw

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-zip", type=Path, required=True)
    parser.add_argument("--bios-zip", type=Path, required=True)
    args = parser.parse_args()
    name, offset, packed_size, epr = read_first_local_entry(args.game_zip)
    bios = None
    with zipfile.ZipFile(args.bios_zip) as archive:
        for member in archive.infolist():
            if member.file_size != 0x80000:
                continue
            raw = archive.read(member)
            if hashlib.sha1(raw).hexdigest() == BIOS_SHA1:
                bios = raw
                bios_name = member.filename
                break
    if bios is None:
        raise ValueError("EPR-20091 jp1 BIOS not found by SHA-1")
    swapped = bytearray(bios)
    swapped[0::2], swapped[1::2] = bios[1::2], bios[0::2]
    swapped_hash = hashlib.sha256(swapped).hexdigest()
    if swapped_hash != SWAPPED_BIOS_SHA256:
        raise ValueError("Word-swapped BIOS hash differs from upstream analysis profile")
    result = {
        "status": "read_only_metadata_check_passed",
        "full_game_zip_valid": zipfile.is_zipfile(args.game_zip),
        "does_not_certify_full_rom_set": True,
        "epr": {
            "member": name,
            "compressed_data_offset": offset,
            "compressed_bytes": packed_size,
            "size": len(epr),
            "sha1": EPR_SHA1,
            "crc32": f"{binascii.crc32(epr) & 0xffffffff:08x}",
            "program_copy": {
                "epr_begin": "0x4000",
                "epr_end_exclusive": "0xfc000",
                "bytes": 0xf8000,
                "sha256": hashlib.sha256(epr[0x4000:0xfc000]).hexdigest(),
            },
            "stack_literal_at_0x06064e7c": f"0x{int.from_bytes(epr[0x64e7c:0x64e80], 'big'):08x}",
            "pure_helper_regions_sha256": {
                "0x0605a670_to_0x0605a6b8_exclusive": hashlib.sha256(epr[0x5a670:0x5a6b8]).hexdigest(),
                "0x0605ac54_to_0x0605ac6e_exclusive": hashlib.sha256(epr[0x5ac54:0x5ac6e]).hexdigest(),
            },
        },
        "bios": {
            "member": bios_name,
            "size": len(bios),
            "raw_sha1": BIOS_SHA1,
            "raw_sha256": hashlib.sha256(bios).hexdigest(),
            "word_swapped_sha256": swapped_hash,
        },
        "not_verified": [
            "Complete cartridge data (game ZIP is truncated)",
            "Resident 16KiB state reconstruction",
            "Execution of either helper or full game on Saturn hardware",
            "Any protection transaction output",
        ],
    }
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
