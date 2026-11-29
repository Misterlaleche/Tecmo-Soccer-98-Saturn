#!/usr/bin/env python3
"""Check P2 confirmation against actual captures and deliberately wrong claims.

The evidence directory must contain p2_team_select_visible, p2_a_confirm, and
p2_right. No emulator is launched. Reports require a new directory outside the
source evidence tree so original capture receipts remain untouched.
"""
import argparse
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
    evidence = args.evidence.resolve(strict=True)
    output = args.output_dir.resolve()
    if output.is_relative_to(evidence) or output.exists():
        parser.error("Use a new report directory outside the source evidence tree")
    output.mkdir(parents=True, exist_ok=False)
    verifier = Path(__file__).with_name("verify_team_confirm.py")
    cases = [
        ("p2_confirmed", "p2_team_select_visible", "p2_a_confirm", "2", "3", True),
        ("wrong_player", "p2_team_select_visible", "p2_a_confirm", "1", "3", False),
        ("wrong_team", "p2_team_select_visible", "p2_a_confirm", "2", "0", False),
        ("direction_is_not_confirmation", "p2_team_select_visible", "p2_right", "2", "0", False),
        ("reverse_chain", "p2_a_confirm", "p2_team_select_visible", "2", "3", False),
    ]
    results = []
    for name, before, after, player, team, wanted in cases:
        report = output / (name + ".json")
        command = [sys.executable, str(verifier), str(evidence / before), str(evidence / after),
                   "--player", player, "--expect-team", team, "--boot", str(args.boot),
                   "--epr", str(args.epr), "--output", str(report)]
        completed = subprocess.run(command, text=True, capture_output=True)
        actual = json.loads(report.read_text()) if report.is_file() else {}
        results.append({"case": name, "passed": completed.returncode == (0 if wanted else 1)
                        and actual.get("passed") is wanted and not completed.stderr,
                        "expected_acceptance": wanted, "exit_code": completed.returncode,
                        "stderr": completed.stderr, "report": str(report),
                        "failed_checks": [c["name"] for c in actual.get("checks", []) if not c["passed"]]})
    summary = {"passed": all(case["passed"] for case in results), "cases": results,
               "scope": "Existing emulator states with positive and wrong-claim controls; no state modification"}
    (output / "verification.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
