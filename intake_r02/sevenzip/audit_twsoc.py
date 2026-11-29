#!/usr/bin/env python3
"""Audit supplied World Soccer archives without writing any decompressed ROM.

Only metadata is saved. SHA/CRC values refer to original, unswapped chip bytes.
The World Soccer program is explicitly distinct from the World Cup program.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys
import zipfile
import zlib

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path.insert(0, str(HERE / "python_deps"))
import py7zr
from py7zr.io import BytesIOFactory


def digests(data):
    return {"size_bytes": len(data), "crc32": f"{zlib.crc32(data) & 0xFFFFFFFF:08x}",
            "sha1": hashlib.sha1(data).hexdigest(), "sha256": hashlib.sha256(data).hexdigest()}


def sevenzip_header(data):
    if data[:6] != b"7z\xbc\xaf\x27\x1c" or len(data) < 32:
        raise ValueError("Not a 7z signature header")
    offset, size, expected_next_crc = struct.unpack_from("<QQI", data, 12)
    end = 32 + offset + size
    start_crc = zlib.crc32(data[12:32]) & 0xFFFFFFFF
    next_crc = zlib.crc32(data[32 + offset:end]) & 0xFFFFFFFF
    return {"version": list(data[6:8]), "start_header_crc32": f"{start_crc:08x}",
            "start_header_crc_matches": start_crc == int.from_bytes(data[8:12], "little"),
            "next_header_offset_from_byte32": offset, "next_header_size_bytes": size,
            "next_header_end_offset": end, "next_header_ends_at_eof": end == len(data),
            "next_header_crc32": f"{next_crc:08x}", "next_header_crc_matches": end <= len(data) and next_crc == expected_next_crc,
            "encoded_header": end <= len(data) and bool(size) and data[32 + offset] == 0x17}


def expected_members(manifest):
    sibling = manifest["sibling_variant"]
    expected = {sibling["program_filename"]: {"role": "World Soccer program; not the World Cup program",
        "size_bytes": sibling["program_size_bytes"], "crc32": sibling["program_crc32"], "sha1": sibling["program_sha1"]}}
    for chip in manifest["roms"][1:]:
        expected[chip["filename"]] = {"role": "Shared World Cup / World Soccer data ROM", **{
            k: chip[k] for k in ["size_bytes", "crc32", "sha1"]}}
    return expected


def classify(entry, expected):
    matching = [name for name, reference in expected.items()
                if all(entry[key] == reference[key] for key in ["size_bytes", "crc32", "sha1"])]
    entry["matched_game_manifest_names"] = matching
    entry["role"] = expected[matching[0]]["role"] if matching else "Additional archive member outside the five game chips"
    entry["matches_named_expected_chip"] = bool(entry["filename"] in expected and entry["filename"] in matching)


def audit_7z(path, expected):
    raw = path.read_bytes()
    header = sevenzip_header(raw)
    factory = BytesIOFactory(limit=8 * 1024 * 1024)
    with py7zr.SevenZipFile(path, "r") as archive:
        info = archive.archiveinfo()
        listed = archive.list()
        if archive.needs_password():
            raise ValueError("Archive requires a password")
        if sum(item.uncompressed for item in listed) > 64 * 1024 * 1024:
            raise ValueError("Unexpected expanded archive size")
        if any(not item.is_file or item.is_symlink for item in listed):
            raise ValueError("Expected plain ROM members only")
        archive.extractall(factory=factory)
    entries = []
    for item in listed:
        member = factory.get(item.filename)
        member.seek(0)
        data = member.read()
        entry = {"filename": item.filename, **digests(data),
                 "declared_size_bytes": item.uncompressed,
                 "stored_crc32": f"{item.crc32:08x}" if item.crc32 is not None else None,
                 "declared_size_matches": len(data) == item.uncompressed,
                 "stored_crc_matches": item.crc32 is not None and zlib.crc32(data) & 0xFFFFFFFF == item.crc32}
        classify(entry, expected)
        entries.append(entry)
    expected_checks = {name: any(e["filename"] == name and e["matches_named_expected_chip"] for e in entries)
                       for name in expected}
    all_crc = all(e["stored_crc_matches"] and e["declared_size_matches"] for e in entries)
    result = {"filename": path.name, "path": str(path), **digests(raw), "format": "7z", "signature_header": header,
              "compression_methods": info.method_names, "solid": info.solid, "blocks": info.blocks,
              "header_size_reported_by_py7zr": info.header_size, "entry_count": len(entries),
              "raw_size_bytes": sum(e["size_bytes"] for e in entries), "raw_size_reported_by_py7zr": info.uncompressed,
              "decompressed_all_members_to_memory": True, "all_member_crc32_and_sizes_pass": all_crc,
              "expected_game_chip_checks": expected_checks, "all_five_game_chips_match_manifest": all(expected_checks.values()),
              "complete_container": all_crc and header["start_header_crc_matches"] and header["next_header_crc_matches"] and header["next_header_ends_at_eof"],
              "entries": entries}
    return result


def audit_zip(path, expected):
    raw = path.read_bytes()
    entries = []
    with zipfile.ZipFile(path) as archive:
        for item in archive.infolist():
            if item.is_dir():
                raise ValueError("Unexpected directory in program ZIP")
            data = archive.read(item)
            entry = {"filename": item.filename, **digests(data), "declared_size_bytes": item.file_size,
                     "stored_crc32": f"{item.CRC:08x}", "stored_crc_matches": zlib.crc32(data) & 0xFFFFFFFF == item.CRC,
                     "declared_size_matches": len(data) == item.file_size}
            classify(entry, expected)
            entries.append(entry)
    return {"filename": path.name, "path": str(path), **digests(raw), "format": "ZIP",
            "valid_central_directory": True, "entry_count": len(entries), "entries": entries,
            "all_member_crc32_and_sizes_pass": all(e["stored_crc_matches"] and e["declared_size_matches"] for e in entries),
            "only_variant_program": len(entries) == 1 and entries[0]["matches_named_expected_chip"] and "program" in entries[0]["role"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sevenzip-one", type=Path, default=BASE / "project_sources/08-twsoc98.7z")
    parser.add_argument("--sevenzip-two", type=Path, default=BASE / "project_sources/10-twsoc98-2.7z")
    parser.add_argument("--program-zip", type=Path, default=BASE / "project_sources/09-twsoc98.zip")
    parser.add_argument("--manifest", type=Path, default=BASE / "research_hw/manifest.json")
    parser.add_argument("--output", type=Path, default=HERE / "archive_audit.json")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    expected = expected_members(manifest)
    first = audit_7z(args.sevenzip_one.resolve(), expected)
    second_raw = args.sevenzip_two.read_bytes()
    identical = args.sevenzip_one.read_bytes() == second_raw
    if identical:
        second = {"filename": args.sevenzip_two.name, "path": str(args.sevenzip_two.resolve()), **digests(second_raw),
                  "format": "7z", "byte_for_byte_identical_to": first["filename"],
                  "signature_header": sevenzip_header(second_raw),
                  "validation_method": "All bytes compared equal; member validation inherited from the identical first archive; no redundant decompression",
                  "complete_container": first["complete_container"], "all_five_game_chips_match_manifest": first["all_five_game_chips_match_manifest"]}
    else:
        second = audit_7z(args.sevenzip_two.resolve(), expected)
    program_zip = audit_zip(args.program_zip.resolve(), expected)
    variant = manifest["sibling_variant"]
    sevenzip_program = next(e for e in first["entries"] if e["filename"] == variant["program_filename"])
    zip_program = program_zip["entries"][0]
    same_program = all(sevenzip_program[k] == zip_program[k] for k in ["size_bytes", "crc32", "sha1", "sha256"])
    shared_names = [e["filename"] for e in manifest["roms"][1:]]
    additional = [e for e in first["entries"] if not e["matched_game_manifest_names"]]
    checks = {"first_7z_complete": first["complete_container"], "second_7z_complete": second["complete_container"],
              "both_7z_byte_identical": identical, "all_five_world_soccer_chips_match": first["all_five_game_chips_match_manifest"],
              "program_zip_valid_and_crc_correct": program_zip["all_member_crc32_and_sizes_pass"],
              "program_zip_only_world_soccer_program": program_zip["only_variant_program"],
              "program_zip_matches_7z_program": same_program,
              "world_cup_program_not_substituted": not any(e["sha1"] == manifest["roms"][0]["sha1"] for e in first["entries"])}
    report = {"schema_version": 1, "passed": all(checks.values()), "scope": "Metadata/integrity audit only; no CD rebuild, ROM modifications, or ROM web downloads",
              "tools": {"py7zr": py7zr.__version__, "dependencies_location": str(HERE / "python_deps"), "decompressed_roms_saved_to_disk": False},
              "mame_reference": manifest["provenance"], "expected_game_members": expected,
              "checks": checks, "archives": [first, second, program_zip],
              "summary": {"sevenzip_total_entries": first["entry_count"], "sevenzip_raw_bytes": first["raw_size_bytes"],
                          "game_chip_count": 5, "game_chip_raw_bytes": sum(e["size_bytes"] for e in first["entries"] if e["matched_game_manifest_names"]),
                          "shared_data_roms": shared_names, "shared_data_bytes": sum(expected[n]["size_bytes"] for n in shared_names),
                          "additional_members": [{"filename": e["filename"], "size_bytes": e["size_bytes"]} for e in additional],
                          "world_soccer_program": variant["program_filename"], "world_cup_program": manifest["roms"][0]["filename"],
                          "variant_boundary": "Four raw MPR files exactly match both manifests; epr-20820.ic24 is World Soccer only and must not replace World Cup epr20819.24."}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "passed": report["passed"], "checks": checks,
                      "method": first["compression_methods"], "solid": first["solid"], "blocks": first["blocks"],
                      "entries": first["entry_count"], "raw_bytes": first["raw_size_bytes"]}))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
