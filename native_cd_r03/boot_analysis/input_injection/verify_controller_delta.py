#!/usr/bin/env python3
"""Independently decode native input/credit deltas from two actual autosaves."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
from read_state_memory import load_state, memory_bytes

INPUT_FIELDS = ["magic", "poll_sequence", "credited_sequence", "last_error",
                "raw_port0", "raw_port1", "raw_port2", "raw_port3", "raw_port4", "raw_port5",
                "coins0", "coins1", "coins_processed", "credits_awarded",
                "starts0", "starts1", "continues0", "continues1",
                "dropped_notifications", "credit_limit", "credits", "remainder"]
FRAME_FIELDS = ["pad_raw0", "pad_raw1", "pad_samples", "pad_busy", "pad_connected",
                "pad_unsupported", "pad_last_sf", "pad_last_sr", "frames",
                "clock_counter", "last_error", "private_commits"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def capture(directory, manifest):
    receipt = json.loads((directory / "run.json").read_text())
    path = Path(receipt["autosaves"][0]["path"])
    raw, _, fields, _ = load_state(path)
    _, ram = memory_bytes(fields, "WorkRAMH")
    symbols = manifest["kernel_symbols"]

    def words(symbol, names):
        s = symbols[symbol]
        if s["bytes"] != len(names) * 4:
            raise ValueError("Native struct size changed: " + symbol)
        start = s["address"] - 0x06000000
        values = struct.unpack(">" + str(len(names)) + "I", ram[start:start + s["bytes"]])
        return dict(zip(names, values))

    report_address = symbols["_twc_kernel_report"]["address"]
    r = report_address - 0x06000000
    report = {name: int.from_bytes(ram[r + offset:r + offset + 4], "big")
              for name, offset in [("magic",0), ("version",4), ("bytes",8), ("phase",12),
                                   ("error",16), ("trap_slot",20), ("rtc_rebases",64),
                                   ("completed_reads",116), ("log_sequence",120)]}
    window = ram[0x3d00:0x4000]
    return {
        "directory": str(directory), "state_path": str(path), "state_sha256": digest(raw),
        "receipt_state_sha256": receipt["autosaves"][0]["sha256"],
        "receipt_sha256": digest((directory / "run.json").read_bytes()),
        "input": words("_twc_native_input_state", INPUT_FIELDS),
        "frame": words("_twc_native_frame_state", FRAME_FIELDS), "report": report,
        "live_resident_sha256": digest(ram[0xd00:0xd00 + manifest["kernel_image_bytes"]]),
        "private_window": {"published_credits": window[0x140],
                           "player_status0": window[0x143], "player_status1": window[0x147],
                           "coin_counter": window[0x21c],
                           "input_system_record_hex": window[0x128:0x130].hex(),
                           "notification_indices_hex": window[0x15c:0x160].hex()},
        "master_pc": "%08x" % struct.unpack("<I", fields[("SH2-M", "PC")][1])[0],
    }, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, default=ROOT / "native_cd_r03/original_boot/evidence/run09")
    parser.add_argument("--after", type=Path, default=ROOT / "native_cd_r03/original_boot/evidence/run09_controls")
    parser.add_argument("--manifest", type=Path, default=ROOT / "native_cd_r03/original_boot/payload_manifest.json")
    parser.add_argument("--output", type=Path, default=HERE / "runtime_run09_controls_verification.json")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    before, before_receipt = capture(args.before, manifest)
    after, receipt = capture(args.after, manifest)
    injection = receipt["input_injection"]
    log_path, script_path = Path(injection["log"]), Path(injection["script"])
    records = [json.loads(line) for line in log_path.read_text().splitlines()]
    events = [e for e in records if e["type"] == "key_event"]
    script = [tuple(map(int, line.split())) for line in script_path.read_text().splitlines()
              if line.strip() and not line.lstrip().startswith("#")]
    checks = []

    def check(name, passed, detail=None):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    check("actual saved-state hashes match both execution receipts",
          all(s["state_sha256"] == s["receipt_state_sha256"] for s in (before, after)))
    check("after run explicitly resumed the exact baseline without changing it",
          receipt["resume_verified"] and receipt["original_autosave_unchanged"] and
          receipt["source_autosave_sha256"] == before["state_sha256"])
    check("both live resident images match the frozen manifest",
          all(s["live_resident_sha256"] == manifest["kernel_sha256"] for s in (before, after)))
    check("native input and frame states have expected structure and no error",
          all(s["input"]["magic"] == 0x54494e31 and s["input"]["last_error"] == 0 and
              s["frame"]["last_error"] == 0 for s in (before, after)))
    check("event script and log match the execution receipt",
          digest(script_path.read_bytes()) == injection["script_sha256"] and
          digest(log_path.read_bytes()) == injection["log_sha256"])
    check("one successful event stream with complete releases and no injector error",
          sum(r["type"] == "injector_started" for r in records) == 1 and
          not any(r["type"] == "injector_error" for r in records) and
          records[-1]["type"] == "script_complete" and
          records[-1]["all_scheduled_keys_released"] and
          all(e["push_result"] == 1 for e in events))
    check("actual submitted key sequence exactly matches the requested schedule",
          [(e["scheduled_ms"],e["scancode"],e["down"]) for e in events] == script and
          all(e["elapsed_ms"] >= e["scheduled_ms"] for e in events))
    deltas = {name: after["input"][name] - before["input"][name]
              for name in INPUT_FIELDS if name not in ("magic", "last_error", "credit_limit")}
    frame_deltas = {name: after["frame"][name] - before["frame"][name]
                    for name in ("frames", "clock_counter", "pad_samples", "pad_busy", "private_commits")}
    check("native frame and pad sampling continued from the mature checkpoint",
          before["frame"]["frames"] > 1000 and frame_deltas["frames"] > 0 and
          frame_deltas["pad_samples"] > 0 and deltas["poll_sequence"] == frame_deltas["frames"] and
          after["input"]["poll_sequence"] == after["input"]["credited_sequence"], frame_deltas)
    check("exactly one port1 coin was processed and awarded",
          deltas["coins0"] == 1 and deltas["coins1"] == 0 and
          deltas["coins_processed"] == 1 and deltas["credits_awarded"] == 1)
    check("shared credit ledger matches awards minus accepted starts",
          deltas["credits"] == deltas["credits_awarded"] - deltas["starts0"] - deltas["starts1"])
    check("private publication and cabinet shadow reflect the credit",
          after["private_window"]["published_credits"] == after["input"]["credits"] and
          (after["private_window"]["coin_counter"] - before["private_window"]["coin_counter"]) % 256 == 1 and
          after["private_window"]["player_status0"] == (2 if after["input"]["credits"] else 0))
    check("final pad and logical inputs are neutral with no unsupported pad",
          after["frame"]["pad_raw0"] == after["frame"]["pad_raw1"] == 0xffff and
          after["frame"]["pad_unsupported"] == 0 and
          all(after["input"]["raw_port" + str(i)] == 0 for i in range(6)))
    check("native execution remains without terminal input or kernel trap",
          after["report"]["phase"] != 255 and after["report"]["error"] == 0 and
          after["report"]["trap_slot"] == 0)
    accepted = deltas["starts0"] + deltas["starts1"]
    result = {
        "schema": 1, "passed": all(c["passed"] for c in checks), "checks": checks,
        "manifest_sha256": digest(args.manifest.read_bytes()),
        "before": before, "after": after, "native_input_deltas": deltas,
        "native_frame_deltas": frame_deltas, "host_event_records": events,
        "actual_hold_ms": [events[1]["monotonic_ms"] - events[0]["monotonic_ms"],
                           events[3]["monotonic_ms"] - events[2]["monotonic_ms"]],
        "coin_transaction_observed": deltas["coins_processed"] == 1 and deltas["credits_awarded"] == 1,
        "accepted_start_transactions_observed": accepted,
        "conclusion": "One native port1 coin/release transaction is proven. No accepted original start transaction is present in this capture." if not accepted else
                      "Native coin and accepted-start transactions are present; gameplay requires separate observation.",
        "limits": ["The host START event pair was queued, but the snapshot does not retain every native pad edge.",
                   "No accepted start during a blocked CD read is not by itself an input bug.",
                   "This verifier reads existing captures and starts no emulator or game.",
                   "No audible sound, visual gameplay or real Saturn hardware result is claimed."],
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks),
                      "coin_transaction_observed": result["coin_transaction_observed"],
                      "accepted_starts": accepted, "credits_after": after["input"]["credits"],
                      "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
