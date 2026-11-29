#!/usr/bin/env python3
"""Audit the verified Tecmo World Cup '98 cartridge directory and native read ABI.

No game code is patched, no missing bytes are synthesized, and no assets are
exported. Input chip hashes must match the pinned MAME manifest. All numbers in
JSON are integers unless named *_hex. The directory does not contain sizes or
protection flags: spans come from adjacent offsets, reader classification from
the explicitly listed static call sites only.
"""
from pathlib import Path
import argparse
import binascii
import collections
import hashlib
import json
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
CHIP_BYTES = 0x400000
FS_CART_OFFSET = 0x400000
FS_CPU_BASE = 0x02400000
FS_CPU_UNCACHED = 0x22400000
PROGRAM_RAM_BASE = 0x06000000
CHIPS = ("mpr20821.12", "mpr20822.13", "mpr20823.14", "mpr20824.15")
PROTECTED = {
    "TECMO.DAT": {"call_pc": 0x0600512c, "filename_pc": 0x06064880, "destination": 0x00200000, "caller_r6": 0x30000},
    "TITLE_W.BIN": {"call_pc": 0x060051f4, "filename_pc": 0x0606488c, "destination": 0x00200000, "caller_r6": 0x60000},
    "TITLE_S.BIN": {"call_pc": 0x060051f4, "filename_pc": 0x06064898, "destination": 0x00200000, "caller_r6": 0x60000},
}
ORDINARY = {
    "FBI.DAT": {"call_pc": 0x06005236, "filename_pc": 0x060648a4, "destination": 0x00200000, "caller_r6": 0x60000},
    "SG_DRV.DAT": {"call_pc": 0x0600989e, "filename_pc": 0x060649bc, "destination": 0x0028c000, "caller_r6": 0x5d70},
}


def hashes(data):
    return {"size_bytes": len(data), "crc32": f"{binascii.crc32(data) & 0xffffffff:08x}",
            "sha1": hashlib.sha1(data).hexdigest(), "sha256": hashlib.sha256(data).hexdigest()}


def swap_pairs(data):
    if len(data) & 1:
        raise ValueError("Odd-length ROM; refusing byte-pair transform")
    out = bytearray(len(data))
    out[0::2], out[1::2] = data[1::2], data[0::2]
    return bytes(out)


