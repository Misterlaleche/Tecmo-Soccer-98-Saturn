#!/usr/bin/env python3
"""Exercise the actual linked SH2 timing wrapper's ABI with a stubbed callee.

Only the wrapper instructions execute in this small host model. No game or
emulator runs. The timing helper's arithmetic is covered by its separate audit.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from review_boot_transfer import Elf


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("elf", type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    elf = Elf(a.elf)
    symbol = elf.symbols["_full_timing_service"]
    start = symbol["address"]
    code = elf.read(start, symbol["bytes"])
    targets = {name: elf.symbols[name]["address"] for name in
               ("_twc_backup_timing", "_twc_trap_688", "_twc_native_backup_state",
                "_twc_stv_window", "_twc_native_frame_state")}
    expected_words = (0x2f86,0x6643,0xd108,0x6843,0xd008,0x4f22,0xd508,0xd409,
                      0x400b,0x5719,0x4011,0x8d04,0x6483,0xd107,0x4f26,0x412b,
                      0x68f6,0x4f26,0x000b,0x68f6)
    if symbol["bytes"] != 60 or struct.unpack_from(">20H", code) != expected_words:
        raise ValueError("Linked wrapper instruction sequence changed; review new instructions first")
    rng = random.Random(0x688)
    cases = []
    for command in (0,1,0x10,0x11,0x20,0x21,2,0xffffffff):
        for result in (0,-0x6881,-0x63c1,-1):
            for _ in range(4):
                r = [rng.getrandbits(32) for _ in range(16)]
                r[4], r[15] = command, 0x060fe000
                before = r.copy()
                original_pr = 0x06004000 + 2*rng.randrange(0x38000)
                pr, t, pc = original_pr, rng.randrange(2), start
                clock = rng.getrandbits(32)
                memory = {targets["_twc_native_frame_state"]+36: clock}
                calls = 0
                def load(address):
                    if address in memory: return memory[address]
                    return struct.unpack(">I", elf.read(address, 4))[0]
                def simple(at):
                    nonlocal pr, t
                    word = struct.unpack(">H", elf.read(at, 2))[0]
                    n, m = word >> 8 & 15, word >> 4 & 15
                    if word & 0xf00f == 0x2006:
                        r[n] = (r[n]-4)&0xffffffff; memory[r[n]] = r[m]
                    elif word & 0xf00f == 0x6003: r[n] = r[m]
                    elif word >> 12 == 13: r[n] = load(((at+4)&~3)+4*(word&255))
                    elif word == 0x4f22:
                        r[15] -= 4; memory[r[15]] = pr
                    elif word == 0x4f26:
                        pr = load(r[15]); r[15] += 4
                    elif word & 0xf00f == 0x6006:
                        r[n] = load(r[m]); r[m] += 4
                    elif word >> 12 == 5: r[n] = load(r[m]+4*(word&15))
                    elif word == 0x4011: t = not bool(r[0]&0x80000000)
                    else: raise ValueError(f"Unexpected simple opcode {word:04x} at {at:08x}")
                for steps in range(32):
                    word = struct.unpack(">H", elf.read(pc, 2))[0]
                    if word == 0x400b:
                        if r[0] != targets["_twc_backup_timing"]:
                            raise AssertionError("Wrong linked timing callee")
                        pr = pc+4
                        simple(pc+2)
                        if r[4:8] != [targets["_twc_native_backup_state"], targets["_twc_stv_window"], command, clock]:
                            raise AssertionError("Wrong SH2 timing arguments")
                        # Exercise all caller-saved registers and T as clobbered
                        # by the callee; R8..R14 obey the normal C ABI.
                        for i in range(8): r[i] = rng.getrandbits(32)
                        r[0] = result & 0xffffffff
                        t = rng.randrange(2)
                        calls += 1
                        pc = pr
                    elif word == 0x8d04:
                        take = t
                        simple(pc+2)
                        pc = pc+4+(word&255)*2 if take else pc+4
                    elif word in (0x412b,0x000b):
                        target = r[1] if word == 0x412b else pr
                        simple(pc+2)
                        break
                    else:
                        simple(pc); pc += 2
                else: raise AssertionError("Wrapper did not exit")
                wanted = targets["_twc_trap_688"] if result < 0 else original_pr
                passed = (target == wanted and pr == original_pr and calls == 1
                          and r[4] == command and r[8:16] == before[8:16]
                          and r[0] == (result&0xffffffff))
                if not passed: raise AssertionError("ABI preservation or terminal target mismatch")
                cases.append({"command": command, "callee_result": result,
                              "exit_target": target, "original_pr": original_pr})
    result = {"schema": 1, "passed": True, "cases": len(cases),
              "elf_sha256": hashlib.sha256(elf.data).hexdigest(),
              "wrapper": {"address": start, "bytes": len(code),
                          "sha256": hashlib.sha256(code).hexdigest()},
              "targets": targets,
              "verified": ["canonical frame clock at+36 is passed in R7",
                           "backup state/window/command passed in R4/R5/R6",
                           "one call regardless of callee result",
                           "normal return restores original PR,SP,R8..R14",
                           "negative result restores original command R4 and PR,SP,R8 before tail-JMP trap688",
                           "R0 preserves the helper result for terminal diagnostics",
                           "no GBR, VBR or SR-mask instruction exists in the exact reviewed wrapper"],
              "limits": ["Callee behavior is stubbed to isolate the caller ABI; this is not a timing arithmetic test.",
                         "No emulator execution or payload modification.",
                         "The exact instruction prefix is required; a changed wrapper must be reviewed again."],
              "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    a.output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({"passed": True, "cases": len(cases), "output": str(a.output)}))


if __name__ == "__main__":
    main()
