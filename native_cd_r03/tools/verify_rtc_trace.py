#!/usr/bin/env python3
"""Verify a real stop at the original RTC rejection before slave submission.

The diagnostic changes only the guard's private submitter literal. This tool
checks actual captured operands, original decision bytes and image identity;
it does not treat host exit success as successful game execution.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
from read_state_memory import load_state, memory_bytes
from inspect_original import NAMES, REPORT_LAYOUTS

EPR_SHA256 = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def signed8(n):
    return (n & 255) - (256 if n & 128 else 0)


def original_rejects(old, current):
    if signed8(old) == (current & 255):
        return False
    previous_tens = signed8(old & 0xf0)
    current_tens = signed8(current & 0xf0)
    if previous_tens == current_tens:
        return False
    next_tens = signed8(previous_tens + 0x10)
    if next_tens > 0x50:
        next_tens = 0
    return next_tens != current_tens


def rtc_trap_target(manifest):
    """Only the two audited layouts for the borrowed630 trap are accepted."""
    symbols = manifest["kernel_symbols"]
    if "_twc_trap_630" in symbols:
        if symbols["_twc_trap_630"]["bytes"] != 8:
            raise ValueError("Named630 trap must be exactly eight bytes")
        return symbols["_twc_trap_630"]["address"]
    return symbols["_twc_service_stubs"]["address"] + 16


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run_dir", type=Path)
    p.add_argument("--build-dir", type=Path, required=True)
    p.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    run = json.loads((a.run_dir / "run.json").read_text())
    manifest = json.loads((a.build_dir / "payload_manifest.json").read_text())
    states = list((a.run_dir / "emulator_state").rglob("*.mca"))
    if len(states) != 1:
        raise ValueError("Exactly one captured state required")
    stored, _, fields, _ = load_state(states[0])
    _, high = memory_bytes(fields, "WorkRAMH")
    epr = a.epr.read_bytes()
    if len(epr) != 0x100000 or sha(epr) != EPR_SHA256:
        raise ValueError("Wrong original program")
    symbols = manifest["kernel_symbols"]
    report_offset = symbols["_twc_kernel_report"]["address"] - 0x06000000
    report = dict(zip(NAMES, struct.unpack_from(">42I", high, report_offset)))
    regs = list(struct.unpack("<16I", fields[("SH2-M", "R")][1]))
    current = high[0x5e162]
    old = regs[13] & 255
    target = rtc_trap_target(manifest)
    patches = [x for x in manifest["patches"] if x["raw_offset"] == 0x36ca8]
    kernel = (a.build_dir / "build/kernel.bin").read_bytes()
    checks = []

    def check(name, value, detail=None):
        checks.append({"name": name, "passed": bool(value), "detail": detail})

    check("clean emulator exit with unchanged disc/firmware", run["exit_code"] == 0 and run["inputs_unchanged_during_run"])
    check("actual state identity", sha(stored) == run["autosaves"][0]["sha256"])
    image = next(x for x in run["input_images_before_run"] if x["role"] == "CUE-referenced emulator input")
    check("exact executed disc", sha((a.build_dir / "game.bin").read_bytes()) == image["sha256"])
    check("complete live initialized kernel unchanged", sha(kernel) == manifest["kernel_sha256"] and high[0xd00:0xd00+len(kernel)] == kernel)
    check("valid report and deliberate unused630 stop", report["magic"] == 0x54574b34 and (report["version"], report["bytes"]) in REPORT_LAYOUTS and report["phase"] == 255 and report["error"] == 0 and report["trap_slot"] == 0x06000630)
    check("stop is the rejected guard submission", report["trap_call_pc"] == 0x06036bcc and report["trap_return_pc"] == 0x06036bd0)
    check("one explicit guard-only submitter literal patch", len(patches) == 1 and patches[0].get("original_be32") == 0x0605a4f0 and patches[0].get("replacement_be32") == target)
    check("live literal targets unused630 stub", int.from_bytes(high[0x36ca8:0x36cac], "big") == target and regs[9] == target)
    check("original guard decision instructions intact", high[0x36b78:0x36ca4] == epr[0x36b78:0x36ca4])
    check("original RTC buffer pointer intact", int.from_bytes(high[0x7651c:0x76520], "big") == 0x0605e15c and regs[14] == 0x0607651c)
    check("callback arguments are original whole-RAM wipe", report["trap_r4"] == report["trap_r5"] == 0x06036bd4)
    check("captured operands actually reject", original_rejects(old, current), {"old_seconds_hex": f"{old:02x}", "current_seconds_hex": f"{current:02x}"})
    check("current tens preserved from actual comparison", report["trap_r0"] == (current & 0xf0) and report["trap_r6"] == (current & 0xf0))
    check("normal original boot and completed CD activity", report["reset_result"] == 0 and report["reset_calls"] == 1 and report["fs_ready"] == 1 and report["completed_reads"] > 0)
    result = {"schema": 1, "passed": all(x["passed"] for x in checks), "checks": checks,
              "state_sha256": sha(stored), "disc_sha256": image["sha256"],
              "manifest_sha256": sha((a.build_dir / "payload_manifest.json").read_bytes()),
              "old_seconds_hex": f"{old:02x}", "current_seconds_hex": f"{current:02x}",
              "master_registers": [f"{x:08x}" for x in regs], "report": report,
              "scope": "Actual original rejected RTC branch before slave submission. This establishes the destructive decision, not by itself which delay caused the RTC gap."}
    out = a.output or a.run_dir / "rtc_trace_verification.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks), "failed": [x["name"] for x in checks if not x["passed"]],
                      "old": f"{old:02x}", "current": f"{current:02x}", "report": str(out)}))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
