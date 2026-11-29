#!/usr/bin/env python3
"""Compare actual neutral/right match branches and original direction fields.

This verifies common provenance and a source-derived direction response. It
does not equate unequal frame counts or attribute an entire trajectory to one
button. No emulator or memory mutation is performed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from inspect_input_path import ROOT, snapshot
from read_state_memory import load_state, memory_bytes

EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
BLOCK_SHA = "bde8278aa80f071f0d572484c2f9c42d78a43f55bbb87490db6db44714004b0a"
SPANS = (("P1_control_index_setter", 0x15010, 0x1502c),
         ("P1_human_actor_binding", 0x14f18, 0x14f4c),
         ("actor_binding_literals", 0x14fb8, 0x14fd8),
         ("input_nibble_to_heading", 0x2367c, 0x23692),
         ("input_heading_pointers", 0x236d8, 0x236e0),
         ("direction_table", 0x65684, 0x656a4),
         ("human_direction_read", 0x1c03a, 0x1c076),
         ("human_heading_store", 0x1c170, 0x1c188),
         ("human_direction_literals", 0x1c0fc, 0x1c114),
         ("heading_offset_literal", 0x1c20a, 0x1c20c),
         ("neutral_human_wait", 0x1b080, 0x1b0a0),
         ("moving_human_wait", 0x1b110, 0x1b180),
         ("relative_coordinate_angle", 0x23692, 0x236b6))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def match_state(run):
    files = list((run / "emulator_state").rglob("*.mca"))
    if len(files) != 1:
        raise ValueError("Exactly one captured MCA is required")
    _, _, fields, _ = load_state(files[0])
    _, ram = memory_bytes(fields, "WorkRAMH")

    def u16(off):
        return int.from_bytes(ram[off:off + 2], "big")

    def actor(index):
        if not 0 <= index < 23:
            raise ValueError("Actor index outside audited23-entry array")
        off = 0x76f48 + index * 0xb0
        packed, sp, entry, low = struct.unpack_from(">4I", ram, 0x78038 + (index + 14) * 16)
        saved_off = sp - 0x06000000
        if not 0 <= saved_off <= len(ram) - 32:
            raise ValueError("Actor coroutine frame outside high RAM")
        return {"index": index, "address": off + 0x06000000,
                "flags": u16(off), "state_byte2": ram[off + 2], "state_byte4": ram[off + 4],
                "port": u16(off) & 3, "human_flag": bool(u16(off) & 4),
                "heading08": u16(off + 8), "heading0a": u16(off + 10),
                "requested_heading94": u16(off + 0x94),
                "coordinate_fields_14_18_1c": list(struct.unpack_from(">3i", ram, off + 0x14)),
                "scalar38": int.from_bytes(ram[off + 0x38:off + 0x3c], "big", signed=True),
                "task": {"index": index + 14, "packed_status_count": packed,
                         "saved_sp": sp, "entry": entry, "stack_low": low,
                         "frame": dict(zip(("pr", "r14", "r13", "r12", "r11", "r10", "r9", "r8"),
                                           struct.unpack_from(">8I", ram, saved_off)))}}

    selected = ram[0x76584]
    return {"p1_actor_index": selected, "p2_actor_index": ram[0x76585],
            "p1_port_assignment": ram[0x7657f], "selection_gate79448": ram[0x79448],
            "camera_heading77f64": u16(0x77f64), "match_timer7654e": u16(0x7654e),
            "possession_word76f44": u16(0x76f44),
            "direction_table": list(struct.unpack_from(">16H", ram, 0x65684)),
            "selected_actor": actor(selected),
            "actor2": actor(2), "actor3": actor(3), "ball_actor22": actor(22)}, ram


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("neutral", type=Path)
    p.add_argument("right", type=Path)
    p.add_argument("--boot", type=Path, default=ROOT / "native_cd_r03/original_boot")
    p.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    manifest_path = args.boot / "payload_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    kernel = (args.boot / "build/kernel.bin").read_bytes()
    source = args.epr.read_bytes()
    runs = (args.baseline, args.neutral, args.right)
    snapshots = [snapshot(x, manifest, kernel) for x in runs]
    states_ram = [match_state(x) for x in runs]
    matches = [x[0] for x in states_ram]
    baseline, neutral, right = snapshots
    old, idle, active = matches
    checks = []

    def check(name, value):
        checks.append({"name": name, "passed": bool(value)})

    check("original supplied program identity matches", sha(source) == EPR_SHA)
    source_spans = [{"name": name, "raw_start": lo, "raw_end_exclusive": hi,
                     "sha256": sha(source[lo:hi]),
                     "all_live_match": all(ram[lo:hi] == source[lo:hi] for _, ram in states_ram)}
                    for name, lo, hi in SPANS]
    check("all audited binding, heading and coroutine instructions match live RAM",
          all(x["all_live_match"] for x in source_spans))
    check("all actual MCA hashes match their capture receipts",
          all(x["receipt"]["state_hash_in_receipt"] for x in snapshots))
    check("neutral and right are separate verified resumes of the exact same baseline",
          all(x["receipt"]["resume_requested"] and x["receipt"]["resume_verified"]
              and x["receipt"]["source_autosave_sha256"] == baseline["actual_mca_sha256"]
              for x in (neutral, right)))
    check("all captures used the same unchanged disc and exited cleanly",
          len({x["receipt"]["executed_disc_sha256"] for x in snapshots}) == 1
          and all(x["receipt"]["exit_code"] == 0 and x["receipt"]["inputs_unchanged_during_run"]
                  for x in snapshots))
    check("live resident and reviewed input-order block remain intact",
          all(x["frozen_resident_matches"] and x["vblank_input_block_sha256"] == BLOCK_SHA
              for x in snapshots))
    ev = right["events"]
    check("right branch contains only one complete physical-path D press and release",
          right["receipt"]["input_injection_validated"] and ev.get("script_complete")
          and not ev.get("injector_error") and not ev.get("held_scancodes_at_log_end")
          and [(x["scancode"], x["down"], x["push_result"]) for x in ev.get("events", [])]
          == [(7, 1, 1), (7, 0, 1)])
    check("neutral branch has no injected event log", not neutral["events"]["present"])
    deltas = {x["capture"]: {key: x["frame"][key] - baseline["frame"][key]
                           for key in ("frames", "samples", "busy", "clock")}
              for x in (neutral, right)}
    check("both branches sampled every added native frame without busy or input errors",
          all(d["frames"] > 0 and d["samples"] == d["frames"] and d["busy"] == 0
              for d in deltas.values())
          and all(x["native_input_error"] == x["frame"]["last_error"] == x["error"] == 0
                  for x in snapshots))
    check("bookkeeping and selected human player remain unchanged",
          all(x["native_credit_ledger"] == baseline["native_credit_ledger"]
              and x["selected_players"] == baseline["selected_players"] == 1 for x in (neutral, right)))
    check("both endings bind human port0 to the same actor2 with original state6",
          all(x["p1_actor_index"] == 2 and x["p1_port_assignment"] == 0
              and x["selection_gate79448"] == 1 and x["actor2"]["human_flag"]
              and x["actor2"]["port"] == 0 and x["actor2"]["state_byte4"] == 6 for x in (idle, active)))
    expected = (active["direction_table"][8] + active["camera_heading77f64"]) & 0xffff
    check("original direction table and camera map right8000 to heading4000",
          all(x["camera_heading77f64"] == 0 and x["direction_table"] == old["direction_table"] for x in matches)
          and expected == 0x4000)
    check("only right branch changes actor2 requested heading to the exact right value",
          idle["actor2"]["requested_heading94"] == old["actor2"]["requested_heading94"]
          != expected and active["actor2"]["requested_heading94"] == expected)
    check("formerly controlled actor3 also retains that exact right input heading",
          old["p1_actor_index"] == 3
          and idle["actor3"]["requested_heading94"] == old["actor3"]["requested_heading94"] != expected
          and active["actor3"]["requested_heading94"] == expected)
    check("actor2 current headings converge to right only in the input branch",
          active["actor2"]["heading08"] == active["actor2"]["heading0a"] == expected
          and idle["actor2"]["heading08"] != expected)
    check("actual human actor coroutine is bound to actor2 and port0 in both endings",
          all(x["actor2"]["task"]["entry"] == 0x06018c00
              and x["actor2"]["task"]["frame"]["r14"] == 0x060770a8
              and x["actor2"]["task"]["frame"]["r13"] == 0
              and x["actor2"]["task"]["frame"]["r12"] == 2 for x in (idle, active)))
    check("captured human wait changes from idle to the original moving/decelerating branch",
          idle["actor2"]["task"]["frame"]["pr"] == 0x0601b09c
          and active["actor2"]["task"]["frame"]["pr"] == 0x0601b148)
    check("native and SGL inputs are released at both endpoints",
          all(x["frame"]["raw_p1"] == 0xffff and x["sgl_players"][0]["current_active_low"] == 0xffff
              for x in (neutral, right)))
    check("neither branch introduces another asset-read completion or terminal service stop",
          all(x["completed_reads"] == baseline["completed_reads"] and x["phase"] == 5 for x in (neutral, right)))
    spatial_difference = [a - b for a, b in zip(active["actor2"]["coordinate_fields_14_18_1c"],
                                                idle["actor2"]["coordinate_fields_14_18_1c"])]
    result = {"schema": 1, "passed": all(x["passed"] for x in checks), "checks": checks,
              "scope": "Read-only source-guided verification of an original human-player direction response in actual match captures",
              "captures": snapshots, "match_state": dict(zip((x.name for x in runs), matches)),
              "frame_deltas_from_common_baseline": deltas,
              "right_minus_neutral_frame_difference": right["frame"]["frames"] - neutral["frame"]["frames"],
              "actor2_right_minus_neutral_coordinate_fields": spatial_difference,
              "source": {"epr_sha256": sha(source), "spans": source_spans,
                  "binding": "15010 updatesB76584 and tailcalls14f18; whenB79448==1 that binds76f48+index*b0 to state6 and humanbit4 plus portB7657f.",
                  "heading": "2367c maps(held>>12) through16-entry table65684, then addsW77f64.1c03a reads that player's heldf000; with possession!=22, zero held returns0 without heading write, nonzero calls2367c and stores to actor+94 at1c172.",
                  "motion": "Human1b04c preserves actor inR14 and port inR13. Captured1b09c is the idle wait, while1b148 follows a moving/decelerating-loop yield.23692 consumes actor+14/+18 relative to+20/+24 as the planar angular-difference inputs."},
              "interpretation": "The completed D input, original human binding, exact source-derived requested heading4000 in two successively controlled actors, current heading and human coroutine transition together support actual game consumption of right. A mere difference between screenshots or positions is not used as the acceptance gate.",
              "limits": ["The two branches end2 native frames apart in the recorded run. Their final positions are reported but are not a matched-frame measure of distance caused by input.",
                         "The final held words are neutral. Persistent original actor fields and the coroutine show response after release; no instruction trace or mid-hold capture is synthesized.",
                         "The bitset identifies one direction response, not a complete match, every action button or physical Saturn behavior.",
                         "Scalar and coordinate fields are reported as raw signed integers without assigning physical distance units.",
                         "No emulator is launched and no state, input code or image is changed."],
              "manifest_sha256": sha(manifest_path.read_bytes()), "verifier_sha256": sha(Path(__file__).read_bytes())}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks),
                      "frame_deltas": deltas, "requested_heading_right": hex(active["actor2"]["requested_heading94"]),
                      "position_difference_raw": spatial_difference,
                      "failed": [x["name"] for x in checks if not x["passed"]], "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
