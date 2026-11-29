#!/usr/bin/env python3
"""Verify an actual original A-action coroutine and its saved call chain.

The verifier reads existing captures only. Action names such as shot or pass
are deliberately not inferred from the button or visual animation alone.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from inspect_input_path import ROOT, snapshot
from compare_match_direction import EPR_SHA, BLOCK_SHA, match_state

SPANS = (("human_possession_action_caller", 0x1ae16, 0x1ae3e),
         ("possession_gate_and_tail_dispatch", 0x1b272, 0x1b2b6),
         ("action_input_reader", 0x1b39c, 0x1b420),
         ("single_A_previous_edge_test", 0x1b520, 0x1b53c),
         ("action_selector_prologue", 0x1b572, 0x1b590),
         ("action_A_literals_and_call", 0x1b5a8, 0x1b5ca),
         ("action_A_target_literal", 0x1b688, 0x1b68c),
         ("action_leaf_prologue", 0x27268, 0x27284),
         ("action_leaf_wait_and_return", 0x2732a, 0x2735e))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--boot", type=Path, default=ROOT / "native_cd_r03/original_boot")
    p.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    manifest_path = args.boot / "payload_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    kernel = (args.boot / "build/kernel.bin").read_bytes()
    source = args.epr.read_bytes()
    before, after = [snapshot(x, manifest, kernel) for x in (args.baseline, args.after)]
    old, old_ram = match_state(args.baseline)
    new, ram = match_state(args.after)
    task = new["actor3"]["task"]
    off = task["saved_sp"] - 0x06000000
    if not 0 <= off <= len(ram) - 84:
        raise ValueError("Audited action stack lies outside high RAM")
    words = struct.unpack_from(">21I", ram, off)
    chain = {"task_saved_sp": task["saved_sp"], "yield_frame_bytes": 32,
             "leaf_local_bytes": 4, "leaf_saved_pr_offset": 36,
             "leaf_return": words[9],
             "leaf_saved_r10": words[10], "leaf_saved_r11": words[11],
             "leaf_saved_selector_r12": words[12], "leaf_saved_actor_index_r13": words[13],
             "leaf_saved_actor_r14": words[14],
             "selector_local_offset": 60, "selector_saved_pr_offset": 64,
             "selector_return": words[16],
             "selector_saved_actor_index_r12": words[18],
             "selector_saved_port_r13": words[19], "selector_saved_actor_r14": words[20],
             "stack_bytes_hex": ram[off:off + 84].hex()}
    checks = []

    def check(name, value):
        checks.append({"name": name, "passed": bool(value)})

    check("verified supplied EPR is the original source", sha(source) == EPR_SHA)
    spans = [{"name": name, "raw_start": lo, "raw_end_exclusive": hi,
              "sha256": sha(source[lo:hi]),
              "both_live_match": old_ram[lo:hi] == ram[lo:hi] == source[lo:hi]}
             for name, lo, hi in SPANS]
    check("all inspected action and stack-frame instructions are original in both captures",
          all(x["both_live_match"] for x in spans))
    check("source A edge and action target literals are exact",
          source[0x1b5a8:0x1b5aa].hex() == "0400"
          and source[0x1b5b0:0x1b5b4].hex() == "06077f70"
          and source[0x1b688:0x1b68c].hex() == "06027268")
    check("actual state hashes match both receipts",
          all(x["receipt"]["state_hash_in_receipt"] for x in (before, after)))
    check("action capture is a verified direct resume of the baseline",
          after["receipt"]["resume_requested"] and after["receipt"]["resume_verified"]
          and after["receipt"]["source_autosave_sha256"] == before["actual_mca_sha256"])
    check("same unchanged disc and clean emulator exits are recorded",
          before["receipt"]["executed_disc_sha256"] == after["receipt"]["executed_disc_sha256"]
          and all(x["receipt"]["exit_code"] == 0 and x["receipt"]["inputs_unchanged_during_run"]
                  for x in (before, after)))
    check("live kernel and reviewed input order remain intact",
          all(x["frozen_resident_matches"] and x["vblank_input_block_sha256"] == BLOCK_SHA
              for x in (before, after)))
    ev = after["events"]
    check("only a complete A press/release was injected through the real SDL event path",
          after["receipt"]["input_injection_validated"] and ev.get("script_complete")
          and not ev.get("injector_error") and not ev.get("held_scancodes_at_log_end")
          and [(x["scancode"], x["down"], x["push_result"]) for x in ev.get("events", [])]
          == [(89, 1, 1), (89, 0, 1)])
    delta = {key: after["frame"][key] - before["frame"][key]
             for key in ("frames", "samples", "busy", "clock")}
    check("native sampler advanced on every frame without input or resident error",
          delta["frames"] > 0 and delta["samples"] == delta["frames"] and delta["busy"] == 0
          and all(x["native_input_error"] == x["frame"]["last_error"] == x["error"] == 0
                  for x in (before, after)))
    check("actor3 stays assigned to the original human port0 path",
          all(x["p1_actor_index"] == 3 and x["p1_port_assignment"] == 0
              and x["actor3"]["human_flag"] and x["actor3"]["port"] == 0
              for x in (old, new)))
    check("actor3 coroutine advanced from ordinary human possession wait to the action leaf",
          old["actor3"]["task"]["frame"]["pr"] == 0x0601af8c
          and task["entry"] == 0x06018c00 and task["frame"]["pr"] == 0x06027340
          and task["frame"]["r14"] == 0x06077158 and task["frame"]["r13"] == 0x06005634)
    check("source-derived leaf frame preserves selector1 and exact human actor arguments",
          chain["leaf_return"] == 0x0601b5c6 and chain["leaf_saved_selector_r12"] == 1
          and chain["leaf_saved_actor_index_r13"] == 3
          and chain["leaf_saved_actor_r14"] == 0x06077158)
    check("source-derived caller frame links back to the original human action invocation",
          chain["selector_return"] == 0x0601ae2c
          and chain["selector_saved_actor_index_r12"] == 3
          and chain["selector_saved_port_r13"] == 0
          and chain["selector_saved_actor_r14"] == 0x06077158)
    check("original ball state progresses out of held possession with positive vertical field",
          old["possession_word76f44"] == 3 and new["possession_word76f44"] == 22
          and old["ball_actor22"]["state_byte2"] == 4
          and new["ball_actor22"]["state_byte2"] == 8
          and old["ball_actor22"]["coordinate_fields_14_18_1c"][2] == 0
          and new["ball_actor22"]["coordinate_fields_14_18_1c"][2] > 0)
    check("credit ledger and selected-player state are unaffected by action",
          before["native_credit_ledger"] == after["native_credit_ledger"]
          and before["selected_players"] == after["selected_players"] == 1)
    check("action completes its physical/native/SGL release without a terminal service stop",
          after["frame"]["raw_p1"] == 0xffff and after["sgl_players"][0]["current_active_low"] == 0xffff
          and after["phase"] == 5 and after["completed_reads"] == before["completed_reads"])
    result = {"schema": 1, "passed": all(x["passed"] for x in checks), "checks": checks,
              "scope": "Actual original in-match action-A dispatch, established by verified input and source-derived saved coroutine frames",
              "before": before, "after": after, "match_before": old, "match_after": new,
              "frame_delta": delta, "saved_call_chain": chain,
              "source": {"epr_sha256": sha(source), "spans": spans,
                  "chain": ["human caller1ae28→1b272, original possession guard",
                            "1b294→1b39c, current/previous action decode;1b520 checks previous0400 for selector1",
                            "1b298 passes selector inR6;1b2a8 tailcalls1b572",
                            "1b582/588 selects case1;1b5c2 calls27268 and returns1b5c6",
                            "27268 savesR14,R13,R12,R11,R10,PR plus4-byte scratch",
                            "2733c calls yield;27340 waits for the action animation flag"],
                  "unwind": "Yield contributes32 bytes.27268 has4 bytes of local space before its savedPR, so callerPR is savedSP+36; savedR12(selector),R13(index),R14(actor) are+48,+52,+56.27268 consumed28 bytes. Its caller1b572 contributes4 local bytes thenPR at savedSP+64, with original human port at+76."},
              "interpretation": "The saved selector1, original caller returns, exact actor and human-port registers establish that the original game consumed the A request and entered its action. The ball-state change is supporting evidence, not the sole acceptance criterion.",
              "limits": ["This records an action mapped to A without assigning an unverified shot/pass label.",
                         "It does not assert an equal-frame counterfactual against a separately timed neutral capture.",
                         "A completed match, every action combination and physical Saturn hardware remain outside this check.",
                         "No emulator is launched, no controller event is generated and no emulated memory is changed."],
              "manifest_sha256": sha(manifest_path.read_bytes()), "verifier_sha256": sha(Path(__file__).read_bytes())}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks),
                      "frame_delta": delta, "selector": chain["leaf_saved_selector_r12"],
                      "original_call_return": hex(chain["leaf_return"]),
                      "failed": [x["name"] for x in checks if not x["passed"]], "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
