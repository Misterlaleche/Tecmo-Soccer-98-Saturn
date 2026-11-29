#!/usr/bin/env python3
"""Audit a source-gated VBlank call reorder without writing a game image.

This is a static control-flow/literal audit, not a Saturn execution test.  The
60-byte proposal runs the existing native 610 binding before SGL can issue the
next INTBACK.  The original SMPC busy guard and command protocol are untouched.
"""
from pathlib import Path
import hashlib
import json
import struct

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
BOOT = ROOT / "native_cd_r03/original_boot"
EPR = ROOT / "intake_r02/recovered/epr20819.24"
EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
BASE = 0x06000000
START, END = 0x5e748, 0x5e784
ORIGINAL = bytes.fromhex(
    "c41320088b13e28442087202612462244118622cc55b212be24431083122"
    "890342108bfdafef0009d064400b0009c6d0400b0009d06a6002400b0009"
)
PROPOSED = bytes.fromhex(
    "d0776002400b0009c41320088b13e28442087202612462244118622cc55b"
    "212be24431083122890342108bfdafef0009d062400b0009c6d0400b0009"
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def word(data, pc):
    return struct.unpack_from(">H", data, pc)[0]


def branch(pc, opcode):
    if opcode >> 12 in (0xa, 0xb):
        displacement = opcode & 0xfff
        if displacement & 0x800:
            displacement -= 0x1000
    elif opcode >> 8 in (0x89, 0x8b, 0x8d, 0x8f):
        displacement = opcode & 0xff
        if displacement & 0x80:
            displacement -= 0x100
    else:
        return None
    return pc + 4 + 2 * displacement


def literal(pc, opcode):
    assert opcode >> 12 == 0xd
    return ((pc + 4) & ~3) + (opcode & 255) * 4


def conditional_path(data, skip_sgl):
    """Walk the actual opcodes, taking the timer-ready exit on first test.

    All loop edges are audited separately.  This deliberately does not model
    time, peripheral hardware, registers inside callees, or Saturn execution.
    """
    pc, r0, calls, visited = START, None, [], []
    for unused in range(100):
        if pc == END:
            return calls, visited
        assert START <= pc < END, hex(pc)
        op = word(data, pc)
        visited.append(f"0x{BASE + pc:08x}")
        if op >> 12 == 0xd:
            r0 = struct.unpack_from(">I", data, literal(pc, op))[0]
        elif op == 0x6002:
            assert r0 in (0x06000610, 0x06003d10)
            r0 = "native610"
        elif op == 0xc6d0:
            r0 = "gbr340_callback"
        elif op == 0x400b:
            assert word(data, pc + 2) == 0x0009
            calls.append("sgl5dd14" if r0 == 0x0605dd14 else r0)
            r0 = None  # every next call must load its own target
            pc += 4
            continue
        elif op == 0x8b13:
            if skip_sgl:
                pc = branch(pc, op)
                continue
        elif op == 0x8903:
            pc = branch(pc, op)
            continue
        elif op >> 12 in (0xa, 0xb) or op >> 8 in (0x89, 0x8b, 0x8d, 0x8f):
            raise AssertionError(f"Unexpected path branch {pc:x}: {op:x}")
        pc += 2
    raise AssertionError("Path did not exit")


def main():
    epr = EPR.read_bytes()
    checks = []

    def check(name, value):
        checks.append({"name": name, "passed": bool(value)})
        if not value:
            raise AssertionError(name)

    check("exact supplied World Cup program source", sha(epr) == EPR_SHA)
    check("original sixty-byte signature", epr[START:END] == ORIGINAL)
    check("replacement has exactly sixty bytes", len(PROPOSED) == END - START)
    check("condition and FRT wait shift unchanged by eight bytes",
          PROPOSED[8:48] == ORIGINAL[:40])
    check("SGL call and delay slot remain unchanged",
          PROPOSED[50:54] == ORIGINAL[42:46])
    check("existing GBR callback remains unchanged",
          PROPOSED[54:60] == ORIGINAL[46:52])
    check("native pointer dereference, JSR and delay remain unchanged",
          PROPOSED[2:8] == ORIGINAL[54:60])

    changed = bytearray(epr)
    changed[START:END] = PROPOSED
    check("only the proposed span differs",
          changed[:START] == epr[:START] and changed[END:] == epr[END:])
    check("native610 still uses its already-relocated literal cell",
          literal(0x5e748, word(changed, 0x5e748)) == 0x5e928)
    check("SGL call still uses its original literal cell",
          literal(0x5e778, word(changed, 0x5e778)) == 0x5e904)
    check("private slot and SGL literal values are untouched",
          changed[0x5e928:0x5e92c] == epr[0x5e928:0x5e92c] and
          changed[0x5e904:0x5e908] == epr[0x5e904:0x5e908])

    old_edges, new_edges, incoming = [], [], []
    for pc in range(0x4000, 0xfc000, 2):
        target = branch(pc, word(epr, pc))
        if target is not None and START <= target < END:
            record = {"source": hex(BASE + pc), "target": hex(BASE + target),
                      "opcode": f"{word(epr, pc):04x}"}
            (old_edges if START <= pc < END else incoming).append(record)
    for pc in range(START, END, 2):
        target = branch(pc, word(changed, pc))
        if target is not None:
            new_edges.append({"source": hex(BASE + pc), "target": hex(BASE + target),
                              "opcode": f"{word(changed, pc):04x}"})
    check("no direct branch candidate enters from outside the moved span", not incoming)
    check("all four internal branch opcodes and targets shift by eight",
          len(old_edges) == len(new_edges) == 4 and all(
              int(n["source"], 16) == int(o["source"], 16) + 8 and
              int(n["target"], 16) == int(o["target"], 16) + 8 and
              n["opcode"] == o["opcode"] for o, n in zip(old_edges, new_edges)))
    pointers = [hex(BASE + p) for p in range(0x4000, 0xfbffe, 2)
                if BASE + START <= struct.unpack_from(">I", epr, p)[0] < BASE + END]
    check("no even-aligned absolute pointer candidate enters moved span", not pointers)

    paths = []
    for skip in (False, True):
        old_calls, old_pcs = conditional_path(epr, skip)
        new_calls, new_pcs = conditional_path(changed, skip)
        expected_old = (["sgl5dd14"] if not skip else []) + ["gbr340_callback", "native610"]
        expected_new = ["native610"] + (["sgl5dd14"] if not skip else []) + ["gbr340_callback"]
        check(f"original call sequence, skip_sgl={skip}", old_calls == expected_old)
        check(f"proposed call sequence, skip_sgl={skip}", new_calls == expected_new)
        paths.append({"skip_sgl": skip, "original_calls": old_calls,
                      "proposed_calls": new_calls, "original_path": old_pcs,
                      "proposed_path": new_pcs})

    program = (BOOT / "cd/PROGRAM.BIN").read_bytes()
    check("current prepared program retains exact original block",
          program[START - 0x4000:END - 0x4000] == ORIGINAL)
    check("current private610 pool is already relocated to06003d10",
          program[0x5e928 - 0x4000:0x5e92c - 0x4000] == bytes.fromhex("06003d10"))
    report = {
        "passed": all(c["passed"] for c in checks), "kind": "static_proposal_only",
        "emulator_execution_performed": False,
        "source_sha256": EPR_SHA, "current_program_sha256": sha(program),
        "current_kernel_sha256": sha((BOOT / "build/kernel.bin").read_bytes()),
        "current_image_sha256": sha((BOOT / "game.bin").read_bytes()),
        "raw_source_offset": hex(START), "program_file_offset": hex(START - 0x4000),
        "runtime_start": hex(BASE + START), "runtime_end_exclusive": hex(BASE + END),
        "original_hex": ORIGINAL.hex(), "proposed_hex": PROPOSED.hex(),
        "original_sha256": sha(ORIGINAL), "proposed_sha256": sha(PROPOSED),
        "resident_growth_bytes": 0,
        "old_direct_edges": old_edges, "proposed_direct_edges": new_edges,
        "external_direct_branch_candidates": incoming,
        "even_aligned_absolute_pointer_candidates": pointers,
        "paths": paths, "checks": checks,
        "abi_notes": [
            "The VBlank prologue/epilogue and stack layout are unchanged.",
            "Each call reloads R0; all call results are ignored.",
            "Native610 is a no-argument C service preserving ABI callee saves, GBR and IRQ mask.",
            "The following MOV.B/TST overwrites native610's scratch R0 and T before control flow.",
            "The timer loop initializes R1/R2 before use; SGL5dd14 initializes its own arguments.",
            "SGL5dd14 and GBR+340 callback keep their relative order.",
            "The observed GBR+340 callback is0605e9f0 RTS/NOP; arbitrary future callbacks are not validated.",
            "Native610 now precedes the FRT wait within the same VBlank; physical Saturn timing is untested."
        ],
        "limits": [
            "A literal/branch scan cannot prove the absence of dynamically computed mid-block targets.",
            "This audit preserves conditional paths and call counts, not exact instruction timing.",
            "SMPC SF guard, direct-port masking/restoration and original INTBACK protocol remain unchanged.",
            "No live source, manifest, image, or capture was modified by this audit."
        ]
    }
    (HERE / "proposal.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "checks": len(checks),
                      "span_bytes": len(PROPOSED), "resident_growth_bytes": 0,
                      "report": str(HERE / "proposal.json")}))


if __name__ == "__main__":
    main()
