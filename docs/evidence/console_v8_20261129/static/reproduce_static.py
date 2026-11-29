#!/usr/bin/env python3
"""Reproduce compact v8 static audits using the user's verified EPR and BIOS.

Only reads source inputs and writes JSON/text receipts into --output-dir.
Does not build, patch inputs, emit ROM bytes or launch an emulator.
"""
from pathlib import Path
import argparse
from datetime import datetime, timezone
import hashlib
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
EPR_SHA256 = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"


def identity(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def load_json(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--bios", type=Path, required=True)
    parser.add_argument("--epr", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    epr = (args.epr or repo / "intake_r02/recovered/epr20819.24").resolve()
    bios = args.bios.resolve()
    output = args.output_dir.resolve()
    if output == HERE or HERE in output.parents:
        parser.error("Choose a scratch output directory outside the evidence snapshot")
    output.mkdir(parents=True, exist_ok=True)
    data = epr.read_bytes()
    if len(data) != 1048576 or hashlib.sha256(data).hexdigest() != EPR_SHA256:
        parser.error("EPR does not match the verified World Cup source")

    commands = [
        ("options", ["options/audit_game_options.py", "--repo", repo,
                     "--epr", epr, "--output", output / "options.json"]),
        ("flow", ["flow/audit_flow.py", "--source", epr,
                  "--output", output / "flow.json"]),
        ("bup_table", ["storage/audit_bup_table.py", "--bios", bios,
                       "--output", output / "bup_table.json"]),
        ("attract", ["crt_attract/analyze_attract.py", "--epr", epr,
                     "--output-dir", output / "attract"]),
    ]
    audits = []
    for name, command in commands:
        argv = [sys.executable, str(HERE / command[0]), *map(str, command[1:])]
        result = subprocess.run(argv, capture_output=True, text=True, check=False)
        record = {"name": name, "command": argv,
                  "exit": result.returncode, "stdout": result.stdout,
                  "stderr": result.stderr}
        audits.append(record)
        if result.returncode:
            (output / "reproduction_results.json").write_text(json.dumps({
                "schema": 1, "passed": False, "audits": audits,
            }, indent=2) + "\n")
            raise SystemExit(f"{name} audit failed; inspect {output}")

    checks = []

    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})

    options = load_json(output / "options.json")
    flow = load_json(output / "flow.json")
    bup = load_json(output / "bup_table.json")
    attract = load_json(output / "attract/attract_text_wait_candidates.json")
    original_attract = load_json(HERE / "crt_attract/attract_text_wait_candidates.json")
    original_flow = load_json(HERE / "flow/flow_contract.json")
    check("options_65_EPR_checks", options["passed"] and options["check_count"] == 65)
    check("BUP_six_static_checks", bup["passed"] and
          len(bup["checks"]) == 6 and all(bup["checks"].values()))
    check("flow_19_credit_callers", len(flow["credit_cave"]["callers"]) == 19)
    check("flow_four_poll_literals", len(flow["idle_poll"]["pointer_literals"]) == 4)
    for key in ("credit_cave", "idle_poll", "coordinator_hook", "text_abi"):
        check("flow_matches_historical_" + key, flow[key] == original_flow[key])
    check("attract_112_guarded_waits", len(attract["entries"]) == 112)
    check("attract_exact_original_candidate_records",
          attract["entries"] == original_attract["entries"])
    check("attract_exact_original_script_summary",
          attract["script_summary"] == original_attract["script_summary"])

    sgl = load_json(HERE / "storage/storage_sgl_contract.json")
    check("SGL_expected_EPR_identity", sgl["epr_sha256"] == EPR_SHA256)
    for row in sgl["checks"]:
        start = int(row["epr_offset"], 16)
        expected = bytes.fromhex(row["bytes"])
        check("SGL_bytes_" + row["runtime_address"],
              data[start:start + len(expected)] == expected)

    crt = load_json(HERE / "crt_attract/crt_contract.json")
    check("CRT_expected_EPR_identity", crt["epr_sha256"] == EPR_SHA256)
    for row in crt["spans"]:
        start = row["raw_offset"]
        expected = bytes.fromhex(row["bytes"])
        actual = data[start:start + len(expected)]
        check("CRT_bytes_" + row["name"], actual == expected and
              hashlib.sha256(actual).hexdigest() == row["sha256"])

    report = {
        "schema": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Static input-byte contracts and copied-script reproducibility; no emulator, hardware, host C tests or full build executed by this recipe.",
        "passed": all(row["passed"] for row in checks),
        "inputs": {"epr": identity(epr), "bios": identity(bios)},
        "scripts": [identity(HERE / command[0]) for _, command in commands],
        "audits": audits,
        "checks": checks,
        "counts": {"options_EPR": options["check_count"],
                   "BUP_static": len(bup["checks"]),
                   "SGL_byte_spans": len(sgl["checks"]),
                   "CRT_byte_spans": len(crt["spans"]),
                   "attract_operands": len(attract["entries"]),
                   "recipe_checks": len(checks)},
    }
    receipt = output / "reproduction_results.json"
    receipt.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "counts": report["counts"],
                      "receipt": str(receipt)}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
