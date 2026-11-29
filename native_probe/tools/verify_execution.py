#!/usr/bin/env python3
"""Independently inspect actual Mednafen RAM after the two automatic CD runs.

This reads emulator evidence; it does not execute or simulate original code.
The delivered ELF supplies symbol addresses, avoiding fixed test RAM locations.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
STATE_READER = ROOT.parent / "cd_environment/read_state_memory.py"
IDENTITY = [0x10000, 0, 0, 0, 0, 0x10000, 0, 0, 0, 0, 0x10000, 0]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(state, elf, raw, payload_dir):
    spec = importlib.util.spec_from_file_location("state_reader", STATE_READER)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    _, _, fields, _ = reader.load_state(state)
    _, memory = reader.memory_bytes(fields, "WorkRAMH")
    listing = subprocess.run(["nm", "-S", "--defined-only", str(elf)],
                             check=True, capture_output=True, text=True).stdout
    symbols = {}
    for line in listing.splitlines():
        parts = line.split()
        if len(parts) == 4:
            symbols[parts[3]] = (int(parts[0], 16), int(parts[1], 16))

    def region(symbol, size):
        address, recorded_size = symbols[symbol]
        if recorded_size != size or not 0x06000000 <= address <= 0x06100000 - size:
            raise ValueError(f"Unexpected symbol layout: {symbol}")
        start = address - 0x06000000
        return address, memory[start:start + size]

    runtime_address, runtime_bytes = region("_twc_runtime", 36)
    report_address, report_bytes = region("_twc_report", 260)
    workspace_address, workspace = region("_workspace", 536)
    runtime = dict(zip(("magic", "version", "phase", "runs", "load_error",
                        "total_original_calls", "cd_bytes", "cd_files", "cd_vblanks"),
                       struct.unpack(">9I", runtime_bytes)))
    words = struct.unpack(">65I", report_bytes)
    report = dict(zip(("code", "passed_checks", "calls_completed", "failed_case",
                       "failure_offset", "expected", "actual", "matrix_fingerprint",
                       "flag_fingerprint", "matrix_return", "matrix_address"), words[:11]))
    report.update(matrix_values=list(words[11:23]), flag_before=list(words[23:27]),
                  flag_after=list(words[27:31]), flag_return=list(words[31:35]))
    traces = [dict(zip(("gbr_before", "gbr_after", "sp_before", "sp_after",
                        "sr_before", "sr_after"), words[start:start + 6]))
              for start in range(35, 65, 6)]
    report["calls"] = traces
    checks = {}
    checks["state_byte_order_matches_program_start"] = memory[0x4000:0x4100] == raw.read_bytes()[:256]
    checks["two_completed_runs_without_load_error"] = (
        runtime["magic"] == 0x54574331 and runtime["version"] == 1
        and runtime["phase"] == 2 and runtime["runs"] == 2
        and runtime["load_error"] == 0 and runtime["total_original_calls"] == 10)
    checks["four_cd_sector_reads"] = runtime["cd_files"] == 4 and runtime["cd_bytes"] == 8192
    checks["native_report_passes_all_groups"] = (
        report["code"] == 0 and report["passed_checks"] == 0x1f
        and report["calls_completed"] == 5 and report["failed_case"] == 0xffffffff)
    checks["report_identity_and_return"] = report["matrix_values"] == IDENTITY and report["matrix_return"] == 1
    checks["flag_cases_and_signed_return"] = (
        report["flag_before"] == [0, 0x1234, 0x8001, 0xffff]
        and report["flag_after"] == [0x8000, 0x9234, 0x8001, 0xffff]
        and report["flag_return"] == [0xffff8000, 0xffff9234, 0xffff8001, 0xffffffff])
    checks["caller_register_context_restored"] = all(
        trace[f"{name}_before"] == trace[f"{name}_after"]
        for trace in traces for name in ("gbr", "sp", "sr"))
    matrix_original = (payload_dir / "MATINIT.BIN").read_bytes()
    flag_original = (payload_dir / "FLAGSET.BIN").read_bytes()
    checks["original_opcode_bytes_unchanged_in_workspace"] = (
        workspace[16:16 + 108] == matrix_original[:108]
        and workspace[204:230] == flag_original)
    checks["actual_matrix_in_ram_is_identity"] = (
        list(struct.unpack(">12I", workspace[124:172])) == IDENTITY
        and report["matrix_address"] == workspace_address + 124)
    checks["actual_final_flag_scratch_is_bounded"] = (
        workspace[264:520] == b"\xa5" * 192 + b"\xff\xff" + b"\xa5" * 62)
    checks["actual_all_workspace_guards_intact"] = all(
        workspace[start:end] == b"\xd7" * (end - start)
        for start, end in ((0, 16), (172, 188), (188, 204), (230, 232),
                           (232, 248), (248, 264), (520, 536)))
    return {
        "ok": all(checks.values()), "checks": checks,
        "evidence_kind": "Actual emulator save-state RAM; independently parsed after native execution",
        "state_sha256": digest(state), "elf_sha256": digest(elf), "raw_sha256": digest(raw),
        "symbols": {"runtime": hex(runtime_address), "report": hex(report_address),
                    "workspace": hex(workspace_address)},
        "runtime": runtime, "report": report,
        "workspace_hex": workspace.hex(),
        "cd_note": "SDK stats count 2048-byte sector transfers: four reads =8192 bytes; two payload pairs contain364 logical bytes.",
        "scope": "Two self-contained original helpers; not original game initialization, graphics, audio, protection or gameplay.",
        "hardware_tested": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    parser.add_argument("--elf", type=Path, default=ROOT / "game.elf")
    parser.add_argument("--raw", type=Path, default=ROOT / "game.raw")
    parser.add_argument("--payload-dir", type=Path, default=ROOT / "cd")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.state, args.elf, args.raw, args.payload_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"ok": result["ok"], "checks": result["checks"], "output": str(args.output)}))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
