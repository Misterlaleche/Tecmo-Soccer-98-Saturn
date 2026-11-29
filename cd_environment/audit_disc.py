#!/usr/bin/env python3
"""Independently validate Jo Saturn ISO/BIN/CUE data, ECC, files, and ELF bounds."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import re
import struct
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "python_deps"))
import pycdlib


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bcd(n):
    return (n // 10) * 16 + n % 10


def tables():
    edc, forward, backward = [], [0] * 256, [0] * 256
    for value in range(256):
        x = value
        for _ in range(8):
            x = (x >> 1) ^ (0xD8018001 if x & 1 else 0)
        edc.append(x)
        x = (value << 1) ^ (0x11D if value & 0x80 else 0)
        forward[value] = x
        backward[value ^ x] = value
    return edc, forward, backward


EDC_TABLE, ECC_FORWARD, ECC_BACKWARD = tables()


def edc(data):
    value = 0
    for byte in data:
        value = (value >> 8) ^ EDC_TABLE[(value ^ byte) & 255]
    return value


def ecc(source, major_count, minor_count, major_mult, minor_inc):
    size, result = major_count * minor_count, bytearray(major_count * 2)
    for major in range(major_count):
        index, a, b = (major >> 1) * major_mult + (major & 1), 0, 0
        for _ in range(minor_count):
            value = source[index]
            index = (index + minor_inc) % size
            a ^= value
            b ^= value
            a = ECC_FORWARD[a]
        a = ECC_BACKWARD[ECC_FORWARD[a] ^ b]
        result[major], result[major + major_count] = a, a ^ b
    return bytes(result)


def elf_audit(path, raw):
    data = path.read_bytes()
    if data[:7] != b"\x7fELF\x01\x02\x01":
        raise ValueError("Expected ELF32 big-endian executable")
    header = struct.unpack_from(">HHIIIIIHHHHHH", data, 16)
    _, machine, _, entry, _, section_offset, flags, _, _, _, section_entry_size, count, strings_index = header
    records = [struct.unpack_from(">IIIIIIIIII", data, section_offset + i * section_entry_size) for i in range(count)]
    string_record = records[strings_index]
    strings = data[string_record[4]:string_record[4] + string_record[5]]
    sections, symbols = [], {}
    for record in records:
        n, kind, section_flags, address, offset, size, link, _, align, entsize = record
        name = strings[n:strings.index(0, n)].decode("ascii") if n else ""
        sections.append({"name": name, "type": kind, "flags": section_flags, "address": address,
                         "file_offset": offset, "size_bytes": size, "alignment": align})
        if kind == 2:
            st = records[link]
            names = data[st[4]:st[4] + st[5]]
            for p in range(offset, offset + size, entsize):
                sn, value, symbol_size, _, _, _ = struct.unpack_from(">IIIBBH", data, p)
                symbol = names[sn:names.index(0, sn)].decode("ascii") if sn else ""
                if symbol:
                    symbols[symbol] = {"address": value, "size_bytes": symbol_size}
    allocated = [s for s in sections if s["flags"] & 2 and s["size_bytes"]]
    by_name = {s["name"]: s for s in sections}
    initialized = [s for s in allocated if s["type"] == 1]
    low_ram_empty = not by_name.get("JO_LOW_WORK_RAM", {}).get("size_bytes", 0)
    raw_matches = False
    if low_ram_empty:
        start = min(s["address"] for s in initialized)
        end = max(s["address"] + s["size_bytes"] for s in initialized)
        rebuilt = bytearray(end - start)
        for s in initialized:
            at = s["address"] - start
            rebuilt[at:at + s["size_bytes"]] = data[s["file_offset"]:s["file_offset"] + s["size_bytes"]]
        raw_matches = bytes(rebuilt) == raw
    named = {n: symbols[n] for n in ["_twc_runtime", "_twc_report", "_workspace", "__bstart", "__bend", "__jo_work_start", "__jo_work_end"]}
    bss, static_data = by_name[".bss"], by_name[".data"]

    def inside(symbol, section):
        s = named[symbol]
        return section["address"] <= s["address"] and s["address"] + s["size_bytes"] <= section["address"] + section["size_bytes"]

    objects = [named[n] for n in ["_twc_runtime", "_twc_report", "_workspace"]]
    separated = all(a["address"] + a["size_bytes"] <= b["address"] or b["address"] + b["size_bytes"] <= a["address"]
                    for i, a in enumerate(objects) for b in objects[i + 1:])
    checks = {
        "sh_machine_42": machine == 42, "sh2_flags": flags & 31 == 2, "entry_06004000": entry == 0x06004000,
        "all_allocated_sections_inside_high_ram_below_master_stack": all(0x06004000 <= s["address"] < s["address"] + s["size_bytes"] <= 0x060FBC00 for s in allocated),
        "raw_matches_elf_initialized_sections": raw_matches, "low_ram_code_empty": low_ram_empty,
        "workspace_inside_bss_and_aligned4": inside("_workspace", bss) and named["_workspace"]["address"] % 4 == 0,
        "report_inside_bss": inside("_twc_report", bss), "runtime_inside_data": inside("_twc_runtime", static_data),
        "named_objects_do_not_overlap": separated,
        "bss_before_jo_work": named["__bend"]["address"] <= named["__jo_work_start"]["address"],
        "jo_work_before_master_stack": named["__jo_work_end"]["address"] <= 0x060FBC00,
    }
    return {"path": str(path), "sha256": sha(data), "entry": f"0x{entry:08x}", "machine": machine, "flags": flags,
            "sections": allocated, "symbols": named, "master_stack_start": "0x060fbc00",
            "gap_after_jo_work_to_stack_bytes": 0x060FBC00 - named["__jo_work_end"]["address"], "checks": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--elf", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    project = args.project.resolve()
    iso_path, bin_path, cue_path, ip_path = [project / n for n in ["game.iso", "game.bin", "game.cue", "game.ip.bin"]]
    iso, binary, ip = iso_path.read_bytes(), bin_path.read_bytes(), ip_path.read_bytes()
    cue = cue_path.read_text()
    errors = {key: [] for key in ["sync", "msf_mode", "payload", "edc", "reserved", "ecc_p", "ecc_q"]}
    sizes_ok = len(iso) % 2048 == 0 and len(binary) % 2352 == 0 and len(iso) // 2048 == len(binary) // 2352
    sectors = min(len(iso) // 2048, len(binary) // 2352)
    for lba in range(sectors):
        sector = binary[lba * 2352:(lba + 1) * 2352]
        frame = lba + 150
        expected_header = bytes([bcd(frame // 4500), bcd((frame // 75) % 60), bcd(frame % 75), 1])
        tests = {"sync": sector[:12] == b"\0" + b"\xff" * 10 + b"\0", "msf_mode": sector[12:16] == expected_header,
                 "payload": sector[16:2064] == iso[lba * 2048:(lba + 1) * 2048],
                 "edc": int.from_bytes(sector[2064:2068], "little") == edc(sector[:2064]),
                 "reserved": sector[2068:2076] == bytes(8),
                 "ecc_p": sector[2076:2248] == ecc(sector[12:2076], 86, 24, 2, 86),
                 "ecc_q": sector[2248:2352] == ecc(sector[12:2248], 52, 43, 86, 88)}
        for name, passed in tests.items():
            if not passed:
                errors[name].append(lba)
    reader = pycdlib.PyCdlib()
    reader.open(str(iso_path))
    files = []
    for path in sorted((project / "cd").rglob("*")):
        if not path.is_file():
            continue
        iso_name = "/" + path.relative_to(project / "cd").as_posix().upper() + ";1"
        recovered = io.BytesIO()
        reader.get_file_from_iso_fp(recovered, iso_path=iso_name)
        raw, actual = path.read_bytes(), recovered.getvalue()
        files.append({"iso_path": iso_name, "source": str(path), "bytes": len(actual), "sha256": sha(actual),
                      "extent_lba": reader.get_record(iso_path=iso_name).extent_location(), "matches_source": actual == raw})
    reader.close()
    payload = (project / "cd/0.bin").read_bytes()
    raw_file = project / "game.raw"
    elf = elf_audit((args.elf or project / "game.elf").resolve(), payload)
    checks = {"iso_bin_size_ratio": sizes_ok, "all_sector_checks_pass": not any(errors.values()),
              "cue_single_binary_mode1_2352": len(re.findall(r"^\s*TRACK\s+", cue, re.M)) == 1 and
                  bool(re.search(r'FILE\s+"game\.bin"\s+BINARY', cue)) and "TRACK 01 MODE1/2352" in cue and "INDEX 01 00:00:00" in cue,
              "saturn_ip_header": ip.startswith(b"SEGA SEGASATURN"), "ip_matches_iso_system_area": iso[:len(ip)] == ip,
              "remaining_system_area_zero": iso[len(ip):32768] == bytes(32768 - len(ip)),
              "all_iso_files_match_assets": all(f["matches_source"] for f in files),
              "0bin_matches_game_raw": payload == raw_file.read_bytes() if raw_file.exists() else None,
              "elf_memory_checks_pass": all(elf["checks"].values())}
    report = {"schema_version": 1, "project": str(project), "passed": all(x is True or x is None for x in checks.values()),
              "checks": checks, "images": {p.name: {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                                           for p in [iso_path, bin_path, cue_path, ip_path]},
              "sectors_checked": sectors, "sector_mismatches": errors, "cue_text": cue,
              "files": files, "elf": elf,
              "scope": "Read-only content, MODE1 EDC/ECC, and static RAM layout checks; not a physical Saturn/MODE test"}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "passed": report["passed"], "sectors_checked": sectors,
                      "mismatch_counts": {k: len(v) for k, v in errors.items()}}))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
