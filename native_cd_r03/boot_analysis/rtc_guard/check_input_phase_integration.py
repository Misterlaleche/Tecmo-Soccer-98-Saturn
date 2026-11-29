#!/usr/bin/env python3
"""Read-only verification of the exact input-before-INTBACK image.

Pins the expected raw-disc hash, unchanged kernel and previous program.
Checks actual ISO files and raw-sector payloads, never modifies the port.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
KERNEL_SHA = "78ed6d24bf4f8175a36fb96a79da35c4a3dc293c82706bf1e703c36697445493"
ISO_SHA = "9517f54a3fb7ff92b7fbb31dd7289a6130f6eef3b2a407eb3b91c882c8554f54"
PREVIOUS_PROGRAM_SHA = "4c837fc0d457f16df183de6e16fd65cbab70d8d5bda6c2acad91481b66f44c7e"
CANDIDATE_SHA = "bde8278aa80f071f0d572484c2f9c42d78a43f55bbb87490db6db44714004b0a"
EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
ORIGINAL = bytes.fromhex(
    "c41320088b13e28442087202612462244118622cc55b212be24431083122"
    "890342108bfdafef0009d064400b0009c6d0400b0009d06a6002400b0009"
)
CANDIDATE = bytes.fromhex(
    "d0776002400b0009c41320088b13e28442087202612462244118622cc55b"
    "212be24431083122890342108bfdafef0009d062400b0009c6d0400b0009"
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def both32(data, at):
    le = int.from_bytes(data[at:at + 4], "little")
    be = int.from_bytes(data[at + 4:at + 8], "big")
    if le != be:
        raise ValueError("ISO paired-endian number mismatch")
    return le


def iso_files(iso):
    pvd = iso[16 * 2048:17 * 2048]
    if pvd[:7] != b"\x01CD001\x01":
        raise ValueError("Expected ISO9660 primary volume descriptor")
    root = pvd[156:]
    extent, length = both32(root, 2), both32(root, 10)
    start, end = extent * 2048, extent * 2048 + length
    if not 0 <= start <= end <= len(iso):
        raise ValueError("ISO root directory out of bounds")
    p, files = start, {}
    while p < end:
        n = iso[p]
        if not n:
            p = (p // 2048 + 1) * 2048
            continue
        if n < 34 or p + n > end or p // 2048 != (p + n - 1) // 2048:
            raise ValueError("Malformed ISO directory record")
        record = iso[p:p + n]
        name_size = record[32]
        if 33 + name_size > n:
            raise ValueError("ISO name out of bounds")
        name = record[33:33 + name_size]
        p += n
        if name in (b"\0", b"\1"):
            continue
        if record[25] & 2:
            continue
        if record[25] & 0x80:
            raise ValueError("Unexpected multi-extent file")
        name = name.decode("ascii").removesuffix(";1")
        extent, length = both32(record, 2), both32(record, 10)
        begin, finish = extent * 2048, extent * 2048 + length
        if not 0 <= begin <= finish <= len(iso) or name in files:
            raise ValueError("ISO file bounds or duplicate-name error")
        files[name] = iso[begin:finish]
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-disc", required=True)
    parser.add_argument("--project", type=Path, default=ROOT / "native_cd_r03/original_boot")
    parser.add_argument("--iso", type=Path,
                        help="Read the exact approved ISO from this path instead of PROJECT/game.iso")
    parser.add_argument("--output", type=Path, default=HERE / "input_phase_integration_review.json")
    args = parser.parse_args()
    p = args.project
    iso_path = args.iso if args.iso is not None else p / "game.iso"
    raw = (p / "game.bin").read_bytes()
    iso = iso_path.read_bytes()
    kernel = (p / "build/kernel.bin").read_bytes()
    program = (p / "cd/PROGRAM.BIN").read_bytes()
    epr = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()
    manifest = json.loads((p / "payload_manifest.json").read_text())
    files = iso_files(iso)
    restored = bytearray(program)
    restored[0x5a748:0x5a784] = ORIGINAL
    checks = {}

    def check(name, value):
        checks[name] = bool(value)

    check("expected_raw_disc", sha(raw) == args.expected_disc)
    check("exact_approved_iso", sha(iso) == ISO_SHA)
    check("verified_original_epr", sha(epr) == EPR_SHA)
    check("unchanged_kernel", sha(kernel) == KERNEL_SHA == manifest["kernel_sha256"])
    check("cd_kernel_copy", (p / "cd/KERNEL.BIN").read_bytes() == kernel)
    check("manifest_program_hash", sha(program) == manifest["program_sha256"])
    check("exact_approved60bytes", program[0x5a748:0x5a784] == CANDIDATE
          and sha(CANDIDATE) == CANDIDATE_SHA)
    check("only_change_from_frozen_previous_program", sha(restored) == PREVIOUS_PROGRAM_SHA)
    check("source_signature", epr[0x5e748:0x5e784] == ORIGINAL)
    check("private610_literal_unchanged", program[0x5a928:0x5a92c].hex() == "06003d10")
    check("original_sgl_literal_unchanged", program[0x5a904:0x5a908].hex() == "0605dd14")
    check("exactly62_manifest_patches", len(manifest["patches"]) == 62)
    check("adaptation_requires_native_input", manifest.get("input_before_intback_enabled") is True
          and manifest.get("native_input_enabled") is True
          and manifest.get("input_before_intback_extra_patches") == 1)
    records = [q for q in manifest["patches"] if q["kind"] == "vblank_native_input_before_intback"]
    check("manifest_exact_reorder_record", len(records) == 1 and
          records[0]["raw_offset"] == 0x5e748 and records[0]["bytes"] == 60 and
          records[0]["original_hex"] == ORIGINAL.hex() and
          records[0]["replacement_hex"] == CANDIDATE.hex())
    pools = [q for q in manifest["patches"] if q.get("raw_offset") == 0x5e928]
    check("manifest_new_live_literal_reference", len(pools) == 1 and
          pools[0].get("live_xrefs", [{}])[0].get("runtime_pc") == 0x0605e748 and
          pools[0].get("live_xrefs", [{}])[0].get("opcode") == "d077")
    check("iso_program_matches_actual_prepared_program", files.get("PROGRAM.BIN") == program)
    check("iso_kernel_matches_actual_linked_kernel", files.get("KERNEL.BIN") == kernel)
    check("raw_sector_count_matches_iso", len(raw) % 2352 == 0 and len(iso) % 2048 == 0
          and len(raw) // 2352 == len(iso) // 2048)
    raw_payloads = (raw[i + 16:i + 2064] for i in range(0, len(raw), 2352))
    check("every_raw_mode1_payload_matches_iso", all(
        block == iso[n * 2048:(n + 1) * 2048] for n, block in enumerate(raw_payloads)))
    check("raw_sector_sync_and_mode1", all(
        raw[i:i + 12] == b"\x00" + b"\xff" * 10 + b"\x00" and raw[i + 15] == 1
        for i in range(0, len(raw), 2352)))
    check("normal_path_candidate_layout", CANDIDATE[:8].hex() == "d0776002400b0009"
          and CANDIDATE[8:48] == ORIGINAL[:40]
          and CANDIDATE[48:54].hex() == "d062400b0009"
          and CANDIDATE[54:].hex() == "c6d0400b0009")
    # Decode the preserved BF directly: after eight-byte relocation its taken
    # destination must be the callback, retaining the unconditional610 call.
    branch_pc, opcode = 0x0605e754, int.from_bytes(CANDIDATE[12:14], "big")
    disp = opcode & 255
    if disp & 128:
        disp -= 256
    check("skip_path_still_reaches_callback", opcode >> 8 == 0x8b and
          branch_pc + 4 + 2 * disp == 0x0605e77e)

    report = {
        "schema": 1, "passed": all(checks.values()), "scope": __doc__,
        "checks": checks, "disc_sha256": sha(raw), "iso_sha256": sha(iso),
        "iso_path": str(iso_path.resolve()),
        "kernel_sha256": sha(kernel), "program_sha256": sha(program),
        "previous_program_sha256_after_in_memory_revert": sha(restored),
        "manifest_sha256": sha((p / "payload_manifest.json").read_bytes()),
        "patch_count": len(manifest["patches"]),
        "candidate_sha256": sha(CANDIDATE),
        "conclusion": "The actual image contains precisely the approved program reorder; "
                      "the kernel and all other program bytes retain the preceding build identity.",
        "execution_limit": "Static image/literal/ownership verification only. Native response "
                           "and physical timing require separate execution evidence.",
        "callback_limit": "Current GBR+340 callback is the observed idle leaf; invocation is "
                          "preserved, but arbitrary future callback side effects are not validated.",
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "checks": len(checks),
                      "failed": [k for k, v in checks.items() if not v],
                      "output": str(args.output)}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
