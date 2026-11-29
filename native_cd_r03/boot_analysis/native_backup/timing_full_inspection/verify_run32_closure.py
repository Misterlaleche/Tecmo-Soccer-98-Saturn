#!/usr/bin/env python3
"""Independent raw-state audit of run31_video→run32's actual timing closes.

Only the MCA file-format reader is shared. This does not import or execute
inspect_capture.py, the closure model, or an earlier verification report.
No emulator, image build or emulated-memory write is performed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "cd_environment"))
from read_state_memory import load_state, memory_bytes

EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
BIOS_SHA = "ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b"
C_SHA = "41d18bfb78ddc9df46896c70d8c335742a55866078b567b84ef73739e53ba2ab"
FIELDS = {"start_count": 2, "continue_count": 6, "player_maximum": 10,
          "player_minimum": 14, "player_total": 18, "session_total": 22}
CODE_SPANS = (("initial640_clock_store", 0x5ada, 0x5ae8),
              ("begin00_call", 0x5898, 0x58a0),
              ("begin10_tail", 0x58b6, 0x58c6),
              ("close20_then_game_clock_and_bookkeeping", 0x5d60, 0x5da6),
              ("close01_call", 0x6378, 0x6380),
              ("game_modulo_time_difference", 0x6efe, 0x6f12),
              ("game_backup_checksum", 0x4a20, 0x4a8a),
              ("checksum_seed_and_sparse_destination", 0x4b0c, 0x4b10))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as source:
        for part in iter(lambda: source.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def read_raw(run, symbols, kernel):
    receipt_path = run / "run.json"
    receipt = json.loads(receipt_path.read_text())
    states = list((run / "emulator_state").rglob("*.mca"))
    if len(states) != 1:
        raise ValueError("Exactly one completed actual MCA is required")
    stored, _, fields, _ = load_state(states[0])
    _, ram = memory_bytes(fields, "WorkRAMH")

    def memory(address, count):
        offset = address - 0x06000000
        if offset < 0 or count < 0 or offset > len(ram) - count:
            raise ValueError("Read outside high work RAM")
        return ram[offset:offset + count]

    def u32(address):
        return int.from_bytes(memory(address, 4), "big")

    ba = symbols["_twc_native_backup_state"]["address"]
    fa = symbols["_twc_native_frame_state"]["address"]
    ia = symbols["_twc_native_input_state"]["address"]
    ra = symbols["_twc_kernel_report"]["address"]
    backup = memory(ba, 552)
    stats = backup[512:544]
    values = {name: int.from_bytes(stats[offset:offset + 4], "big") for name, offset in FIELDS.items()}
    frame = list(struct.unpack(">12I", memory(fa, 48)))
    native_input = list(struct.unpack(">22I", memory(ia, 88)))
    report = list(struct.unpack(">42I", memory(ra, 168)))
    registers = struct.unpack("<16I", fields[("SH2-M", "R")][1])
    _, _, pr = struct.unpack("<3I", fields[("SH2-M", "SysRegs")][1])
    pc = struct.unpack("<I", fields[("SH2-M", "PC")][1])[0]
    input_images = [x for x in receipt.get("input_images_before_run", [])
                    if x.get("role") == "CUE-referenced emulator input"]
    checksum = (0x1234 + sum(struct.unpack(">106I", backup[:424]))) & 0xffffffff
    result = {
        "capture": run.name, "mca_sha256": sha(stored), "receipt_sha256": sha(receipt_path.read_bytes()),
        "receipt_state_matches": len(receipt.get("autosaves", [])) == 1
            and receipt["autosaves"][0]["sha256"] == sha(stored),
        "exit_code": receipt.get("exit_code"), "inputs_unchanged": receipt.get("inputs_unchanged_during_run"),
        "resume_requested": receipt.get("resume_requested"), "resume_verified": receipt.get("resume_verified"),
        "source_mca_sha256": receipt.get("source_autosave_sha256"),
        "executed_disc_sha256": input_images[0]["sha256"] if len(input_images) == 1 else None,
        "kernel_matches": memory(0x06000d00, len(kernel)) == kernel,
        "live_kernel_sha256": sha(memory(0x06000d00, len(kernel))),
        "addresses": {"backup": ba, "stats": ba + 512, "clock": fa + 36, "backup_error": ba + 548},
        "stats_hex": stats.hex(), "stats": values, "elapsed_global": u32(ba + 544),
        "backup_error": u32(ba + 548), "slot": memory(0x06003d50, 1)[0], "dirty": memory(0x06003d53, 1)[0],
        "stamps": {"player1": u32(0x06003f30), "player2": u32(0x06003f34), "session": u32(0x06003f40)},
        "clock_final": frame[9], "native_frames": frame[8], "native_samples": frame[2], "native_busy": frame[3],
        "frame_error": frame[10], "private_publications": frame[11],
        "input_magic": native_input[0], "input_error": native_input[3],
        "ledger_words10_through21": native_input[10:22],
        "accepted_starts": native_input[14:16], "accepted_continues": native_input[16:18],
        "credits_awarded": native_input[13], "credits_remaining": native_input[20],
        "report_header": report[:3], "phase": report[3], "report_error": report[4],
        "completed_reads": report[29], "reset_calls": report[22], "reset_result": report[23],
        "slot640": u32(0x06003d40), "slot688": u32(0x06003d88),
        "master": {"pc": pc, "pr": pr, "sp": registers[15]},
        "game_block_sha256": sha(backup[:512]),
        "game_checksum_computed": checksum, "game_checksum_stored": int.from_bytes(backup[424:428], "big"),
        "game_dense_words16_and24": [int.from_bytes(backup[o:o + 4], "big") for o in (16, 24)],
        "game_runtime_words792c4_and792cc": [u32(0x060792c4), u32(0x060792cc)],
    }
    return result, memory, backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--boot", type=Path, default=ROOT / "native_cd_r03/original_boot")
    parser.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    parser.add_argument("--bios", type=Path, default=ROOT / "native_cd_r03/private_stv_reference/epr-20091.ic8")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest_path = args.boot / "payload_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    symbols = manifest["kernel_symbols"]
    kernel = (args.boot / "build/kernel.bin").read_bytes()
    disc_sha = file_sha(args.boot / "game.bin")
    epr = args.epr.read_bytes()
    raw_bios = args.bios.read_bytes()
    bios = bytearray(raw_bios)
    bios[0::2], bios[1::2] = raw_bios[1::2], raw_bios[0::2]
    before, old_memory, old_backup = read_raw(args.before, symbols, kernel)
    after, new_memory, new_backup = read_raw(args.after, symbols, kernel)
    pair = (before, after)
    checks = []

    def check(name, result, detail=None):
        checks.append({"name": name, "passed": bool(result), "detail": detail})

    check("both actual MCA files match completed clean unchanged-input receipts",
          all(x["receipt_state_matches"] and x["exit_code"] == 0 and x["inputs_unchanged"] for x in pair))
    check("run32 is a verified direct continuation of the exact zero-duration baseline",
          after["resume_requested"] and after["resume_verified"] and after["source_mca_sha256"] == before["mca_sha256"])
    check("both captures execute the selected frozen disc", all(x["executed_disc_sha256"] == disc_sha for x in pair), disc_sha)
    check("entire initialized resident matches the frozen kernel in both states",
          len(kernel) == manifest["kernel_image_bytes"] and sha(kernel) == manifest["kernel_sha256"]
          and all(x["kernel_matches"] for x in pair), sha(kernel))
    check("full688 profile and fixed state layouts are explicitly recorded",
          manifest.get("timing_full_enabled") is True and manifest.get("transient_boot_enabled") is True
          and manifest.get("timing_full_supported_commands") == [0, 1, 16, 17, 32, 33]
          and symbols["_twc_native_backup_state"]["bytes"] == 552
          and symbols["_twc_native_frame_state"]["bytes"] == 48)
    check("live full688 and canonical640 targets match in both states",
          all(x["slot688"] == symbols["_full_timing_service"]["address"]
              and x["slot640"] == symbols["_native_clock_service"]["address"] for x in pair))
    check("audited supplied EPR BIOS and canonical native source identities match",
          sha(epr) == EPR_SHA and sha(raw_bios) == BIOS_SHA
          and file_sha(args.boot / "backup/twc_native_backup.c") == C_SHA)
    source_spans = [{"name": name, "raw_start": lo, "raw_end_exclusive": hi, "sha256": sha(epr[lo:hi]),
                     "both_live_match": old_memory(0x06000000 + lo, hi - lo) == new_memory(0x06000000 + lo, hi - lo) == epr[lo:hi]}
                    for name, lo, hi in CODE_SPANS]
    check("begin close arithmetic and checksum instructions are original in both states",
          all(s["both_live_match"] for s in source_spans), source_spans)
    check("command00 command20 and command01 operands remain distinct and exact",
          epr[0x589c:0x58a0].hex() == "430be400" and epr[0x5d64:0x5d68].hex() == "430be420"
          and epr[0x637c:0x6380].hex() == "420be401"
          and all(old_memory(address, 4) == new_memory(address, 4) == (0x06003d88).to_bytes(4, "big")
                  for address in (0x06005a60, 0x06005f64, 0x060063c8)))
    check("BIOS timing and exact addition source ranges retain their pinned hashes",
          sha(bios[0x3842:0x39d4]) == "7be9090878b607b96783c225477ccd29889e50167d98734ea9bd59e490073c2b"
          and sha(bios[0xecc:0xefc]) == "69369ee9dd9c2f300b2a7df646e1701f4b2302097892355f0e8e46b551dd9189")
    check("baseline selected durations and global elapsed total are truly zero",
          before["stats_hex"] == "1a01" + "00" * 30 and before["elapsed_global"] == 0)
    check("all begin timestamps remain unchanged with no new accepted start or continue",
          before["stamps"] == after["stamps"] == {"player1": 7506, "player2": 0, "session": 7506}
          and before["ledger_words10_through21"] == after["ledger_words10_through21"]
          and after["accepted_starts"] == [1, 0] and after["accepted_continues"] == [0, 0]
          and after["credits_awarded"] == 1 and after["credits_remaining"] == 0)
    check("player maximum minimum and accumulated duration all contain52bc",
          all(after["stats"][name] == 0x52bc for name in ("player_maximum", "player_minimum", "player_total")))
    check("session close separately updated selected and global totals to52c2",
          after["stats"]["session_total"] == after["elapsed_global"] == 0x52c2)
    stats_changes = [i for i in range(32) if old_backup[512 + i] != new_backup[512 + i]]
    check("only the four duration fields changed within the selected statistics record",
          stats_changes == [12, 13, 16, 17, 20, 21, 24, 25]
          and new_backup[512:522] == old_backup[512:522]
          and new_backup[538:544] == old_backup[538:544], stats_changes)
    check("native counters advance without a session reset",
          before["clock_final"] == 28224 and after["clock_final"] == 31827
          and after["native_frames"] > before["native_frames"]
          and before["reset_calls"] == after["reset_calls"] == 1 and before["reset_result"] == after["reset_result"] == 0)
    p_close = after["stamps"]["player1"] + after["stats"]["player_total"]
    session_close = after["stamps"]["session"] + after["stats"]["session_total"]
    check("separate reconstructed closing clocks lie within the actual continuation",
          before["clock_final"] <= p_close == 28686 < session_close == 28692 <= after["clock_final"]
          and session_close - p_close == 6)
    check("player2 timestamp cannot explain this bounded single player interval",
          after["stamps"]["player2"] + after["stats"]["player_total"] < before["clock_final"])
    check("two positive closes cannot fit the observed small non-overflowing totals",
          0 < before["clock_final"] - before["stamps"]["player1"] <= after["stats"]["player_total"]
          < 2 * (before["clock_final"] - before["stamps"]["player1"])
          and after["stats"]["session_total"] < 2 * (before["clock_final"] - before["stamps"]["session"])
          and after["clock_final"] < 0x80000000)
    check("dirty publication completed without native input frame backup or report error",
          all(x["input_magic"] == 0x54494e31 and x["input_error"] == x["frame_error"]
              == x["backup_error"] == x["report_error"] == 0 and x["slot"] == 0 and x["dirty"] == 0 for x in pair)
          and before["private_publications"] == 3 and after["private_publications"] == 5)
    check("original game backup bookkeeping has a valid independently recomputed checksum",
          all(x["game_checksum_computed"] == x["game_checksum_stored"] for x in pair)
          and before["game_checksum_stored"] == 0x832a3d1e and after["game_checksum_stored"] == 0x832ae2a2
          and epr[0x4b0c:0x4b10].hex() == "12340350")
    check("game-owned interval bookkeeping is separate from688 statistics",
          before["game_dense_words16_and24"] == [0, 0]
          and after["game_dense_words16_and24"] == after["game_runtime_words792c4_and792cc"] == [21183, 21183]
          and after["stats"]["player_total"] < 21183 < after["stats"]["session_total"])
    timing_ranges = [(symbols[name]["address"], symbols[name]["address"] + symbols[name]["bytes"])
                     for name in ("_full_timing_service", "_twc_backup_timing")]
    check("execution progressed beyond both timing services into later native resource loading",
          after["report_header"] == before["report_header"] == [0x54574b34, 4, 208]
          and after["phase"] == 4 and before["completed_reads"] == 96 and after["completed_reads"] == 118
          and not any(lo <= after["master"]["pc"] < hi for lo, hi in timing_ranges))
    game_changes = [{"dense_offset": i, "before": old_backup[i], "after": new_backup[i]}
                    for i in range(512) if old_backup[i] != new_backup[i]]
    result = {"schema": 1, "passed": all(x["passed"] for x in checks), "checks": checks,
              "scope": "Independent direct-byte verification of real player20 and session01 close effects during run31_video→run32",
              "before": before, "after": after,
              "closing_clock_reconstruction": {
                  "player20": {"begin": 7506, "duration": after["stats"]["player_total"],
                               "inferred_sampled_clock": p_close, "ticks_before_final_capture": after["clock_final"] - p_close},
                  "session01": {"begin": 7506, "duration": after["stats"]["session_total"],
                                "inferred_sampled_clock": session_close, "ticks_before_final_capture": after["clock_final"] - session_close},
                  "separation_ticks": session_close - p_close,
                  "qualification": "Reconstructed from the raw changed statistics and unchanged timestamps, not from new runtime trace fields. The bounded monotonic-clock and no-reset/no-new-start session is verified by the paired capture and source profile."},
              "game_block_changes_not_attributed_to688": game_changes,
              "source": {"epr_sha256": sha(epr), "japan_bios_raw_sha256": sha(raw_bios),
                         "canonical_native_c_sha256": C_SHA, "spans": source_spans,
                         "source_commands": {"00_begin_call": 0x0600589c, "20_player_close_call": 0x06005d64,
                                             "01_session_close_call": 0x0600637c},
                         "distinction": "BIOS688/20 updates dense stats+10/+14/+18;688/01 updates selected+22 and global elapsed.00 writes only its begin timestamp. The game additionally writes its own512-byte block through644 and regenerates checksum4a20/4a6c."},
              "limits": ["The recorded final clock31827 is not the earlier sampled closing clock.",
                         "The source-derived reconstruction is not an instruction-by-instruction trace and uses the explicitly bounded unchanged-timestamp/no-reset session.",
                         "Native clock units are retained; no conversion to seconds is assumed.",
                         "The512-byte game block changed through separate original bookkeeping; it is not falsely declared unchanged across the whole continuation.",
                         "Start/continue statistics remain zero because the optional cabinet tally hook is not linked; accepted-start diagnostics remain1/0 without being backfilled.",
                         "This verifies the observed closing path and later progress, not every match outcome, continue flow or physical Saturn hardware."],
              "manifest_sha256": sha(manifest_path.read_bytes()), "verifier_sha256": sha(Path(__file__).read_bytes())}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks),
                      "player_close_clock": p_close, "session_close_clock": session_close,
                      "final_clock": after["clock_final"], "game_checksum": hex(after["game_checksum_stored"]),
                      "failed": [x["name"] for x in checks if not x["passed"]], "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
