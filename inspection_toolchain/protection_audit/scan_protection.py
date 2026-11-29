#!/usr/bin/env python3
"""Read-only, hash-gated SH-2 protection reference audit of epr20819.24.

The source ZIP is never repaired or modified. A complete, CRC/hash-correct local
entry can be read even when the containing ZIP lacks its central directory.
No missing ROM data is synthesized. Decoder PCs are raw file offsets; separately
labeled RAM PCs use the corroborated ST-V loader mapping. Uses the independently
built MAME SH-2 decoder.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import zipfile
import zlib


BASE = Path(__file__).resolve().parents[2]
TARGETS = [0x04FFFFF0 + i for i in range(16)] + [0x24FFFFF0 + i for i in range(16)]
REQUESTED = [0x04FFFFF0, 0x04FFFFF8, 0x04FFFFFC, 0x24FFFFF0, 0x24FFFFF8, 0x24FFFFFC]
MAIN_RAW_START, MAIN_RAW_END, MAIN_RUNTIME_DELTA = 0x4000, 0xFC000, 0x06000000


def hx(value):
    return f"0x{value:08x}"


def runtime_pc(raw_offset):
    return hx(raw_offset + MAIN_RUNTIME_DELTA) if MAIN_RAW_START <= raw_offset < MAIN_RAW_END else None


def offsets(blob, needle):
    found, start = [], 0
    while True:
        p = blob.find(needle, start)
        if p < 0:
            return found
        found.append(p)
        start = p + 1


def get_program(archive, filename):
    data = archive.read_bytes()
    archive_info = {
        "path": str(archive), "stored_size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "valid_zip_central_directory": zipfile.is_zipfile(archive),
    }
    if archive_info["valid_zip_central_directory"]:
        with zipfile.ZipFile(archive) as z:
            info = z.getinfo(filename)
            raw = z.read(info)
            extraction = {"method": "standard_zipfile", "compressed_size_bytes": info.compress_size}
    else:
        p = 0
        while p + 30 <= len(data) and data[p:p + 4] == b"PK\x03\x04":
            fields = struct.unpack_from("<IHHHHHIIIHH", data, p)
            _, _, flags, method, _, _, crc, csize, usize, nlen, xlen = fields
            name = data[p + 30:p + 30 + nlen].decode("utf-8")
            payload = p + 30 + nlen + xlen
            if flags & 1 or flags & 8:
                raise ValueError("Cannot independently validate encrypted/descriptor local entry")
            if payload + csize > len(data):
                raise ValueError(f"Incomplete payload for {name}; no filler permitted")
            if name == filename:
                if method != 8:
                    raise ValueError(f"Unexpected compression method {method}")
                inflater = zlib.decompressobj(-15)
                raw = inflater.decompress(data[payload:payload + csize]) + inflater.flush()
                if not inflater.eof or inflater.unused_data:
                    raise ValueError("Entry does not contain exactly one complete DEFLATE stream")
                if len(raw) != usize or zlib.crc32(raw) & 0xFFFFFFFF != crc:
                    raise ValueError("Local entry size or CRC mismatch")
                extraction = {
                    "method": "complete_local_header_entry_only",
                    "local_header_raw_offset": hx(p), "compressed_payload_raw_offset": hx(payload),
                    "compressed_size_bytes": csize, "uncompressed_size_bytes": usize,
                    "local_crc32": f"{crc:08x}", "deflate_stream_complete": True,
                    "warning": "Containing archive is incomplete; this validates only the named program entry.",
                }
                break
            p = payload + csize
        else:
            raise ValueError(f"No independently recoverable complete entry for {filename}")
    return raw, archive_info, extraction


def decode(raw, decoder, begin, end):
    positions = list(range(begin, end, 2))
    source = "".join(f"{p:x} {int.from_bytes(raw[p:p + 2], 'big'):x}\n" for p in positions)
    proc = subprocess.run([str(decoder)], input=source, text=True, capture_output=True, check=True)
    lines = proc.stdout.splitlines()
    if len(lines) != len(positions):
        raise ValueError("Unexpected decoder output length")
    return [{"raw_offset": hx(p), "runtime_pc": runtime_pc(p),
             "opcode_hex": raw[p:p + 2].hex(), "instruction": line}
            for p, line in zip(positions, lines)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=BASE / "rom_inputs/twcup98.zip")
    parser.add_argument("--manifest", type=Path, default=BASE / "research_hw/manifest.json")
    parser.add_argument("--decoder", type=Path, default=BASE / "research_hw/dasm/sh2_dasm")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("protection_audit.json"))
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    expected = next(x for x in manifest["roms"] if x["filename"] == "epr20819.24")
    raw, archive, extraction = get_program(args.archive, expected["filename"])
    actual = {
        "filename": expected["filename"], "size_bytes": len(raw),
        "crc32": f"{zlib.crc32(raw) & 0xFFFFFFFF:08x}",
        "sha1": hashlib.sha1(raw).hexdigest(), "sha256": hashlib.sha256(raw).hexdigest(),
    }
    for key in ("size_bytes", "crc32", "sha1"):
        if actual[key] != expected[key]:
            raise ValueError(f"Program does not match manifest: {key}")
    actual["matches_manifest"] = True
    descriptor = struct.unpack_from(">IIII", raw, 0xF20)
    if descriptor != (0x22008000, 0x06004000, 0x0003E000, 0x06004000):
        raise ValueError("Game copy descriptor differs from the corroborated loader mapping")

    matches, counts, refs = [], {}, []
    for address in TARGETS:
        be = address.to_bytes(4, "big")
        encodings = {"native_big_endian": be, "little_endian": be[::-1],
                     "adjacent_byte_swap_16bit": bytes((be[1], be[0], be[3], be[2]))}
        counts[hx(address)] = {}
        for encoding, pattern in encodings.items():
            found = offsets(raw, pattern)
            counts[hx(address)][encoding] = len(found)
            if found:
                matches.append({"address": hx(address), "encoding": encoding,
                                "raw_signature_hex": pattern.hex(), "count": len(found),
                                "raw_offsets": [hx(p) for p in found],
                                "interpretation": ("Native-endian literal candidate; inspect references" if encoding == "native_big_endian"
                                                   else "Uninterpreted alternate-encoding byte match, not established pointer evidence")})
            if encoding != "native_big_endian":
                continue
            for literal in found:
                for p in range(max(0, literal - 1024) & ~1, literal, 2):
                    word = int.from_bytes(raw[p:p + 2], "big")
                    if word >> 12 == 0xD and ((p + 4) & ~3) + 4 * (word & 255) == literal:
                        refs.append({"address": hx(address), "literal_raw_offset": hx(literal),
                                     "load_raw_offset": hx(p), "destination_register": f"R{(word >> 8) & 15}",
                                     "load": decode(raw, args.decoder, p, p + 2)[0]})

    # These hash-specific observations are checked against exact instruction bytes.
    # The literal-to-register chains are present in the disassembly windows below.
    sites = [
        (0x967A, "2451", 0x04FFFFF8, "write", 16, "R5", "R4", "0x1234 from raw literal 0x9728"),
        (0x967C, "6241", 0x04FFFFF8, "read", 16, "R2", "R4", "Read-back loop compares with 0x1234; BF at raw 0x9682 targets 0x967c"),
        (0x9818, "27c0", 0x04FFFFF1, "write", 8, "R12", "R7", "0; R12 initialized at raw 0x976e"),
        (0x981C, "2251", 0x04FFFFF8, "write", 16, "R5", "R2", "Low word of source-pointer-derived stream address"),
        (0x9824, "2151", 0x04FFFFFA, "write", 16, "R5", "R1", "High word after SHLR16 R5 at raw 0x9820"),
        (0x9826, "2031", 0x04FFFFFC, "write", 16, "R3", "R0", "0x1212 from raw literal 0x9850, loaded at 0x9814"),
        (0x9828, "2720", 0x04FFFFF1, "write", 8, "R2", "R7", "1; R2 initialized at raw 0x9822"),
        (0x9834, "6362", 0x24FFFFFC, "read", 32, "R3", "R6", "Loop read; value stored at @R13 by raw 0x9838; BFS at 0x983a targets 0x9832"),
        (0x983E, "27c0", 0x04FFFFF1, "write", 8, "R12", "R7", "0 after the loop"),
    ]
    access_records = []
    for p, op, target, direction, width, datareg, addressreg, value in sites:
        if raw[p:p + 2].hex() != op:
            raise ValueError(f"Unexpected opcode at {hx(p)}")
        access_records.append({"raw_offset": hx(p), "runtime_pc": runtime_pc(p), "opcode_hex": op, "address": hx(target),
                               "direction": direction, "width_bits": width, "data_register": datareg,
                               "address_register": addressreg, "value_or_role": value,
                               "instruction": decode(raw, args.decoder, p, p + 2)[0]["instruction"]})
    assert raw[0x9728:0x972A] == b"\x12\x34"
    assert raw[0x9850:0x9852] == b"\x12\x12"
    assert raw[0x976E:0x9770] == b"\xec\x00"

    routine_pointer_records = []
    for pointer in (0x06009764, 0x26009764):
        for literal in offsets(raw, pointer.to_bytes(4, "big")):
            for p in range(max(0, literal - 1024) & ~1, literal, 2):
                word = int.from_bytes(raw[p:p + 2], "big")
                if word >> 12 != 0xD or ((p + 4) & ~3) + 4 * (word & 255) != literal:
                    continue
                reg = (word >> 8) & 15
                call_word = int.from_bytes(raw[p + 2:p + 4], "big")
                routine_pointer_records.append({
                    "routine_pointer": hx(pointer), "literal_raw_offset": hx(literal),
                    "literal_signature_hex": raw[literal:literal + 4].hex(),
                    "load_raw_offset": hx(p), "load_runtime_pc": runtime_pc(p),
                    "following_jsr_matches_loaded_register": call_word == (0x400B | reg << 8),
                    "call_raw_offset": hx(p + 2), "call_runtime_pc": runtime_pc(p + 2),
                    "instructions": decode(raw, args.decoder, p, p + 6),
                })
    call_arguments = []
    for call, pointer_literal, expected_name in [(0x512C, 0x51AC, "TECMO.DAT"),
                                                (0x51F4, 0x52E8, "TITLE_W.BIN"),
                                                (0x51F4, 0x52EC, "TITLE_S.BIN")]:
        pointer = int.from_bytes(raw[pointer_literal:pointer_literal + 4], "big")
        string_offset = pointer - MAIN_RUNTIME_DELTA
        name = raw[string_offset:raw.index(0, string_offset)].decode("ascii")
        if name != expected_name:
            raise ValueError("Unexpected protected-load name argument")
        call_arguments.append({"call_raw_offset": hx(call), "call_runtime_pc": runtime_pc(call),
                               "argument_register": "R4", "pointer_literal_raw_offset": hx(pointer_literal),
                               "string_pointer": hx(pointer), "string_raw_offset": hx(string_offset),
                               "string": name, "note": "The second call site selects between two names via a branch." if call == 0x51F4 else ""})

    incoming_bsr = []
    for p in range(0, len(raw) - 1, 2):
        word = int.from_bytes(raw[p:p + 2], "big")
        if word >> 12 == 0xB:
            displacement = word & 0xFFF
            if displacement & 0x800:
                displacement -= 0x1000
            if p + 4 + 2 * displacement == 0x9764:
                incoming_bsr.append(hx(p))

    windows = []
    for name, begin, end in [("word_write_readback_loop", 0x9670, 0x9698),
                             ("protected_read_routine", 0x9764, 0x9850)]:
        windows.append({"name": name, "begin_raw_offset": hx(begin), "end_raw_offset_exclusive": hx(end),
                        "raw_signature_hex": raw[begin:end].hex(),
                        "instructions": decode(raw, args.decoder, begin, end)})

    result = {
        "schema_version": 1,
        "scope": "Static, hash-gated program literal/instruction evidence; no patches or runtime emulation.",
        "archive": archive, "program": actual, "extraction": extraction,
        "manifest": {"path": str(args.manifest), "mame_commit": manifest["provenance"]["commit"]},
        "disassembler": {"path": str(args.decoder), "source": "MAME src/devices/cpu/sh/sh_dasm.cpp and .h",
                         "mame_commit": manifest["provenance"]["commit"], "mode": "SH-2",
                         "host_objdump": "GNU binutils 2.44 objdump -i reports only i386/iamcu, no SH support"},
        "coordinate_system": {
            "all_reported_instruction_offsets": "Zero-based raw byte offsets in unswapped epr20819.24.",
            "instruction_bytes": "Native big-endian 16-bit SH-2 words; no swap applied.",
            "contiguous_cart_reload_mapping": "CPU = 0x02200000 + raw_offset, or CPU = 0x02300000 + raw_offset (manifest ROM_RELOAD_PLAIN).",
            "initial_interleaved_mapping": "CPU byte = 0x02000001 + 2 * raw_offset (ROM_LOAD16_BYTE); this is not the contiguous instruction view used here.",
            "runtime_ram_mapping": {
                "raw_start_inclusive": "0x00004000", "raw_end_exclusive": "0x000fc000",
                "runtime_start": "0x06004000", "runtime_end_exclusive": "0x060fc000",
                "formula": "runtime_pc = raw_offset + 0x06000000 within the initialized main-program copy",
                "descriptor_raw_offset": "0x00000f20", "descriptor_raw_hex": raw[0xF20:0xF30].hex(),
                "descriptor_fields": {"cart_source": hx(descriptor[0]), "ram_destination": hx(descriptor[1]),
                                      "longword_count": hx(descriptor[2]), "main_entry": hx(descriptor[3])},
                "provenance": "Corroborated by hardware_audit's static ST-V BIOS loader analysis; descriptor bytes independently checked by this script.",
                "loader_analysis": "USA ST-V BIOS pointer at 0x06000694 resolves to 0x00004500; copy routine at 0x00004526 handles the odd-byte cartridge lane. Source 0x22008000 thus corresponds to raw offset 0x4000, not raw offset 0x8000.",
            },
            "runtime_ram_mapping_status": "Established statically from loader analysis, not observed in a live execution trace. Later RAM initialization can overwrite part of the copied range; reported protection routines and strings are below raw 0x764d0.",
            "pc_relative_reference_assumption": "Instruction and literal copied together with their four-byte alignment preserved; decoder is fed raw offsets as pseudo-PCs.",
        },
        "literal_scan": {
            "scanned_program_bytes": len(raw), "target_ranges_inclusive": [["0x04fffff0", "0x04ffffff"], ["0x24fffff0", "0x24ffffff"]],
            "requested_address_counts": {hx(a): counts[hx(a)] for a in REQUESTED},
            "nonzero_matches": matches, "pc_relative_mov_l_load_candidates": refs,
        },
        "static_accesses": access_records,
        "routine": {"entry_raw_offset": "0x00009764", "entry_runtime_pc": "0x06009764",
                    "return_raw_offset": "0x0000984c", "return_runtime_pc": "0x0600984c",
                    "incoming_direct_bsr_candidates": incoming_bsr,
                    "incoming_calls_status": "No direct BSR encoding targets this raw offset. Two literal-load/JSR chains target 0x06009764; this does not prove all callers were found.",
                    "incoming_literal_jsr_calls": routine_pointer_records, "incoming_name_arguments": call_arguments,
                    "nearby_calls": [
                        {"raw_offset": "0x0000979c", "opcode_hex": "bf7c", "kind": "BSR", "target_raw_offset": "0x00009698"},
                        {"raw_offset": "0x000097d6", "opcode_hex": "420b", "kind": "JSR R2", "literal_target": "0x0605d2a8", "literal_raw_offset": "0x00009864"},
                        {"raw_offset": "0x000097f4", "opcode_hex": "420b", "kind": "JSR R2", "literal_target": "0x0605d2a8", "literal_raw_offset": "0x00009864"}],
                    "stream_address_formula": "At raw 0x9812, R5 = (((R14 & 0x07ffffff) + 0xfe000000) modulo 2^32) >> 1; actual R14 is not known from this static audit.",
                    "sequence": "Write 0 to f1; write source address low/high words to f8/fa; write 0x1212 to fc; write 1 to f1; read longwords through 0x24fffffc into destination; write 0 to f1."},
        "windows": windows,
        "limits": [
            "Literal scanning is not complete control-flow or data-flow analysis and does not enumerate all protection uses.",
            "No exact 0x04fffff0 literal is not evidence of absence: byte-address 0x04fffff1 is explicitly used.",
            "Static instruction evidence does not prove any instruction executed during a particular game state.",
            "No missing bytes in the truncated fifth data ROM were recovered, replaced, or assumed valid.",
            "No ROM files or patches are written by this script; output is metadata and bounded instruction snippets only.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "program_matches_manifest": True,
                      "archive_stored_bytes": archive["stored_size_bytes"], "literal_matches": len(matches),
                      "pc_relative_loads": len(refs), "static_access_sites": len(access_records)}))


if __name__ == "__main__":
    main()
