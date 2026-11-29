#!/usr/bin/env python3
"""Verify the actual run29→run30 match-to-scene transition, read-only.

This is a bounded checkpoint verifier, not a universal match-end detector.
It neither requires nor claims that timing688 closure already ran.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from inspect_input_path import ROOT, snapshot
from compare_match_direction import EPR_SHA, BLOCK_SHA, match_state

SPANS = (
    ("task_suspend", 0x554a, 0x555c),
    ("game_timer_wait", 0xd166, 0xd17a),
    ("game_timer_literal", 0xd310, 0xd314),
    ("score_field_literals", 0xd320, 0xd32c),
    ("game_task_scene_wait", 0xd4c0, 0xd4d0),
    ("scene_suspends_game_tasks", 0x17064, 0x1707c),
    ("scene_suspend_literals", 0x17114, 0x17120),
    ("scene_owner_wait", 0x1716c, 0x17192),
    ("scene_owner_flag_literal", 0x17160, 0x17164),
    ("script_process_flag_and_mode", 0x1728c, 0x172b2),
    ("script_process_literals", 0x1734c, 0x17354),
    ("script_dispatch", 0x17468, 0x1748a),
    ("opcode3b_branch_entry", 0x1752a, 0x1752c),
    ("finite_or_infinite_wait_opcode", 0x17d9a, 0x17dc2),
    ("wait_yield_literal", 0x17e08, 0x17e0c),
    ("suspend_all23_actor_tasks", 0x18f14, 0x18f40),
    ("actor_suspend_literal", 0x19014, 0x19018),
    ("observed_scene_script", 0x72e55, 0x72f03),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def task(ram, index):
    if not 0 <= index < 37:
        raise ValueError("Outside the audited37-entry task table")
    offset = 0x78038 + index * 16
    packed, sp, entry, low = struct.unpack_from(">4I", ram, offset)
    if not 0x06000000 <= sp <= 0x060fffe0:
        raise ValueError("Saved task frame outside high work RAM")
    frame = dict(zip(("pr", "r14", "r13", "r12", "r11", "r10", "r9", "r8"),
                     struct.unpack_from(">8I", ram, sp - 0x06000000)))
    return {"index": index, "address": 0x06000000 + offset, "packed": packed,
            "status": packed >> 16, "remaining_wait": packed & 0xffff,
            "saved_sp": sp, "entry": entry, "stack_low": low, "frame": frame}


def scene_fields(ram):
    def value(offset, size):
        return int.from_bytes(ram[offset:offset + size], "big")
    return {"timer7654e": value(0x7654e, 2),
            "score_words7655a_7655c": [value(0x7655a, 2), value(0x7655c, 2)],
            "main_wait_flag792af": value(0x792af, 1),
            "scene_active95684": value(0x95684, 1), "mode77f62": value(0x77f62, 2),
            "script_start95688": value(0x95688, 4), "script_next9568c": value(0x9568c, 4),
            "game_task_wait_word793fa": value(0x793fa, 2),
            "tasks": {str(index): task(ram, index) for index in (1, 2, 3, 4, 7)},
            "actor_task_statuses14_through36": [task(ram, index)["status"] for index in range(14, 37)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--boot", type=Path, default=ROOT / "native_cd_r03/original_boot")
    parser.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest_path = args.boot / "payload_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    kernel = (args.boot / "build/kernel.bin").read_bytes()
    epr = args.epr.read_bytes()
    snapshots = [snapshot(p, manifest, kernel) for p in (args.before, args.after)]
    matches_ram = [match_state(p) for p in (args.before, args.after)]
    old_match, new_match = [pair[0] for pair in matches_ram]
    old_ram, new_ram = [pair[1] for pair in matches_ram]
    old, new = [scene_fields(ram) for ram in (old_ram, new_ram)]
    before, after = snapshots
    spans = [{"name": name, "raw_start": lo, "raw_end_exclusive": hi,
              "sha256": sha(epr[lo:hi]), "both_live_match": old_ram[lo:hi] == new_ram[lo:hi] == epr[lo:hi]}
             for name, lo, hi in SPANS]
    checks = []

    def check(name, result):
        checks.append({"name": name, "passed": bool(result)})

    check("supplied EPR and every audited live instruction/table span match",
          sha(epr) == EPR_SHA and all(s["both_live_match"] for s in spans))
    check("actual MCA identities match completed clean receipts", all(x["receipt"]["state_hash_in_receipt"]
          and x["receipt"]["exit_code"] == 0 and x["receipt"]["inputs_unchanged_during_run"] for x in snapshots))
    check("after is the verified direct continuation of before", after["receipt"]["resume_requested"]
          and after["receipt"]["resume_verified"]
          and after["receipt"]["source_autosave_sha256"] == before["actual_mca_sha256"])
    check("same live resident and reviewed input block remain intact", all(x["frozen_resident_matches"]
          and x["vblank_input_block_sha256"] == BLOCK_SHA for x in snapshots)
          and before["receipt"]["executed_disc_sha256"] == after["receipt"]["executed_disc_sha256"])
    delta = {key: after["frame"][key] - before["frame"][key] for key in ("frames", "samples", "busy", "clock")}
    check("native scheduler samples continue without reported errors", delta["frames"] > 0
          and delta["samples"] == delta["frames"] and delta["busy"] == 0
          and all(x["native_input_error"] == x["frame"]["last_error"] == x["error"] == 0 for x in snapshots))
    check("observed original timer reaches zero while score words change", old["timer7654e"] == 1
          and new["timer7654e"] == 0 and old["score_words7655a_7655c"] == [0, 0]
          and new["score_words7655a_7655c"] == [0, 1])
    check("original game task advances beyond its positive timer wait", old["tasks"]["2"]["frame"]["pr"] == 0x0600d170
          and new["tasks"]["2"]["frame"]["pr"] == 0x0600d4ca
          and old["tasks"]["2"]["entry"] == new["tasks"]["2"]["entry"] == 0x0600d114)
    check("scene is active and its mode is set by the original script process", old["scene_active95684"] == 0
          and new["scene_active95684"] == 1 and old["mode77f62"] == 5 and new["mode77f62"] == 6
          and epr[0x1734c:0x17354].hex() == "0609568406077f62")
    check("all23 actor tasks show the source suspension operation", old["actor_task_statuses14_through36"] == [0x80] * 23
          and new["actor_task_statuses14_through36"] == [0x40] * 23
          and epr[0x19014:0x19018].hex() == "0600554a"
          and new["tasks"]["2"]["status"] == new["tasks"]["4"]["status"] == 0x40)
    check("scene owner is yielding while the actual scene-active flag is one",
          new["tasks"]["3"]["frame"]["pr"] == 0x0601718c
          and new["tasks"]["3"]["frame"]["r9"] == 0x06095684
          and new["tasks"]["3"]["frame"]["r12"] == 0x06005634)
    target = 0x0601748a + int.from_bytes(epr[0x1752a:0x1752c], "big", signed=True)
    check("opcode3b maps to the original timed-yield handler", target == 0x06017d9a
          and epr[0x17e08:0x17e0c].hex() == "06005634")
    check("actual script consumed a finite60-cycle wait and retains58", new["script_start95688"] == 0x06072e55
          and new["script_next9568c"] == 0x06072f00 and epr[0x72efd:0x72f00].hex() == "3b003c"
          and new["tasks"]["7"]["entry"] == 0x0601728c
          and new["tasks"]["7"]["frame"]["pr"] == 0x06017dbe
          and new["tasks"]["7"]["frame"]["r14"] == 0x0609568c
          and new["tasks"]["7"]["status"] == 0x80 and new["tasks"]["7"]["remaining_wait"] == 58)
    check("main game task still awaits its original scene/game completion flag", all(x["main_wait_flag792af"] == 1
          and x["tasks"]["1"]["frame"]["pr"] == 0x0600686e for x in (old, new)))
    check("transition has no terminal service stop or new file-read completion", all(x["phase"] == 5 for x in snapshots)
          and before["completed_reads"] == after["completed_reads"] == 89)
    check("neutral captures retain the same accepted-start ledger", not before["events"]["present"]
          and not after["events"]["present"] and before["native_credit_ledger"] == after["native_credit_ledger"])
    result = {"schema": 1, "passed": all(x["passed"] for x in checks), "checks": checks,
              "scope": "Actual run29→run30 match progression into an original scripted scene, not a688 closure claim",
              "before": before, "after": after, "scene_before": old, "scene_after": new,
              "match_before": old_match, "match_after": new_match, "native_counter_delta": delta,
              "source": {"epr_sha256": sha(epr), "spans": spans, "opcode3b_handler": target,
                  "suspension": "17064/1706a call554a for tasks2/4.17070 calls18f14, which applies554a to23 actor tasks14..36.554a shifts the task status word right once, matching80→40.",
                  "scene_lifetime": "1728c setsB95684=1 andW77f62=6, runs17400, then clearsB95684 and restoresW77f62=5 when it returns.1718c waits onB95684 with an original one-cycle yield.",
                  "finite_wait": "3b dispatches to17d9a. A nonzero word is passed to5634 at17dba, returning17dbe then branching17468; only argument0 enters the separate indefinite-yield loop17dac."},
              "interpretation": "The match timer and score state changed, the game task passed its timer wait, and original scene code deliberately suspended gameplay actors. The current script wait is finite and is not a button wait or a688 stop.",
              "limits": ["This verifies the captured scene point, not that every future scene terminates or that20/01 already ran.",
                         "Task wait counts are native scheduler units, not converted into assumed wall-clock seconds.",
                         "No gate was weakened and no emulator, input injection, state edit or image change was performed."],
              "manifest_sha256": sha(manifest_path.read_bytes()), "verifier_sha256": sha(Path(__file__).read_bytes())}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks), "native_counter_delta": delta,
                      "script_start": hex(new["script_start95688"]), "script_next": hex(new["script_next9568c"]),
                      "remaining_wait": new["tasks"]["7"]["remaining_wait"],
                      "failed": [x["name"] for x in checks if not x["passed"]], "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
