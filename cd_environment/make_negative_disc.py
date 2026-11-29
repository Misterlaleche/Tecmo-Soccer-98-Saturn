#!/usr/bin/env python3
"""Create a separate single-byte payload corruption test from a built probe ISO.

Copies the positive disc, executable payload and IP unchanged; changes the final
byte of MATINIT.BIN within the ISO and its copied asset, then regenerates raw ECC.
The source project is never modified.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "python_deps"))
import pycdlib


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("positive_project", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "negative_probe")
    parser.add_argument("--sdk", type=Path, default=ROOT / "sdk/joengine-2026.7")
    args = parser.parse_args()
    src, out = args.positive_project.resolve(), args.output.resolve()
    if out.exists():
        raise SystemExit("Choose a fresh output directory; existing evidence will not be overwritten")
    out.mkdir(parents=True)
    shutil.copytree(src / "cd", out / "cd")
    shutil.copy2(src / "game.ip.bin", out / "game.ip.bin")
    original = (src / "game.iso").read_bytes()
    payload = (src / "cd/MATINIT.BIN").read_bytes()
    iso = pycdlib.PyCdlib()
    iso.open(str(src / "game.iso"))
    record = iso.get_record(iso_path="/MATINIT.BIN;1")
    extent = record.extent_location()
    iso.close()
    if original[extent * 2048:extent * 2048 + len(payload)] != payload:
        raise ValueError("Positive ISO payload does not match source asset")
    relative = len(payload) - 1
    location = extent * 2048 + relative
    altered_payload = bytearray(payload)
    altered_payload[relative] ^= 1
    altered_iso = bytearray(original)
    altered_iso[location] ^= 1
    (out / "cd/MATINIT.BIN").write_bytes(altered_payload)
    (out / "game.iso").write_bytes(altered_iso)
    utility = args.sdk.resolve() / "Compiler/LINUX/Other Utilities"
    commands = [[str(utility / "JoEngineCueMaker"), "game.iso", "."],
                [str(utility / "JoEngineIsoToBin"), "game.iso", "game.bin", "game.cue"]]
    command_records = []
    for command in commands:
        result = subprocess.run(command, cwd=out, capture_output=True, text=True, check=True)
        command_records.append({"argv": command, "exit_code": result.returncode, "stdout": result.stdout, "stderr": result.stderr})
    report = {
        "purpose": "Negative fingerprint-gate test only; not the deliverable diagnostic disc",
        "positive_project": str(src), "output": str(out),
        "mutation": {"file": "MATINIT.BIN", "file_offset": relative, "iso_offset": location,
                     "extent_lba": extent, "before_byte": payload[relative], "after_byte": altered_payload[relative],
                     "xor_mask": 1, "changed_iso_bytes": sum(a != b for a, b in zip(original, altered_iso)),
                     "rationale": "Mutates embedded matrix data rather than an instruction; the fingerprint gate must still reject before execution."},
        "positive_iso_sha256": sha(original), "negative_iso_sha256": sha(altered_iso),
        "positive_payload_sha256": sha(payload), "negative_payload_sha256": sha(altered_payload),
        "same_executable_payload": (src / "cd/0.bin").read_bytes() == (out / "cd/0.bin").read_bytes(),
        "executable_sha256": sha((out / "cd/0.bin").read_bytes()),
        "same_ip_file": (src / "game.ip.bin").read_bytes() == (out / "game.ip.bin").read_bytes(),
        "same_iso_system_area": original[:32768] == altered_iso[:32768],
        "bin_sha256": sha((out / "game.bin").read_bytes()), "commands": command_records,
        "expected_result": {"code": 3, "code_name": "TWC_PROBE_BAD_FINGERPRINT", "calls_completed": 0, "total_original_calls": 0},
    }
    (out / "mutation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(out), "iso_bytes_changed": report["mutation"]["changed_iso_bytes"],
                      "same_executable": report["same_executable_payload"], "same_ip": report["same_ip_file"]}))


if __name__ == "__main__":
    main()
