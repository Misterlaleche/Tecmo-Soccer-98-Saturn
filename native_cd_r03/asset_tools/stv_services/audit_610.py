#!/usr/bin/env python3
"""Reproduce bounded slot610/clock findings from supplied BIOS and game EPR."""
import hashlib
import json
import subprocess
from pathlib import Path


def main():
    here = Path(__file__).resolve().parent
    workspace = here.parents[2]
    raw = (workspace / "native_cd_r03/private_stv_reference/epr-20091.ic8").read_bytes()
    assert len(raw) == 0x80000
    assert hashlib.sha1(raw).hexdigest() == "eff0f54c70bce05ff3a289bf30b1027e1c8cd117"
    bios = bytearray(raw)
    bios[0::2], bios[1::2] = raw[1::2], raw[0::2]
    epr = (workspace / "intake_r02/recovered/epr20819.24").read_bytes()
    assert hashlib.sha1(epr).hexdigest() == "f66cc955181720661a0334fe67fa5750ddf9758b"
    u32 = lambda data, p: int.from_bytes(data[p:p + 4], "big")
    u16 = lambda data, p: int.from_bytes(data[p:p + 2], "big")
    assert u32(bios, 0xc10) == 0x06000d14
    assert u32(bios, 0x10e8) == 0xefc
    assert u32(bios, 0xf38) == 0x55929fad
    assert u16(bios, 0xf04) == 0x320f  # ADDV R0,R2
    assert u32(bios, 0xf40) + 0xf0e + 4 == 0x0600143e
    assert u32(bios, 0xf44) + 0xf1c + 4 == 0x06001464
    assert u32(epr, 0x5e928) == 0x06000610

    delta = 0x06000c00 - 0x30000
    ranges = [
        ("slot610_main_before_literal_pool", bios, 0x30114, 0x301c6, delta),
        ("slot610_backup_copy_and_output_tail", bios, 0x30208, 0x30222, delta),
        ("input_poll_and_decoder_dispatch", bios, 0x31498, 0x31522, delta),
        ("cabinet_output_flush", bios, 0x306a8, 0x306da, delta),
        ("clock_update", bios, 0xefc, 0xf26, 0),
        ("saturating_add_nonnegative", bios, 0xecc, 0xed6, 0),
        ("saturating_add_negative", bios, 0xef0, 0xefc, 0),
        ("strided_read32", bios, 0x3083e, 0x30858, delta),
        ("strided_write32", bios, 0x30864, 0x30878, delta),
        ("game_call_and_saved_context_restore", epr, 0x5e77c, 0x5e7a0, 0x06000000),
        ("layout_word64c_reader", bios, 0x4680, 0x4698, 0),
        ("config_words6b8_reader", bios, 0x4ae2, 0x4b04, 0),
    ]
    text = ["Bounded instruction ranges only. Literal-pool addresses are annotated; this is not a complete control-flow graph."]
    chunks = []
    disassembler = workspace / "research_hw/dasm/sh2_dasm"
    for name, data, start, end, base in ranges:
        text.append(f"\n## {name}: CPU/file offset{start:06x}..{end:06x}, mapped PC{base + start:08x}")
        source = "".join(f"{base+p:08x} {u16(data,p):04x}\n" for p in range(start, end, 2))
        decoded = subprocess.run([str(disassembler)], input=source, text=True,
                                 capture_output=True, check=True).stdout.splitlines()
        assert len(decoded) == (end - start) // 2
        for p, line in zip(range(start, end, 2), decoded):
            op = u16(data, p)
            suffix = ""
            if op >> 12 == 13:
                q = ((p + 4) & ~3) + (op & 255) * 4
                suffix = f" ; literal ROM/file{q:06x}={u32(data,q):08x}"
            elif op >> 12 == 9:
                q = p + 4 + (op & 255) * 2
                suffix = f" ; word ROM/file{q:06x}={u16(data,q):04x}"
            text.append(f"{base+p:08x}: {op:04x}  {line}{suffix}")
        chunks.append({"name": name, "file_start": hex(start), "file_end_exclusive": hex(end),
                       "mapped_start": hex(base + start),
                       "sha256": hashlib.sha256(data[start:end]).hexdigest()})
    (here / "service610_disassembly.txt").write_text("\n".join(text) + "\n")

    bios_refs = []
    p = 0
    needle = bytes.fromhex("06000610")
    while (p := bios.find(needle, p)) >= 0:
        bios_refs.append(hex(p))
        p += 1
    assert bios_refs == ["0x4390", "0xd2f8", "0xd3c0"]
    facts = {
        "bios_raw_sha1": hashlib.sha1(raw).hexdigest(),
        "epr_sha1": hashlib.sha1(epr).hexdigest(),
        "default_slot610": "0x06000d14", "game_call_pc": "0x0605e780",
        "bios_literal610_locations": bios_refs,
        "literal_references": "The three observed references read/call the slot. No clock-only rebinding is established by this bounded audit; relative/indirect assignments are not excluded.",
        "full_service_sequence": [
            {"entry": "0x06002098", "when": "always first", "role": "poll ST-V ports and dispatch input decoder"},
            {"entry": "0x00000efc", "when": "L(0x06000800)==0", "role": "fraction and backup clock update"},
            {"entry": "0x06001988", "when": "L(0x06000800)==0", "role": "credit processing"},
            {"entry": "0x060014fe", "when": "L(0x06000800)==0", "role": "publish credit/eligibility state"},
            {"role": "conditional service/test/reset, statistics checksum and backup mirror paths"},
            {"entry": "0x060012a8", "when": "tail call", "role": "cabinet output flush via port20400007"},
        ],
        "input_dependencies": {
            "read_mmio": ["0x20400001", "0x20400003", "0x20400005", "0x20400009", "0x2040000b", "0x20100077"],
            "decoded_port_mirrors": "0x06002864..0x0600287b",
            "decoder_table": "0x06002850 indexed by low2 bits of L(0x06000798)",
            "native_kernel_risk": "Original port mirror/decoder addresses lie in the proposed resident kernel interval. They require relocation, not direct execution/copy.",
        },
        "clock_subroutine": {
            "source_entry": "0x00000efc", "fraction_address": "0x06000758",
            "increment": "0x55929fad", "operation": "32-bit ADDV; stored fraction wraps modulo2^32",
            "overflow_event": "old fraction nonnegative, new fraction negative (positive signed overflow)",
            "counter_original_base": "0x20180000", "counter_byte_offsets": [1, 3, 5, 7],
            "counter_operation": "unsigned saturating add3 on overflow event",
            "bsrf_targets": [
                {"pc": "0x00000f0e", "loaded_displacement": "0x0600052c", "target": "0x0600143e", "role": "read strided BE32"},
                {"pc": "0x00000f1c", "loaded_displacement": "0x06000544", "target": "0x06001464", "role": "write strided BE32"},
            ],
            "not_a_callback": "06000544 is an immediate BSRF displacement, not a dereferenced callback slot.",
            "private_adaptation": "Valid as a time-update subroutine with caller-owned fraction/counter; no need to write Saturn backup memory. Not equivalent to full slot610.",
        },
        "additional_state_words": {
            "0x0600064c": "ROM4686 reads a word for cartridge layout selection; do not fill it with a trap pointer.",
            "0x060006b4": "Resident0d68..0d74 reads byte indexed by current game, then tests bit0.",
            "0x060006b8..0x060006bf": "ROM4ae2..4b02 reads four successive16-bit configuration words; do not blanket-fill with trap pointers.",
        },
        "ranges": chunks,
        "status": "Audited original source behavior. A source-derived home-console610 adapter is supplied separately; it does not claim identical firmware or cabinet hardware execution.",
    }
    (here / "service610_audit.json").write_text(json.dumps(facts, indent=2) + "\n")
    print(json.dumps({"status": "passed", "bounded_ranges": len(chunks),
                      "default_slot610": facts["default_slot610"],
                      "clock_only_is_full610": False}, indent=2))


if __name__ == "__main__":
    main()
