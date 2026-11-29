#!/usr/bin/env python3
"""Exercise profile rejection on a real linked v5 payload; never rewrite it."""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import sys

BOOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BOOT))
from prepare_payload import elf_symbols, verify_edge_profile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boot", type=Path, default=BOOT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    kernel_path = args.boot / "build/kernel.bin"
    kernel = kernel_path.read_bytes()
    symbols = elf_symbols(args.boot / "build/kernel.elf")
    checks = []
    valid = verify_edge_profile(symbols, kernel, True, True)
    checks.append({"name": "actual v5 object accepted with its own profile",
                   "passed": valid["report_version"] == 5 and valid["pending_mask"] == 0x0f000f00})

    def rejects(name, syms, data, start=True, actions=True):
        try:
            verify_edge_profile(syms, data, start, actions)
        except ValueError as error:
            checks.append({"name": name, "passed": True, "rejection": str(error)})
        else:
            checks.append({"name": name, "passed": False})

    rejects("v5 object cannot masquerade as v4", symbols, kernel, actions=False)
    rejects("actions cannot omit START transport", symbols, kernel, start=False)
    missing = copy.deepcopy(symbols)
    del missing["_twc_action_edges_profile"]
    rejects("v5 requires its source-specific producer marker", missing, kernel)
    wrong = copy.deepcopy(symbols)
    wrong["_twc_action_edges_profile"]["address"] += 2
    rejects("marker must alias the actual producer", wrong, kernel)

    # These are local copies for rejection tests, never emulated memory or
    # files. Corrupt one required linked literal inside its own function.
    for name, symbol, value in [
        ("P1 private press address is checked", "_twc_start_edges_latch", 0x06003e0c),
        ("P2 private press address is checked", "_twc_start_edges_latch", 0x06003e14),
        ("consumer destination is checked", "_twc_start_edges_consume", 0x06077f6c),
        ("consumer action mask is checked", "_twc_start_edges_consume", 0x0f000f00),
    ]:
        info = symbols[symbol]
        offset = info["address"] - 0x06000d00
        pos = kernel.index(value.to_bytes(4, "big"), offset, offset + info["bytes"])
        changed = bytearray(kernel)
        changed[pos + 3] ^= 2
        rejects(name, symbols, bytes(changed))

    unchanged = kernel_path.read_bytes() == kernel
    checks.append({"name": "on-disk kernel left unchanged", "passed": unchanged})
    result = {"schema": 1, "passed": all(c["passed"] for c in checks), "checks": checks,
              "kernel_sha256": hashlib.sha256(kernel).hexdigest(),
              "scope": "Real linked-object identity and rejection tests; no emulator execution"}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks),
                      "failed": [c["name"] for c in checks if not c["passed"]]}))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
