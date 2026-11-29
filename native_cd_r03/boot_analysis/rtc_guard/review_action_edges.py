#!/usr/bin/env python3
"""Independent original-formatter and linked-ABI review of the action prototype.

Interprets only the bounded original629b0 formatter on the host. No game or
emulator execution and no image/build mutation. Writes this review directory.
"""
from pathlib import Path
import hashlib
import json
import random
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BOOT = ROOT / "native_cd_r03/original_boot"
PROTOTYPE = BOOT / "prototypes/input_buttons"
MASK = 0x0f000f00


def sha(data):
    return hashlib.sha256(data).hexdigest()


def signed(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def original_format(epr, port, start, player):
    """Execute the actual straight-line SH2 words of the original formatter."""
    r, mem, t, pc = [0] * 16, {}, 0, 0x629b0
    r[3] = 0x1000
    r[4] = signed((~port) & 255, 8) & 0xffffffff
    r[5] = 0xffffffff >> (4 if player else 0)
    system = (~((0x10 << player) if start else 0)) & 255
    r[6] = (signed(system, 8) & 0xffffffff) >> (player + 1)
    for unused in range(50):
        op = int.from_bytes(epr[pc:pc + 2], "big")
        n, m = (op >> 8) & 15, (op >> 4) & 15
        if op >> 12 == 6 and op & 15 == 3:
            r[n] = r[m]
        elif op >> 12 == 0xe:
            r[n] = signed(op & 255, 8)
        elif op >> 12 == 9:
            at = pc + 4 + (op & 255) * 2
            r[n] = signed(int.from_bytes(epr[at:at + 2], "big"), 16)
        elif op & 0xf0ff == 0x4000:
            t, r[n] = (r[n] >> 31) & 1, r[n] << 1
        elif op & 0xf0ff == 0x4001:
            t, r[n] = r[n] & 1, r[n] >> 1
        elif op & 0xf0ff == 0x4008:
            r[n] <<= 2
        elif op & 0xf0ff == 0x4018:
            r[n] <<= 8
        elif op & 0xf0ff == 0x4019:
            r[n] >>= 8
        elif op & 0xf0ff == 0x4024:
            old_t = t
            t, r[n] = (r[n] >> 31) & 1, (r[n] << 1) | old_t
        elif op >> 12 == 2 and op & 15 == 0xb:
            r[n] |= r[m]
        elif op >> 12 == 2 and op & 15 == 9:
            r[n] &= r[m]
        elif op >> 12 == 2 and op & 15 == 0:
            mem[r[n]] = r[m] & 255
        elif op >> 12 == 7:
            r[n] += signed(op & 255, 8)
        elif op == 0x000b:
            assert epr[pc + 2:pc + 4].hex() == "7301"
            return (~((mem[0x1000] << 8) | mem[0x1001])) & 0xffff
        else:
            raise AssertionError(f"Unexpected original opcode{op:04x} at{pc:06x}")
        r = [x & 0xffffffff for x in r]
        pc += 2
    raise AssertionError("Original formatter did not return")


def main():
    epr = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()
    assert sha(epr) == "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
    helper = runpy.run_path(str(HERE / "check_start_integration.py"))
    symbols, read = helper["read_elf"]((PROTOTYPE / "build/kernel.elf").read_bytes())
    old, _ = helper["read_elf"]((BOOT / "build/kernel.elf").read_bytes())
    body = lambda name: read(symbols[name]["address"], symbols[name]["bytes"])
    at = lambda name: symbols[name]["address"]
    producer, consumer, tail = (body("_twc_start_edges_" + x) for x in ("latch", "consume", "tail"))
    mapping_cases = 0
    for player in range(2):
        for port in range(256):
            for start in (0, 1):
                original = original_format(epr, port, start, player)
                private = (port & 7) | ((port << 2) & 0x3c0) | (0x400 if start else 0)
                mapped = ((private & 1) << 10) | ((private & 6) << 7) | ((private & 0x400) << 1)
                assert original & 0x0f00 == mapped
                mapping_cases += 1
    rng = random.Random(0x629b0)
    equivalence_cases = 0
    for unused in range(1024):
        original, pending = rng.getrandbits(32), rng.getrandbits(32)
        replaced = original ^ ((original ^ pending) & MASK)
        assert replaced == ((original & ~MASK) | (pending & MASK))
        assert (replaced ^ original) & ~MASK == 0
        assert original ^ ((original ^ 0) & MASK) == original & ~MASK
        equivalence_cases += 1

    pending = at("_twc_pending_start_edges")
    checks = {
        "producer84_consumer48_tail12": [len(producer), len(consumer), len(tail)] == [84, 48, 12],
        "aligned_private_press_words": producer[-24:-16].hex() == "06003e0c06003e14",
        "producer_masks_and_pending": producer[-16:].hex() ==
            "0400040003000300" + pending.to_bytes(4, "big").hex() + "08000800",
        "consumer_saves_full_sr_masks_before_reads": consumer[:8].hex() == "06026063cbf0400e",
        "consumer_store_then_ack_then_restore": consumer[24:36].hex() == "2312e1002212460e000b0009",
        "consumer_literals_only_edge_pair": consumer[-12:].hex() ==
            pending.to_bytes(4, "big").hex() + "06077f6c0f000f00",
        "consumer_uses_no_stack_pr_gbr_or_callee_saves": consumer[8:24].hex() ==
            "d206d30761226732d506217a2159217a",
        "tail_pops_and_nop": tail[:8].hex() == "6bf66cf66df66ef6" and tail[-2:].hex() == "0009",
        "tail_bra_reaches_consumer": at("_twc_start_edges_tail") + 12 +
            signed(int.from_bytes(tail[8:10], "big") & 0xfff, 12) * 2 == at("_twc_start_edges_consume"),
        "pending_is_aligned_report_alias": pending == at("_twc_kernel_report") + 68 and pending % 4 == 0,
        "no_new_bss": at("_kernel_bss_end") - at("_kernel_bss_start") ==
            old["_kernel_bss_end"]["address"] - old["_kernel_bss_start"]["address"],
        "resident_delta36_and_four_bytes_free": at("_kernel_end") == 0x06003cfc and
            at("_kernel_end") - old["_kernel_end"]["address"] == 36,
    }
    assert all(checks.values()), checks
    host = json.loads((HERE / "action_edge_review/host_rerun.json").read_text())
    for name, digest in host["source_sha256"].items():
        assert sha((PROTOTYPE / name).read_bytes()) == digest
    measurement = json.loads((PROTOTYPE / "measurement.json").read_text())
    frozen = {name: sha((BOOT / name).read_bytes()) for name in measurement["frozen_input_hashes"]}
    assert frozen == measurement["frozen_input_hashes"]
    report = {
        "schema": 1, "status": "No concrete blocker in the isolated declared-profile prototype.",
        "scope": __doc__, "checks": checks,
        "original_formatter_cases": mapping_cases, "xor_replacement_cases": equivalence_cases,
        "independent_host_rerun": host["host_result"],
        "source_sha256": host["source_sha256"],
        "original629b0_formatter_sha256": sha(epr[0x629b0:0x629f4]),
        "prototype_elf_sha256": sha((PROTOTYPE / "build/kernel.elf").read_bytes()),
        "symbols": {n: symbols[n] for n in ["_twc_start_edges_latch", "_twc_start_edges_consume",
            "_twc_start_edges_tail", "_twc_kernel_report", "_twc_pending_start_edges", "_kernel_end"]},
        "unchanged_live_artifacts": frozen,
        "mapping": {"native1": "A0400", "native2": "B0100", "native4": "C0200", "native0400": "START0800"},
        "race_and_abi": [
            "Producer runs once after successful native poll; both player press records use~old&now. Busy reuse or held input therefore produces no repeated edge.",
            "Producer is master VBlank code and main-loop consumer cannot preempt it. Consumer masks IRQs before reading pending, replaces masked game bits, acknowledges, then restores the complete savedSR.",
            "Pending/game writes complete before interrupts are restored. An earlier interrupt is included; a later one is retained for the next snapshot.",
            "Producer and consumer are leaf routines with caller-save registers only, noPR/SP/GBR changes. Existing tail restoresR11..R14 and branches back to consumer with originalPR intact.",
            "XOR expression is exact masked replacement, so a delayed original SGL action edge cannot deliver a second event after the native pending bit was acknowledged.",
        ],
        "mandatory_integration_gates": [
            "Select report version5 and declare packed pending mask0f000f00. Version4's logical START bits10/20 are incompatible. Update manifests, state decoders and continuation identity checks together.",
            "Require native input and the successful-tick producer. Preserve the input-before-INTBACK profile and SF/IRQ ownership check.",
            "Rebind the original snapshot's tail literal to the newly linked tail; this prototype moves it from1040 to102c.",
            "Rebuild and verify every moved resident symbol/literal. Do not execute this footprint-only ELF, which retains the old version4 bootstrap metadata.",
            "Preserve the existing06003d00 linker boundary. Only4 bytes remain in the measured link.",
        ],
        "limitations": [
            "Repeated same-button transitions before one snapshot coalesce; event ordering is not retained.",
            "A retained press can arrive after a load or scene change; no context expiry is implemented.",
            "Only primary presswords77f6c/6e change. Held state, releases, history, and repeatwords77f74/76 retain original behavior.",
            "This validates source/host/linked ABI, not actual native action-button execution or physical Saturn timing.",
            "Current menu confirms with0e00(A,C,START); B0100 is retained for other original consumers, not misreported as menu confirmation.",
        ],
    }
    path = HERE / "action_edges_independent_review.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": True, "linked_checks": len(checks), "formatter_cases": mapping_cases,
                      "xor_cases": equivalence_cases, "report": str(path)}, indent=2))


if __name__ == "__main__":
    main()
