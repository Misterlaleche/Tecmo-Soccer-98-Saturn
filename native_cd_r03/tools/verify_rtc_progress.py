#!/usr/bin/env python3
"""Verify bounded original-engine progress with checked CD/RTC compensation.

The resident verifier runs first. This adds checks for an active, error-free
original engine and a still-present original RTC guard. It does not establish
playable football or physical Saturn compatibility.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
sys.path.insert(0, str(ROOT / "native_cd_r03"))
from read_state_memory import load_state, memory_bytes
from report_profile import validate_report_profile
from verify_rtc_trace import EPR_SHA256, original_rejects, rtc_trap_target


def sha(data):
    return hashlib.sha256(data).hexdigest()


def valid_seconds(value):
    return value in {(n // 10) * 16 + n % 10 for n in range(60)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run_dir", type=Path)
    p.add_argument("--build-dir", type=Path, required=True)
    p.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    p.add_argument("--minimum-reads", type=int, default=24)
    a = p.parse_args()
    subprocess.run([sys.executable, str(Path(__file__).with_name("inspect_original.py")),
                    str(a.run_dir), "--build-dir", str(a.build_dir)], check=True,
                   capture_output=True, text=True)
    generic = json.loads((a.run_dir / "independent_validation.json").read_text())
    manifest = json.loads((a.build_dir / "payload_manifest.json").read_text())
    build = json.loads((a.build_dir / "build_report.json").read_text())
    states = list((a.run_dir / "emulator_state").rglob("*.mca"))
    stored, _, fields, _ = load_state(states[0])
    _, high = memory_bytes(fields, "WorkRAMH")
    epr = a.epr.read_bytes()
    if len(epr) != 0x100000 or sha(epr) != EPR_SHA256:
        raise ValueError("Wrong original program")
    symbols = manifest["kernel_symbols"]

    def words(symbol, count):
        return list(struct.unpack_from(f">{count}I", high,
                                       symbols[symbol]["address"] - 0x06000000))

    report = generic["report"]
    profile = validate_report_profile(report, manifest)
    frame = words("_twc_native_frame_state", 12)
    inputs = words("_twc_native_input_state", 22)
    adapters = words("_twc_game_adapter_report", 13)
    task = list(struct.unpack_from(">4I", high, 0x78108))
    saved = list(struct.unpack_from(">8I", high, 0xc4be0))
    rtc = high[0x5e162]
    checks = []

    def check(name, passed, detail=None):
        checks.append(dict(name=name, passed=bool(passed), detail=detail))

    check("same actual state passed independent resident checks",
          generic["passed"] and generic["state_sha256"] == sha(stored),
          len(generic["checks"]))
    check("explicit checked-rebase build", build.get("rtc_io_rebase_enabled")
          and build.get("compact_diagnostics")
          and "_twc_rtc_guard_begin" in symbols and "_twc_rtc_guard_end" in symbols)
    check("resident memory remains below private STV window",
          symbols["_kernel_end"]["address"] <= 0x06003d00,
          {"end": f"{symbols['_kernel_end']['address']:08x}"})
    check("active original engine without terminal stop or error",
          report["phase"] in (4, 5) and report["error"] == 0
          and report["trap_slot"] == 0)
    check("versioned rebase counter records qualified updates",
          report["version"] in (3, 4, 5) and report["bytes"] == 208
          and 0 < profile["observations"].get("rtc_rebases", 0) <= report["completed_reads"],
          profile["observations"].get("rtc_rebases"))
    check("initial resource workload completed",
          report["completed_reads"] >= a.minimum_reads, report["completed_reads"])
    check("native input and interrupt frame state records activity without errors",
          frame[8] > 0 and frame[9] > 0 and frame[10] == 0 and inputs[3] == 0,
          {"frames": frame[8], "clock": frame[9], "input_polls": inputs[1]})
    check("game table and sound adapter has no recorded error", adapters[1] == 0,
          {"table_completed": adapters[12], "sound_calls": adapters[2]})
    check("original guard decision instructions remain intact",
          high[0x36b78:0x36ca4] == epr[0x36b78:0x36ca4])
    check("guard remains an identified suspended original coroutine",
          task[0] >> 16 == 0x80 and task[1:] == [0x060c4be0, 0x06036b78, 0x060c4800]
          and saved[:2] == [0x06036b9a, 0x0607651c]
          and int.from_bytes(high[0x7651c:0x76520], "big") == 0x0605e15c)
    check("current guard observation has valid BCD seconds and does not reject",
          valid_seconds(saved[2]) and valid_seconds(rtc)
          and not original_rejects(saved[2], rtc),
          {"saved_seconds_hex": f"{saved[2]:08x}", "rtc_seconds_hex": f"{rtc:02x}"})
    check("diagnostic rejection hook remains installed",
          build.get("rtc_guard_trace_enabled")
          and int.from_bytes(high[0x36ca8:0x36cac], "big")
          == rtc_trap_target(manifest))
    check("master PC remains within resident or original program",
          0x06000d00 <= generic["machine"].get("PC", 0) < 0x060764d0,
          f"{generic['machine'].get('PC', 0):08x}")
    result = dict(schema=1, passed=all(x["passed"] for x in checks), checks=checks,
                  state_sha256=sha(stored), kernel_sha256=manifest["kernel_sha256"],
                  rebase_count=profile["observations"].get("rtc_rebases"), report_profile=profile,
                  completed_reads=report["completed_reads"], report=report,
                  task=[f"{x:08x}" for x in task],
                  saved_frame=[f"{x:08x}" for x in saved],
                  rtc_seconds_hex=f"{rtc:02x}", input_state=inputs, frame_state=frame,
                  scope="Bounded original execution with checked CD/RTC compensation. No claim of complete gameplay, audible sound or real Saturn hardware.")
    output = a.run_dir / "rtc_progress_verification.json"
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(dict(passed=result["passed"], checks=len(checks),
                          failed=[x["name"] for x in checks if not x["passed"]],
                          reads=result["completed_reads"], rebases=result["rebase_count"],
                          phase=report["phase"], output=str(output))))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
