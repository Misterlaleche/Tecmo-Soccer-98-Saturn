#!/usr/bin/env python3
"""Check the reviewed VBlank bytes in a real BIN/CUE payload and optional MCA.

This reads the actual Mode1 sectors and ISO root directory, independently of
the payload constructor. It does not create an image or start an emulator.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
from read_state_memory import load_state, memory_bytes

RAW_START, RAW_END = 0x5e748, 0x5e784
EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
REVIEWED_BLOCK_SHA = "bde8278aa80f071f0d572484c2f9c42d78a43f55bbb87490db6db44714004b0a"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def disc_files(cue_path):
    cue = cue_path.read_text()
    names = re.findall(r'^\s*FILE\s+"([^"]+)"\s+BINARY\s*$', cue, re.M)
    if len(names) != 1 or len(re.findall(r"^\s*TRACK\s+", cue, re.M)) != 1:
        raise ValueError("Only the audited single binary track is supported")
    if not re.search(r"^\s*TRACK\s+01\s+MODE1/2352\s*$", cue, re.M) or not re.search(r"^\s*INDEX\s+01\s+00:00:00\s*$", cue, re.M):
        raise ValueError("Expected Mode1/2352 at index zero")
    image_path = cue_path.parent / names[0]
    binary = image_path.read_bytes()
    if len(binary) % 2352:
        raise ValueError("Truncated Mode1 image")
    sectors = len(binary) // 2352

    def sector(lba):
        if lba < 0 or lba >= sectors:
            raise ValueError("ISO extent outside the actual disc")
        raw = binary[lba * 2352:(lba + 1) * 2352]
        if raw[:12] != b"\0" + b"\xff" * 10 + b"\0" or raw[15] != 1:
            raise ValueError("Unexpected sector framing")
        return raw[16:2064]

    def extent(lba, size):
        if size < 0 or lba + (size + 2047) // 2048 > sectors:
            raise ValueError("ISO file is outside the actual disc")
        return b"".join(sector(n) for n in range(lba, lba + (size + 2047) // 2048))[:size]

    def pair32(record, offset):
        little = int.from_bytes(record[offset:offset + 4], "little")
        if little != int.from_bytes(record[offset + 4:offset + 8], "big"):
            raise ValueError("ISO both-endian integer disagrees")
        return little

    pvd = sector(16)
    if pvd[:7] != b"\x01CD001\x01" or pvd[128:132] != b"\x00\x08\x08\x00":
        raise ValueError("Expected ISO9660 primary volume and 2048-byte blocks")
    root = pvd[156:156 + pvd[156]]
    if len(root) < 34 or not root[25] & 2:
        raise ValueError("Invalid ISO root directory")
    directory = extent(pair32(root, 2), pair32(root, 10))
    files, cursor = {}, 0
    while cursor < len(directory):
        length = directory[cursor]
        if length == 0:
            cursor = (cursor // 2048 + 1) * 2048
            continue
        if length < 34 or cursor + length > len(directory) or cursor % 2048 + length > 2048:
            raise ValueError("Invalid ISO root record")
        record = directory[cursor:cursor + length]
        name_length = record[32]
        if 33 + name_length > length:
            raise ValueError("Truncated ISO filename")
        name = record[33:33 + name_length].decode("ascii").split(";", 1)[0]
        if name in ("PROGRAM.BIN", "KERNEL.BIN"):
            if name in files or record[25] & 0x82 or record[26] or record[27]:
                raise ValueError("Unsupported or duplicate payload extent")
            lba, size = pair32(record, 2), pair32(record, 10)
            files[name] = {"lba": lba, "bytes": size, "data": extent(lba, size)}
        cursor += length
    if set(files) != {"PROGRAM.BIN", "KERNEL.BIN"}:
        raise ValueError("Required files absent from actual disc")
    return binary, image_path, files


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--boot", type=Path, default=ROOT / "native_cd_r03/original_boot")
    p.add_argument("--proposal", type=Path, default=ROOT / "native_cd_r03/original_boot/prototypes/input_phase/proposal.json")
    p.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    p.add_argument("--run-dir", type=Path, help="Optional completed capture whose actual RAM must contain this build")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    proposal = json.loads(a.proposal.read_text())
    candidate = bytes.fromhex(proposal["proposed_hex"])
    manifest_path = a.boot / "payload_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    source = a.epr.read_bytes()
    binary, image_path, files = disc_files(a.boot / "game.cue")
    program, kernel = files["PROGRAM.BIN"]["data"], files["KERNEL.BIN"]["data"]
    prepared = (a.boot / "cd/PROGRAM.BIN").read_bytes()
    checks = []

    def check(name, passed, detail=None):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    check("exact supplied program source", sha(source) == EPR_SHA == manifest["source_epr_sha256"])
    check("candidate is the independently reviewed sixty-byte block", len(candidate) == 60 and sha(candidate) == REVIEWED_BLOCK_SHA)
    check("actual disc PROGRAM matches prepared payload and manifest", program == prepared and sha(program) == manifest["program_sha256"])
    check("actual disc KERNEL matches frozen resident and manifest", kernel == (a.boot / "build/kernel.bin").read_bytes()
          and sha(kernel) == manifest["kernel_sha256"] == proposal["current_kernel_sha256"])
    block = program[RAW_START - 0x4000:RAW_END - 0x4000]
    check("actual disc contains the exact reviewed VBlank block", block == candidate, sha(block))
    records = [q for q in manifest["patches"] if q["raw_offset"] == RAW_START and q["bytes"] == 60]
    check("manifest declares the complete source-gated block patch", len(records) == 1
          and records[0].get("original_hex") == source[RAW_START:RAW_END].hex()
          and records[0].get("replacement_hex") == candidate.hex())
    rebuilt = bytearray(source)
    signatures_ok = True
    for q in manifest["patches"]:
        offset, size = q["raw_offset"], q["bytes"]
        old = bytes.fromhex(q["original_hex"]) if "original_hex" in q else q["original_be32"].to_bytes(4, "big")
        new = bytes.fromhex(q["replacement_hex"]) if "replacement_hex" in q else q["replacement_be32"].to_bytes(4, "big")
        signatures_ok &= len(old) == len(new) == size and rebuilt[offset:offset + size] == old
        rebuilt[offset:offset + size] = new
    lo, hi = manifest["full_initialized_raw_span"]
    check("all source signatures reconstruct the exact on-disc program", signatures_ok and bytes(rebuilt[lo:hi]) == program)
    check("private610 and SGL literal cells remain unchanged", program[0x5e928 - lo:0x5e92c - lo] == bytes.fromhex("06003d10")
          and program[0x5e904 - lo:0x5e908 - lo] == bytes.fromhex("0605dd14"))
    check("outer save and restore instructions remain original", program[0x5e672 - lo:0x5e68c - lo] == source[0x5e672:0x5e68c]
          and program[0x5e784 - lo:0x5e7a0 - lo] == source[0x5e784:0x5e7a0])
    check("resident boundary remains fixed", manifest["kernel_symbols"]["_kernel_end"]["address"] == 0x06003cd8)
    live = None
    if a.run_dir is not None:
        receipt_path = a.run_dir / "run.json"
        receipt = json.loads(receipt_path.read_text())
        states = list((a.run_dir / "emulator_state").rglob("*.mca"))
        if len(states) != 1:
            raise ValueError("Exactly one MCA is required")
        stored, _, fields, _ = load_state(states[0])
        _, ram = memory_bytes(fields, "WorkRAMH")
        image_records = [x for x in receipt["input_images_before_run"] if x["role"] == "CUE-referenced emulator input"]
        check("actual state hash matches its capture receipt", len(receipt["autosaves"]) == 1 and sha(stored) == receipt["autosaves"][0]["sha256"])
        check("capture executed this unchanged actual disc", len(image_records) == 1 and image_records[0]["sha256"] == sha(binary)
              and receipt["exit_code"] == 0 and receipt["inputs_unchanged_during_run"])
        check("live original code contains the reviewed block", ram[RAW_START:RAW_END] == candidate)
        check("live initialized kernel matches the actual disc", ram[0xd00:0xd00 + len(kernel)] == kernel)
        live = {"state_sha256": sha(stored), "receipt_sha256": sha(receipt_path.read_bytes()),
                "block_sha256": sha(ram[RAW_START:RAW_END]), "run": a.run_dir.name}
    result = {"schema": 1, "passed": all(q["passed"] for q in checks), "checks": checks,
              "scope": "Independent actual-disc payload extraction and optional read-only RAM comparison; no new execution",
              "verifier_sha256": sha(Path(__file__).read_bytes()), "manifest_sha256": sha(manifest_path.read_bytes()),
              "proposal_sha256": sha(a.proposal.read_bytes()), "executed_image": str(image_path),
              "disc_sha256": sha(binary), "program_sha256": sha(program), "kernel_sha256": sha(kernel),
              "block_sha256": sha(block), "patch_count": len(manifest["patches"]),
              "iso_extents": {name: {"lba": q["lba"], "bytes": q["bytes"]} for name, q in files.items()},
              "live_capture_checked": live is not None, "live_capture": live,
              "limits": ["This verifies data-sector framing and payload identities, not the disc's complete EDC/ECC or general ISO conformance.",
                         "A correct block in a disc or RAM does not by itself prove useful controller sampling; inspect native sample/busy/frame counters and actual game response separately."]}
    a.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks), "disc_sha256": sha(binary),
                      "block_sha256": sha(block), "live_checked": live is not None,
                      "failed": [q["name"] for q in checks if not q["passed"]], "output": str(a.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
