#!/usr/bin/env python3
"""Export three original protected resources, preserving the native read ABI.

All chip hashes are checked before decoding. The tool never patches a ROM or
infers missing input. Copyrighted decoded resources remain separate from tools.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXPECTED = {
    "mpr20821.12": (0x400000, "2d930d23", "5fcaf4257f3639cb3aa407d2936f616499a09d97"),
    "mpr20822.13": (0x400000, "8b33a5e2", "d5689ac8aad63509febe9aa4077351be09b2d8d4"),
    "mpr20823.14": (0x400000, "6e6d4e95", "c387d03ba27580c62ac0bf780915fdf41552df6f"),
    "mpr20824.15": (0x400000, "4cf18a25", "310961a5f114fea8938a3f514dffd5231e910a5a"),
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fnv1a32(data: bytes) -> str:
    value = 0x811c9dc5
    for byte in data:
        value = ((value ^ byte) * 0x01000193) & 0xffffffff
    return f"{value:08x}"


def verified_filesystem(chip_dir: Path) -> tuple[bytes, list[dict]]:
    fs = bytearray()
    records = []
    for name, expected in EXPECTED.items():
        raw = (chip_dir / name).read_bytes()
        identity = (len(raw), f"{zlib.crc32(raw) & 0xffffffff:08x}", hashlib.sha1(raw).hexdigest())
        if identity != expected:
            raise ValueError(f"Unverified chip {name}: {identity!r}")
        swapped = bytearray(len(raw))
        swapped[0::2] = raw[1::2]
        swapped[1::2] = raw[0::2]
        fs.extend(swapped)
        records.append({"name": name, "bytes": len(raw), "crc32": identity[1], "sha1": identity[2], "sha256": sha(raw)})
    return bytes(fs), records


def inspect_prefix(resource: bytes) -> dict:
    if len(resource) < 16:
        raise ValueError("Resource header is truncated")
    banks = struct.unpack_from(">I", resource, 8)[0]
    secondary = 12 + 32 * banks
    if secondary + 4 > len(resource):
        raise ValueError("Palette count exceeds resource span")
    images = struct.unpack_from(">I", resource, secondary)[0]
    prefix = secondary + 4 + images * 4
    if prefix > len(resource):
        raise ValueError("Texture descriptor count exceeds resource span")
    descriptors = []
    for i in range(images):
        width, height, mode = struct.unpack_from(">HBB", resource, secondary + 4 + i * 4)
        if width == 0 or height == 0:
            raise ValueError("Zero-size texture")
        descriptors.append({"index": i, "width": width, "height": height, "mode": mode,
                            "descriptor_offset": secondary + 4 + i * 4})
    return {"tag": resource[:8].decode("ascii"), "palette_banks_16_colors": banks,
            "palette_colors": banks * 16, "palette_offset": 12,
            "palette_bytes": banks * 32, "textures": descriptors,
            "clear_prefix_bytes": prefix}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chips", type=Path, default=ROOT / "intake_r02/recovered")
    parser.add_argument("--catalog", type=Path, default=ROOT / "intake_r02/catalog/catalog.json")
    parser.add_argument("--out", type=Path, default=HERE.parent / "assets")
    parser.add_argument("--decoder", type=Path, default=HERE / "build/decode_stream")
    parser.add_argument("--all-files", action="store_true", help="Also export all 234 bounded spans; only the three established protected resources are replaced by decoded bytes")
    args = parser.parse_args()
    fs, chip_records = verified_filesystem(args.chips)
    catalog = json.loads(args.catalog.read_text())
    args.out.mkdir(parents=True, exist_ok=True)
    dependency_files = [HERE / "decode_stream.cpp", HERE / "vendor/native_crypt5881.cpp", HERE / "vendor/native_crypt5881.hpp"]
    if not args.decoder.exists() or any(path.stat().st_mtime_ns > args.decoder.stat().st_mtime_ns for path in dependency_files):
        args.decoder.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["c++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(HERE / "decode_stream.cpp"), str(HERE / "vendor/native_crypt5881.cpp"),
                        "-o", str(args.decoder)], check=True)
    report = {"schema": "twc98-protected-export-v1", "game_key": "05200913", "subkey": "1212",
              "decoder_source_commit": "317383cfd3efc4e1f094748629948fe392bafbf8",
              "chips": chip_records, "resources": [], "claims": "Host protection decode and structural validation; not full game execution"}
    for tx in catalog["known_protected_transactions"]:
        name = tx["name"]
        if name not in {"TECMO.DAT", "TITLE_S.BIN", "TITLE_W.BIN"}:
            continue
        start, end = tx["fs_start"], tx["fs_end_exclusive"]
        if not 0 <= start < end <= len(fs):
            raise ValueError(f"Invalid directory span for {name}")
        source = fs[start:end]
        info = inspect_prefix(source)
        prefix = info["clear_prefix_bytes"]
        encrypted_start = start + prefix
        output_bytes = (end - encrypted_start) & ~3
        if end - encrypted_start != output_bytes:
            raise ValueError("Unexpected non-longword resource tail")
        source_word = (0x400000 + encrypted_start) // 2
        if (prefix != tx["clear_prefix_bytes"] or source_word != tx["source_word_address"]
                or output_bytes != tx["requested_output_bytes"]
                or sha(source[:prefix]) != tx["clear_prefix_sha256"]):
            raise ValueError(f"Resource contract differs from original-reader audit: {name}")
        if any(item["mode"] != 2 for item in info["textures"]):
            raise ValueError("This export validates only the observed mode-2 textures")
        pixel_bytes = sum(item["width"] * item["height"] for item in info["textures"])
        if pixel_bytes != output_bytes:
            raise ValueError("Texture dimension total differs from native requested output length")
        stem = name.replace(".", "_")
        tail_path = args.out / (stem + ".tail.bin")
        stats_path = args.out / (stem + ".reads.json")
        subprocess.run([str(args.decoder), str(args.chips), hex(source_word), str(output_bytes),
                        str(start), str(end), str(tail_path), str(stats_path)], check=True)
        tail = tail_path.read_bytes()
        stats = json.loads(stats_path.read_text())
        if len(tail) != output_bytes or stats["status"] != "ok":
            raise ValueError("Decoder did not produce the requested bytes")
        complete = source[:prefix] + tail
        output_path = args.out / name
        output_path.write_bytes(complete)
        offset = prefix
        for texture in info["textures"]:
            size = texture["width"] * texture["height"]
            texture.update({"payload_offset": offset, "bytes": size, "sha256": sha(complete[offset:offset+size])})
            offset += size
        item = {"name": name, "path": str(output_path), "bytes": len(complete), "sha256": sha(complete),
                "crc32": f"{zlib.crc32(complete) & 0xffffffff:08x}", "fnv1a32": fnv1a32(complete),
                "clear_prefix_sha256": sha(source[:prefix]), "decoded_tail_sha256": sha(tail),
                "source_word": source_word, "source_fs_start": start, "source_fs_end_exclusive": end,
                "encrypted_start_fs": encrypted_start, "layout": info, "decoder_reads": stats}
        report["resources"].append(item)
        print(json.dumps({"name": name, "bytes": len(complete), "sha256": sha(complete),
                          "source_bytes_read": stats["source_bytes_read"],
                          "out_of_span_reads": stats["source_reads_outside_resource_span"]}))
    if args.all_files:
        directory = args.out / "filesystem"
        directory.mkdir(parents=True, exist_ok=True)
        decoded_by_name = {item["name"]: item for item in report["resources"]}
        files = []
        for entry in catalog["entries"]:
            start, end = entry["fs_start"], entry["fs_end_exclusive"]
            if end is None:
                continue
            name = entry["name"]
            if Path(name).name != name or name in {".", ".."} or not 0 <= start <= end <= len(fs):
                raise ValueError("Invalid catalog filename or range")
            if name in decoded_by_name:
                data = (args.out / name).read_bytes()
                treatment = "original_protected_reader_output"
            else:
                data = fs[start:end]
                treatment = "unchanged_cpu_order_span; protection_classification_not_established"
            (directory / name).write_bytes(data)
            files.append({"name": name, "bytes": len(data), "sha256": sha(data), "fs_start": start,
                          "fs_end_exclusive": end, "treatment": treatment})
        (directory / "catalog_manifest.json").write_text(json.dumps({"schema": "twc98-cd-span-export-v1", "files": files,
            "unsized_terminal_record_exported": False, "classification_note": "Only TECMO.DAT, TITLE_S.BIN and TITLE_W.BIN are proven protected-reader outputs; all other spans remain unchanged, with protection classification unproven."}, indent=2) + "\n")
        report["all_bounded_spans"] = {"directory": str(directory), "count": len(files), "bytes": sum(item["bytes"] for item in files)}
    (args.out / "export_manifest.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
