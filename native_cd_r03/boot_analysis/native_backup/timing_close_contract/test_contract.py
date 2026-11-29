#!/usr/bin/env python3
"""Host regressions for the read-only20/21 contract; no target execution.

Compare independent Python predictions with the existing canonical native C
function, and execute the supplied BIOS addition helper's audited opcodes.
The temporary host shared object is removed before this script returns.
"""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from contract import be32, bios_add, execute_source_add, predict_close, put32

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BIOS_SHA = "ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b"


class Backup(ctypes.Structure):
    _fields_ = [("game", ctypes.c_ubyte * 512), ("stats", ctypes.c_ubyte * 32),
                ("elapsed_total", ctypes.c_uint32), ("last_error", ctypes.c_uint32)]


def run(bios_path, cc):
    raw = bios_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BIOS_SHA:
        raise ValueError("Supplied BIOS does not match the audited Japan source")
    cpu = bytearray(raw)
    cpu[0::2], cpu[1::2] = raw[1::2], raw[0::2]
    checks = []

    def check(name, result):
        checks.append({"name": name, "passed": bool(result)})

    check("host unsigned fields preserve552-byte target structure", ctypes.sizeof(Backup) == 552
          and Backup.elapsed_total.offset == 544 and Backup.last_error.offset == 548)
    addition_cases = [(0, 0), (0, 0xffffffff), (0x7fffffff, 1),
                      (0x70000000, 0x90000001), (0x80000000, 0),
                      (0x80000000, 0x80000000), (0xfffffff0, 0x20),
                      (0xffffffff, 0), (0xffffffff, 1)]
    for old, delta in addition_cases:
        check(f"source helper versus formula {old:08x}+{delta:08x}",
              execute_source_add(cpu, old, delta) == bios_add(old, delta))
    check("low-half large overflow wraps instead of generically saturating",
          bios_add(0x70000000, 0x90000001) == 1)
    check("high-half to low-half wrap saturates exactly as source",
          bios_add(0xfffffff0, 0x20) == 0xffffffff)

    scenarios = [
        {"name": "actual_run25", "now": 24615, "stamp": 7710},
        {"name": "clear_prior_error", "now": 50, "stamp": 10, "error": 0x6881},
        {"name": "timestamp_wrap", "now": 0x10, "stamp": 0xfffffff0},
        {"name": "total_high_half_wrap", "now": 0x20, "total": 0xfffffff0},
        {"name": "total_low_half_large_wrap", "now": 0x90000001, "total": 0x70000000},
        {"name": "unsigned_maximum_retained", "now": 1, "maximum": 0x80000000},
        {"name": "unsigned_maximum_increased", "now": 0x80000000, "maximum": 0x7fffffff},
        {"name": "minimum_decreased", "now": 20, "minimum": 25},
        {"name": "minimum_retained", "now": 25, "minimum": 20},
        {"name": "equal_limits", "now": 20, "maximum": 20, "minimum": 20},
        {"name": "zero_duration_resets_minimum_sentinel", "now": 20, "stamp": 20, "minimum": 25},
        {"name": "player2_uses_own_timestamp", "command": 0x21, "now": 100, "stamp": 99, "stamp2": 60},
        {"name": "invalid_slot_changes_only_error", "slot": 1, "now": 100, "error": 0x6881},
        {"name": "invalid_slot_precedes_command_error", "slot": 255, "command": 0x22, "now": 100},
        {"name": "unsupported_selector_is_not_success", "command": 0x22, "now": 100},
        {"name": "repeat_close_counts_same_interval_again", "now": 100, "stamp": 80, "repeat": True},
    ]
    with tempfile.TemporaryDirectory(prefix="twc688_contract_") as temp:
        output = Path(temp) / "libbackup.so"
        source = HERE.parent / "twc_native_backup.c"
        command = [cc, "-std=c99", "-O2", "-fPIC", "-shared", str(source), "-o", str(output)]
        subprocess.run(command, check=True, capture_output=True, text=True)
        lib = ctypes.CDLL(str(output))
        lib.twc_backup_timing.argtypes = [ctypes.POINTER(Backup), ctypes.POINTER(ctypes.c_ubyte),
                                          ctypes.c_uint, ctypes.c_uint32]
        lib.twc_backup_timing.restype = ctypes.c_int
        for case in scenarios:
            before_b, before_w = bytearray(552), bytearray(0x300)
            before_b[:512] = bytes((i * 37 + 5) & 255 for i in range(512))
            before_b[512:514] = b"\x1a\x01"
            put32(before_b, 514, 7)  # starts must not be backfilled or reset
            put32(before_b, 518, 3)  # continues unchanged
            put32(before_b, 522, case.get("maximum", 0))
            put32(before_b, 526, case.get("minimum", 0))
            put32(before_b, 530, case.get("total", 0))
            put32(before_b, 534, 0x5678)  # session total unchanged
            put32(before_b, 544, 0x1234)  # global elapsed unchanged
            put32(before_b, 548, case.get("error", 0))
            before_w[0x50] = case.get("slot", 0)
            put32(before_w, 0x230, case.get("stamp", 0))
            put32(before_w, 0x234, case.get("stamp2", 0))
            put32(before_w, 0x240, 0x10203040)
            before_b, before_w = bytes(before_b), bytes(before_w)
            args = (case.get("command", 0x20), case["now"])
            expected_b, expected_w, expected_status, delta = predict_close(before_b, before_w, *args)
            native_b = Backup()
            native_b.game[:] = before_b[:512]
            native_b.stats[:] = before_b[512:544]
            native_b.elapsed_total = be32(before_b, 544)
            native_b.last_error = be32(before_b, 548)
            native_w = (ctypes.c_ubyte * 0x300).from_buffer_copy(before_w)
            status = lib.twc_backup_timing(ctypes.byref(native_b), native_w, *args)
            actual_b = (bytes(native_b.game) + bytes(native_b.stats)
                        + native_b.elapsed_total.to_bytes(4, "big") + native_b.last_error.to_bytes(4, "big"))
            check(case["name"] + ": full backup matches canonical C", actual_b == expected_b)
            check(case["name"] + ": full window matches canonical C", bytes(native_w) == expected_w)
            check(case["name"] + ": status matches canonical C", status == expected_status)
            check(case["name"] + ": immutable input snapshots", before_b[:512] == bytes((i * 37 + 5) & 255 for i in range(512))
                  and before_w[0x53] == 0)
            if delta is not None:
                check(case["name"] + ": sum agrees with executed source helper",
                      be32(expected_b, 530) == execute_source_add(cpu, be32(before_b, 530), delta))
            if case.get("repeat"):
                again_b, again_w, again_status, again_delta = predict_close(expected_b, expected_w, *args)
                check("repeated close deliberately is not idempotent", again_status == 0 and again_delta == delta
                      and be32(again_b, 530) == 2 * delta and again_w == expected_w)
    return {"schema": 1, "passed": all(x["passed"] for x in checks), "checks": checks,
            "scenario_count": len(scenarios), "source_addition_cases": len(addition_cases),
            "bios_raw_sha256": BIOS_SHA,
            "source_sha256": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
                              for name in ("contract.py", "test_contract.py")},
            "canonical_c_sha256": hashlib.sha256((HERE.parent / "twc_native_backup.c").read_bytes()).hexdigest(),
            "host_compile_recipe": "cc -std=c99 -O2 -fPIC -shared ../twc_native_backup.c -o <temporary>/libbackup.so",
            "scope": "Host comparison and limited execution of the source addition helper; no native688 closure execution or new resident implementation."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bios", type=Path, default=ROOT / "native_cd_r03/private_stv_reference/epr-20091.ic8")
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.bios, args.cc)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]),
                      "scenarios": result["scenario_count"],
                      "failed": [x["name"] for x in result["checks"] if not x["passed"]],
                      "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
