#!/usr/bin/env python3
"""Read-only R03 Saturn disc/SH-2 layout audit, independent of the runtime."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import io
import json
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("r01_disc_checks", ROOT / "cd_environment/audit_disc.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_elf(path):
    data = path.read_bytes()
    if data[:7] != b"\x7fELF\x01\x02\x01":
        raise ValueError("Expected ELF32 big-endian executable")
    header = struct.unpack_from(">HHIIIIIHHHHHH", data, 16)
    kind, machine, _, entry, _, offset, flags, _, _, _, stride, count, names_index = header
    records = [struct.unpack_from(">IIIIIIIIII", data, offset + i * stride) for i in range(count)]
    names_record = records[names_index]
    names = data[names_record[4]:names_record[4] + names_record[5]]
    sections, symbols = [], {}
    for record in records:
        n, typ, attributes, address, pos, length, link, _, align, entsize = record
        name = names[n:names.index(0, n)].decode("ascii") if n else ""
        sections.append(dict(name=name, type=typ, flags=attributes, address=address,
                             file_offset=pos, size_bytes=length, alignment=align))
        if typ == 2:
            nr = records[link]
            symbol_names = data[nr[4]:nr[4] + nr[5]]
            for at in range(pos, pos + length, entsize):
                sn, value, size, _, _, _ = struct.unpack_from(">IIIBBH", data, at)
                label = symbol_names[sn:symbol_names.index(0, sn)].decode("ascii") if sn else ""
                if label:
                    symbols[label] = dict(address=value, size_bytes=size)
    return data, kind, machine, entry, flags, sections, symbols


def elf_audit(path, raw):
    data, kind, machine, entry, flags, sections, symbols = read_elf(path)
    allocated = [s for s in sections if s["flags"] & 2 and s["size_bytes"]]
    initialized = [s for s in allocated if s["type"] != 8]
    start = min(s["address"] for s in initialized)
    end = max(s["address"] + s["size_bytes"] for s in initialized)
    if end - start > 1048576:
        raise ValueError("Initialized sections span more than the high work RAM")
    image = bytearray(end - start)
    for s in initialized:
        at = s["address"] - start
        image[at:at + s["size_bytes"]] = data[s["file_offset"]:s["file_offset"] + s["size_bytes"]]
    checks = {
        "executable_sh2_big_endian": kind == 2 and machine == 42 and flags & 31 == 2,
        "entry_and_image_start_06004000": entry == start == 0x06004000,
        "raw_matches_initialized_elf_sections": image == raw,
        "allocated_sections_below_reserved_master_stack": all(
            0x06004000 <= s["address"] < s["address"] + s["size_bytes"] <= 0x060FBC00 for s in allocated),
        "allocated_sections_do_not_overlap": all(
            a["address"] + a["size_bytes"] <= b["address"] or b["address"] + b["size_bytes"] <= a["address"]
            for i, a in enumerate(allocated) for b in allocated[i + 1:]),
    }
    return dict(path=str(path), sha256=digest(data), entry=hex(entry), checks=checks,
                allocated_sections=allocated, symbols=symbols,
                stack_lower_bound="0x060fbc00",
                remaining_static_gap_bytes=0x060FBC00 - max(s["address"] + s["size_bytes"] for s in allocated))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    project = args.project.resolve()
    iso, binary, ip = [(project / n).read_bytes() for n in ["game.iso", "game.bin", "game.ip.bin"]]
    cue = (project / "game.cue").read_text()
    errors = {k: [] for k in ["sync", "msf_mode", "payload", "edc", "reserved", "ecc_p", "ecc_q"]}
    sizes_ok = len(iso) % 2048 == 0 and len(binary) % 2352 == 0 and len(iso) // 2048 == len(binary) // 2352
    sectors = min(len(iso) // 2048, len(binary) // 2352)
    for lba in range(sectors):
        sector = binary[lba * 2352:(lba + 1) * 2352]
        frame = lba + 150
        header = bytes([base.bcd(frame // 4500), base.bcd(frame // 75 % 60), base.bcd(frame % 75), 1])
        checks = {
            "sync": sector[:12] == b"\0" + b"\xff" * 10 + b"\0",
            "msf_mode": sector[12:16] == header,
            "payload": sector[16:2064] == iso[lba * 2048:(lba + 1) * 2048],
            "edc": int.from_bytes(sector[2064:2068], "little") == base.edc(sector[:2064]),
            "reserved": sector[2068:2076] == bytes(8),
            "ecc_p": sector[2076:2248] == base.ecc(sector[12:2076], 86, 24, 2, 86),
            "ecc_q": sector[2248:2352] == base.ecc(sector[12:2248], 52, 43, 86, 88),
        }
        for key, good in checks.items():
            if not good:
                errors[key].append(lba)
    reader = base.pycdlib.PyCdlib()
    reader.open(str(project / "game.iso"))
    iso_metadata=json.loads((project/'game.iso.meta.json').read_text())
    encoded_manifest=iso_metadata.get('asset_encoding')
    asset_rows={}
    logical_checks=[]
    if encoded_manifest:
        manifest_path=project/'build/packed_assets.json'
        manifest_bytes=manifest_path.read_bytes()
        if digest(manifest_bytes)!=encoded_manifest['manifest_sha256']:
            raise ValueError('Packed-asset manifest does not match mastered ISO')
        asset_rows={r['name']:r for r in json.loads(manifest_bytes)['assets']}
        codec_spec=importlib.util.spec_from_file_location('twz1_check',project/'console/pack_assets.py')
        codec=importlib.util.module_from_spec(codec_spec);codec_spec.loader.exec_module(codec)
    files = []
    try:
        for path in sorted((project / "cd").rglob("*")):
            if not path.is_file():
                continue
            relative=path.relative_to(project/'cd').as_posix().upper()
            asset=asset_rows.get(relative)
            version=asset['iso_version'] if asset else 1
            name = "/" + relative + ";" + str(version)
            recovered = io.BytesIO()
            reader.get_file_from_iso_fp(recovered, iso_path=name)
            data = recovered.getvalue()
            if asset:
                decoded=codec.unpack(data) if asset['encoded'] else data
                logical_checks.append(len(decoded)==asset['original_bytes']
                    and digest(decoded)==asset['original_sha256']
                    and digest(data)==asset['stored_sha256']
                    and (len(data)<len(decoded) if asset['encoded'] else data==decoded))
            files.append(dict(iso_path=name, bytes=len(data), sha256=digest(data),
                              extent_lba=reader.get_record(iso_path=name).extent_location(),
                              matches_source=data == path.read_bytes()))
    finally:
        reader.close()
    raw = (project / "game.raw").read_bytes()
    elf = elf_audit(project / "game.elf", raw)
    checks = {
        "iso_bin_size_ratio": sizes_ok,
        "all_sectors_match_payload_edc_ecc": not any(errors.values()),
        "cue_single_binary_mode1_2352": len(re.findall(r"^\s*TRACK\s+", cue, re.M)) == 1 and
            bool(re.search(r'FILE\s+"game\.bin"\s+BINARY', cue)) and
            "TRACK 01 MODE1/2352" in cue and "INDEX 01 00:00:00" in cue,
        "saturn_ip_header": ip.startswith(b"SEGA SEGASATURN"),
        "ip_matches_system_area": iso[:len(ip)] == ip,
        "remaining_system_area_zero": iso[len(ip):32768] == bytes(32768 - len(ip)),
        "all_iso_files_match_sources": bool(files) and all(f["matches_source"] for f in files),
        "packed_assets_round_trip_and_raw_unchanged": not encoded_manifest or
            (len(logical_checks)==234 and all(logical_checks)),
        "boot_executable_matches_raw": (project / "cd/0.bin").read_bytes() == raw,
        "elf_layout_valid": all(elf["checks"].values()),
    }
    report = dict(schema=1, passed=all(checks.values()), checks=checks, project=str(project),
                  sectors_checked=sectors, sector_mismatches=errors, files=files, elf=elf,
                  images={n: dict(bytes=(project / n).stat().st_size, sha256=digest((project / n).read_bytes()))
                          for n in ["game.iso", "game.bin", "game.cue", "game.ip.bin"]},
                  scope="Read-only disc, content and static RAM layout checks. This is not gameplay or hardware validation.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(dict(output=str(args.output), passed=report["passed"], sectors=sectors)))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
