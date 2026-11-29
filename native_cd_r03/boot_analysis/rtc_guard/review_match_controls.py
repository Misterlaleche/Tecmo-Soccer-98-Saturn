#!/usr/bin/env python3
"""Independent, read-only source/frame check of the existing run20/run21 captures.

This is intentionally a bounded review. It neither runs a game nor writes any
emulated memory. The original action is named by its A input, not by an assumed
shot/pass label. No positional counterfactual is inferred between captures
whose final frame counts differ.
"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import struct

ROOT = Path(__file__).resolve().parents[3]
EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
STATES = {
    "run20_video": "2f2939b19b928739bce59ec2f416496d159f28c16409090b138ccdcfd265c33f",
    "run21_neutral": "b0f2551415a2a01baec62fc2dbac38f91c2034e44c422fca88251c05c4eb309f",
    "run21_right": "7877675613f476ae5c042b80c8f7c96beb2b9ae47e9344705a73ff36ef7ee32f",
    "run21_action_a": "9b651e57bfc95be90fc145028f680ad6fb0074067c4ac24ba3611fd892295c52",
}
SPANS = [
    ("coroutine_save_and_restore", 0x5634, 0x5668),
    ("p1_human_control_assignment", 0x14f18, 0x14f4c),
    ("control_assignment_literals", 0x14fb6, 0x14fd8),
    ("human_action_call", 0x1ae16, 0x1ae34),
    ("possession_gate_and_tail_dispatch", 0x1b272, 0x1b2b6),
    ("action_selector", 0x1b39c, 0x1b572),
    ("dispatch_prologue_and_A_call", 0x1b572, 0x1b5ca),
    ("A_target_literal", 0x1b688, 0x1b68c),
    ("direction_heading_helper", 0x2367c, 0x23692),
    ("direction_helper_literals", 0x236d8, 0x236e0),
    ("action_leaf", 0x27268, 0x2735e),
    ("direction_lookup", 0x65684, 0x656a4),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence", type=Path,
                   default=Path("/tmp/tecmo_port_artifacts/input_order_evidence"))
    p.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    p.add_argument("--state-reader", type=Path, default=ROOT / "cd_environment/read_state_memory.py")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    source = a.epr.read_bytes()
    reader = runpy.run_path(str(a.state_reader))
    checks, captured = [], {}

    def check(name, ok):
        checks.append({"name": name, "passed": bool(ok)})

    check("source is the verified user-supplied EPR", sha(source) == EPR_SHA)
    for name, expected_sha in STATES.items():
        paths = list((a.evidence / name / "emulator_state/mcs").glob("*.mca"))
        if len(paths) != 1:
            raise ValueError(f"Expected one state for {name}, found {len(paths)}")
        path = paths[0]
        _, _, fields, _ = reader["load_state"](path)
        _, ram = reader["memory_bytes"](fields, "WorkRAMH")
        def b(off): return ram[off]
        def w(off): return struct.unpack_from(">H", ram, off)[0]
        def l(off): return struct.unpack_from(">I", ram, off)[0]
        index = b(0x76584)
        actor = 0x76f48 + 0xb0 * index
        task = 0x78038 + 16 * (14 + index)
        sp = l(task + 4) - 0x06000000
        if not (0 <= sp <= len(ram) - 84):
            raise ValueError("Actor stack lies outside high RAM")
        entry = {
            "state": str(path), "state_sha256": sha(path.read_bytes()),
            "frames": l(0x33d4 + 32), "samples": l(0x33d4 + 8),
            "busy": l(0x33d4 + 12), "clock": l(0x33d4 + 36),
            "p1_actor_index": index, "p1_port": b(0x7657f),
            "actor_address": f"0x{0x06000000 + actor:08x}",
            "actor_flags": f"0x{w(actor):04x}",
            "actor_target_heading": w(actor + 0x94),
            "actor_facing": w(actor + 0x0a),
            "coordinate_fields_14_18_1c": [l(actor + x) for x in (0x14, 0x18, 0x1c)],
            "raw_movement_fields_38_3c": [l(actor + x) for x in (0x38, 0x3c)],
            "camera_angle": w(0x77f64),
            "task_entry": l(task + 8), "task_saved_sp": l(task + 4),
            "task_frame": dict(zip(("pr", "r14", "r13", "r12", "r11", "r10", "r9", "r8"),
                                    struct.unpack_from(">8I", ram, sp))),
            "stack_words_84_bytes": list(struct.unpack_from(">21I", ram, sp)),
            "live_spans_match_original": all(ram[lo:hi] == source[lo:hi] for _, lo, hi in SPANS),
        }
        captured[name] = entry
        check(f"{name}: exact recorded state identity", entry["state_sha256"] == expected_sha)
        check(f"{name}: all reviewed source spans remain original", entry["live_spans_match_original"])
        check(f"{name}: selected actor is bound to human port0",
              entry["p1_port"] == 0 and w(actor) & 7 == 4 and entry["task_frame"]["r14"] == 0x06000000 + actor)

    # Derive the frame layout from the original pushes, rather than searching
    # the captured stack for a plausible caller address.
    check("yield pushes exactly R8..R14 and PR (32 bytes)",
          source[0x5634:0x5644].hex() == "2f862f962fa62fb62fc62fd62fe64f22")
    check("leaf pushes R14,R13,R12,R11,R10,PR and allocates four bytes",
          [source[x:x+2].hex() for x in (0x27268, 0x2726e, 0x27270, 0x27274, 0x2727a, 0x2727c, 0x2727e)]
          == ["2fe6", "2fd6", "2fc6", "2fb6", "2fa6", "4f22", "7ffc"])
    check("dispatch saves R14,R13,R12,R11,PR and allocates four bytes",
          [source[x:x+2].hex() for x in (0x1b572, 0x1b574, 0x1b578, 0x1b57c, 0x1b580, 0x1b586)]
          == ["2fe6", "2fd6", "2fc6", "2fb6", "4f22", "7ffc"])
    one_returns = [x for x in range(0x1b39c, 0x1b572, 2) if source[x:x+2] == b"\xe0\x01"]
    check("input selector has only the source-reviewed return-one assignment", one_returns == [0x1b532])
    check("return one is guarded by the original previous-A-edge mask",
          source[0x1b5a8:0x1b5aa].hex() == "0400"
          and source[0x1b5b0:0x1b5b4].hex() == "06077f70"
          and source[0x1b52c:0x1b534].hex() == "221942158b04e001")
    check("case one calls the original action leaf", source[0x1b688:0x1b68c].hex() == "06027268")
    action = captured["run21_action_a"]
    stack = action["stack_words_84_bytes"]
    check("actual action coroutine is suspended in the leaf animation wait",
          action["task_frame"]["pr"] == 0x06027340 and action["task_frame"]["r13"] == 0x06005634)
    check("unwound leaf caller retains selector1 and the exact human actor",
          stack[9] == 0x0601b5c6 and stack[12:15] == [1, 3, 0x06077158])
    check("unwound dispatcher links to human action invocation with port0",
          stack[16] == 0x0601ae2c and stack[18:21] == [3, 0, 0x06077158])
    table = struct.unpack_from(">16h", source, 0x65684)
    check("heading helper literals point to camera and 16-direction table",
          source[0x236d8:0x236e0].hex() == "06077f6406065684")
    right = captured["run21_right"]
    predicted = (table[0x8000 >> 12] + right["camera_angle"]) & 0xffff
    check("D capture target heading equals the original right-direction lookup",
          right["p1_actor_index"] == 2 and predicted == right["actor_target_heading"] == 0x4000)
    neutral = captured["run21_neutral"]
    check("neutral and D share controlled actor2 but retain distinct movement waits",
          neutral["p1_actor_index"] == right["p1_actor_index"] == 2
          and neutral["task_frame"]["pr"] == 0x0601b09c
          and right["task_frame"]["pr"] == 0x0601b148)
    result = {
        "schema": 1, "passed": all(x["passed"] for x in checks), "checks": checks,
        "source_sha256": sha(source),
        "source_spans": [{"name": n, "raw_start": lo, "raw_end_exclusive": hi,
                          "sha256": sha(source[lo:hi])} for n, lo, hi in SPANS],
        "captured": captured,
        "source_review": {
            "control_binding": "14f18, gated by B79448==1, forms actor=76f48+0xb0*index; clears flags bits0..2 and ORs B7657f|4. Human control uses mask0x0004 and the input port uses mask0x0003. Captured flags8004 therefore select human port0.",
            "direction": "2367c returns signed table65684[held>>12]+camera77f64. Held8000 selects4000 with camera0; 1ae74/7c and 1b2f0/f8 store this result at actor+94. The captured D actor has target and facing4000.",
            "action_input": "Human caller1ae28 invokes1b272. Its possession check must pass before1b39c; the tail at1b2a8 preserves callerPR. Within1b39c, only1b532 returns1, and that requires previous_pressed[port]&0400 at1b520..530. Combination branches return4..7 or rejoin the mask test; helper results are tested and not returned directly.",
            "action_dispatch": "1b572 receives selectorR6=1, saves it inR12, and calls27268 at1b5c2. Its exact return1b5c6 is retained in the captured leaf frame. The next saved caller1ae2c and preserved actor/index/port identify the human path rather than a coincidentally similar animation.",
            "stack_derivation": "5634 saves32 bytes.27268 saves24 bytes and4 local, placing its callerPR at savedSP+36, callerR12/R13/R14 at+48/+52/+56. The dispatcher's localword is+60 and callerPR+64; its saved actor index/port/actor are+72/+76/+80.",
        },
        "independent_review": "The hardware agent's action-frame offsets and human-input attribution agree with an independent decode of the original source. No concrete ABI/frame blocker found.",
        "limits": [
            "The bit-mask and control-chain proof does not classify the A action as a shot or pass.",
            "Neutral and D final states differ by two native frames; coordinate differences alone are not an equal-frame movement experiment.",
            "Fields+38/+3c are reported as raw movement fields; their axis/units have not been established here.",
            "This check reuses captured states; no emulator run, controller injection, image mutation or RAM modification occurs.",
            "A whole completed match, all button combinations and physical Saturn hardware remain outside this review.",
        ],
        "verifier_sha256": sha(Path(__file__).read_bytes()),
    }
    a.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks),
                      "failed": [x["name"] for x in checks if not x["passed"]],
                      "output": str(a.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
