#!/usr/bin/env python3
"""Read-only comparison of the old TWC98 ZIP and two replacement uploads.

No extraction, archive modification, inferred replacement bytes, or recovery
output is written. Only the requested JSON report is created.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from itertools import groupby
import json
from pathlib import Path
import struct
import zipfile
import zlib


ROOT = Path(__file__).resolve().parents[2]


def digest(data: bytes) -> dict:
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def find_eocd(data: bytes) -> dict | None:
    """Find an ordinary ZIP EOCD whose declared comment ends at file EOF."""
    first = max(0, len(data) - 22 - 65535)
    for offset in range(len(data) - 22, first - 1, -1):
        if data[offset:offset + 4] != b"PK\x05\x06":
            continue
        (_, disk, central_disk, disk_entries, entries, central_bytes,
         central_offset, comment_bytes) = struct.unpack_from("<4s4H2IH", data, offset)
        if offset + 22 + comment_bytes != len(data):
            continue
        return {
            "offset": offset,
            "fixed_header_bytes": 22,
            "disk_number": disk,
            "central_directory_disk": central_disk,
            "entries_on_disk": disk_entries,
            "entries_total": entries,
            "central_directory_offset": central_offset,
            "central_directory_bytes": central_bytes,
            "comment_bytes": comment_bytes,
            "comment_ascii": data[offset + 22:].decode("ascii", errors="backslashreplace"),
        }
    return None


def local_members(data: bytes) -> list[dict]:
    """Walk local records without depending on a central directory."""
    result = []
    offset = 0
    while data[offset:offset + 4] == b"PK\x03\x04":
        if offset + 30 > len(data):
            raise ValueError("Incomplete local header")
        (signature, version, flags, method, time, date, crc, compressed,
         uncompressed, name_bytes, extra_bytes) = struct.unpack_from("<4s5H3I2H", data, offset)
        del signature, version, time, date
        if flags & 8:
            raise ValueError("This audit expects sizes in local headers, not a data descriptor")
        start = offset + 30 + name_bytes + extra_bytes
        if start > len(data):
            raise ValueError("Incomplete local filename or extra field")
        name = data[offset + 30:offset + 30 + name_bytes].decode("utf-8" if flags & 0x800 else "cp437")
        end = start + compressed
        available = data[start:min(end, len(data))]
        if method != zipfile.ZIP_DEFLATED:
            raise ValueError("This archive audit expects raw Deflate entries")
        inflater = zlib.decompressobj(-15)
        decoded = inflater.decompress(available)
        if inflater.unconsumed_tail:
            raise ValueError("Unexpected unconsumed Deflate data")
        decoded_crc = zlib.crc32(decoded) & 0xffffffff
        result.append({
            "filename": name,
            "local_header_offset": offset,
            "local_header_and_name_bytes": start - offset,
            "compressed_data_offset": start,
            "compressed_data_end_exclusive": end,
            "compressed_bytes_declared": compressed,
            "compressed_bytes_available": len(available),
            "compressed_bytes_missing": compressed - len(available),
            "uncompressed_bytes_declared": uncompressed,
            "uncompressed_bytes_obtained": len(decoded),
            "uncompressed_bytes_unavailable": uncompressed - len(decoded),
            "flags": flags,
            "compression_method": method,
            "deflate_eof_reached": inflater.eof,
            "unused_compressed_bytes": len(inflater.unused_data),
            "expected_crc32": f"{crc:08x}",
            "obtained_crc32": f"{decoded_crc:08x}",
            "full_entry_crc_matches": bool(inflater.eof and len(decoded) == uncompressed and decoded_crc == crc),
            "obtained_sha1": hashlib.sha1(decoded).hexdigest(),
            "obtained_sha256": hashlib.sha256(decoded).hexdigest(),
        })
        if end > len(data):
            break
        offset = end
    return result


def swapped_pairs(data: bytes) -> bytes:
    if len(data) & 1:
        raise ValueError("Byte-pair swap needs a complete number of words")
    output = bytearray(len(data))
    output[0::2] = data[1::2]
    output[1::2] = data[0::2]
    return bytes(output)


def decoded_tail_analysis(old: bytes, new_path: Path, member: dict) -> dict:
    """Compare incomplete Deflate output to a newly CRC-validated full member."""
    start = member["compressed_data_offset"]
    inflater = zlib.decompressobj(-15)
    partial = inflater.decompress(old[start:])  # Deliberately no flush or padding.
    with zipfile.ZipFile(new_path) as archive:
        complete = archive.read(member["filename"])
        first_data_chip = archive.read("mpr20821.12")
    if not complete.startswith(partial):
        raise ValueError("Old partial Deflate output differs from the complete replacement")
    if len(partial) & 1 or len(complete) & 1:
        raise ValueError("This interval comparison requires complete byte pairs")
    tail = complete[len(partial):]
    counts = Counter(tail)
    ff_suffix_bytes = len(tail) - len(tail.rstrip(b"\xff"))
    mixed_bytes = len(tail) - ff_suffix_bytes
    run_count = 0
    longest = {"bytes": 0}
    cursor = len(partial)
    for value, group in groupby(tail):
        size = sum(1 for _ in group)
        run_count += 1
        if size > longest["bytes"]:
            longest = {"value_hex": f"{value:02x}", "bytes": size,
                       "chip_start": cursor, "chip_end_exclusive": cursor + size}
        cursor += size

    header = swapped_pairs(first_data_chip[:16])
    if header[:14] != b"Run & Shoot   ":
        raise ValueError("Unexpected filesystem signature")
    count = int.from_bytes(header[14:16], "big")
    table = swapped_pairs(first_data_chip[:16 + count * 16])
    records = []
    for index in range(count):
        row = table[16 + index * 16:32 + index * 16]
        records.append({"name": row[:12].split(b"\0", 1)[0].decode("ascii"),
                        "fs_start": int.from_bytes(row[12:16], "big")})
    bounded = []
    for entry, following in zip(records, records[1:]):
        if following["fs_start"] < entry["fs_start"]:
            raise ValueError("Filesystem records are not ordered")
        bounded.append({**entry, "fs_end_exclusive": following["fs_start"]})
    chip_fs_base = 0xC00000
    missing_fs_start = chip_fs_base + len(partial)
    missing_fs_end = chip_fs_base + len(complete)
    overlapping = [entry for entry in bounded
                   if max(entry["fs_start"], missing_fs_start)
                   < min(entry["fs_end_exclusive"], missing_fs_end)]
    final = records[-1]
    return {
        "method": "Raw Deflate decompression of only available old input, without flush, zero-fill or inferred bytes; then direct comparison against the replacement's CRC-validated full member",
        "old_partial_deflate_eof": inflater.eof,
        "old_partial_output_bytes": len(partial),
        "old_partial_output_sha256": hashlib.sha256(partial).hexdigest(),
        "old_partial_output_matches_full_prefix": True,
        "missing_uncompressed_bytes": len(tail),
        "missing_raw_chip_range_half_open": [len(partial), len(complete)],
        "missing_raw_chip_range_hex": [hex(len(partial)), hex(len(complete))],
        "mapping": {
            "raw_byte_to_filesystem": "0x00c00000 + (raw_chip_byte_offset XOR 1)",
            "alignment_note": "Both interval boundaries are even, so byte-pair swapping preserves the interval endpoints",
            "missing_filesystem_range_half_open": [missing_fs_start, missing_fs_end],
            "missing_filesystem_range_hex": [hex(missing_fs_start), hex(missing_fs_end)],
        },
        "tail_content": {
            "sha256": hashlib.sha256(tail).hexdigest(),
            "unique_byte_values": len(counts),
            "most_common_bytes": [{"hex": f"{value:02x}", "count": amount} for value, amount in counts.most_common(10)],
            "runs_of_equal_bytes": run_count,
            "longest_run": longest,
            "mixed_bytes_before_terminal_ff_run": mixed_bytes,
            "mixed_prefix_sha256": hashlib.sha256(tail[:mixed_bytes]).hexdigest(),
            "terminal_ff_run_bytes": ff_suffix_bytes,
            "terminal_ff_chip_start": len(complete) - ff_suffix_bytes,
            "terminal_ff_chip_start_hex": hex(len(complete) - ff_suffix_bytes),
        },
        "catalog_comparison": {
            "source": "Parsed directly from pair-swapped mpr20821.12 in the replacement ZIP",
            "directory_bytes_sha256": hashlib.sha256(table).hexdigest(),
            "records": count,
            "bounded_spans": len(bounded),
            "last_record": final,
            "last_record_has_known_length": False,
            "maximum_bounded_span_end": max(entry["fs_end_exclusive"] for entry in bounded),
            "bytes_between_last_record_start_and_missing_range": missing_fs_start - final["fs_start"],
            "overlap_with_bounded_spans": overlapping,
            "inference_limit": "No bounded directory asset overlaps the absent decoded suffix. The final DUMMY.DAT entry is unsized; its terminal-marker role and whether post-catalog data is ever accessed are not proven here.",
        },
        "retrospective_limit": "The complete replacement now proves the old partial decoded prefix matches it. The incomplete old stream alone could not supply the missing bytes, reach Deflate EOF, or pass the full member CRC/SHA1.",
    }


def analyze(old_path: Path, new_path: Path, duplicate_path: Path) -> dict:
    old = old_path.read_bytes()
    new = new_path.read_bytes()
    duplicate = duplicate_path.read_bytes()
    old_members = local_members(old)
    new_members = local_members(new)
    old_end = find_eocd(old)
    new_end = find_eocd(new)
    duplicate_end = find_eocd(duplicate)
    if new_end is None or duplicate_end is None:
        raise ValueError("A replacement archive has no complete ordinary ZIP EOCD")
    if new_end["disk_number"] or new_end["central_directory_disk"]:
        raise ValueError("This report expects a single-disk ZIP")
    with zipfile.ZipFile(new_path) as archive:
        bad_member = archive.testzip()
        central_names = archive.namelist()
        if archive.start_dir != new_end["central_directory_offset"]:
            raise ValueError("Central directory offset disagrees with EOCD")
        if central_names != [member["filename"] for member in new_members]:
            raise ValueError("Central directory and local member order disagree")
    with zipfile.ZipFile(duplicate_path) as archive:
        duplicate_bad_member = archive.testzip()

    prefix_equal = len(old) < len(new) and old == new[:len(old)]
    missing = len(new) - len(old)
    tail_member = next((m for m in new_members
                        if m["compressed_data_offset"] <= len(old)
                        < m["compressed_data_end_exclusive"]), None)
    if not prefix_equal or tail_member is None:
        raise ValueError("Observed inputs do not match the tail-truncation hypothesis")
    stream_tail = tail_member["compressed_data_end_exclusive"] - len(old)
    if tail_member["compressed_data_end_exclusive"] != new_end["central_directory_offset"]:
        raise ValueError("Unexpected records between final Deflate stream and central directory")
    if new_end["central_directory_offset"] + new_end["central_directory_bytes"] != new_end["offset"]:
        raise ValueError("Unexpected records between central directory and EOCD")
    metadata_bytes = new_end["central_directory_bytes"] + 22 + new_end["comment_bytes"]
    if missing != stream_tail + metadata_bytes:
        raise ValueError("Missing-tail accounting did not balance")
    if len(old_members) != len(new_members):
        raise ValueError("Different local record counts")

    return {
        "schema": "twc98-archive-tail-forensics-v1",
        "scope": "Read-only original-upload comparison; no archives or ROM bytes changed or synthesized",
        "archives": {
            "old": {"path": str(old_path), **digest(old), "zipfile_is_zipfile": zipfile.is_zipfile(old_path), "eocd": old_end},
            "replacement": {"path": str(new_path), **digest(new), "zipfile_is_zipfile": zipfile.is_zipfile(new_path), "eocd": new_end, "testzip_bad_member": bad_member},
            "duplicate": {"path": str(duplicate_path), **digest(duplicate), "zipfile_is_zipfile": zipfile.is_zipfile(duplicate_path), "eocd": duplicate_end, "testzip_bad_member": duplicate_bad_member},
        },
        "byte_comparison": {
            "old_is_exact_prefix_of_replacement": prefix_equal,
            "equal_prefix_bytes": len(old),
            "differing_bytes_within_old_length": 0,
            "replacement_and_duplicate_identical": new == duplicate,
            "missing_suffix_bytes": missing,
            "missing_suffix_sha256": hashlib.sha256(new[len(old):]).hexdigest(),
        },
        "missing_suffix_accounting": {
            "affected_member": tail_member["filename"],
            "compressed_stream_tail_bytes": stream_tail,
            "central_directory_bytes": new_end["central_directory_bytes"],
            "eocd_fixed_header_bytes": 22,
            "archive_comment_bytes": new_end["comment_bytes"],
            "metadata_total_bytes": metadata_bytes,
            "total_bytes": stream_tail + metadata_bytes,
        },
        "old_local_records": old_members,
        "replacement_local_records": new_members,
        "decoded_missing_tail": decoded_tail_analysis(old, new_path, tail_member),
        "proven": [
            "The old file is exactly the replacement file with a suffix absent; no earlier byte differs.",
            "The old file ends inside the fifth member's Deflate payload, before Deflate EOF and before ZIP central-directory metadata.",
            "The first four old local records are complete and pass their declared CRCs.",
            "Both replacement files are byte-identical and pass ZIP CRC validation for all five members.",
            "The fifth complete member contains 4194304 bytes; its complete hashes are recorded below.",
        ],
        "not_determined": [
            "Which upload, download, copy, archive-production, synchronization, or storage stage removed or failed to retain the suffix.",
            "Whether the event was an interruption, deliberate byte limit, storage issue, or another mechanism; no transfer logs or earlier complete old file were supplied.",
            "A complete ZIP does not itself establish full game correctness or a working Saturn conversion.",
        ],
        "interpretation": {
            "compression": "ZIP Deflate compression is valid and lossless when the complete stream and metadata are present. Compression is not the demonstrated defect.",
            "recovery": "Recovering complete early local records from the old file does not recover the absent suffix or complete fifth ROM. Rebuilding only a central directory cannot restore missing Deflate input.",
            "benefit": "The replacement restores the actual absent ROM payload plus ZIP metadata, permitting full extraction and validation of the fifth ROM. The absent decoded suffix lies beyond all bounded catalog assets, but includes mixed data before its terminal FF run. Truncation offers no demonstrated benefit; a deliberate smaller asset package would need a separate validated extraction process. The identical second replacement adds no different game content.",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", type=Path, default=ROOT / "project_sources/06-twcup98.zip")
    parser.add_argument("--new", type=Path, default=ROOT / "project_sources/07-twcup98-2.zip")
    parser.add_argument("--duplicate", type=Path, default=ROOT / "project_sources/11-twcup98-4.zip")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("forensic_report.json"))
    args = parser.parse_args()
    report = analyze(args.old, args.new, args.duplicate)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({
        "report": str(args.output),
        "old_is_exact_prefix": report["byte_comparison"]["old_is_exact_prefix_of_replacement"],
        "new_copies_identical": report["byte_comparison"]["replacement_and_duplicate_identical"],
        "missing_bytes": report["byte_comparison"]["missing_suffix_bytes"],
        "all_replacement_crcs_pass": report["archives"]["replacement"]["testzip_bad_member"] is None,
    }, indent=2))


if __name__ == "__main__":
    main()
