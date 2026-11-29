#!/usr/bin/env python3
"""Verify actual run25's 688/20 stop and predict its source-derived updates.

Read-only inputs. No emulator launch, state editing, ROM patch or CD build.
The output is evidence of an unimplemented boundary, not executed closure.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "cd_environment"))
from read_state_memory import load_state, memory_bytes
from contract import be32, execute_source_add, predict_close

BIOS_SHA = "ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b"
EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
SCORE_SHA = "16909b8f9308e00a50118d4179f7c4dab604e5b1417ca45053f72d874d663225"
SOURCE_SPANS = {
    "timing_dispatch_and_close": (0x3842, 0x39d4, "7be9090878b607b96783c225477ccd29889e50167d98734ea9bd59e490073c2b"),
    "player_close_and_dirty_tail": (0x392c, 0x39d4, "0a0122e4d95193985e922427991c039dd7955153ea2418d6c6f622e19acf840d"),
    "exact_statistics_add": (0xecc, 0xefc, "69369ee9dd9c2f300b2a7df646e1701f4b2302097892355f0e8e46b551dd9189"),
    "dirty_setter_resident_rom": (0x30590, 0x30598, "0ce2ae966ef4cdcd685459f8e2f3fa0d23c8743c5f0a96428c3cc8c08f89783f"),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(args):
    begin_path = HERE.parent / "timing_begin/inspect_capture.py"
    spec = importlib.util.spec_from_file_location("timing_begin_capture", begin_path)
    begin = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(begin)
    integrity = begin.inspect(args.run_dir, args.build_dir, [0x00, 0x10])
    checks = list(integrity["checks"]) + list(integrity["expectations"])

    def check(name, passed, detail=None):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    manifest = json.loads((args.build_dir / "payload_manifest.json").read_text())
    symbols = manifest["kernel_symbols"]
    states = list((args.run_dir / "emulator_state").rglob("*.mca"))
    if len(states) != 1:
        raise ValueError("Exactly one actual MCA is required")
    stored, _, fields, _ = load_state(states[0])
    _, ram = memory_bytes(fields, "WorkRAMH")

    def memory(address, length):
        offset = address - 0x06000000
        if not 0 <= offset <= len(ram) - length:
            raise ValueError("Read outside high work RAM")
        return ram[offset:offset + length]

    def address(name):
        return symbols[name]["address"]

    raw_bios = args.bios.read_bytes()
    cpu = bytearray(raw_bios)
    cpu[0::2], cpu[1::2] = raw_bios[1::2], raw_bios[0::2]
    epr = args.epr.read_bytes()
    check("supplied Japan BIOS identity", sha(raw_bios) == BIOS_SHA, sha(raw_bios))
    check("supplied program identity", sha(epr) == EPR_SHA == manifest["source_epr_sha256"], sha(epr))
    source_ranges = []
    for name, (lo, hi, digest) in SOURCE_SPANS.items():
        source_ranges.append({"name": name, "cpu_rom_start": lo, "cpu_rom_end_exclusive": hi,
                              "sha256": sha(cpu[lo:hi]), "matches_pinned_source": sha(cpu[lo:hi]) == digest})
    check("audited BIOS source spans match", all(x["matches_pinned_source"] for x in source_ranges), source_ranges)
    check("successful timing tail reaches source dirty setter", be32(cpu, 0x39d0) == 0x06000648
          and be32(cpu, 0xc48) == 0x06001190 and be32(cpu, 0x305c0) == 0x06000653,
          {"slot": "06000648", "resident_target": "06001190", "dirty_byte": "06000653"})
    report = integrity["report"]
    check("actual stop is the observed player1 close boundary", report["phase"] == 255
          and report["error"] == 0 and report["trap_slot"] == 0x06000688
          and report["trap_r4"] == 0x20 and report["trap_call_pc"] == 0x06005d64
          and report["trap_return_pc"] == 0x06005d68, integrity["terminal_boundary"])
    call_source = bytes.fromhex("d1806312430be420d37f430b0009")
    check("unmodified native call sets20 in JSR delay slot", epr[0x5d60:0x5d6e] == call_source
          and memory(0x06005d60, len(call_source)) == call_source,
          {"raw_start": 0x5d60, "source_sha256": sha(epr[0x5d60:0x5d6e]),
           "call_pc": 0x06005d64, "return_pc": 0x06005d68})
    check("that call resolves the relocated private688 slot", be32(epr, 0x5f64) == 0x06000688
          and be32(memory(0x06005f64, 4), 0) == 0x06003d88,
          {"literal_cell": 0x06005f64, "original_value": 0x06000688, "live_value": 0x06003d88})
    backup_address = address("_twc_native_backup_state")
    backup = memory(backup_address, 552)
    window = memory(0x06003d00, 0x300)
    now = be32(memory(address("_twc_timing_clock"), 4), 0)
    check("actual boundary has the recorded clock and player timestamp", now == 24615
          and be32(window, 0x230) == 7710 and be32(window, 0x240) == 7710,
          {"clock": now, "player1": be32(window, 0x230), "player2": be32(window, 0x234),
           "session": be32(window, 0x240)})
    check("selected statistics remain the original fresh1a01 record", backup[512:544] == bytes.fromhex("1a01" + "00" * 30),
          backup[512:544].hex())
    check("original initialized scores remain intact", sha(backup[:512]) == SCORE_SHA, sha(backup[:512]))
    check("no prior close error or global elapsed total", be32(backup, 544) == be32(backup, 548) == 0,
          {"elapsed_total": be32(backup, 544), "last_error": be32(backup, 548)})
    predicted_b, predicted_w, status, delta = predict_close(backup, window, 0x20, now)
    check("source addition returns the predicted player total", execute_source_add(cpu, be32(backup, 530), delta)
          == be32(predicted_b, 530) == 16905)
    writes = []
    for name, offset, token in (("maximum_player_duration", 10, 0x20183d94),
                                ("minimum_player_duration", 14, 0x20183d9c),
                                ("accumulated_player_duration", 18, 0x20183da4)):
        writes.append({"field": name, "dense_stats_offset": offset,
                       "private_ram_address": backup_address + 512 + offset, "sparse_backup_token": token,
                       "before": be32(backup, 512 + offset), "predicted_after": be32(predicted_b, 512 + offset),
                       "aligned_u32_access_permitted": False})
    changed_backup = [i for i, (old, new) in enumerate(zip(backup, predicted_b)) if old != new]
    changed_window = [i for i, (old, new) in enumerate(zip(window, predicted_w)) if old != new]
    allowed_backup = set(range(522, 534)) | set(range(548, 552))
    check("predicted mutation is confined to the source close contract", status == 0
          and set(changed_backup) <= allowed_backup and changed_window == [0x53]
          and predicted_w[0x53] == 1 and predicted_b[:512] == backup[:512]
          and predicted_w[0x230:0x244] == window[0x230:0x244],
          {"changed_backup_byte_offsets": changed_backup, "changed_window_byte_offsets": changed_window})
    check("all three predicted duration values are4209", all(x["predicted_after"] == 0x4209 for x in writes))
    return {
        "schema": 1, "passed": all(x["passed"] for x in checks), "checks": checks,
        "scope": "Read-only actual688/20 boundary verification and source-derived prediction. Player close has NOT executed in this capture.",
        "state_sha256": sha(stored), "receipt_sha256": integrity["receipt_sha256"],
        "manifest_sha256": integrity["manifest_sha256"], "executed_disc_sha256": integrity["executed_disc_sha256"],
        "live_kernel_sha256": integrity["kernel_sha256"],
        "source": {"bios_file": args.bios.name, "bios_region": "Japan", "bios_raw_sha256": sha(raw_bios),
                   "bios_cpu_order": "Adjacent bytes swapped within each16-bit word", "ranges": source_ranges,
                   "program_file": args.epr.name, "program_sha256": sha(epr), "program_pc_bias": 0x06000000},
        "inspection_tools": {"verify_close_boundary.py": sha(Path(__file__).read_bytes()),
                             "contract.py": sha((HERE / "contract.py").read_bytes()),
                             "timing_begin/inspect_capture.py": sha(begin_path.read_bytes())},
        "observed": {"terminal": integrity["terminal_boundary"], "clock_address": address("_twc_timing_clock"),
                     "clock": now, "player1_timestamp": be32(window, 0x230), "player2_timestamp": be32(window, 0x234),
                     "session_timestamp": be32(window, 0x240), "slot": window[0x50], "dirty": window[0x53],
                     "backup_address": backup_address, "stats_address": backup_address + 512,
                     "stats_hex": backup[512:544].hex(), "elapsed_total": be32(backup, 544),
                     "last_error": be32(backup, 548), "game_scores_sha256": sha(backup[:512]),
                     "frame": integrity["frame"], "input": integrity["input"],
                     "completed_reads": report["completed_reads"], "cpu": integrity["cpu"]},
        "predicted_successful_close": {"executed": False, "command": 0x20, "sampled_clock": now,
                                       "delta_modulo_u32": delta, "writes": writes,
                                       "stats_hex": predicted_b[512:544].hex(), "dirty_after": predicted_w[0x53],
                                       "last_error_after": be32(predicted_b, 548), "adapter_status": status,
                                       "unchanged": ["all512 score bytes", "statistics ID/start/continue/session totals",
                                                     "both player timestamps", "session timestamp", "elapsed_total", "selected slot"]},
        "limits": [
            "The delta uses native clock units; no conversion to seconds is assumed.",
            "The supported native profile is slot0. Its rejection/error policy is an explicit home-console adaptation.",
            "The BIOS addition predicate is signed-boundary based; it is not generic unsigned saturation.",
            "Both players accumulate in the same selected statistics record, using their respective timestamps.",
            "A repeated close adds the same interval again because the source does not advance its timestamp.",
            "Stats values are byte-addressed big-endian and unaligned for SH-2 32-bit accesses.",
            "The next native tick may publish and clear dirty; the stated dirty=1 is the immediate service postcondition.",
            "Optional start-count statistics are not currently linked; accepted-start diagnostic counts must not be used to backfill this close.",
            "No closure implementation, completed match flow, physical Saturn behavior or audio result is established here.",
            "The frozen matching manifest, kernel, disc and actual MCA are required; receipt paths are not followed as local artifact identities."
        ]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--build-dir", type=Path, default=ROOT / "native_cd_r03/original_boot")
    parser.add_argument("--bios", type=Path, default=ROOT / "native_cd_r03/private_stv_reference/epr-20091.ic8")
    parser.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]),
                      "failed": [x["name"] for x in result["checks"] if not x["passed"]],
                      "state_sha256": result["state_sha256"],
                      "delta": result["predicted_successful_close"]["delta_modulo_u32"],
                      "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
