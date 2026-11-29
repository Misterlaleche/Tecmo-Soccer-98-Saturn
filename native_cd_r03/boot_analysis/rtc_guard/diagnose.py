#!/usr/bin/env python3
"""Read-only source/capture diagnosis of the original RTC guard and WRAM wipe.

Writes analysis JSON/disassembly only. Does not patch code, modify inputs,
resume a state or launch an emulator.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
from read_state_memory import load_state, memory_bytes

EPR_SHA256 = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
RANGES = [
    (0x4124, 0x4138, "RTC pointer establishment"),
    (0x5782, 0x578a, "Guard process0d creation"),
    (0x54f0, 0x5512, "Process table indexing and saved stack"),
    (0x5634, 0x5668, "Coroutine yield/register frame"),
    (0x36b78, 0x36bea, "RTC guard and destructive callback"),
    (0x36ca4, 0x36cc8, "Guard/clear literals; data, not executable instructions"),
    (0x5a4f0, 0x5a504, "SGL slave command0x30 submission"),
    (0x62b96, 0x62bb0, "Slave command dispatch"),
    (0x62c38, 0x62c64, "Generic slave callback wrapper"),
    (0x9bfe, 0x9c28, "Synchronous zero-fill wrapper"),
    (0x5d32c, 0x5d39a, "DMA mode configuration"),
    (0x5d3cc, 0x5d3da, "DMA completion wait"),
    (0x5d9c8, 0x5d9d8, "SGL SMPC status pointer initialization"),
    (0x628bc, 0x628f8, "INTBACK status/RTC copy"),
    (0x5e9c8, 0x5e9d2, "Default synchronization callback installation"),
    (0x5e9f0, 0x5e9f4, "Default synchronization callback"),
    (0x5edd8, 0x5ede4, "Master saved-PR origin"),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def signed8(value):
    value &= 255
    return value - 256 if value & 128 else value


def guard_decision(previous, current):
    """Exact byte/sign operations of original36b9a..36bc8."""
    current &= 255
    if signed8(previous) == current:
        return "continue_waiting_for_change"
    old_tens = signed8(previous & 0xf0)
    new_tens = signed8(current & 0xf0)
    if old_tens == new_tens:
        return "accept_same_decade"
    candidate = signed8(old_tens + 0x10)
    if candidate > 0x50:
        candidate = 0
    return "accept_next_decade" if candidate == new_tens else "enqueue_wram_wipe"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    p.add_argument("--evidence", type=Path, default=ROOT / "native_cd_r03/original_boot/evidence")
    p.add_argument("--disassembler", type=Path, default=ROOT / "research_hw/dasm/sh2_dasm")
    p.add_argument("--out", type=Path, default=HERE)
    a = p.parse_args()
    epr = a.epr.read_bytes()
    if len(epr) != 0x100000 or sha(epr) != EPR_SHA256:
        raise ValueError("Exact verified World Cup program required")
    u32 = lambda at: int.from_bytes(epr[at:at + 4], "big")
    u16 = lambda at: int.from_bytes(epr[at:at + 2], "big")
    checks = {
        "guard_entry_literal": u32(0x5800) == 0x06036b78,
        "guard_uses_rtc_pointer": u32(0x36cb0) == 0x0607651c,
        "wipe_literal": u32(0x36cb4) == 0x06036bd4,
        "wipe_length_and_destinations": [u32(x) for x in (0x36cb8, 0x36cbc, 0x36cc4)] == [0x100000, 0x200000, 0x6000000],
        "wipe_uses_sync_clear": u32(0x36cc0) == 0x06009bfe,
        "clear_mode_index17": u16(0x9c02) == 0xe711,
        "dma_mode17_fixed_source_increment_destination_long": u16(0x5d3a0 + 17 * 2) == 0x4a01,
        "command30_selects_generic_callback": u32(0x62bec + 0x30) == 0x06062c38,
        "master_callback_load_jsr": epr[0x5edd8:0x5edde].hex() == "c6f2400b0009",
        "master_default_callback_rts_nop": epr[0x5e9f0:0x5e9f4].hex() == "000b0009",
    }
    if not all(checks.values()):
        raise ValueError(checks)
    cases = [(0x48, 0x51, "accept_next_decade"),
             (0x31, 0x54, "enqueue_wram_wipe"),
             (0x59, 0x00, "accept_next_decade"),
             (0x31, 0x39, "accept_same_decade"),
             (0x31, 0x31, "continue_waiting_for_change")]
    for old, new, expected in cases:
        if guard_decision(old, new) != expected:
            raise AssertionError((old, new, expected))
    result = {"schema": 1, "source_epr_sha256": sha(epr), "source_checks": checks,
              "source_ranges": [{"raw_start": lo, "raw_end_exclusive": hi, "purpose": title,
                                 "sha256": sha(epr[lo:hi])} for lo, hi, title in RANGES],
              "predicate_cases": [{"old_hex": f"{x:02x}", "new_hex": f"{y:02x}", "decision": z}
                                  for x, y, z in cases], "captures": []}
    for run in ("run04", "run05", "run06", "run07"):
        folder = a.evidence / run
        states = list((folder / "emulator_state").rglob("*.mca"))
        if len(states) != 1:
            result["captures"].append({"run": run, "status": "one captured state unavailable"})
            continue
        stored, _, fields, _ = load_state(states[0])
        _, high = memory_bytes(fields, "WorkRAMH")

        def raw(address, length):
            at = address - 0x06000000
            if not 0 <= at <= at + length <= len(high):
                raise ValueError("Captured high-RAM read out of bounds")
            return high[at:at + length]

        def word(address):
            return int.from_bytes(raw(address, 4), "big")

        tcb = 0x06078038 + 13 * 16
        sp = word(tcb + 4)
        item = {"run": run, "state_sha256": sha(stored), "tcb_address": tcb,
                "tcb_hex": raw(tcb, 16).hex(), "tcb_status": int.from_bytes(raw(tcb, 2), "big"),
                "tcb_wait": int.from_bytes(raw(tcb + 2, 2), "big"),
                "saved_sp": sp, "rtc_pointer": word(0x0607651c),
                "smpc_status_hex": raw(0x0605e158, 20).hex(),
                "current_rtc_seconds_hex": f"{raw(0x0605e162, 1)[0]:02x}",
                "default_callback_cell_hex": raw(0x060fffc8, 4).hex()}
        if 0x06000000 <= sp <= 0x060fffe0:
            values = struct.unpack(">8I", raw(sp, 32))
            frame = dict(zip(("PR", "R14", "R13", "R12", "R11", "R10", "R9", "R8"), values))
            item["saved_frame_hex"] = {k: f"{v:08x}" for k, v in frame.items()}
            established = (frame["PR"] == 0x06036b9a and frame["R14"] == 0x0607651c
                           and frame["R12"] == 0x06005634 and frame["R9"] == 0x0605a4f0
                           and item["rtc_pointer"] == 0x0605e15c)
            item["saved_guard_frame_identified"] = established
            if established:
                item["pending_decision_for_captured_seconds"] = guard_decision(frame["R13"], raw(0x0605e162, 1)[0])
                item["scope"] = "State at the suspended comparison, not a record of its later execution."
        else:
            item["saved_guard_frame_identified"] = False
            item["scope"] = "State already corrupted; do not infer a valid RTC predicate from these bytes."
        run_json = folder / "run.json"
        if run_json.is_file():
            report = json.loads(run_json.read_text())
            item["capture_wall_seconds"] = report.get("wall_seconds")
            item["cue_sha256"] = report.get("cue_sha256")
            item["image_sha256"] = {Path(x["path"]).name: x["sha256"] for x in report.get("input_images_before_run", [])}
        result["captures"].append(item)
    a.out.mkdir(parents=True, exist_ok=True)
    if a.disassembler.is_file():
        lines = ["Exact private EPR SHA256: " + sha(epr), "PC = raw EPR offset + 06000000."]
        for lo, hi, title in RANGES:
            lines += ["", f"{title}: raw[{lo:05x},{hi:05x})"]
            inputs = "".join(f"{at + 0x06000000:x} {u16(at):04x}\n" for at in range(lo, hi, 2))
            decoded = subprocess.check_output([str(a.disassembler)], input=inputs, text=True).splitlines()
            for at, instruction in zip(range(lo, hi, 2), decoded):
                op, extra = u16(at), ""
                if op >> 12 == 13:
                    literal = ((at + 4) & ~3) + (op & 255) * 4
                    extra = f" ; EPR[{literal:05x}]={u32(literal):08x}"
                elif op >> 12 == 9:
                    literal = at + 4 + (op & 255) * 2
                    extra = f" ; EPR[{literal:05x}]={u16(literal):04x}"
                lines.append(f"{at + 0x06000000:08x}: {op:04x} {instruction}{extra}")
        (a.out / "source_disassembly.txt").write_text("\n".join(lines) + "\n")
    result["limits"] = ["No patch or emulator run was performed.",
        "Run07 contains a suspended failing RTC predicate; continuation is not executed by this tool.",
        "The exact first violating RTC transition in the separate run06 remains uncaptured.",
        "Synchronous CD stalls are a source-supported cause candidate, not an isolated causal experiment."]
    (a.out / "diagnosis.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"source_checks_passed": len(checks), "captures": [
        {"run": x["run"], "pending": x.get("pending_decision_for_captured_seconds")}
        for x in result["captures"]], "output": str(a.out / "diagnosis.json")}))


if __name__ == "__main__":
    main()
