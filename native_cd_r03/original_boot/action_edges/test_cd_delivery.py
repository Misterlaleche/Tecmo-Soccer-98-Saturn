#!/usr/bin/env python3
"""Exercise the CD-delivery verifier against supplied real captures, read-only.

This is an evidence test, not a ROM-independent host test. It never launches an
emulator. Reports are written only under --output-dir, outside capture folders.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--boot", type=Path, required=True)
    parser.add_argument("--epr", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    verifier = Path(__file__).with_name("verify_cd_delivery.py")
    cases = [
        ("A", "run35_right_load", "run36_a_pending", "run37_a_delivery", "A", True, None),
        ("B", "run35_right_load", "run38_b_pending", "run39_b_delivery", "B", True, None),
        ("C", "run35_right_load", "run40_c_pending", "run41_c_delivery", "C", True, None),
        ("wrong_button", "run35_right_load", "run36_a_pending", "run37_a_delivery", "B", False, "pending_button"),
        ("reverse_chain", "run37_a_delivery", "run36_a_pending", "run35_right_load", "A", False, "direct_resume_1"),
        ("no_delivery", "run35_right_load", "run36_a_pending", "run36_a_pending", "A", False, "pending_acknowledged"),
    ]
    results = []
    for name, before, pending, after, button, wanted, failed_check in cases:
        output = args.output_dir / (name + ".json")
        if any(output.resolve().is_relative_to((args.evidence / item).resolve())
               for item in (before, pending, after)):
            raise ValueError("Test reports must remain outside all source captures")
        # A crashed rerun must not inherit a previous negative case's JSON.
        output.unlink(missing_ok=True)
        command = [sys.executable, str(verifier), *[str(args.evidence / item) for item in (before, pending, after)],
                   "--button", button, "--expect-team", "1", "--boot", str(args.boot),
                   "--epr", str(args.epr), "--output", str(output)]
        result = subprocess.run(command, capture_output=True, text=True)
        actual = json.loads(output.read_text()) if output.is_file() else {}
        passed = result.returncode == (0 if wanted else 1) and actual.get("passed") is wanted and not result.stderr
        if failed_check:
            passed = passed and any(x["id"] == failed_check and not x["passed"] for x in actual.get("checks", []))
        results.append({"case": name, "passed": bool(passed), "expected_acceptance": wanted,
                        "verifier_exit_code": result.returncode,
                        "expected_failed_gate": failed_check,
                        "report": str(output), "stderr": result.stderr.strip(),
                        "actual_failed_checks": [x["id"] for x in actual.get("checks", []) if not x["passed"]]})
    summary = {"passed": all(x["passed"] for x in results), "cases": results,
               "scope": "Existing real captures plus deliberately mismatched arguments; no capture, image or state changes",
               "verifier_sha256": hashlib.sha256(verifier.read_bytes()).hexdigest() if verifier.is_file() else None}
    (args.output_dir / "verification.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
