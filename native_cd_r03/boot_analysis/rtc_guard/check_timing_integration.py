#!/usr/bin/env python3
"""Read-only, hash-pinned review of the run14 shared-helper/begin688 build."""
import argparse
import json
from pathlib import Path
import struct
from check_start_integration import read_elf, sha

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = 0x06000D00
DISC_SHA = "c18ce57330d462b44870abf3971b67f8c1f112648d5c4869286955b07d982c08"
KERNEL_SHA = "78ed6d24bf4f8175a36fb96a79da35c4a3dc293c82706bf1e703c36697445493"
EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, default=ROOT / "native_cd_r03/original_boot")
    ap.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    ap.add_argument("--output", type=Path, default=HERE / "timing_integration_review.json")
    a = ap.parse_args()
    p = a.project
    kernel = (p / "build/kernel.bin").read_bytes()
    program = (p / "cd/PROGRAM.BIN").read_bytes()
    raw = a.epr.read_bytes()
    m = json.loads((p / "payload_manifest.json").read_text())
    symbols, read = read_elf((p / "build/kernel.elf").read_bytes())
    checks = {}
    def ck(label, value):
        checks[label] = bool(value)
    def addr(name):
        return symbols[name]["address"]
    def body(name):
        item = symbols[name]
        return read(item["address"], item["bytes"])
    def lit(pc):
        op = int.from_bytes(read(pc, 2), "big")
        if op >> 12 != 13:
            raise ValueError("Expected MOV.L PC-relative load")
        return int.from_bytes(read(((pc + 4) & ~3) + (op & 255) * 4, 4), "big")

    ck("exact_disc", sha((p / "game.bin").read_bytes()) == DISC_SHA)
    ck("exact_kernel", sha(kernel) == KERNEL_SHA == m["kernel_sha256"])
    ck("verified_epr", sha(raw) == EPR_SHA)
    ck("manifest_program", sha(program) == m["program_sha256"])
    ck("cd_kernel_copy", (p / "cd/KERNEL.BIN").read_bytes() == kernel)
    ck("timing_native_profile", m["timing_begin_enabled"] and m["native_input_enabled"] and
       m["start_edge_latch_enabled"] and m["report_version"] == 4 and m["report_bytes"] == 208)
    ck("bounded_command_manifest", m["timing_begin_supported_commands"] == [0, 16, 17])
    ck("no_new_game_instruction_patch", len(m["patches"]) == 61)
    ck("resident_boundary", addr("_kernel_end") == 0x06003CD8 and addr("_kernel_end") < 0x06003D00)
    ck("clock_alias", addr("_twc_timing_clock") == addr("_twc_native_frame_state") + 36 == 0x060033F8)
    ck("error_alias", addr("_twc_timing_backup_error") == addr("_twc_native_backup_state") + 548 == 0x060033D0)
    ck("unchanged_state_sizes", symbols["_twc_native_frame_state"]["bytes"] == 48 and
       symbols["_twc_native_backup_state"]["bytes"] == 552)
    ck("pending_report_alias", addr("_twc_pending_start_edges") == addr("_twc_kernel_report") + 68 == 0x06003120)
    ck("report_bss_nonoverlap", addr("_kernel_binary_end") == addr("_kernel_bss_start") ==
       addr("_twc_kernel_report") == 0x060030DC and addr("_twc_kernel_report") + 208 ==
       addr("_twc_native_backup_state") and addr("_twc_native_backup_state") + 552 == addr("_twc_native_frame_state"))
    selected = ["_twc_timing_begin", "_twc_wait_smpc", "_twc_read_be32", "_twc_start_edges_latch",
                "_twc_start_edges_consume", "_twc_start_edges_tail", "_native_tick_service", "_twc_trap_688"]
    for name in selected:
        b = body(name)
        at = addr(name) - BASE
        ck(name + "_elf_bin_manifest", kernel[at:at + len(b)] == b and symbols[name] == m["kernel_symbols"][name])
    ck("shared_wait_unchanged", len(body("_twc_wait_smpc")) == 36 and sha(body("_twc_wait_smpc")) ==
       "70235aa893b50db162cf18c3affee1130a54ec35fec2e18828b614de4b622c41")
    ck("shared_be32_unchanged", len(body("_twc_read_be32")) == 42 and sha(body("_twc_read_be32")) ==
       "07b8340461d14d217e2cf60c5ecc530ac3a42cc329e3ae6578110f5900a75936")

    e = addr("_twc_timing_begin")
    ck("timing92_and_reviewed_instructions", len(body("_twc_timing_begin")) == 92 and
       sha(read(e, 68)) == "233e7791a9e00068fc80e83a0ef58445497d31b15c89a6116752cec8da6b10aa")
    ck("timing_literals", [lit(e + n) for n in [0, 12, 24, 44, 48, 58]] ==
       [0x06003D50, addr("_twc_timing_backup_error"), addr("_twc_trap_688"),
        addr("_twc_timing_clock"), 0x06003F30, 0x06003D53])
    ck("tail_trap_preserves_pr_r4", read(e + 26, 4).hex() == "412b0009")
    ck("compiled_slot688_binding", lit(0x06000D88) == 0x06003D30 and lit(0x06000D90) == e and
       read(0x06000D8E, 2).hex() == "7158" and read(0x06000D92, 2).hex() == "71d8" and
       read(0x06000D96, 2).hex() == "112a")
    ck("aligned_bounded_timestamp_destinations", all(x % 4 == 0 and
       0x06003D00 <= x and x + 4 <= 0x06004000 for x in [0x06003F30, 0x06003F34, 0x06003F40]))

    replacement = bytes.fromhex("d001402b0009") + struct.pack(">I", addr("_twc_start_edges_tail"))
    ck("start_tail_patch_unchanged", program[0x4E6:0x4F0] == replacement and
       raw[0x44E6:0x44F0].hex() == "6bf66cf66df6000b6ef6")
    ck("original_snapshot_body_and_callers", program[0x3E4:0x4E6] == raw[0x43E4:0x44E6] and
       program[0x18E:0x192].hex() == "b1290009" and program[0x1C8:0x1CC].hex() == "b10c0009")
    ck("start_wrapper_unchanged", sha(body("_twc_start_edges_tail")) ==
       "9f787d2b7a8c0e3f05d7dad576a5d1b820da8b26d4159efe718f39a3fc89fbfb")
    consume = body("_twc_start_edges_consume")
    ck("start_consumer_sr_and_alias", consume[:8].hex() == "05026053cbf0400e" and
       consume[50:56].hex() == "450e000b0009" and consume[-12:] ==
       struct.pack(">III", addr("_twc_pending_start_edges"), 0x06077F6C, 0xF7FFF7FF))
    tick = addr("_native_tick_service")
    ck("fresh_producer_success_tailcall", lit(tick) == addr("_twc_bridge_tick") and
       read(tick + 14, 8).hex() == "400b000940118d08" and
       read(tick + 40, 8).hex() == "d1094f26412b68f6" and lit(tick + 40) == addr("_twc_start_edges_latch"))
    ck("producer_native_press_and_pending", body("_twc_start_edges_latch")[-8:] ==
       struct.pack(">II", 0x06003E2D, addr("_twc_pending_start_edges")))
    ck("rtc_rejection_instructions_retained", program[0x36BCA - 0x4000:0x36BD4 - 0x4000].hex() ==
       "d53a490b6453afdb0009")
    ck("rtc_diagnostic_target_retained", int.from_bytes(program[0x36CA8 - 0x4000:0x36CAC - 0x4000], "big") == addr("_twc_trap_630"))

    source_pairs = [
        (p / "timing_begin/twc_timing_begin.c", ROOT / "native_cd_r03/boot_analysis/native_backup/timing_begin/twc_timing_begin.c"),
        (p / "common/twc_smpc.c", p / "prototypes/timing_build/common/twc_smpc.c"),
        (p / "common/twc_be.c", p / "prototypes/timing_build/common/twc_be.c"),
        (p / "input/twc_native_input.c", p / "prototypes/timing_build/input/twc_native_input.c"),
        (p / "input/twc_stv_bridge.c", p / "prototypes/timing_build/input/twc_stv_bridge.c"),
    ]
    for actual, reviewed in source_pairs:
        ck("reviewed_source_" + actual.name, actual.read_bytes() == reviewed.read_bytes())
    report = {"schema": 1, "passed": all(checks.values()), "scope": __doc__, "checks": checks,
        "disc_sha256": DISC_SHA, "kernel_sha256": KERNEL_SHA,
        "symbols": {n: symbols[n] for n in selected + ["_twc_timing_clock", "_twc_timing_backup_error",
            "_twc_native_frame_state", "_twc_native_backup_state", "_twc_kernel_report", "_twc_pending_start_edges", "_kernel_end"]},
        "source_sha256": {str(q.relative_to(p)): sha(q.read_bytes()) for q in
            [p / "kernel.c", p / "kernel.ld", p / "prepare_payload.py", *(x[0] for x in source_pairs)]},
        "conclusion": "No linked ABI, alias, range or retained-input-contract blocker found. The92-byte function and shared helpers fit with40 bytes before the existing private-window boundary.",
        "execution": "No emulator or game execution performed by this review.",
        "remaining_scope": "Only688 timestamp begin00/10/11 is implemented. Unknown selectors remain terminal through the original688 diagnostic, with originalR4/PR preserved."}
    a.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "checks": len(checks),
                     "failed": [n for n, ok in checks.items() if not ok], "output": str(a.output)}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
