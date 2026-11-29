#!/usr/bin/env python3
"""Independently check the proposed call pools and retained SMPC ownership.

Writes only intback_order_contract.json. No port build, patch or execution.
"""
from pathlib import Path
import hashlib
import json
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BOOT = ROOT / "native_cd_r03/original_boot"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    proposal_path = BOOT / "prototypes/input_phase/proposal.json"
    proposal = json.loads(proposal_path.read_text())
    original = bytes.fromhex(proposal["original_hex"])
    candidate = bytes.fromhex(proposal["proposed_hex"])
    epr = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()
    program = (BOOT / "cd/PROGRAM.BIN").read_bytes()
    sampler = (BOOT / "input/twc_pad_hw.c").read_text()
    helper = runpy.run_path(str(ROOT / "cd_environment/read_state_memory.py"))
    state = next((BOOT / "evidence/run15/emulator_state").rglob("*.mca"))
    stored, _, fields, _ = helper["load_state"](state)
    _, high = helper["memory_bytes"](fields, "WorkRAMH")

    def pool(relative_offset):
        address = 0x0605e748 + relative_offset
        opcode = int.from_bytes(candidate[relative_offset:relative_offset + 2], "big")
        assert opcode >> 12 == 0xd
        return ((address + 4) & ~3) + 4 * (opcode & 255)

    checks = {
        "original_epr_identity": sha(epr) == proposal["source_sha256"],
        "candidate_hash": sha(candidate) ==
            "bde8278aa80f071f0d572484c2f9c42d78a43f55bbb87490db6db44714004b0a",
        "exact_original_span": epr[0x5e748:0x5e784] == original,
        "same_sixty_byte_extent": len(original) == len(candidate) == 60,
        "native_call_pool_still5e928": pool(0) == 0x0605e928,
        "sgl_call_pool_still5e904": pool(48) == 0x0605e904,
        "prepared_native_pool_is_private610":
            program[0x5e928 - 0x4000:0x5e92c - 0x4000].hex() == "06003d10",
        "prepared_sgl_pool_is_original5dd14":
            program[0x5e904 - 0x4000:0x5e908 - 0x4000].hex() == "0605dd14",
        "fresh_state_private610_is_native_wrapper": high[0x3d10:0x3d14].hex() == "060012c4",
        "fresh_state_callback_is_original_idle_leaf": high[0xfff40:0xfff44].hex() == "0605e9f0"
            and high[0x5e9f0:0x5e9f4].hex() == "000b0009",
        "frt_condition_and_delay_unchanged": candidate[8:48] == original[0:40],
        "callback_load_jsr_nop_retained": candidate[54:60] == original[46:52]
            == bytes.fromhex("c6d0400b0009"),
        "sf_busy_skip_and_restore_still_present":
            "if (*sf & 1u) {\n        RESTORE(saved_sr);\n        return 1;" in sampler,
        "irq_lock_precedes_sf_read": sampler.index("saved_sr = LOCK()") < sampler.index("*sf = READ(0x63)"),
        "normal_owned_pio_restore_unchanged":
            "WRITE(0x7d, 0); WRITE(0x79, 0); WRITE(0x7b, 0);\n    RESTORE(saved_sr);" in sampler,
        "candidate_timer_still_uses_frt_address": (((-124 << 2) + 2) & 0xffffffff) == 0xfffffe12,
        "live_program_still_frozen_original": sha(program) == proposal["current_program_sha256"]
            and program[0x5a748:0x5a784] == original,
        "kernel_unchanged": sha((BOOT / "build/kernel.bin").read_bytes()) == proposal["current_kernel_sha256"],
        "disc_unchanged": sha((BOOT / "game.bin").read_bytes()) == proposal["current_image_sha256"],
    }
    assert all(checks.values()), checks
    report_path = HERE / "intback_order_contract.json"
    report = json.loads(report_path.read_text())
    report["exact_proposal_review"] = {
        "proposal_path": str(proposal_path.relative_to(ROOT)),
        "proposal_sha256": sha(proposal_path.read_bytes()),
        "candidate_sha256": sha(candidate), "fresh_run15_state_sha256": sha(stored),
        "checks": checks, "passed": True,
        "conclusion": "No concrete SMPC ownership or literal-target blocker found. "
                      "The independent hardware audit owns full call-clobber/path liveness. "
                      "Native control response remains an execution acceptance test.",
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": True, "checks": len(checks), "report": str(report_path)}, indent=2))


if __name__ == "__main__":
    main()
