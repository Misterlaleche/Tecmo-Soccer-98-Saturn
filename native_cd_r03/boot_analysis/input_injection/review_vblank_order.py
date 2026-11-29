#!/usr/bin/env python3
"""Independent bounded SH2 control-flow/ABI review of the VBlank proposal.

The proposal supplies bytes only; none of its constructor or test functions is
imported. This small interpreter covers the actual moved block and unchanged
save/restore frame. Calls are adversarial ABI stubs, not emulated hardware.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
START, END = 0x0605e748, 0x0605e784
EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"


def sx(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Machine:
    def __init__(self, program, block, native, flag, anchor, readings, seed, after_call_t):
        self.program, self.block, self.native = program, block, native
        self.flag, self.anchor, self.readings = flag, anchor, readings
        self.rng = random.Random(seed)
        self.r = [self.rng.getrandbits(32) for _ in range(16)]
        self.r[15] = 0x060ffac0
        self.pr, self.gbr, self.sr = 0x06012344, self.rng.getrandbits(32), self.rng.getrandbits(32) & 0x3f3
        self.mach, self.macl = self.rng.getrandbits(32), self.rng.getrandbits(32)
        self.outer = (self.r.copy(), self.pr, self.gbr, self.sr, self.mach, self.macl)
        self.stack, self.calls, self.pcs, self.timer_samples = {}, [], [], []
        self.next_sample, self.sample, self.after_call_t = 0, 0, after_call_t
        self.pc = START
        # Execute actual original save-frame opcodes, rather than inventing a
        # parallel frame layout. Other pre-block work is outside this model.
        for pc in range(0x0605e672, 0x0605e68c, 2):
            op = self.code(pc)
            if op & 0xff0f == 0x2f06:
                value = self.r[(op >> 4) & 15]
            else:
                value = {0x4f22: self.pr, 0x4f13: self.gbr, 0x4f02: self.mach,
                         0x4f12: self.macl, 0x4f03: self.sr}[op]
            self.r[15] -= 4
            self.stack[self.r[15]] = value
        self.saved_sp = self.r[15]
        # Original handler installs GBR and SR=0 at5e68c..5e696. Earlier calls
        # may leave arbitrary caller-clobbered registers/T at this boundary.
        self.gbr, self.sr, self.pr = 0x060ffc00, seed & 1, START
        for n in range(8):
            self.r[n] = self.rng.getrandbits(32)

    def code(self, pc):
        if START <= pc < END:
            return int.from_bytes(self.block[pc - START:pc - START + 2], "big")
        return int.from_bytes(self.program[pc - 0x06004000:pc - 0x06004000 + 2], "big")

    def read(self, address, size):
        if address == 0x06003d10 and size == 4:
            return self.native
        if address == self.gbr + 0x340 and size == 4:
            return 0x0605e9f0
        if address == self.gbr + 0x13 and size == 1:
            return self.flag
        if address == self.gbr + 0xb6 and size == 2:
            return self.anchor
        if address == 0xfffffe12 and size == 1:
            if self.next_sample >= len(self.readings):
                raise AssertionError("unexpected extra FRT sample")
            self.sample = self.readings[self.next_sample]
            self.next_sample += 1
            self.timer_samples.append(self.sample)
            return self.sample >> 8
        if address == 0xfffffe13 and size == 1:
            return self.sample & 255
        if size == 4 and address in self.stack:
            return self.stack[address]
        if 0x06004000 <= address <= 0x06004000 + len(self.program) - size:
            off = address - 0x06004000
            return int.from_bytes(self.program[off:off + size], "big")
        raise AssertionError(f"unexpected memory read {address:08x}/{size}")

    def set_t(self, value):
        self.sr = (self.sr & ~1) | bool(value)

    def call(self, target, call_pc):
        name = {self.native: "native610", 0x0605dd14: "sgl5dd14", 0x0605e9f0: "gbr340_callback"}.get(target)
        if name is None:
            raise AssertionError(f"unexpected call target {target:08x}")
        self.calls.append({"name": name, "pc": call_pc, "return_pc": call_pc + 4})
        self.pr = call_pc + 4
        # No call in this block has incoming arguments or a consumed result.
        # Allow every ordinary scratch register and condition flag to change.
        # Preserve IRQ mask, GBR, SP and R8-R14 under the audited native ABI.
        for n in range(8):
            self.r[n] = self.rng.getrandbits(32)
        self.sr = (self.sr & 0xf0) | (self.rng.getrandbits(32) & 0x302) | self.after_call_t
        self.mach, self.macl = self.rng.getrandbits(32), self.rng.getrandbits(32)

    def one(self, op, pc):
        n, m = (op >> 8) & 15, (op >> 4) & 15
        if op == 0x0009:
            pass
        elif op >> 12 == 0xd:
            self.r[n] = self.read(((pc + 4) & ~3) + 4 * (op & 255), 4)
        elif op & 0xf00f == 0x6002:
            self.r[n] = self.read(self.r[m], 4)
        elif op >> 8 in (0xc4, 0xc5, 0xc6):
            size = 1 << ((op >> 8) - 0xc4)
            value = self.read(self.gbr + size * (op & 255), size)
            self.r[0] = (sx(value, size * 8) if size < 4 else value) & 0xffffffff
        elif op >> 12 == 0xe:
            self.r[n] = sx(op & 255, 8) & 0xffffffff
        elif op >> 12 == 7:
            self.r[n] = (self.r[n] + sx(op & 255, 8)) & 0xffffffff
        elif op & 0xf00f == 0x2008:
            self.set_t((self.r[n] & self.r[m]) == 0)
        elif op & 0xf0ff in (0x4008, 0x4018):
            self.r[n] = (self.r[n] << (2 if op & 255 == 8 else 8)) & 0xffffffff
        elif op & 0xf00f == 0x6004:
            old = self.r[m]
            self.r[n] = sx(self.read(old, 1), 8) & 0xffffffff
            if n != m:
                self.r[m] = (old + 1) & 0xffffffff
        elif op & 0xf00f == 0x600c:
            self.r[n] = self.r[m] & 255
        elif op & 0xf00f == 0x200b:
            self.r[n] |= self.r[m]
        elif op & 0xf00f == 0x3008:
            self.r[n] = (self.r[n] - self.r[m]) & 0xffffffff
        elif op & 0xf00f == 0x3002:
            self.set_t(self.r[n] >= self.r[m])
        elif op & 0xf0ff == 0x4010:
            self.r[n] = (self.r[n] - 1) & 0xffffffff
            self.set_t(self.r[n] == 0)
        elif op in (0x4f07, 0x4f16, 0x4f06, 0x4f17, 0x4f26):
            field = {0x4f07: "sr", 0x4f16: "macl", 0x4f06: "mach", 0x4f17: "gbr", 0x4f26: "pr"}[op]
            setattr(self, field, self.read(self.r[15], 4))
            self.r[15] += 4
        elif op & 0xf0ff == 0x60f6:
            self.r[n] = self.read(self.r[15], 4)
            self.r[15] += 4
        else:
            raise AssertionError(f"unmodeled opcode {op:04x} at {pc:08x}")

    def run(self):
        for _ in range(2000):
            pc, op = self.pc, self.code(self.pc)
            self.pcs.append(pc)
            if op & 0xf0ff == 0x400b:
                assert self.code(pc + 2) == 0x0009
                self.call(self.r[(op >> 8) & 15], pc)
                self.pc = pc + 4
            elif op >> 8 in (0x89, 0x8b):
                take = bool(self.sr & 1) == (op >> 8 == 0x89)
                self.pc = pc + 4 + 2 * sx(op & 255, 8) if take else pc + 2
            elif op >> 12 == 0xa:
                self.one(self.code(pc + 2), pc + 2)
                self.pc = pc + 4 + 2 * sx(op & 0xfff, 12)
            elif op == 0x000b:
                self.one(self.code(pc + 2), pc + 2)
                assert self.pr == self.outer[1]
                assert (self.r, self.pr, self.gbr, self.sr, self.mach, self.macl) == self.outer
                return {"calls": self.calls, "frt_samples": self.timer_samples,
                        "steps": len(self.pcs), "full_outer_state_restored": True}
            else:
                self.one(op, pc)
                self.pc = pc + 2
        raise AssertionError("bounded execution failed to return")


def exercise(program, block, native):
    count, samples = 0, []
    for seed in range(16):
        for flag in (0, 1, 0x80, 0xff):
            for anchor, readings in ((0x1000, [0x1044]), (0x1000, [0x1000, 0x103f, 0x1044]),
                                     (0xffe0, [0xffe0, 0xffff, 0x24]), (0x7ff0, [0x7fff, 0x8000])):
                for t in (0, 1):
                    result = Machine(program, block, native, flag, anchor, readings, seed, t).run()
                    expected = ["native610"] + ([] if flag else ["sgl5dd14"]) + ["gbr340_callback"]
                    assert [c["name"] for c in result["calls"]] == expected
                    assert result["calls"][0]["pc"] == 0x0605e74c
                    assert result["calls"][-1]["pc"] == 0x0605e780
                    if flag:
                        assert result["frt_samples"] == []
                    if seed == 0 and t == 0:
                        samples.append({"flag": flag, "anchor": anchor, "timer_input": readings, **result})
                    count += 1
    return count, samples


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--proposal", type=Path, default=ROOT / "native_cd_r03/original_boot/prototypes/input_phase/proposal.json")
    p.add_argument("--boot", type=Path, default=ROOT / "native_cd_r03/original_boot")
    p.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    p.add_argument("--output", type=Path, default=HERE / "vblank_order_independent_review.json")
    args = p.parse_args()
    proposal = json.loads(args.proposal.read_text())
    block = bytes.fromhex(proposal["proposed_hex"])
    epr = args.epr.read_bytes()
    assert sha(epr) == EPR_SHA and len(block) == 60
    program = (args.boot / "cd/PROGRAM.BIN").read_bytes()
    manifest = json.loads((args.boot / "payload_manifest.json").read_text())
    assert sha(program) == manifest["program_sha256"]
    assert program[START - 0x06004000:END - 0x06004000] == epr[START - 0x06000000:END - 0x06000000]
    assert epr[0x5e9f0:0x5e9f4] == bytes.fromhex("000b0009")
    native = manifest["kernel_symbols"]["_native_tick_service"]["address"]
    count, paths = exercise(program, block, native)
    negative = []
    for name, offset, replacement in (("remove condition TST, leaving callee T live", 10, b"\x00\x09"),
                                      ("omit native service call", 4, b"\x00\x09"),
                                      ("redirect skip branch beyond callback", 12, b"\x8b\x17")):
        mutated = bytearray(block)
        mutated[offset:offset + 2] = replacement
        try:
            exercise(program, bytes(mutated), native)
        except (AssertionError, KeyError) as error:
            negative.append({"case": name, "rejected": True, "reason": str(error)})
        else:
            raise AssertionError("mutation was not rejected: " + name)
    result = {"schema": 1, "passed": True, "scope": "Independent bounded opcode model and source ABI review; no emulator or game image change",
              "reviewer_sha256": sha(Path(__file__).read_bytes()),
              "proposal_sha256": sha(args.proposal.read_bytes()), "candidate_sha256": sha(block),
              "source_epr_sha256": sha(epr), "prepared_program_sha256": sha(program),
              "kernel_sha256": manifest["kernel_sha256"], "modeled_cases": count, "sample_paths": paths,
              "original_prologue_sha256": sha(epr[0x5e672:0x5e68c]),
              "original_epilogue_sha256": sha(epr[0x5e784:0x5e7a0]),
              "negative_controls": negative,
              "liveness": {"incoming_required": ["GBR", "SP", "valid outer saved frame", "IRQ mask discipline"],
                           "incoming_R0_R7_T_required": False,
                           "reason": "The native call target reloads R0. After the call, MOV.B/TST reloads the branch value and T; the FRT loop defines R2 then R1 before use. Every later call reloads its target. No call result is consumed.",
                           "callee_saved": "Native C helpers preserve R8-R14/SP/GBR; existing IRQ lock restores its incoming SR. No new helper is introduced.",
                           "outer_restoration": "Unchanged original prologue/epilogue save and restore R0-R7, PR, GBR, MACH, MACL and full SR; the model deliberately clobbers scratch registers, arithmetic flags and MAC state before checking restoration.",
                           "callback": "Current profile's GBR+340 target0605e9f0 is RTS/NOP. Arbitrary later callback side effects are not established."},
              "timing": "The unchanged wait reads SH2 FRT atfffffe12/13 and compares againstGBR+b6 with threshold44. Work now precedes that wait; exact cycle timing is intentionally not claimed equal.",
              "limits": ["This model covers only the moved instructions and original save/restore frame. It does not emulate SMPC hardware, IRQ nesting or callee implementations.",
                         "ABI stubs deliberately clobber caller state while preserving the established callee-save/IRQ contract; source and existing component reviews establish that contract.",
                         "A successful static review does not demonstrate restored controller sampling or physical Saturn behavior.",
                         "Dynamically computed entry into the middle of this block is outside the direct control-flow evidence."]}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": True, "modeled_cases": count, "negative_controls": len(negative),
                      "candidate_sha256": sha(block), "output": str(args.output)}))


if __name__ == "__main__":
    main()
