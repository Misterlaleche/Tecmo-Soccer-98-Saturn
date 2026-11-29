#!/usr/bin/env python3
"""Inspect the standalone native CD test independently, including payload RAM."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
from read_state_memory import load_state, memory_bytes
from verify_disc import read_elf, base

SMOKE = "magic version bytes phase attempts error started_frame finished_frame takeover_started init_result find_result read_result file_lba file_bytes required_bytes expected_fnv1a32 actual_fnv1a32 allocation_base payload_address allocation_bytes capacity guard_before_a guard_before_b guard_after_a guard_after_b guards_intact buffer_released passed sdk_cd_files_at_takeover sdk_cd_bytes_at_takeover".split()
STATUS = "code last_lba hirq response commands sectors_read batches fifo_bytes bytes_copied display_off_paces read_calls last_command requested_bytes capacity".split()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("state", type=Path)
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--asset", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    saved, _, fields, _ = load_state(a.state)
    _, high = memory_bytes(fields, "WorkRAMH")
    symbols = read_elf(a.project / "game.elf")[-1]

    def at(address, size):
        offset = (address & 0x1FFFFFFF) - 0x06000000
        if not 0 <= offset <= offset + size <= len(high):
            raise ValueError("Evidence outside high RAM")
        return high[offset:offset + size]

    symbol = symbols["_twc_cd_smoke"]
    raw = at(symbol["address"], symbol["size_bytes"])
    smoke = dict(zip(SMOKE, struct.unpack(">30I", raw[:120])))
    status = dict(zip(STATUS, struct.unpack(">14I", raw[120:176])))
    live_status = symbols["_twc_cd_status"]
    source = a.asset.read_bytes()
    reader = base.pycdlib.PyCdlib()
    reader.open(str(a.project / "game.iso"))
    entry = reader.get_record(iso_path="/TITLE_W.BIN;1")
    file_lba = entry.extent_location()
    reader.close()
    payload = at(smoke["payload_address"], len(source))
    guards = [smoke[k] for k in ["guard_before_a", "guard_before_b", "guard_after_a", "guard_after_b"]]
    checks = {
        "structure_identified": (smoke["magic"], smoke["version"], smoke["bytes"]) == (0x54434333, 1, 176),
        "one_native_read_completed": smoke["phase"] == 6 and smoke["attempts"] == 1 and smoke["passed"] == 1 and smoke["error"] == 0,
        "native_api_results_zero": smoke["init_result"] == smoke["find_result"] == smoke["read_result"] == status["code"] == 0,
        "root_lookup_matches_actual_iso_extent": smoke["file_lba"] == file_lba,
        "sizes_match_source": smoke["file_bytes"] == smoke["required_bytes"] == smoke["capacity"] == len(source) == 315936,
        "native_full_file_fingerprint": smoke["actual_fnv1a32"] == smoke["expected_fnv1a32"] == 0x70595BDD,
        "independent_full_payload_ram_matches_source": payload == source,
        "guard_words_intact": guards == [0x74637733, 0xA5C35A3C, 0xA5C35A3C, 0x74637733] and smoke["guards_intact"] == 1,
        "allocation_bounded_and_released": smoke["allocation_bytes"] == len(source) + 16 and smoke["payload_address"] == smoke["allocation_base"] + 8 and smoke["buffer_released"] == 1,
        "sdk_read_sequence_finished_before_takeover": smoke["takeover_started"] == 1 and smoke["sdk_cd_files_at_takeover"] == 4,
        "native_logical_bytes_exact": status["read_calls"] == 1 and status["bytes_copied"] == status["requested_bytes"] == len(source),
        "native_transport_includes_sector_padding_and_metadata": status["sectors_read"] >= (len(source) + 2047) // 2048 + 2 and status["fifo_bytes"] == status["sectors_read"] * 2048,
        "live_backend_status_matches_completed_snapshot": at(live_status["address"], live_status["size_bytes"]) == raw[120:176],
    }
    result = dict(schema=1, passed=all(checks.values()), checks=checks, smoke=smoke, backend=status,
                  state_sha256=sha(saved), source_sha256=sha(source), independently_read_payload_sha256=sha(payload),
                  actual_iso_extent_lba=file_lba,
                  scope="Native Saturn CD-register transport executed in Mednafen after SDK reads. Entire 315936-byte RAM payload is compared independently even after allocator release; no later allocation reused it. This does not demonstrate whole-game startup or real optical/MODE hardware timing.")
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(dict(output=str(a.output), passed=result["passed"], failed=[k for k, v in checks.items() if not v])))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
