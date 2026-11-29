#!/usr/bin/env python3
"""Read-only audit of the frozen run13 START-retention native build.

Requires locally rebuilt/private PROGRAM.BIN, kernel ELF/BIN and the verified
user-supplied EPR. Produces metadata only; does not execute or patch the game.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = 0x06000D00
EXPECTED = {
    "disc": "9296aa20830fcba87d4d54bdf5105aef29fa91d86982a3ebe5b315e1b3728458",
    "kernel": "c531c98eed5b0589940a83723a1ace2e6499bffb92fe40d3c471beb6008bcb75",
    "epr": "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c",
}
FUNCTION_HASHES = {
    "_twc_start_edges_latch": "7e674e0c93224aa6076180106fcb579e0580f3911ba23d27c24cf980ccdc60e1",
    "_twc_start_edges_consume": "cbc0067adef06511b394aabc9b2a106db56264367b0207613e3bed4e85e8f5b7",
    "_twc_start_edges_tail": "9f787d2b7a8c0e3f05d7dad576a5d1b820da8b26d4159efe718f39a3fc89fbfb",
    "_native_tick_service": "8ec511e6bb464d8764183834ca232252f282aaefec09fcfe8a4e7b72ab41b32c",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_elf(data):
    if data[:7] != b"\x7fELF\x01\x02\x01":
        raise ValueError("Expected big-endian ELF32")
    h = struct.unpack_from(">16sHHIIIIIHHHHHH", data)
    if h[2] != 42:
        raise ValueError("Expected SuperH ELF")
    rows = [struct.unpack_from(">10I", data, h[6] + i * h[11]) for i in range(h[12])]
    symbols = {}
    for row in rows:
        if row[1] != 2:
            continue
        st = rows[row[6]]
        names = data[st[4]:st[4] + st[5]]
        for at in range(row[4], row[4] + row[5], row[9]):
            n, value, size, _, _, index = struct.unpack_from(">IIIBBH", data, at)
            if n and index:
                name = names[n:].split(b"\0", 1)[0].decode()
                symbols[name] = {"address": value, "bytes": size}

    def code(address, size):
        for row in rows:
            if row[1] != 8 and row[3] <= address and address + size <= row[3] + row[5]:
                at = row[4] + address - row[3]
                return data[at:at + size]
        raise ValueError("Address outside initialized ELF sections")
    return symbols, code


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project", type=Path, default=ROOT / "native_cd_r03/original_boot")
    p.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    p.add_argument("--output", type=Path, default=HERE / "start_integration_review.json")
    a = p.parse_args()
    project = a.project.resolve()
    manifest = json.loads((project / "payload_manifest.json").read_text())
    images = {"disc": (project / "game.bin").read_bytes(),
              "kernel": (project / "build/kernel.bin").read_bytes(),
              "epr": a.epr.read_bytes()}
    program = (project / "cd/PROGRAM.BIN").read_bytes()
    symbols, elf_code = read_elf((project / "build/kernel.elf").read_bytes())
    checks = {}
    def check(name, condition):
        checks[name] = bool(condition)
    def address(name):
        return symbols[name]["address"]
    def code(name):
        item = symbols[name]
        return elf_code(item["address"], item["bytes"])
    def literal(pc):
        word = int.from_bytes(elf_code(pc, 2), "big")
        if word >> 12 != 13:
            raise ValueError("Expected MOV.L PC-relative literal load")
        return int.from_bytes(elf_code(((pc + 4) & ~3) + (word & 255) * 4, 4), "big")

    for name, value in EXPECTED.items():
        check(name + "_identity", sha(images[name]) == value)
    check("program_matches_manifest", sha(program) == manifest["program_sha256"])
    check("kernel_matches_manifest", sha(images["kernel"]) == manifest["kernel_sha256"])
    check("disc_kernel_copy_matches", (project / "cd/KERNEL.BIN").read_bytes() == images["kernel"])
    selected = set(FUNCTION_HASHES) | {"_twc_pending_start_edges", "_twc_kernel_report",
        "_kernel_end", "_kernel_binary_end", "_kernel_bss_start", "_kernel_bss_end",
        "_twc_trap_630", "_twc_trap_688", "_twc_service_trap"}
    check("manifest_symbols_match_elf", all(symbols[n] == manifest["kernel_symbols"][n] for n in selected))
    for name, value in FUNCTION_HASHES.items():
        body = code(name)
        check(name + "_reviewed_code", sha(body) == value)
        at = address(name) - BASE
        check(name + "_elf_matches_bin", images["kernel"][at:at + len(body)] == body)
    check("profile_is_native_start_v4", manifest["start_edge_latch_enabled"] and
          manifest["native_input_enabled"] and manifest["compact_diagnostics"] and
          manifest["report_version"] == 4 and manifest["report_bytes"] == 208)
    check("exactly_one_new_patch", manifest["start_edge_extra_patches"] == 1 and len(manifest["patches"]) == 61)
    check("pending_alias_aligned_inside_report", address("_twc_pending_start_edges") ==
          address("_twc_kernel_report") + 68 == 0x06003130 and
          address("_twc_pending_start_edges") + 4 <= address("_twc_kernel_report") + 208)
    check("pending_in_cleared_bss_after_code", address("_kernel_binary_end") ==
          address("_kernel_bss_start") == address("_twc_kernel_report") == 0x060030EC and
          address("_twc_pending_start_edges") + 4 <= address("_kernel_bss_end"))
    check("resident_window_separation", address("_kernel_end") == 0x06003CE8 and
          address("_kernel_end") <= 0x06003D00)
    source = (project / "kernel.c").read_text()
    check("source_zeroes_linked_bss", "for (p = &kernel_bss_start; p < &kernel_bss_end; ++p) *p = 0u;" in source)
    check("source_requires_native_input", "#if !TWC_ENABLE_NATIVE_INPUT || !TWC_COMPACT_DIAGNOSTICS" in source)

    tail = code("_twc_start_edges_tail")
    branch = int.from_bytes(tail[8:10], "big")
    disp = branch & 0xFFF
    disp = disp - 4096 if disp & 2048 else disp
    check("tail_pops_and_branch", tail[:8].hex() == "6bf66cf66df66ef6" and
          branch >> 12 == 10 and address("_twc_start_edges_tail") + 12 + 2 * disp ==
          address("_twc_start_edges_consume") and tail[10:].hex() == "0009")
    replacement = bytes.fromhex("d001402b0009") + struct.pack(">I", address("_twc_start_edges_tail"))
    check("exact_ten_byte_game_tail_patch", program[0x4E6:0x4F0] == replacement and
          images["epr"][0x44E6:0x44F0].hex() == "6bf66cf66df6000b6ef6")
    check("original_snapshot_body_unchanged", program[0x3E4:0x4E6] == images["epr"][0x43E4:0x44E6])
    check("following_function_unchanged", program[0x4F0:0x500] == images["epr"][0x44F0:0x4500])
    check("both_callers_unchanged", program[0x18E:0x192].hex() == "b1290009" and
          program[0x1C8:0x1CC].hex() == "b10c0009")
    tick = address("_native_tick_service")
    check("tick_calls_exact_bridge", literal(tick) == address("_twc_bridge_tick") and
          elf_code(tick + 14, 8).hex() == "400b000940118d08")
    check("tick_success_tailcall_restores_pr_r8", elf_code(tick + 40, 8).hex() ==
          "d1094f26412b68f6" and literal(tick + 40) == address("_twc_start_edges_latch"))
    consumer = code("_twc_start_edges_consume")
    check("consumer_masks_then_restores_full_sr", consumer[:8].hex() == "05026053cbf0400e" and
          consumer[50:56].hex() == "450e000b0009")
    check("consumer_alias_game_pair_and_mask", consumer[-12:] == struct.pack(">III",
          address("_twc_pending_start_edges"), 0x06077F6C, 0xF7FFF7FF))
    check("producer_has_exact_native_press_source", code("_twc_start_edges_latch")[-8:] ==
          struct.pack(">II", 0x06003E2D, address("_twc_pending_start_edges")))
    for name in ["twc_start_edges.c", "twc_start_edges_tail.s"]:
        check("reviewed_source_copy_" + name, (project / "start_edges" / name).read_bytes() ==
              (ROOT / "native_cd_r03/boot_analysis/input_injection/edge_retention" / name).read_bytes())
    for slot in (0x630, 0x688):
        name = f"_twc_trap_{slot:x}"
        words = struct.unpack(">4H", code(name))
        disp = words[2] & 0xFFF
        disp = disp - 4096 if disp & 2048 else disp
        check(name + "_linked_contract", words[0] == 0x2F06 and words[1] ==
              0xE000 | ((slot - 0x600) // 4) and words[2] >> 12 == 10 and words[3] == 9 and
              address(name) + 8 + 2 * disp == address("_twc_service_trap"))

    report = {"schema": 1, "passed": all(checks.values()), "scope": __doc__,
        "checks": checks, "image_sha256": {n: sha(d) for n, d in images.items()},
        "program_sha256": sha(program), "symbols": {n: symbols[n] for n in sorted(selected)},
        "source_sha256": {str(f.relative_to(project)): sha(f.read_bytes()) for f in
            [project / n for n in ["kernel.c", "kernel.h", "kernel.ld", "trap_stubs.s",
             "prepare_payload.py", "start_edges/twc_start_edges.c", "start_edges/twc_start_edges_tail.s"]]},
        "conclusions": [
            "Successful native610 restores its original PR and R8 before tail-calling the fresh-edge producer exactly once; its error path is terminal.",
            "The ten-byte original tail replacement restores the remaining R11-R14 and preserves the original caller return address.",
            "The consumer masks master interrupts across read, START-only replacement and acknowledgement, then restores full entry SR before RTS/NOP.",
            "Pending is the aligned report+68 word; report+64 rebase counter and neighboring fields are not overlapped. BSS initialization zeros it before original entry.",
            "The final resident ends 24 bytes before the private STV window; the integrated build retains the linker boundary assertion."],
        "limits": ["This is linked-image/source validation, not an emulator or hardware run.",
                   "A pending bit acknowledges snapshot publication; original game eligibility and credit consumption are still required for accepted START.",
                   "Multiple same-player presses before a snapshot coalesce into one bit."]}
    a.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "checks": len(checks), "failed":
        [k for k, v in checks.items() if not v], "output": str(a.output)}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
