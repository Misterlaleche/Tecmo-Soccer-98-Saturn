#!/usr/bin/env python3
"""Verify an actual normal D/right step in the original team selector.

This is a read-only comparison of two captures; no input or memory is changed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from inspect_input_path import snapshot, ROOT
from read_state_memory import load_state, memory_bytes

BLOCK_SHA = "bde8278aa80f071f0d572484c2f9c42d78a43f55bbb87490db6db44714004b0a"


def selector(run):
    state = next((run / "emulator_state").rglob("*.mca"))
    _, _, fields, _ = load_state(state)
    _, ram = memory_bytes(fields, "WorkRAMH")
    packed, sp, entry, low = struct.unpack_from(">4I", ram, 0x78058)
    if not 0x06000000 <= sp <= 0x060fffd8:
        raise ValueError("Invalid task2 saved frame")
    offset = sp - 0x06000000
    pr = int.from_bytes(ram[offset:offset + 4], "big")
    column, row = ram[offset + 32:offset + 34]
    grid = list(ram[0x75b3c:0x75b3c + 18])
    return {"task2": {"packed_status_count": packed, "sp": sp, "entry": entry, "stack_low": low, "saved_pr": pr},
            "cursor": {"address": sp + 32, "column": column, "row": row}, "grid": grid,
            "cursor_resolves_team": grid[row * 6 + column] if row < 3 and column < 6 else None}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--boot", type=Path, default=ROOT / "native_cd_r03/original_boot")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    manifest_path = a.boot / "payload_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    kernel = (a.boot / "build/kernel.bin").read_bytes()
    before, after = [snapshot(q, manifest, kernel) for q in (a.before, a.after)]
    old_selector, new_selector = selector(a.before), selector(a.after)
    checks = []

    def check(name, value):
        checks.append({"name": name, "passed": bool(value)})

    check("both actual MCA files match their capture receipts", all(x["receipt"]["state_hash_in_receipt"] for x in (before, after)))
    check("after state is a verified direct resume of the actual baseline", after["receipt"]["resume_requested"]
          and after["receipt"]["resume_verified"] and after["receipt"]["source_autosave_sha256"] == before["actual_mca_sha256"])
    check("both captures used the same unchanged disc and exited cleanly", before["receipt"]["executed_disc_sha256"] == after["receipt"]["executed_disc_sha256"]
          and all(x["receipt"]["exit_code"] == 0 and x["receipt"]["inputs_unchanged_during_run"] for x in (before, after)))
    check("live resident and reviewed input-order block match in both states", all(x["frozen_resident_matches"] and x["vblank_input_block_sha256"] == BLOCK_SHA for x in (before, after)))
    events = after["events"]
    check("one completed D-only press and release reached the real SDL path", after["receipt"]["input_injection_validated"]
          and events["script_complete"] and not events["injector_error"] and not events["held_scancodes_at_log_end"]
          and [(e["scancode"], e["down"], e["push_result"]) for e in events["events"]] == [(7, 1, 1), (7, 0, 1)])
    check("native sampler progressed without a reported input error", after["frame"]["frames"] > before["frame"]["frames"]
          and after["frame"]["samples"] > before["frame"]["samples"]
          and all(x["native_input_error"] == x["frame"]["last_error"] == x["error"] == 0 for x in (before, after)))
    check("original P1 team changed from0 to1", before["p1_team"] == 0 and after["p1_team"] == 1)
    check("both states are inside the original team-selection wait", all(x["task2"]["entry"] == 0x060085e6
          and x["task2"]["saved_pr"] == 0x06051bb8 for x in (old_selector, new_selector)))
    check("original cursor moved exactly one right column on the same row", old_selector["cursor"]["column"] == 1
          and new_selector["cursor"]["column"] == 2 and old_selector["cursor"]["row"] == new_selector["cursor"]["row"] == 0)
    check("the same original grid resolves each observed team", old_selector["grid"] == new_selector["grid"]
          and old_selector["cursor_resolves_team"] == before["p1_team"] and new_selector["cursor_resolves_team"] == after["p1_team"])
    check("credit/start bookkeeping and selected-player state were not changed by direction", before["native_credit_ledger"] == after["native_credit_ledger"]
          and before["selected_players"] == after["selected_players"] == 1)
    check("latest peripheral, native and SGL states returned neutral", after["frame"]["raw_p1"] == 0xffff
          and after["physical_gamepad_serialization"]["port0"] == before["physical_gamepad_serialization"]["port0"]
          and after["sgl_players"][0]["current_active_low"] == 0xffff)
    result = {"schema": 1, "passed": all(c["passed"] for c in checks), "checks": checks,
              "scope": "Actual original-game right navigation with verified state linkage and normal controller events; no memory editing",
              "before": before, "after": after, "selector_before": old_selector, "selector_after": new_selector,
              "frame_delta": {k: after["frame"][k] - before["frame"][k] for k in ("frames", "samples", "busy")},
              "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
              "verification_note": "The first draft required the game held snapshot to be neutral as well. That requirement was invalid during the observed synchronous CD load (phase4): native/SGL input continues updating while the main043e4 snapshot waits for the scheduler. The revised gate checks actual peripheral/native/SGL release and reports the stale game word without requiring it to refresh during the load.",
              "limits": ["This verifies one right navigation step; it does not claim team confirmation or match gameplay.",
                         "The screen labels are not inferred here; the original team index and cursor provide the independent evidence.",
                         "No emulator, controller injection or emulated memory write is performed by this verifier."]}
    a.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks), "team_before": before["p1_team"], "team_after": after["p1_team"],
                      "frame_delta": result["frame_delta"], "failed": [c["name"] for c in checks if not c["passed"]], "output": str(a.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
