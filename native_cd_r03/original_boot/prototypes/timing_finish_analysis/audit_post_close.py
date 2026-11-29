#!/usr/bin/env python3
"""Bounded source trace from the observed P1 close to global timing close.

Reads the verified program only. Does not patch a disc or execute the game.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import struct
import subprocess

HERE = Path(__file__).resolve().parent
BOOT = HERE.parents[1]
ROOT = BOOT.parents[1]
SOURCE_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--witness-state", type=Path,
                        help="optional immutable run25 stop20 autosave; never modified")
    args = parser.parse_args()
    raw = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()
    assert sha(raw) == SOURCE_SHA
    checks = {}

    def signature(name, offset, expected):
        checks[name] = raw[offset:offset + len(bytes.fromhex(expected))].hex() == expected

    def word(offset):
        return struct.unpack_from(">H", raw, offset)[0]

    def branch(offset):
        opcode = word(offset)
        bits = 12 if opcode >> 12 in (10, 11) else 8
        disp = opcode & ((1 << bits) - 1)
        if disp & (1 << (bits - 1)):
            disp -= 1 << bits
        return offset + 4 + 2 * disp

    signature("p1_close_only_after_R9_not_equal_one", 0x5d2c, "6903609e88018b0d")
    signature("p1_close_call20", 0x5d60, "d1806312430be420")
    signature("branch_after_player_counters", 0x5dca, "a1670009")
    signature("same_R9_condition_bypasses_round_restart", 0x609c, "609e88018d02ec08a0860009")
    signature("round_restart10_is_separate_path", 0x6158, "d20d6122410be410a0260009")
    signature("round_restart11_is_separate_path", 0x61a8, "d15e6212420be41160b380fc")
    signature("default_return_flag_initialized_zero", 0x5a92, "ed00d18160d3")
    signature("default_return_flag_store", 0x5aa6, "80fc")
    signature("global_close_before_local_return", 0x6378, "d3136232420be40184fc7f10")
    signature("outer_return_zero_avoids_immediate_reentry", 0x5888, "6403604e880189f3af890009")
    signature("publication_bucket_loop_bound", 0x61c4, "94ac65036bd3e60735428b047b0162bd32638ff93548")
    signature("backup_publication_slot_base", 0x8a5c, "d33c7ff42f421f516e324e0b0009")
    signature("backup_publication_index_times_eight", 0x8a6c, "d339e60065f262324500450835ec1f52420be401")
    signature("backup_publication_add_and_write32", 0x8a80, "2f026103d233632256f1361c55f2430be403")
    signature("checksum_loop106_items", 0x4a32, "ea6a4f229b69")
    signature("checksum_two_items_per_loop", 0x4a52, "7c0263cd33a38fee7e08")
    signature("checksum_write32_at_offset350", 0x4a76, "6603d32be4039147623265f27f04351c422b4f26")
    checks["exact_conditional_and_unconditional_targets"] = (
        branch(0x5d32) == 0x5d50 and branch(0x5dca) == 0x609c and
        branch(0x60a0) == 0x60a8 and branch(0x60a4) == 0x61b4 and
        branch(0x588e) == 0x5878 and branch(0x5890) == 0x57a6)
    checks["checksum_literal350"] = word(0x4b0e) == 0x350
    checks["duration_bucket_literal3600"] = word(0x6320) == 0xe10

    # Six pair-unrolled arrays, each with the same 0..7 index bound in R12.
    arrays = [(0x622c, 0x10, 0x625e), (0x6260, 0x18, 0x6292),
              (0x6294, 0x20, 0x62c6), (0x62c8, 0x28, 0x62fa),
              (0x62fc, 0x30, 0x6342), (0x6344, 0x38, 0x6376)]
    for start, index, ending in arrays:
        checks[f"publication_array_{index:02x}_eight_entries"] = (
            word(start) == 0x6bd3 and word(ending) >> 8 == 0x8b and
            branch(ending) == start + 2)
    cleanup_path = ROOT / "native_cd_r03/boot_analysis/rtc_guard/cleanup_6df2_review.json"
    cleanup = json.loads(cleanup_path.read_text())
    checks["independent_cleanup_source_identity"] = cleanup["source"]["sha256"] == SOURCE_SHA
    checks["independent_cleanup_all13_spans_match"] = all(
        sha(raw[int(s["start"], 16) - 0x06000000:int(s["end_exclusive"], 16) - 0x06000000]) == s["sha256"]
        for s in cleanup["spans"])
    witness = None
    if args.witness_state:
        spec = importlib.util.spec_from_file_location("state_memory", ROOT / "cd_environment/read_state_memory.py")
        memory = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(memory)
        stored, _, fields, _ = memory.load_state(args.witness_state)
        _, high = memory.memory_bytes(fields, "WorkRAMH")
        task = int.from_bytes(high[0x7828c:0x7828e], "big")
        regs = struct.unpack("<16I", fields[("SH2-M", "R")][1])
        witness = {"state": str(args.witness_state.resolve()), "sha256": sha(stored),
                   "current_task_id_address": "0x0607828c", "current_task_id_word": task,
                   "current_tcb": hex(int.from_bytes(high[0x78288:0x7828c], "big")),
                   "actual_R9": hex(regs[9]),
                   "scope": "Captured old145c stop20 witness; not execution of the new full-timing image"}
        checks["actual_witness_task1_is_not_cancelled_or_self_exited"] = task == 1
        checks["actual_witness_R9_low_byte_is_not_one"] = regs[9] & 255 != 1
    assert all(checks.values()), checks

    spans = [(0x5d2c, 0x5dce), (0x609c, 0x60a8), (0x6146, 0x6164),
             (0x61a8, 0x6396), (0x8a58, 0x8a9e), (0x4a20, 0x4a8a), (0x5884, 0x58dc)]
    pcs = [pc for start, end in spans for pc in range(start, end, 2)]
    decoded = subprocess.check_output([str(ROOT / "research_hw/dasm/sh2_dasm")],
        input="".join(f"{pc + 0x06000000:x} {word(pc):04x}\n" for pc in pcs), text=True).splitlines()
    lines = []
    for pc, text in zip(pcs, decoded):
        opcode = word(pc)
        if opcode >> 12 == 13:
            cell = ((pc + 4) & ~3) + (opcode & 255) * 4
            text += f" ; raw pool {cell:05x} = {struct.unpack_from('>I', raw, cell)[0]:08x}"
        lines.append(f"{pc + 0x06000000:08x} {opcode:04x} {text}")
    (HERE / "post_close_verified_disassembly.txt").write_text("\n".join(lines) + "\n")

    report = {
        "schema": 1, "passed": True, "checks": checks, "source_epr_sha256": SOURCE_SHA,
        "scope": "Observed P1 close path at06005d64, not every possible player/continue path",
        "runtime_mapping": "Verified raw offset +06000000 for this initialized program span",
        "path": [
            {"pc": "06005d32", "fact": "R9 signed byte differs from1; path reaches20 at5d64"},
            {"pc": "06005d68", "fact": "Scene cleanup06006df2, then canonical640 and pure subtraction06006efe"},
            {"pc": "06005dca", "fact": "Branch609c after counters; R9 is the retained outcome"},
            {"pc": "0600609c", "fact": "Same non1 outcome bypasses60a8..61b2 and jumps61b4"},
            {"pc": "060061b4", "fact": "Read640, subtract initial function clock, publish57 game-backup counters"},
            {"pc": "0600637c", "fact": "Call688/01 once, then return existing local flag0"},
            {"pc": "06005890", "fact": "Return0 branches57a6 into outer flow, not straight into a new00"}],
        "timestamp_restart_paths_excluded_by_observed_outcome": ["0600615c command10", "060061ac command11"],
        "initial_new_session_begin": "06005ae6 calls06005894, which issues00 at0600589c and player begin10/11 afterward",
        "publication": {"routine": "06008a58", "calls": 57,
            "indices": "0..7, one duration bucket8..15, six eight-entry arrays16..63",
            "per_call": "63c base;644 read32 and write32 at base+8*index;4a6c recomputes checksum",
            "checksum": {"read32_calls_per_publication": 106, "last_read_token_offset": "0x348",
                         "write32_token_offset": "0x350", "last_byte_bus_offset": "0x356"},
            "score_shadow_sparse_capacity": "0x400", "within_existing_backup_capacity": True,
            "total_service63c_calls": 57, "total_service644_calls": 6213,
            "new_bios_slots_in_this_bounded_publication": [], "cd_reads_in_publication_routine": 0},
        "cleanup": {"independent_report": str(cleanup_path.relative_to(ROOT)),
            "report_sha256": sha(cleanup_path.read_bytes()),
            "source_spans_verified": len(cleanup["spans"]),
            "conclusions": cleanup["conclusions"],
            "returning_path_precondition": "current task must not take the6/8 self-exit paths or be cancelled before its final yield; actual run25 task1 is outside all cancelled IDs",
            "witness": witness},
        "capture_guidance": [
            "Use neutral input through this finish; do not inject another coin or START while isolating it.",
            "The first state with player finish stats plus nonzero backup.stats+22/elapsed_total can cover20 and01. Verify unchanged global/P1 timestamps against the prior state.",
            "A final clock later than the close operation is normal; infer operation time only from audited accumulator changes and timestamp identity.",
            "Inspect the first short continuation after a player-close witness; no later session start is required for01.",
            "If01 is absent, inspect cleanup6df2 or a controlled adapter stop before assuming a timing arithmetic defect."],
        "limits": [
            "Source control flow only; this script neither runs the game nor proves a wall-clock deadline for reaching01.",
            "R9 retention across cleanup is covered by the independent bounded call-chain review, subject to its returning-task precondition.",
            "The outer attract/start gate can later reenter5a88; this bounded trace does not assert that arbitrary later activity cannot reset timestamps.",
            "Disassembly spans include literal-pool bytes; only the signature-checked reachable instructions are used as control-flow evidence."],
        "image_modified": False, "emulator_execution": False,
        "script_sha256": sha(Path(__file__).read_bytes())}
    (HERE / "post_close_flow.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": True, "checks": len(checks), "publication_calls": 57,
                      "next_close": "688/01 at0600637c", "image_modified": False}))


if __name__ == "__main__":
    main()