class VerifiedImage:
    def __init__(self, rom_dir, manifest):
        self.audit = []
        self.raw = {}
        expected = {r["filename"]: r for r in manifest["roms"]}
        for name in ("epr20819.24",) + CHIPS:
            path = rom_dir / name
            if not path.is_file():
                self.audit.append({"filename": name, "status": "not_available"})
                continue
            data = path.read_bytes()
            actual = hashes(data)
            if not all(actual[k] == expected[name][k] for k in ("size_bytes", "crc32", "sha1")):
                raise ValueError(f"Manifest mismatch for {name}; refusing analysis")
            self.raw[name] = data
            self.audit.append({"filename": name, "status": "verified", **actual})
        if "epr20819.24" not in self.raw or CHIPS[0] not in self.raw:
            raise ValueError("Verified program and first data chip are required")
        self.program = self.raw["epr20819.24"]
        self.cpu = {i: swap_pairs(self.raw[n]) for i, n in enumerate(CHIPS) if n in self.raw}

    def fragments(self, start, end):
        if not 0 <= start <= end <= len(CHIPS) * CHIP_BYTES:
            raise ValueError(f"Filesystem range outside four-chip area: {start:x}..{end:x}")
        out = []
        for i in range(start // CHIP_BYTES, (end + CHIP_BYTES - 1) // CHIP_BYTES):
            lo, hi = max(start, i * CHIP_BYTES), min(end, (i + 1) * CHIP_BYTES)
            out.append({"chip": CHIPS[i], "fs_start": lo, "fs_end_exclusive": hi,
                        "chip_cpu_start": lo - i * CHIP_BYTES, "chip_cpu_end_exclusive": hi - i * CHIP_BYTES,
                        "bytes": hi - lo, "available": i in self.cpu})
        return out

    def read(self, start, end):
        parts = self.fragments(start, end)
        if not all(p["available"] for p in parts):
            raise ValueError(f"Read crosses unavailable ROM at fs {start:x}..{end:x}")
        return b"".join(self.cpu[CHIPS.index(p["chip"])][p["chip_cpu_start"]:p["chip_cpu_end_exclusive"]] for p in parts)


def protected_spec(image, record):
    start, end = record["fs_start"], record["fs_end_exclusive"]
    first12 = image.read(start, start + 12)
    n32 = int.from_bytes(first12[8:12], "big")
    n4_at = start + 12 + 32 * n32
    if n4_at + 4 > end:
        raise ValueError(f"Invalid N32 header in {record['name']}")
    n4 = int.from_bytes(image.read(n4_at, n4_at + 4), "big")
    encrypted = n4_at + 4 + 4 * n4
    if encrypted > end or (end - encrypted) % 4:
        raise ValueError(f"Invalid protected tail alignment in {record['name']}")
    prefix = image.read(start, encrypted)
    return {
        "name": record["name"], "catalog_index": record["index"],
        "fs_start": start, "fs_end_exclusive": end, "directory_span_bytes": end - start,
        "first_eight_bytes_ascii": first12[:8].decode("ascii"),
        "count_32byte_records": n32, "count_4byte_records_fs_offset": n4_at, "count_4byte_records": n4,
        "clear_prefix_bytes": encrypted - start, "clear_prefix_sha256": hashlib.sha256(prefix).hexdigest(),
        "encrypted_start_fs": encrypted,
        "encrypted_start_cpu": FS_CPU_BASE + encrypted,
        "encrypted_start_cpu_uncached": FS_CPU_UNCACHED + encrypted,
        "source_word_address": (FS_CART_OFFSET + encrypted) // 2,
        "game_key": 0x05200913, "subkey": 0x1212,
        "requested_output_bytes": end - encrypted,
        "requested_output_longwords": (end - encrypted) // 4,
        "source_words_consumed": None,
        "source_words_consumed_note": "Must be measured by decoder; output count is not source-consumption count.",
        "input_tail_sha256": hashlib.sha256(image.read(encrypted, end)).hexdigest(),
        "decoded_output_sha256": None,
        "decoder_executed": False,
        "caller": PROTECTED[record["name"]],
    }


def catalog(image, manifest):
    header = image.read(0, 16)
    if header[:14] != b"Run & Shoot   ":
        raise ValueError("Unexpected filesystem signature")
    count = int.from_bytes(header[14:16], "big")
    table_end = 16 + count * 16
    table = image.read(16, table_end)
    entries = []
    for index in range(count):
        p = index * 16
        raw_name = table[p:p+12]
        name = raw_name.split(b"\0", 1)[0].decode("ascii")
        start = int.from_bytes(table[p+12:p+16], "big")
        entries.append({"index": index, "name": name, "name_field_hex": raw_name.hex(),
                        "directory_record_fs": 16 + p, "fs_start": start})
    if not all(a["fs_start"] < b["fs_start"] for a, b in zip(entries, entries[1:])):
        raise ValueError("Non-increasing offsets; adjacent-span interpretation requires review")
    if entries[0]["fs_start"] != table_end:
        raise ValueError("First resource does not immediately follow expected directory")
    protected = []
    for i, r in enumerate(entries):
        r.update(fs_start_hex=f"0x{r['fs_start']:08x}", cart_region_start=FS_CART_OFFSET + r["fs_start"],
                 cpu_start=FS_CPU_BASE + r["fs_start"], cpu_uncached_start=FS_CPU_UNCACHED + r["fs_start"],
                 protection_flag=None, protection_flag_note="No field exists in directory record")
        r["reader_evidence"] = ("protected_call_observed" if r["name"] in PROTECTED else
                                "ordinary_call_observed" if r["name"] in ORDINARY else "not_classified")
        r["fs_end_exclusive"] = entries[i+1]["fs_start"] if i + 1 < len(entries) else None
        end = r["fs_end_exclusive"]
        if end is None:
            r.update(directory_span_bytes=None, availability="terminal_unsized", available_bytes=None,
                     cpu_order_sha256=None, fragments=[], terminal_marker_is_inference=True)
            continue
        parts = image.fragments(r["fs_start"], end)
        available = sum(p["bytes"] for p in parts if p["available"])
        size = end - r["fs_start"]
        r.update(directory_span_bytes=size, available_bytes=available, fragments=parts,
                 availability="verified_complete" if available == size else "missing" if available == 0 else "partially_available",
                 cpu_order_sha256=None)
        if available == size:
            data = image.read(r["fs_start"], end)
            r["cpu_order_sha256"] = hashlib.sha256(data).hexdigest()
            r["first_16_bytes_hex"] = data[:16].hex()
            if r["name"] in PROTECTED:
                protected.append(protected_spec(image, r))
    result = {
        "schema_version": 1, "game": "twcup98", "analysis_mode": "static_verified_rom_bytes",
        "game_emulation_executed": False, "manifest_provenance": manifest["provenance"],
        "raw_chip_audit": image.audit,
        "transform": "Each raw 4 MiB data chip is byte-pair swapped (ROM_LOAD16_WORD_SWAP); program is not swapped.",
        "address_mapping": {"filesystem_cart_region_offset": FS_CART_OFFSET, "cpu_base": FS_CPU_BASE,
                            "cpu_uncached_base": FS_CPU_UNCACHED, "raw_byte_offset_formula": "chip_cpu_offset XOR 1",
                            "program_raw_to_ram_addend": PROGRAM_RAM_BASE,
                            "program_mapping_evidence": "../research_hw/boot_analysis.json"},
        "directory": {"signature_ascii": header[:14].decode("ascii"), "signature_hex": header[:14].hex(),
                      "count": count, "count_fs_offset": 14, "count_encoding": "big-endian uint16",
                      "table_fs_start": 16, "record_bytes": 16, "name_bytes": 12, "offset_field_record_offset": 12,
                      "offset_encoding": "big-endian uint32 relative to filesystem base",
                      "table_end_exclusive": table_end, "sha256": hashlib.sha256(header + table).hexdigest(),
                      "size_field_present": False, "protection_flag_present": False,
                      "span_rule": "record[i+1].offset - record[i].offset, observed in both native readers",
                      "last_record_note": "DUMMY.DAT is an unsized final record; terminal boundary intent is an inference."},
        "summary": dict(collections.Counter(r["availability"] for r in entries)),
        "entries": entries,
        "known_protected_transactions": protected,
        "classification_scope": "Only five named calls inspected; unclassified entries are not asserted to be unprotected.",
    }
    return result


def disassembly(program, decoder):
    # Excludes literal pools where practical. This is selected static evidence,
    # not control-flow discovery or proof every listed instruction executes.
    ranges = ((0x511e,0x5166), (0x51d4,0x5228), (0x5228,0x526a),
              (0x9614,0x9728), (0x9764,0x9850), (0x9884,0x98a2),
              (0x5d2a8,0x5d320), (0x5d3cc,0x5d3da))
    words = [(p, int.from_bytes(program[p:p+2], "big")) for lo, hi in ranges for p in range(lo,hi,2)]
    inp = "".join(f"{PROGRAM_RAM_BASE+p:08x} {word:04x}\n" for p, word in words)
    proc = subprocess.run([str(decoder)], input=inp, text=True, capture_output=True, check=True)
    lines = proc.stdout.splitlines()
    if len(lines) != len(words):
        raise ValueError("Disassembler output length mismatch")
    out = ["Selected static SH-2 disassembly; raw offset = PC - 0x06000000.",
           "Decoder provenance: ../research_hw/dasm/PROVENANCE.md. No game execution.\n"]
    for (p, word), line in zip(words, lines):
        pc = PROGRAM_RAM_BASE + p
        annotation = ""
        if word >> 12 in (9, 13):
            size = 2 if word >> 12 == 9 else 4
            raw = p + 4 + (word & 255)*2 if size == 2 else ((p+4)&~3) + (word&255)*4
            value = int.from_bytes(program[raw:raw+size], "big")
            annotation = f" ; literal[{PROGRAM_RAM_BASE+raw:08x}]={value:0{size*2}x}"
        out.append(f"{p:06x} | {pc:08x}: {word:04x}  {line}{annotation}")
    return "\n".join(out) + "\n"


def reader_abi(result):
    return {
        "schema_version": 1,
        "evidence_type": "static program analysis; no game execution or decryption by this audit",
        "program_raw_to_runtime_addend": PROGRAM_RAM_BASE,
        "program_mapping_evidence": "../research_hw/boot_analysis.json",
        "disassembly_evidence": "reader_disassembly.txt",
        "entry_points": {"filesystem_init": 0x06009614, "filename_comparator": 0x06009698,
                         "ordinary_reader": 0x060096bc, "protected_reader": 0x06009764,
                         "dma_transfer": 0x0605d2a8, "dma_wait": 0x0605d3cc},
        "reader_common": {
            "inputs": {"R4": "filename pointer", "R5": "destination pointer", "R6": "overwritten; not a checked capacity or requested byte count"},
            "saved_and_restored_registers": ["R10", "R11", "R12", "R13", "R14", "PR"],
            "untouched_registers_in_selected_bodies": ["R8", "R9"],
            "defined_return_value": None,
            "side_effect": {"write_byte_address": 0x0607931c, "write_value": 1, "cleared_before_return": False},
            "lookup": "Linear case-sensitive comparison, next catalog byte NUL or max12 stops match; wraps at count; no not-found return observed",
            "size_source": "next directory start offset minus current start offset",
        },
        "initializer": {"signature_bytes": 14, "expected_program_string": 0x06065120,
                        "filesystem_base": FS_CPU_UNCACHED, "flag_clear_address": 0x0607931c,
                        "probe_address": 0x04fffff8, "probe_value": 0x1234,
                        "probe_behavior": "write word then spin until same value reads back"},
        "ordinary_reader": {
            "transfer_arguments": {"R4": "0x22400000 + directory start", "R5": "original destination", "R6": "adjacent-offset span"},
            "completion": "tail-call dma_wait before returning to original caller",
            "callers_observed": [{"name": n, **v} for n, v in ORDINARY.items()],
        },
        "dma_helper": {
            "engine": "SH-2 on-chip DMAC channel0, not SCU DMA",
            "registers": {"SAR0": 0xffffff80, "DAR0": 0xffffff84, "TCR0": 0xffffff88, "CHCR0": 0xffffff8c, "DMAOR": 0xffffffb0},
            "busy_predicate": "(CHCR0 & 3) == 1",
            "other_writes": [{"address": 0xfffffe71, "value": 0}, {"address_expression": "GBR+0xb9", "value": 0x10},
                             {"address": 0xfffffe92, "value": 0x11, "condition": "destination < 0x20000000", "register": "CCR", "bits": "cache purge plus enable"}],
        },
        "protected_reader": {
            "clear_prefix_rule": "12 + 32*N32 + 4 + 4*N4",
            "N32_location": "BE32 at resource+8",
            "N4_location": "BE32 at resource+12+32*N32",
            "source_word_rule": "(0x00400000 + encrypted_start_fs) / 2",
            "output_longword_count_rule": "(next_directory_offset - encrypted_start_fs) >> 2",
            "output_length_evidence_pcs": [0x06009816, 0x0600981a, 0x0600981e, 0x06009834, 0x06009836, 0x06009838, 0x0600983a, 0x0600983c],
            "source_compressed_length": None,
            "source_consumption": "unknown until measured; must not be equated to requested output length",
            "game_key": 0x05200913, "fixed_subkey": 0x1212,
            "register_sequence": [
                {"op": "write8", "address": 0x04fffff1, "value": 0},
                {"op": "write16", "address": 0x04fffff8, "value_expression": "source_word & 0xffff"},
                {"op": "write16", "address": 0x04fffffa, "value_expression": "source_word >>16"},
                {"op": "write16", "address": 0x04fffffc, "value": 0x1212},
                {"op": "write8", "address": 0x04fffff1, "value": 1},
                {"op": "read32_repeat", "address": 0x24fffffc, "count_expression": "output_longword_count"},
                {"op": "write8", "address": 0x04fffff1, "value": 0},
            ],
            "transactions": result["known_protected_transactions"],
            "title_selection": {"address": 0x0607652b, "zero": "TITLE_W.BIN", "nonzero": "TITLE_S.BIN", "meaning_traced": False},
        },
        "standalone_crypto_glue": {
            "candidate": "../research_prior/upstream_recomp/native-port/src/native_crypt5881.*",
            "input_callback": "read LE16 from CPU-order filesystem image at 2*source_word - 0x00400000",
            "output_store": "write each next() uint16 little-endian; two outputs per original longword read",
            "requirement": "Reject unverified source reads; record consumed range; flag reads beyond catalog span for investigation",
            "execution_performed_by_this_audit": False,
        },
        "source_provenance": {
            "mame_commit": "dc524e15acfddf13d94455a0c59e7a8ae36ee228",
            "stv_cpp_blob_sha": "f0995a90e64139c93c03cde1e135cccd91730463",
            "stv_protection_glue_url": "https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/stv.cpp#L348-L399",
            "sh7604_cpp_blob_sha": "7c29e62e54537046831cc8fe9cbb48d0ef5749d5",
            "sh7604_url": "https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/devices/cpu/sh/sh7604.cpp",
        },
        "limits": ["Only selected call sites classified", "No whole-game control flow traced", "No Saturn or game execution", "No game patches", "No asset decryption in this audit"],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rom-dir", type=Path, default=BASE / "research_hw/recovered")
    ap.add_argument("--manifest", type=Path, default=BASE / "research_hw/manifest.json")
    ap.add_argument("--decoder", type=Path, default=BASE / "research_hw/dasm/sh2_dasm")
    ap.add_argument("--output-dir", type=Path, default=HERE)
    ap.add_argument("--segabill-archive", type=Path, default=BASE / "project_sources/04-segabill.zip")
    args = ap.parse_args()
    manifest = json.loads(args.manifest.read_text())
    image = VerifiedImage(args.rom_dir, manifest)
    result = catalog(image, manifest)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "catalog.json").write_text(json.dumps(result, indent=2) + "\n")
    (args.output_dir / "reader_abi.json").write_text(json.dumps(reader_abi(result), indent=2) + "\n")
    if args.decoder.is_file():
        (args.output_dir / "reader_disassembly.txt").write_text(disassembly(image.program, args.decoder))
    if args.segabill_archive.is_file():
        with zipfile.ZipFile(args.segabill_archive) as z:
            data = z.read("epr-18022.ic2")
        actual = hashes(data)
        result_bill = {"file": "epr-18022.ic2", "actual": actual,
                       "matches_pinned_mame": actual["size_bytes"] == 65536 and actual["crc32"] == "0ca70f80" and actual["sha1"] == "edf5ade72d9fa2f4d5f83f9f89e6cecfadd77f56",
                       "role": "Sega VERSUS CITY external billboard control ROM, Z80, not a twcup98 asset chip",
                       "source_url": "https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/segabill.cpp",
                       "source_blob_sha": "e3fc9034ccb5187ec13ceeb3ba2a9e64dd4d7dec",
                       "source_lines": {"board_description": 16, "rom_manifest": [135,138], "cpu_configuration": [149,164]}}
        if not result_bill["matches_pinned_mame"]:
            raise ValueError("segabill input does not match source manifest")
        (args.output_dir / "segabill_audit.json").write_text(json.dumps(result_bill, indent=2) + "\n")
    print(json.dumps({"output": str(args.output_dir / "catalog.json"), "summary": result["summary"],
                      "known_protected": result["known_protected_transactions"]}, indent=2))


if __name__ == "__main__":
    main()
