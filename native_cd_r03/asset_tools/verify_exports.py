#!/usr/bin/env python3
"""Verify real exports, malformed-input rejection and decoder memory bounds."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
from export_assets import HERE, ROOT, inspect_prefix, verified_filesystem


def main() -> None:
    assets = HERE.parent / "assets"
    report = json.loads((assets / "export_manifest.json").read_text())
    chips = ROOT / "intake_r02/recovered"
    normal = HERE / "build/decode_stream"
    sanitized = HERE / "build/decode_stream_sanitized"
    subprocess.run(["c++", "-std=c++17", "-O1", "-g", "-fno-omit-frame-pointer",
                    "-fsanitize=address,undefined", str(HERE / "decode_stream.cpp"),
                    str(HERE / "vendor/native_crypt5881.cpp"), "-o", str(sanitized)], check=True)
    checks = []
    sanitizer_env = dict(os.environ)
    # LeakSanitizer aborts under this workspace's ptrace execution harness.
    # AddressSanitizer and UndefinedBehaviorSanitizer remain active.
    sanitizer_env["ASAN_OPTIONS"] = "detect_leaks=0"
    with tempfile.TemporaryDirectory(prefix="asset-check-", dir=HERE / "build") as temp:
        temporary = Path(temp)
        for item in report["resources"]:
            out, stats = temporary / "decoded.bin", temporary / "reads.json"
            run = subprocess.run([str(sanitized), str(chips), hex(item["source_word"]),
                                  str(item["decoder_reads"]["requested_output_bytes"]), str(item["source_fs_start"]),
                                  str(item["source_fs_end_exclusive"]), str(out), str(stats)], capture_output=True, text=True, env=sanitizer_env)
            if run.returncode or run.stderr:
                raise RuntimeError(f"Sanitizer replay failed: {item['name']}: {run.stderr}")
            decoded = out.read_bytes()
            if hashlib.sha256(decoded).hexdigest() != item["decoded_tail_sha256"]:
                raise ValueError("Sanitizer replay differs from normal decode")
            observed = json.loads(stats.read_text())
            if observed != item["decoder_reads"]:
                raise ValueError("Sanitizer replay source-read evidence differs")
            checks.append({"name": item["name"], "check": "ASan/UBSan replay, exact decoded hash and exact read statistics", "passed": True})

        # Reject a callback at the first word beyond the complete ROM window.
        bad_output, bad_stats = temporary / "bad.bin", temporary / "bad.json"
        run = subprocess.run([str(normal), str(chips), "0xa00000", "4", "0", "16777216",
                              str(bad_output), str(bad_stats)], capture_output=True, text=True)
        state = json.loads(bad_stats.read_text())
        if run.returncode != 1 or bad_output.exists() or state["source_word_reads"] != 0 or "out-of-ROM" not in state["error"]:
            raise ValueError("Out-of-ROM guard did not fail closed")
        checks.append({"check": "Out-of-ROM callback rejected before any read/output", "passed": True})

        # Crossing a catalog span is recorded, independently of whole-ROM bounds.
        sample = report["resources"][0]
        start = sample["encrypted_start_fs"]
        run = subprocess.run([str(normal), str(chips), hex(sample["source_word"]), "4", str(start), str(start + 2),
                              str(temporary / "short.bin"), str(temporary / "short.json")], capture_output=True, text=True)
        state = json.loads((temporary / "short.json").read_text())
        if run.returncode != 0 or state["source_reads_outside_resource_span"] == 0:
            raise ValueError("Catalog-span crossing was not reported")
        checks.append({"check": "Catalog-span crossing is explicitly reported", "passed": True})

        # A full-size wrong chip must fail its identity gate before decode.
        invalid = temporary / "invalid-chips"
        invalid.mkdir()
        (invalid / "mpr20821.12").write_bytes(bytes(0x400000))
        try:
            verified_filesystem(invalid)
        except ValueError as error:
            if "Unverified chip" not in str(error):
                raise
        else:
            raise ValueError("Wrong chip hash was accepted")
        checks.append({"check": "Full-size wrong chip rejected by CRC/SHA1 gate", "passed": True})

        malformed = [b"tiny", b"TITLE   " + struct.pack(">I", 0x10000000) + bytes(4),
                     b"TITLE   " + struct.pack(">I", 1) + bytes(32) + struct.pack(">I", 1) + b"\x00\x00\x01\x02"]
        for data in malformed:
            try:
                inspect_prefix(data)
            except ValueError:
                pass
            else:
                raise ValueError("Malformed resource header accepted")
        checks.append({"check": "Short header, oversized palette count and zero-width texture rejected", "passed": True})

    result = {"schema": "twc98-asset-export-verification-v1", "checks": checks,
              "passed": len(checks), "failed": 0,
              "visual_review": "Original TECMO red/white logo and Cup98/Soccer98 title artwork recognized from all three generated contact previews",
              "sanitizer_scope": "AddressSanitizer and UndefinedBehaviorSanitizer active; LeakSanitizer disabled because the workspace ptrace harness prevents it from operating",
              "not_claimed": ["Original ST-V hardware capture comparison", "Full game boot", "Protection classification of other resources"]}
    (HERE / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": len(checks), "failed": 0}))


if __name__ == "__main__":
    main()
