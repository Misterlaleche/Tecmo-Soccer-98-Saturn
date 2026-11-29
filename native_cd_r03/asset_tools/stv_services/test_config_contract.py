#!/usr/bin/env python3
"""Verify optional slot634 against the supplied BIOS; do not seed config."""
import argparse
import hashlib
import json
from pathlib import Path
from test_contract import elf_sections, word


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bios", type=Path, required=True)
    ap.add_argument("--elf", type=Path, required=True)
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    raw = args.bios.read_bytes()
    assert len(raw) == 0x80000
    assert hashlib.sha1(raw).hexdigest() == "eff0f54c70bce05ff3a289bf30b1027e1c8cd117"
    cpu = bytearray(raw)
    cpu[0::2], cpu[1::2] = raw[1::2], raw[0::2]
    sections, symbols = elf_sections(args.elf)
    checks = ["supplied BIOS length and SHA-1"]
    pc, size, _ = symbols["_twc_stv_copy8"]
    window = symbols["_twc_stv_window"][0]
    assert window == 0x06003d00 and window % 4 == 0
    assert size == 48
    assert int.from_bytes(cpu[0x556:0x558], "big") + 0x06000200 == 0x06000634
    assert int.from_bytes(cpu[0x5b0:0x5b4], "big") == 0x00004dc0
    checks.append("BIOS dynamic table binds slot634 to ROM4dc0")

    def read_native(addr, count):
        for sec, content in sections.values():
            if sec[1] == 1 and sec[3] <= addr and addr + count <= sec[3] + sec[5]:
                return content[addr - sec[3]:addr - sec[3] + count]
        raise AssertionError(f"unmapped native data {addr:#x}+{count}")

    original = bytes(cpu[0x4dc0:0x4df0])
    native = read_native(pc, size)

    def check_code(candidate):
        for off in range(0, 48, 2):
            a, b = word(original, off), word(candidate, off)
            if off in (0, 16):
                assert a >> 12 == b >> 12 == 13
                assert a & 0xff00 == b & 0xff00
                old_addr = ((0x4dc0 + off + 4) & ~3) + (a & 255) * 4
                new_addr = ((pc + off + 4) & ~3) + (b & 255) * 4
                old = 0x06000650 if off == 0 else 0x0600079c
                assert int.from_bytes(cpu[old_addr:old_addr + 4], "big") == old
                assert int.from_bytes(read_native(new_addr, 4), "big") == window + old - 0x06000600
            else:
                assert a == b, (off, hex(a), hex(b))

    check_code(native)
    checks.append("all24 instructions and both relocated state literals")
    for off in (14, 28, 46):
        changed = bytearray(native)
        changed[off] ^= 1
        try:
            check_code(changed)
        except AssertionError:
            checks.append(f"changed instruction at+{off:#x} rejected")
        else:
            raise AssertionError("mutation accepted")
    # Every byte-valued index stays within the private window; this verifies
    # source bounds, not that an arbitrary index/configuration is meaningful.
    for index in range(256):
        delta = ((10 * index + 128) & 255) - 128
        begin = 0x19e + delta
        assert 0 <= begin and begin + 8 <= 0x300
    checks.append("all256 byte indices keep eight source bytes within private window")
    assert not [name for name, (_, _, ndx) in symbols.items() if name and ndx == 0]
    assert not any(sec[1] in (4, 9) and sec[5] for sec, _ in sections.values())
    checks.append("freestanding final ELF has no undefined symbols or relocations")
    text_size = sum(sec[5] for sec, _ in sections.values() if sec[2] & 4)
    assert text_size == 56
    checks.append("56 executable bytes including two address literals")
    report = {"status": "passed", "check_count": len(checks), "checks": checks,
              "slot": "0x06000634", "bios_cpu_rom_entry": "0x4dc0",
              "bios_raw_sha1": hashlib.sha1(raw).hexdigest(),
              "original_instruction_sha256": hashlib.sha256(original).hexdigest(),
              "elf_sha256": hashlib.sha256(args.elf.read_bytes()).hexdigest(),
              "text_bytes": text_size, "initial_state_supplied": False,
              "contract": "R4=destination; ascending byte copy8 from private+0x19e+sign_extend8(10*B(private+0x50)); preserves R0.",
              "limits": ["Structural instruction equivalence only, no hardware execution.",
                         "Caller must provide writable destination and valid profile state."]}
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
