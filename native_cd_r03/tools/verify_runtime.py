#!/usr/bin/env python3
"""Independently compare R03 Mednafen RAM/VRAM with source assets and SH-2 code."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
from read_state_memory import load_state, memory_bytes
from verify_disc import read_elf

RUNTIME_FIELDS = "magic version bytes phase frame phase_frame resource_id pending_id transition_requests resources_completed completed_resource_mask error keys_down keys_held manual_transitions auto_transitions diagnostics screen_width screen_height brightness_signed cd_physical_bytes cd_files cd_vblanks logical_bytes_loaded last_logical_bytes last_fnv1a32 held_frames texture_count heap_percent resident_cpu_resource_bytes".split()
IMPORT_FIELDS = "magic version bytes code_ready palette_code_fnv1a32 texture_code_fnv1a32 error failed_index expected actual palette_calls_completed texture_calls_completed bridge_calls_attempted bridge_copies_completed bridge_bytes_copied source_resource_id guards_intact".split()
CALL_FIELDS = "entry source argument5 argument6 gbr_before gbr_after sp_before sp_after sr_before sr_after result".split()
RESOURCE_FIELDS = "id load_attempts completed_loads logical_bytes expected_fnv1a32 actual_fnv1a32 source_fs_start palette_address palette_colors palette_source_fnv1a32 palette_ram_fnv1a32 texture_count pixel_bytes native_calls_completed bridge_copies_completed bridge_bytes_copied verify_mask error".split()
TEXTURE_FIELDS = "width height format payload_offset pixel_bytes sprite_id vram_address source_fnv1a32 vram_fnv1a32 definition_address".split()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fnv(data):
    result = 2166136261
    for byte in data:
        result = ((result ^ byte) * 16777619) & 0xFFFFFFFF
    return result


def decode_words(raw, fields):
    if len(raw) != len(fields) * 4:
        raise ValueError("Unexpected evidence structure size")
    return dict(zip(fields, struct.unpack(">" + "I" * len(fields), raw)))


def swapped_words(raw):
    result = bytearray(len(raw))
    result[0::2], result[1::2] = raw[1::2], raw[0::2]
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    stored, _, state_fields, _ = load_state(args.state)
    _, high = memory_bytes(state_fields, "WorkRAMH")
    vram = swapped_words(state_fields[("VDP1", "VRAM")][1])
    cram = swapped_words(state_fields[("VDP2", "CRAM")][1])
    elf_raw, _, _, _, _, sections, symbols = read_elf(args.project / "game.elf")

    def high_at(address, length):
        physical = address & 0x1FFFFFFF
        offset = physical - 0x06000000
        if not 0 <= offset <= offset + length <= len(high):
            raise ValueError(f"High-RAM range invalid: {address:x}+{length:x}")
        return high[offset:offset + length]

    def symbol_bytes(name):
        symbol = symbols[name]
        return high_at(symbol["address"], symbol["size_bytes"])

    runtime = decode_words(symbol_bytes("_twc_runtime"), RUNTIME_FIELDS)
    raw_import = symbol_bytes("_twc_import_evidence")
    imp = decode_words(raw_import[:68], IMPORT_FIELDS)
    imp["palette_call"] = decode_words(raw_import[68:112], CALL_FIELDS)
    imp["texture_call"] = decode_words(raw_import[112:156], CALL_FIELDS)
    record_bytes = symbol_bytes("_twc_resource_records")
    records = []
    for i in range(2):
        raw = record_bytes[i * 232:(i + 1) * 232]
        record = decode_words(raw[:72], RESOURCE_FIELDS)
        record["textures"] = [decode_words(raw[72 + j * 40:112 + j * 40], TEXTURE_FIELDS) for j in range(4)]
        records.append(record)

    manifest = json.loads((args.assets / "export_manifest.json").read_text())
    expected = {r["name"]: r for r in manifest["resources"]}
    names = ["TECMO.DAT", "TITLE_W.BIN"]
    asset_evidence = []
    for i, (name, record) in enumerate(zip(names, records)):
        asset = (args.assets / name).read_bytes()
        layout = expected[name]["layout"]
        checks = {
            "prepared_asset_matches_export_hash": sha(asset) == expected[name]["sha256"],
            "correct_resource_identity": record["id"] == i + 1 and record["source_fs_start"] == expected[name]["source_fs_start"],
            "read_length_and_hash_match_actual_file": record["logical_bytes"] == len(asset) and record["actual_fnv1a32"] == record["expected_fnv1a32"] == fnv(asset),
            "native_import_was_completed": record["completed_loads"] >= 1 and record["native_calls_completed"] == 2,
            "all_runtime_checks_passed": record["verify_mask"] == 31 and record["error"] == 0,
            "recorded_palette_matches_source": record["palette_colors"] == 256 and record["palette_source_fnv1a32"] == record["palette_ram_fnv1a32"] == fnv(asset[12:524]),
            "texture_count_matches_source": record["texture_count"] == len(layout["textures"]),
            "copy_count_and_bytes_match_source": record["bridge_copies_completed"] == 1 + len(layout["textures"]) and record["bridge_bytes_copied"] == 512 + sum(t["bytes"] for t in layout["textures"]),
        }
        for j, spec in enumerate(layout["textures"]):
            texture = record["textures"][j]
            pixels = asset[spec["payload_offset"]:spec["payload_offset"] + spec["bytes"]]
            checks[f"texture_{j}_metadata_and_recorded_hash"] = (
                texture["width"] == spec["width"] and texture["height"] == spec["height"] and texture["format"] == spec["mode"] and
                texture["payload_offset"] == spec["payload_offset"] and texture["pixel_bytes"] == spec["bytes"] and
                texture["source_fnv1a32"] == texture["vram_fnv1a32"] == fnv(pixels))
            if record["id"] == runtime["resource_id"]:
                at = (texture["vram_address"] & 0x1FFFFFFF) - 0x05C00000
                if not 0 <= at <= at + len(pixels) <= len(vram):
                    raise ValueError("Live texture is outside VDP1 VRAM")
                actual_pixels = vram[at:at + len(pixels)]
                checks[f"texture_{j}_live_vram_equals_source_bytes"] = actual_pixels == pixels
                row = high_at(texture["definition_address"], 8)
                width, height, adr, size = struct.unpack(">HHHH", row)
                checks[f"texture_{j}_live_definition_is_original_result"] = (
                    (width, height, adr, size) == (spec["width"], spec["height"], at >> 3, ((spec["width"] & 0x1F8) << 5) | spec["height"]))
        if record["id"] == runtime["resource_id"]:
            at = (record["palette_address"] & 0x1FFFFFFF) - 0x05F00000
            checks["live_cram_equals_original_palette"] = 0 <= at <= len(cram) - 512 and cram[at:at + 512] == asset[12:524]
        asset_evidence.append(dict(name=name, checks=checks, passed=all(checks.values()), record=record))

    code_checks = {}
    source_manifest = json.loads((args.project / "import_manifest.json").read_text())
    for item, short in zip(source_manifest["slices"], ["palette", "texture"]):
        source = (args.project / item["file"]).read_bytes()
        code_checks[short + "_unchanged_cd_source_hash"] = sha(source) == item["sha256"]
        code_checks[short + "_pristine_ram_matches_source"] = symbol_bytes("_pristine_" + short) == source
        block = symbol_bytes("_" + short + "_code")
        code_checks[short + "_code_guards_intact"] = block[:4] == bytes.fromhex("13579bdf") and block[-4:] == bytes.fromhex("2468ace0")
        wanted = bytearray(source)
        if short == "palette":
            bindings = {0xA0: symbols["_twc_import_copy_bridge"]["address"]}
        else:
            texture = records[runtime["resource_id"] - 1]["textures"][0]
            at = (texture["vram_address"] & 0x1FFFFFFF) - 0x05C00000
            bindings = {0x158: texture["definition_address"], 0x160: at,
                        0x164: symbols["_twc_import_arithmetic_shift"]["address"],
                        0x168: texture["vram_address"], 0x16C: symbols["_twc_import_copy_bridge"]["address"]}
        for offset, value in bindings.items():
            struct.pack_into(">I", wanted, offset, value)
        code_checks[short + "_code_differs_only_in_documented_dependency_literals"] = block[4:-4] == wanted
        call = imp[short + "_call"]
        code_checks[short + "_call_used_original_code"] = call["entry"] == symbols["_" + short + "_code"]["address"] + 4
        code_checks[short + "_call_restored_context"] = call["gbr_before"] == call["gbr_after"] and call["sp_before"] == call["sp_after"] and call["sr_before"] & 0xF0 == call["sr_after"] & 0xF0

    text_sections = [s for s in sections if s["flags"] & 2 and s["name"] in [".text", ".rodata", ".init"]]
    code_checks["immutable_executable_sections_match_elf"] = all(high_at(s["address"], s["size_bytes"]) == elf_raw[s["file_offset"]:s["file_offset"] + s["size_bytes"]] for s in text_sections)
    checks = {
        "runtime_structure": (runtime["magic"], runtime["version"], runtime["bytes"]) == (0x54575233, 3, 120),
        "title_reached_and_held_without_error": runtime["resource_id"] == 2 and runtime["phase"] == 4 and runtime["held_frames"] > 0 and runtime["error"] == 0,
        "logo_and_title_completed": runtime["completed_resource_mask"] == 3 and runtime["resources_completed"] >= 2 and sum(r["completed_loads"] for r in records) == runtime["resources_completed"],
        "native_import_structure": (imp["magic"], imp["version"], imp["bytes"], imp["code_ready"], imp["error"], imp["guards_intact"]) == (0x54574933, 3, 156, 1, 0, 1),
        "native_call_count": imp["palette_calls_completed"] == imp["texture_calls_completed"] == runtime["resources_completed"],
        "all_bridge_calls_completed": imp["bridge_calls_attempted"] == imp["bridge_copies_completed"] == sum(r["completed_loads"] * (1 + r["texture_count"]) for r in records),
        "bridge_byte_count_matches_completed_resources": imp["bridge_bytes_copied"] == sum(r["completed_loads"] * (512 + r["pixel_bytes"]) for r in records),
        "logical_cd_bytes_match_complete_reads": runtime["logical_bytes_loaded"] == 532 + sum(r["completed_loads"] * r["logical_bytes"] for r in records),
        "resource_cpu_buffer_released": runtime["resident_cpu_resource_bytes"] == 0,
        "display_resolution": (runtime["screen_width"], runtime["screen_height"]) == (352, 224),
        "cd_reads_observed": runtime["cd_files"] >= 4 and runtime["cd_physical_bytes"] >= 378880,
        "assets_and_live_vram_pass": all(r["passed"] for r in asset_evidence),
        "original_code_and_context_pass": all(code_checks.values()),
    }
    result = dict(schema=1, passed=all(checks.values()), checks=checks, runtime=runtime,
                  native_import=imp, original_code_checks=code_checks, resources=asset_evidence,
                  state_sha256=sha(stored), elf_sha256=sha(elf_raw),
                  evidence_scope="Independent final RAM, CRAM and VDP1 VRAM inspection. Previous logo VRAM was overwritten by title; its earlier comparisons are recorded runtime evidence. This is original asset/importer execution, not the original game loop.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(dict(output=str(args.output), passed=result["passed"], failed=[k for k, v in checks.items() if not v])))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
