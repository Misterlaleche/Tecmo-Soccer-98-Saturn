#!/usr/bin/env python3
"""Verify the two new twcup98 archives and extract only manifest-verified chips.

Preserves the input archives and all earlier reports/recovered files.
Run from any directory; outputs are confined to this script's directory.
"""
from pathlib import Path
import binascii
import hashlib
import json
import struct
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NEW = (ROOT / "project_sources/07-twcup98-2.zip", ROOT / "project_sources/11-twcup98-4.zip")
OLD = ROOT / "project_sources/06-twcup98.zip"


def hashes(data):
    return {"size_bytes": len(data), "crc32": f"{binascii.crc32(data) & 0xffffffff:08x}",
            "sha1": hashlib.sha1(data).hexdigest(), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    manifest = json.loads((ROOT / "research_hw/manifest.json").read_text())
    expected = {r["filename"]: r for r in manifest["roms"]}
    archives, source_bytes, selected_chips = [], [], None
    for path in NEW:
        raw = path.read_bytes()
        source_bytes.append(raw)
        chips = {}
        archive = {"path": str(path.relative_to(ROOT)), "hashes": hashes(raw), "roms": []}
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if len(names) != len(expected) or set(names) != set(expected):
                raise ValueError(f"Unexpected or duplicate archive members: {path}")
            archive["zip_central_directory_offset"] = z.start_dir
            archive["zip_eocd_offset"] = raw.rfind(b"PK\x05\x06")
            for info in z.infolist():
                data = z.read(info.filename)  # also verifies ZIP member CRC
                actual = hashes(data)
                exp = {k: expected[info.filename][k] for k in ("size_bytes", "crc32", "sha1")}
                match = all(actual[k] == exp[k] for k in exp)
                if not match:
                    raise ValueError(f"Pinned manifest mismatch: {path.name}:{info.filename}")
                name_len, extra_len = struct.unpack_from("<HH", raw, info.header_offset + 26)
                payload_start = info.header_offset + 30 + name_len + extra_len
                record = {"filename": info.filename, "actual": actual, "expected": exp,
                          "matches_pinned_manifest": True, "zip_crc_checked": True,
                          "compressed_size": info.compress_size, "compressed_payload_start": payload_start,
                          "compressed_payload_end_exclusive": payload_start + info.compress_size}
                old_chip = ROOT / "research_hw/recovered" / info.filename
                record["previously_verified_chip_present"] = old_chip.is_file()
                record["identical_to_previously_verified_chip"] = old_chip.read_bytes() == data if old_chip.is_file() else None
                if old_chip.is_file() and not record["identical_to_previously_verified_chip"]:
                    raise ValueError(f"Previously verified chip changed: {info.filename}")
                archive["roms"].append(record)
                chips[info.filename] = data
            archive["all_five_members_pass_size_crc32_sha1"] = True
        if selected_chips is None:
            selected_chips = chips
        elif chips != selected_chips:
            raise ValueError("The two new archives contain different verified chips")
        archives.append(archive)

    old = OLD.read_bytes()
    new = source_bytes[0]
    is_prefix = len(old) < len(new) and old == new[:len(old)]
    last = next(r for r in archives[0]["roms"] if r["filename"] == "mpr20824.15")
    comparison = {
        "old_path": str(OLD.relative_to(ROOT)), "old_hashes": hashes(old),
        "new_archive_bytes": len(new), "additional_bytes_in_complete_archive": len(new) - len(old),
        "old_is_exact_byte_prefix_of_complete_archive": is_prefix,
        "physical_or_software_cause_of_previous_truncation": "Not established by file comparison",
    }
    if is_prefix:
        comparison.update({
            "old_ends_inside_member": "mpr20824.15",
            "missing_final_member_compressed_bytes": last["compressed_payload_end_exclusive"] - len(old),
            "missing_central_directory_and_trailer_bytes": len(new) - last["compressed_payload_end_exclusive"],
            "interpretation": "Old file is the exact beginning of the complete ZIP with its tail absent; no repair or guessed bytes needed once the complete input is available.",
        })

    recovered = HERE / "recovered"
    recovered.mkdir(parents=True, exist_ok=True)
    for name, data in selected_chips.items():
        output = recovered / name
        if output.exists() and output.read_bytes() != data:
            raise ValueError(f"Refusing to overwrite differing recovered file: {output}")
        if not output.exists():
            output.write_bytes(data)

    report = {
        "schema_version": 1, "purpose": "R02 complete-input intake; no game patch or CD rebuild",
        "manifest_provenance": manifest["provenance"], "archives": archives,
        "new_archives_byte_identical": source_bytes[0] == source_bytes[1],
        "old_archive_comparison": comparison,
        "verified_unique_rom_count": len(selected_chips),
        "verified_unique_rom_bytes": sum(map(len, selected_chips.values())),
        "verified_program_bytes": len(selected_chips["epr20819.24"]),
        "verified_data_chip_bytes": sum(len(v) for k,v in selected_chips.items() if k != "epr20819.24"),
        "previous_four_chips_identical": all(r["identical_to_previously_verified_chip"] is True for r in archives[0]["roms"] if r["previously_verified_chip_present"]),
        "new_complete_chip": "mpr20824.15",
        "recovered_directory": str(recovered.relative_to(ROOT)),
        "earlier_reports_or_recovered_files_changed": False,
        "game_execution_performed": False, "cd_rebuilt": False,
    }
    (HERE / "chip_verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"report": str(HERE / "chip_verification.json"), "all_new_archive_members_pass": True,
                      "new_archives_byte_identical": report["new_archives_byte_identical"],
                      "verified_unique_rom_count": report["verified_unique_rom_count"],
                      "verified_unique_rom_bytes": report["verified_unique_rom_bytes"],
                      "previous_four_chips_identical": report["previous_four_chips_identical"],
                      "old_archive_comparison": comparison,
                      "new_complete_chip": next(r for r in archives[0]["roms"] if r["filename"] == "mpr20824.15")}, indent=2))


if __name__ == "__main__":
    main()
