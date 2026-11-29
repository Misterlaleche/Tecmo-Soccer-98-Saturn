#!/usr/bin/env python3
"""Read an existing native timing-begin capture; never run or alter the game.

The selected build must be the frozen build used by the capture. Receipt paths
are not followed for the state or disc: restored local artifacts are hashed.
A later controlled service trap is reported separately from timestamp evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "cd_environment"))
from read_state_memory import load_state, memory_bytes

INPUT_NAMES = ("magic poll_sequence credited_sequence last_error raw_port0 raw_port1 raw_port2 raw_port3 raw_port4 raw_port5 "
               "coins0 coins1 coins_processed credits_awarded starts0 starts1 continues0 continues1 "
               "dropped_notifications credit_limit credits remainder").split()
FRAME_NAMES = ("pad_raw0 pad_raw1 pad_samples pad_busy pad_connected pad_unsupported pad_last_sf pad_last_sr "
               "frames clock_counter last_error private_commits").split()
REPORT_NAMES = ("magic version bytes phase error trap_slot trap_return_pc trap_call_pc trap_sr trap_sp trap_gbr trap_vbr "
                "trap_r4 trap_r5 trap_r6 trap_r7 trap_r0 trap_r1 trap_r2 trap_r3 original_entry reset_enabled reset_calls "
                "reset_result config634_enabled fs_init_calls fs_ready ordinary_reads protected_reads completed_reads "
                "log_sequence last_destination last_size last_lba last_fnv1a32 last_caller preserved_retail_before "
                "preserved_retail_before_original copied_program_fnv1a32 window_address window_bytes window_seed").split()
STAMP_OFFSETS = {0x00: 0x240, 0x10: 0x230, 0x11: 0x234}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect(run_dir, build_dir, required_begins):
    receipt_path = run_dir / "run.json"
    receipt = json.loads(receipt_path.read_text())
    manifest_path = build_dir / "payload_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    symbols = manifest["kernel_symbols"]
    states = list((run_dir / "emulator_state").rglob("*.mca"))
    if len(states) != 1:
        raise ValueError("Exactly one completed-capture MCA is required")
    stored, _, fields, _ = load_state(states[0])
    _, ram = memory_bytes(fields, "WorkRAMH")

    def memory(address, size):
        offset = address - 0x06000000
        if offset < 0 or size < 0 or offset + size > len(ram):
            raise ValueError("Read outside high work RAM")
        return ram[offset:offset + size]

    def word(address):
        return int.from_bytes(memory(address, 4), "big")

    def address(name):
        return symbols[name]["address"]

    def block(name, names):
        size = 4 * len(names)
        if symbols[name]["bytes"] < size:
            raise ValueError("Recorded structure is smaller than the audited layout")
        return dict(zip(names, struct.unpack(">" + str(len(names)) + "I", memory(address(name), size))))

    checks = []

    def check(name, passed, detail=None):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    report = block("_twc_kernel_report", REPORT_NAMES)
    frame = block("_twc_native_frame_state", FRAME_NAMES)
    inp = block("_twc_native_input_state", INPUT_NAMES)
    kernel = (build_dir / "build/kernel.bin").read_bytes()
    live_kernel = memory(0x06000d00, len(kernel))
    disc_sha = file_sha(build_dir / "game.bin")
    disc_records = [x for x in receipt["input_images_before_run"] if x["role"] == "CUE-referenced emulator input"]
    check("actual MCA identity matches completed capture receipt", len(receipt["autosaves"]) == 1
          and sha(stored) == receipt["autosaves"][0]["sha256"])
    check("capture exited cleanly without changing its inputs", receipt["exit_code"] == 0
          and receipt["inputs_unchanged_during_run"])
    check("local frozen disc matches executed disc receipt", len(disc_records) == 1
          and disc_sha == disc_records[0]["sha256"], disc_sha)
    check("enabled bounded 688 profile", manifest.get("timing_begin_enabled") is True
          and manifest.get("timing_begin_supported_commands") == [0, 16, 17])
    check("all initialized resident code matches frozen build", len(kernel) == manifest["kernel_image_bytes"]
          and sha(kernel) == manifest["kernel_sha256"] and kernel == live_kernel,
          {"bytes": len(kernel), "live_sha256": sha(live_kernel)})
    check("resident remains below fixed private window", 0x06000d00 <= address("_kernel_binary_end")
          <= address("_kernel_end") <= 0x06003d00,
          {"resident_end": address("_kernel_end"), "remaining_bytes": 0x06003d00 - address("_kernel_end")})
    check("versioned report and private window identity", report["magic"] == 0x54574b34
          and report["version"] == manifest["report_version"] == 4
          and report["bytes"] == manifest["report_bytes"] == symbols["_twc_kernel_report"]["bytes"] == 208
          and report["window_address"] == 0x06003d00 and report["window_bytes"] == 0x300)
    clock_address = address("_twc_timing_clock")
    error_address = address("_twc_timing_backup_error")
    check("clock alias is the canonical 48-byte frame state's counter", symbols["_twc_native_frame_state"]["bytes"] == 48
          and clock_address == address("_twc_native_frame_state") + 36
          and word(clock_address) == frame["clock_counter"], clock_address)
    check("error alias is the existing 552-byte backup state's last_error", symbols["_twc_native_backup_state"]["bytes"] == 552
          and error_address == address("_twc_native_backup_state") + 548, error_address)
    timing = symbols["_twc_timing_begin"]
    offset = timing["address"] - 0x06000d00
    check("live 688 slot is bound to the exact 92-byte begin implementation", timing["bytes"] == 92
          and 0 <= offset <= len(kernel) - timing["bytes"]
          and manifest["timing_begin_slot_address"] == 0x06003d88
          and word(0x06003d88) == timing["address"]
          and memory(timing["address"], timing["bytes"]) == kernel[offset:offset + timing["bytes"]], timing)
    live_patches = []
    for patch in manifest["patches"]:
        if patch["raw_offset"] < 0x764d0:
            replacement = (bytes.fromhex(patch["replacement_hex"]) if "replacement_hex" in patch
                           else patch["replacement_be32"].to_bytes(4, "big"))
            live_patches.append({"raw_offset": patch["raw_offset"], "kind": patch["kind"],
                                 "passed": memory(0x06000000 + patch["raw_offset"], len(replacement)) == replacement})
    check("all surviving declared program patches match actual RAM", bool(live_patches)
          and all(x["passed"] for x in live_patches),
          {"count": len(live_patches), "failed": [x for x in live_patches if not x["passed"]]})
    slot = memory(0x06003d50, 1)[0]
    dirty = memory(0x06003d53, 1)[0]
    error = word(error_address)
    check("fresh slot0 remains selected", slot == 0, slot)
    check("dirty byte remains boolean; publication may already have cleared it", dirty in (0, 1), dirty)
    check("native input, frame and backup contain no reported error", inp["magic"] == 0x54494e31
          and inp["last_error"] == frame["last_error"] == error == 0,
          {"input": inp["last_error"], "frame": frame["last_error"], "backup": error})
    check("one credit is accounted for each accepted start", inp["credits_awarded"] >= inp["starts0"] + inp["starts1"]
          and inp["credits"] == inp["credits_awarded"] - inp["starts0"] - inp["starts1"])
    timestamps = {}
    for command, relative in STAMP_OFFSETS.items():
        value = word(0x06003d00 + relative)
        timestamps[f"{command:02x}"] = {"private_offset": relative, "address": 0x06003d00 + relative,
                                       "value": value, "counter_delta_modulo_u32": (frame["clock_counter"] - value) & 0xffffffff}
    expectations = []
    for command in required_begins:
        sample = timestamps[f"{command:02x}"]
        expectations.append({"name": f"begin {command:02x} has a nonzero timestamp at or before the captured clock",
                             "passed": sample["value"] != 0 and sample["counter_delta_modulo_u32"] < 0x80000000,
                             "detail": sample})
    cpu = {}
    for name in ("SH2-M", "SH2-S"):
        regs = struct.unpack("<16I", fields[(name, "R")][1])
        sr, gbr, vbr = struct.unpack("<3I", fields[(name, "CtrlRegs")][1])
        mach, macl, pr = struct.unpack("<3I", fields[(name, "SysRegs")][1])
        cpu[name] = {"pc": struct.unpack("<I", fields[(name, "PC")][1])[0], "pr": pr,
                     "sr": sr, "gbr": gbr, "vbr": vbr, "sp": regs[15], "r4_r7": list(regs[4:8])}
    terminal = report["phase"] == 255
    integrity = all(x["passed"] for x in checks)
    return {"schema": 1, "passed": integrity and all(x["passed"] for x in expectations),
            "integrity_passed": integrity, "checks": checks, "expectations": expectations,
            "state_sha256": sha(stored), "receipt_sha256": file_sha(receipt_path),
            "manifest_sha256": file_sha(manifest_path), "executed_disc_sha256": disc_sha,
            "kernel_sha256": sha(live_kernel), "timing_code_sha256": sha(memory(timing["address"], timing["bytes"])),
            "aliases": {"clock": clock_address, "backup_error": error_address,
                        "pending_start_edges": address("_twc_pending_start_edges")},
            "timestamps": timestamps, "clock_counter": frame["clock_counter"], "dirty": dirty,
            "selected_slot": slot, "backup_error": error, "input": inp, "frame": frame, "report": report,
            "selected_players": int.from_bytes(memory(0x06097148, 2), "big"),
            "game_inputs": {"held_p1": int.from_bytes(memory(0x06077f68, 2), "big"),
                            "held_p2": int.from_bytes(memory(0x06077f6a, 2), "big"),
                            "pressed_p1": int.from_bytes(memory(0x06077f6c, 2), "big"),
                            "pressed_p2": int.from_bytes(memory(0x06077f6e, 2), "big")},
            "cpu": cpu,
            "terminal_boundary": {"present": terminal, "slot": report["trap_slot"], "error": report["error"],
                                  "call_pc": report["trap_call_pc"], "return_pc": report["trap_return_pc"],
                                  "args_r4_r7": [report["trap_r" + str(n)] for n in range(4, 8)]},
            "scope": "Read-only code/binding/alias checks and captured timestamp/input state. This is not a general gameplay success test.",
            "limits": ["Counter values are not converted to guessed seconds.",
                       "Dirty=0 is permitted because the native tick commits private state and clears it.",
                       "A timestamp can legitimately be zero if a begin occurs at clock zero; --require-begins is an explicit nonzero checkpoint expectation, not a universal service invariant.",
                       "A later controlled trap is recorded separately and does not erase earlier timestamp evidence.",
                       "No elapsed-statistics implementation for selectors01/20/21, audible audio, physical hardware result or completed match is established.",
                       "The selected build must be the frozen build used by this state; newer build artifacts are rejected."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--build-dir", type=Path, default=ROOT / "native_cd_r03/original_boot")
    parser.add_argument("--require-begins", nargs="*", type=lambda text: int(text, 16), choices=tuple(STAMP_OFFSETS), default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.run_dir, args.build_dir, args.require_begins)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]),
                      "expectations": len(result["expectations"]), "clock": result["clock_counter"],
                      "timestamps": {k: v["value"] for k, v in result["timestamps"].items()},
                      "selected_players": result["selected_players"], "phase": result["report"]["phase"],
                      "terminal": result["terminal_boundary"],
                      "failed": [x["name"] for x in result["checks"] + result["expectations"] if not x["passed"]],
                      "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
