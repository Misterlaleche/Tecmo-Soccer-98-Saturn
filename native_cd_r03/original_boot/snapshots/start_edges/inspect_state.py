#!/usr/bin/env python3
"""Decode resident-bridge observations; this does not replace an independent verifier."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "cd_environment"))
from read_state_memory import load_state, memory_bytes


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("state", type=Path)
    ap.add_argument("--manifest", type=Path, default=HERE / "payload_manifest.json")
    ap.add_argument("--output", type=Path)
    a = ap.parse_args()
    stored, _, fields, _ = load_state(a.state)
    _, high = memory_bytes(fields, "WorkRAMH")
    _, low = memory_bytes(fields, "WorkRAML")
    manifest = json.loads(a.manifest.read_text())
    schema = json.loads((HERE / "report_schema.json").read_text())
    symbols = manifest["kernel_symbols"]
    base = symbols["_twc_kernel_report"]["address"] - 0x06000000
    report_bytes = int.from_bytes(high[base + 8:base + 12], "big")
    report_version = int.from_bytes(high[base + 4:base + 8], "big")
    versions = {1: (808, 16), 2: (328, 4), 3: (208, 1), 4: (208, 1)}
    if report_version not in versions or report_bytes != versions[report_version][0]:
        raise ValueError("Unsupported resident report version/length")
    raw = high[base:base + report_bytes]
    report = {f["name"]: int.from_bytes(raw[f["offset"]:f["offset"] + 4], "big")
              for f in schema["fields"]}
    if report_version in (3, 4) and report["phase"] != 255:
        report["rtc_rebases"] = report["trap_r0"]
    if report_version == 4 and report["phase"] != 255:
        report["pending_start_edges"] = report["trap_r1"]
    records = []
    for i in range(versions[report_version][1]):
        p = schema["files"]["offset"] + i * schema["files"]["stride"]
        record = {}
        for f in schema["files"]["fields"]:
            v = raw[p + f["offset"]:p + f["offset"] + f["bytes"]]
            record[f["name"]] = v.split(b"\0", 1)[0].decode("ascii", "replace") if f["type"].startswith("char") else int.from_bytes(v, "big")
        records.append(record)
    report["files"] = records
    def words(symbol):
        s = symbols[symbol]
        p = s["address"] - 0x06000000
        return list(struct.unpack(">" + "I" * (s["bytes"] // 4), high[p:p + s["bytes"]]))
    cpu = {}
    for name in ("PC", "PC_IF", "PC_ID", "R", "CtrlRegs", "SysRegs"):
        if ("SH2-M", name) in fields:
            v = fields[("SH2-M", name)][1]
            cpu[name] = [f"{n:08x}" for n in struct.unpack("<" + "I" * (len(v) // 4), v)]
    result = {"schema": 1, "state": str(a.state.resolve()),
              "state_sha256": hashlib.sha256(stored).hexdigest(),
              "manifest": str(a.manifest.resolve()),
              "manifest_sha256": hashlib.sha256(a.manifest.read_bytes()).hexdigest(),
              "report_address": f"0x{base + 0x06000000:08x}",
              "report": report,
              "leaf_call_counts": words("_twc_stv_call_counts") if "_twc_stv_call_counts" in symbols else None,
              "cd_status_u32": words("_twc_cd_status"),
              "loader_report_u32": list(struct.unpack(">64I", low[0xfe000:0xfe100])),
              "master_cpu_saved_u32": cpu,
              "scope": "Decoded observations only; no automatic pass or gameplay verdict."}
    result["optional_state_u32"] = {name: words(name) for name in
        ("_twc_native_input_state", "_twc_native_frame_state", "_twc_game_adapter_report")
        if name in symbols}
    if "_twc_jamma_mmio_shadow" in symbols:
        at = symbols["_twc_jamma_mmio_shadow"]["address"] - 0x06000000
        result["jamma_mmio_shadow_hex"] = high[at:at + 12].hex()
    if "_twc_native_backup_state" in symbols:
        at = symbols["_twc_native_backup_state"]["address"] - 0x06000000
        backup = high[at:at + 552]
        result["native_backup"] = {"score_hex": backup[:512].hex(),
            "score_sha256": hashlib.sha256(backup[:512]).hexdigest(),
            "stats_hex": backup[512:544].hex(),
            "elapsed_total": int.from_bytes(backup[544:548], "big"),
            "last_error": int.from_bytes(backup[548:552], "big")}
    text = json.dumps(result, indent=2) + "\n"
    if a.output:
        a.output.write_text(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
