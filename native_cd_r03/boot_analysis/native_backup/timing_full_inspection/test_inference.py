#!/usr/bin/env python3
"""Bounded tests for avoiding false closing-clock claims; no game access."""
import argparse
import hashlib
import json
from pathlib import Path
from inspect_capture import infer_single_close

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cases = [
        ("run25 source prediction at stop", 24615, 7710, 16905, True, (24615, 0)),
        ("later final clock stays separate", 24630, 7710, 16905, True, (24615, 15)),
        ("zero begin timestamp is legitimate", 100, 0, 50, True, (50, 50)),
        ("small elapsed interval crosses counter wrap", 0x10, 0xfffffff0, 0x10, True, (0, 0x10)),
        ("no completed duration", 100, 50, 0, True, None),
        ("duration extends past final capture", 100, 50, 51, True, None),
        ("missing single interval evidence", 24630, 7710, 16905, False, None),
        ("saturated total cannot yield a call clock", 100, 50, 0xffffffff, True, None),
        ("half range duration is deliberately unsupported", 0x80000000, 0, 0x80000000, True, None),
        ("ambiguous final clock ordering is rejected", 0x80000000, 0, 1, True, None),
        ("counter before timestamp cannot prove closure", 50, 100, 1, True, None),
    ]
    checks = []
    for name, now, stamp, duration, context, expected in cases:
        actual = infer_single_close(now, stamp, duration, context)
        got = ((actual["inferred_sampled_clock"], actual["counter_ticks_between_inferred_close_and_capture"])
               if actual["available"] else None)
        checks.append({"name": name, "passed": got == expected, "actual": actual})
    result = {"schema": 1, "passed": all(x["passed"] for x in checks), "checks": checks,
              "source_sha256": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
                                for name in ("inspect_capture.py", "test_inference.py")},
              "scope": "Host-only conditions for cautious clock reconstruction. No native execution or completed688 closure is claimed."}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks), "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
