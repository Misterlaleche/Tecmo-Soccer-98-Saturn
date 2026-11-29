#!/usr/bin/env python3
"""Check the single-literal RTC rejection stop; never patch a program image."""
from pathlib import Path
import argparse
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EPR_SHA256 = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    p.add_argument("--manifest", type=Path, default=ROOT / "native_cd_r03/original_boot/payload_manifest.json")
    p.add_argument("--kernel", type=Path, default=ROOT / "native_cd_r03/original_boot/build/kernel.bin")
    p.add_argument("--output", type=Path, default=HERE / "trace_contract.json")
    a = p.parse_args()
    data = a.epr.read_bytes()
    if len(data) != 0x100000 or hashlib.sha256(data).hexdigest() != EPR_SHA256:
        raise ValueError("Wrong original program identity")
    refs = []
    for at in range(0x4000, 0xfc000, 2):
        op = int.from_bytes(data[at:at + 2], "big")
        if op >> 12 == 13 and ((at + 4) & ~3) + (op & 255) * 4 == 0x36ca8:
            refs.append((at, op))
    if refs != [(0x36b80, 0xd949)]:
        raise ValueError("RTC submitter literal XREF inventory changed")
    if data[0x36ca8:0x36cac].hex() != "0605a4f0":
        raise ValueError("RTC submitter literal changed")
    if data[0x36bca:0x36bd4].hex() != "d53a490b6453afdb0009":
        raise ValueError("Original rejected branch changed")
    report = {
        "schema": 1, "passed": True, "source_epr_sha256": EPR_SHA256,
        "patch_kind": "diagnostic stop before rejected RTC branch submits a slave callback",
        "raw_literal_offset": 0x36ca8, "payload_literal_offset": 0x36ca8 - 0x4000,
        "expected_be32": 0x0605a4f0, "only_mov_l_xref": 0x06036b80,
        "xref_opcode_hex": "d949", "xref_scan_raw_span": [0x4000, 0xfc000],
        "retained_reject_span": [0x06036bca, 0x06036bd4],
        "retained_reject_hex": "d53a490b6453afdb0009",
        "target_expression": "kernel symbol _twc_service_stubs + 16",
        "resident_growth_bytes": 0,
        "expected_capture": {
            "phase": 255, "trap_slot": 0x06000630,
            "trap_call_pc": 0x06036bcc, "trap_return_pc": 0x06036bd0,
            "trap_arguments_r4_r5": [0x06036bd4, 0x06036bd4],
            "trap_r0": "high nibble of the RTC seconds used by the comparison",
            "master_r13": "previous RTC seconds, preserved by the assembly trap",
            "master_r14": 0x0607651c,
            "rtc_seconds_address": 0x0605e162,
            "rtc_seconds_scope": "Status buffer at capture, possibly updated by an interrupt after comparison but before masking. trap_r0 preserves the compared high nibble.",
        },
        "abi": "Original JSR/delay slot retained; existing assembly trap is terminal, preserves R8-R14, records pre-trap SP/SR/GBR/VBR, and masks interrupts before terminal loop.",
        "label": "Slot630 is an explicitly borrowed diagnostic marker, not an observed BIOS630 call.",
        "limits": ["PC-relative XREF scan does not prove absence of constructed addresses.",
                   "No CD timing compensation is included.", "This tool does not write game, kernel or disc bytes."]}
    if a.manifest.is_file() and a.kernel.is_file():
        manifest = json.loads(a.manifest.read_text())
        kernel = a.kernel.read_bytes()
        if hashlib.sha256(kernel).hexdigest() != manifest["kernel_sha256"]:
            raise ValueError("Kernel does not match supplied manifest")
        target = manifest["kernel_symbols"]["_twc_service_stubs"]["address"] + 16
        offset = target - 0x06000d00
        if not 0 <= offset <= len(kernel) - 8:
            raise ValueError("Diagnostic stub outside resident image")
        push, index, branch, delay = struct.unpack_from(">4H", kernel, offset)
        if push != 0x2f06 or index != 0xe00c or branch >> 12 != 0xa or delay != 9:
            raise ValueError("Expected compact630 stub not found")
        report["checked_kernel"] = {"sha256": hashlib.sha256(kernel).hexdigest(),
                                    "target_address": target, "stub_hex": kernel[offset:offset + 8].hex()}
    a.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": True, "output": str(a.output), "resident_growth_bytes": 0}))


if __name__ == "__main__":
    main()
