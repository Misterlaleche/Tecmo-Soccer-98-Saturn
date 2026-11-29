#!/usr/bin/env python3
"""Audit explicit cartridge table and arcade sound-wiring dependencies."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXPECTED = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"


def fnv(data):
    value = 2166136261
    for byte in data:
        value = ((value ^ byte) * 16777619) & 0xffffffff
    return value


def main():
    rom = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()
    assert len(rom) == 1048576 and hashlib.sha256(rom).hexdigest() == EXPECTED
    u16 = lambda at: struct.unpack_from(">H", rom, at)[0]
    u32 = lambda at: struct.unpack_from(">I", rom, at)[0]
    checks = []

    def check(name, value):
        checks.append({"name": name, "passed": bool(value)})
        if not value:
            raise ValueError(name)

    check("two explicit sound port stores", [u16(at) for at in (0x5d464, 0x5d4fe)] == [0x2100, 0x2100])
    check("shadow stores remain useful JSR delay slots", [u16(at) for at in (0x5d466, 0x5d500)] == [0x2200, 0x2200])
    check("arcade PDR2 port literal", u32(0x5d614) == 0x20100077)
    check("relocated shadow literal is separate", u32(0x5d618) == 0x2600065b)
    refs = []
    for off in range(0x4000, 0x764d0, 2):
        op = u16(off)
        if op >> 12 == 13 and ((off + 4) & ~3) + (op & 255) * 4 == 0x5d614:
            refs.append(off)
    check("both port users resolve to R1", refs == [0x5d45e, 0x5d4f8] and all((u16(x) >> 8) & 15 == 1 for x in refs))
    check("sound function saves original PR", u16(0x5d450) == 0x4f22)
    check("sound function restores original PR", u16(0x5d542) == 0x4f26)
    check("SGL input handler reads arcade port base", u16(0x62922) == 0xd822 and u32(0x629ac) == 0x20400001)
    check("SGL input handler five odd-spaced reads", [u16(x) for x in (0x62924, 0x62928, 0x6292c, 0x62930, 0x62934)] == [0x6a84, 0x6b84, 0x6c84, 0x6d84, 0x6e84])
    tables = []
    for name, entry, literal, raw_offset, count, callee in [
        ("ACCT_TBL", 0x9ac8, 0x9b2c, 0xa0000, 0x38000, 0x0603fec0),
        ("CAPA_TBL", 0x9aec, 0x9b3c, 0xc0000, 0x8000, 0x06040044),
    ]:
        port = u32(literal)
        check(name + " odd-lane raw mapping", (port - 0x22000001) // 2 == raw_offset and port & 1)
        data = rom[raw_offset:raw_offset + count]
        check(name + " source signature", data[:8] == name.encode("ascii"))
        tables.append(dict(name=name, entry=entry, runtime_entry=entry + 0x06000000,
                           original_first12=rom[entry:entry + 12].hex(),
                           source_literal_offset=literal, source_uncached_address=port,
                           raw_offset=raw_offset, bytes=count, program_file_offset=raw_offset - 0x4000,
                           destination=0x00200000, original_parser=callee,
                           sha256=hashlib.sha256(data).hexdigest(), fnv1a32=fnv(data)))
    text = "#ifndef TWC_TABLE_HASHES_H\n#define TWC_TABLE_HASHES_H\n"
    for item, symbol in zip(tables, ("ACCT", "CAPA")):
        text += f"#define TWC_{symbol}_TABLE_FNV 0x{item['fnv1a32']:08x}u\n"
    text += "#endif\n"
    (HERE / "table_hashes.h").write_text(text)
    result = dict(source_epr_sha256=EXPECTED, passed=all(c["passed"] for c in checks), checks=checks,
                  sound=dict(literal_offset=0x5d614, expected_literal=0x20100077,
                             target_symbol="_twc_sound_port_bridge", opcode_patches=[
                                 dict(offset=x, expected="2100", replacement="410b") for x in (0x5d464, 0x5d4fe)],
                             mapping="ST-V PDR2 bit4 set => Saturn SNDOFF7; clear => Saturn SNDON6"),
                  tables=tables,
                  sgllib_input=dict(literal_offset=0x629ac, expected_literal=0x20400001,
                                    referencing_instruction=0x62922, target_symbol="_twc_jamma_mmio_shadow",
                                    shadow_bytes=12, byte_offsets=[0, 2, 4, 8, 10],
                                    logical_port_indexes=[0, 1, 2, 3, 4],
                                    polarity="Active-low bytes: bitwise complement of active-high logical JAMMA ports.",
                                    initial_value="All FF; no buttons held before first poll.",
                                    preserved="Original input packet formatter060629b0/060629f4 and original INTBACK handler06062a26"),
                  scope="Source-backed adapter contracts and compiled code; actual execution must be separately verified.")
    (HERE / "adapter_contract.json").write_text(json.dumps(result, indent=2) + "\n")
    lines = []
    for start, end in [(0x9ac8, 0x9b08), (0x5d450, 0x5d548), (0x628f8, 0x62a8c)]:
        pairs = "".join(f"{i + 0x06000000:x} {u16(i):04x}\n" for i in range(start, end, 2))
        disassembly = subprocess.check_output([str(ROOT / "research_hw/dasm/sh2_dasm")], input=pairs, text=True)
        for at, instruction in zip(range(start, end, 2), disassembly.splitlines()):
            op = u16(at)
            extra = ""
            if op >> 12 == 13:
                literal = ((at + 4) & ~3) + (op & 255) * 4
                extra = f" ; EPR[{literal:05x}]={u32(literal):08x}"
            lines.append(f"{at + 0x06000000:08x} {instruction}{extra}")
    (HERE / "source_disassembly.txt").write_text("\n".join(lines) + "\n")
    print(json.dumps(dict(passed=result["passed"], checks=len(checks), tables=tables), indent=2))


if __name__ == "__main__":
    main()
