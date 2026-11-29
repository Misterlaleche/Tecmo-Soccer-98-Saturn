#!/usr/bin/env python3
"""Check relocated leaf instruction paths against the user's verified JP BIOS.

No BIOS bytes are saved. Run after building leaf_contract.elf with the included
linker script. The test compares all executable instructions except the one
PC-relative load whose displacement necessarily changes, then resolves and
checks that load. This is a structural equivalence check, not a hardware run.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path


def elf_sections(path):
    data = path.read_bytes()
    if data[:7] != b"\x7fELF\x01\x02\x01":
        raise ValueError("expected 32-bit big-endian ELF")
    h = struct.unpack_from(">16sHHIIIIIHHHHHH", data)
    if h[2] != 42:
        raise ValueError("expected SH ELF machine 42")
    raw = [struct.unpack_from(">10I", data, h[6] + i * h[11])
           for i in range(h[12])]
    shstr = raw[h[13]]
    strings = data[shstr[4]:shstr[4] + shstr[5]]
    result = {}
    for sec in raw:
        name = strings[sec[0]:].split(b"\0", 1)[0].decode()
        result[name] = (sec, data[sec[4]:sec[4] + sec[5]])
    symbols = {}
    for name, (sec, content) in result.items():
        if sec[1] != 2:
            continue
        st = raw[sec[6]]
        strs = data[st[4]:st[4] + st[5]]
        for off in range(0, len(content), sec[9]):
            sn, value, size, info, other, ndx = struct.unpack_from(">IIIBBH", content, off)
            sym = strs[sn:].split(b"\0", 1)[0].decode()
            symbols[sym] = (value, size, ndx)
    return result, symbols


def word(data, offset):
    return int.from_bytes(data[offset:offset + 2], "big")


def equivalent(original, native, original_pc, native_pc, load_index,
               expected_original_literal, expected_native_literal,
               read_original, read_native):
    assert len(original) == len(native)
    for i in range(0, len(original), 2):
        a, b = word(original, i), word(native, i)
        if i == load_index * 2:
            assert a >> 12 == b >> 12 == 13
            assert (a & 0xff00) == (b & 0xff00)
            pa = ((original_pc + i + 4) & ~3) + (a & 255) * 4
            pb = ((native_pc + i + 4) & ~3) + (b & 255) * 4
            assert read_original(pa, 4) == expected_original_literal.to_bytes(4, "big")
            assert read_native(pb, 4) == expected_native_literal.to_bytes(4, "big")
        else:
            assert a == b, f"instruction {i // 2}: {a:04x} != {b:04x}"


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
    checks = []

    def passed(name):
        checks.append(name)

    passed("supplied BIOS length and SHA-1")
    assert cpu[0x672c:0x673c].hex() == "000000000100010100000000000808fd"
    passed("factory config recognized; not used as service740 state")
    window = symbols["_twc_stv_window"][0]
    assert window == 0x06003d00
    assert symbols["_twc_stv_window"][2] == 0xfff1  # absolute linker symbol
    passed("private window absolute symbol and four-byte alignment")

    def read_native(addr, count):
        for sec, content in sections.values():
            if sec[1] == 1 and sec[3] <= addr and addr + count <= sec[3] + sec[5]:
                return content[addr - sec[3]:addr - sec[3] + count]
        raise AssertionError(f"unmapped native data {addr:#x}+{count}")

    delta = 0x06000c00 - 0x30000

    def read_original(addr, count):
        off = addr - delta
        assert 0x30000 <= off and off + count <= 0x32400
        return bytes(cpu[off:off + count])

    contracts = [
        ("copy20", 0x660, 0x308e0, 30, 0, 0x06000740),
        ("queue_pop", 0x668, 0x30598, 40, 0, 0x06000700),
        ("copy4", 0x66c, 0x305c8, 30, 1, 0x06000828),
    ]
    details = []
    for name, slot, off, count, load_index, old_literal in contracts:
        symbol = "_twc_stv_" + name
        pc, size, ndx = symbols[symbol]
        assert size == count
        old_pc = off + delta
        assert int.from_bytes(cpu[0x600 + slot:0x604 + slot], "big") == old_pc
        original = bytes(cpu[off:off + count])
        native = read_native(pc, count)
        new_literal = window + old_literal - 0x06000600
        equivalent(original, native, old_pc, pc, load_index, old_literal,
                   new_literal, read_original, read_native)
        passed(name + " all instructions and resolved private literal")
        # A changed instruction must fail this check rather than be overlooked.
        mutated = bytearray(native)
        mutated[-1] ^= 1
        try:
            equivalent(original, mutated, old_pc, pc, load_index, old_literal,
                       new_literal, read_original, read_native)
        except AssertionError:
            passed(name + " altered executable instruction rejected")
        else:
            raise AssertionError("mutation was accepted")
        details.append({"name": name, "slot": hex(slot),
                        "bios_cpu_rom_offset": hex(off),
                        "original_entry": hex(old_pc), "instruction_bytes": count,
                        "original_instruction_sha256": hashlib.sha256(original).hexdigest(),
                        "native_entry": hex(pc), "native_state_literal": hex(new_literal)})

    undef = [name for name, (_, _, ndx) in symbols.items() if name and ndx == 0]
    assert not undef, undef
    assert not any(sec[1] in (4, 9) and sec[5] for sec, _ in sections.values())
    passed("freestanding final ELF has no undefined symbols or relocations")
    text_size = sum(sec[5] for sec, _ in sections.values() if sec[2] & 4)
    assert text_size <= 128
    passed("native leaves fit within 128 executable bytes including literals")
    result = {"status": "passed", "check_count": len(checks), "checks": checks,
              "bios_raw_sha1": hashlib.sha1(raw).hexdigest(),
              "bios_cpu_sha256": hashlib.sha256(cpu).hexdigest(),
              "elf_sha256": hashlib.sha256(args.elf.read_bytes()).hexdigest(),
              "text_bytes": text_size, "private_window_bytes": 0x300,
              "details": details,
              "limits": ["Structural instruction equivalence, not an executed hardware test.",
                         "Initial derived state, event producer, credit logic and other services are not supplied."]}
    if args.report:
        args.report.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
