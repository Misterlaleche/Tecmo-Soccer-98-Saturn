#!/usr/bin/env python3
"""Read a frozen full688 capture without adding runtime instrumentation.

Final clock and reconstructed closing clocks are separate observations. A
reconstructed clock is explicitly conditional on a single, non-overflowing
interval; it is not a stored trace of the call itself.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "cd_environment"))
sys.path.insert(0, str(ROOT / "native_cd_r03"))
from read_state_memory import load_state, memory_bytes
from report_profile import decode_report
_layout_spec = importlib.util.spec_from_file_location(
    "timing_begin_capture_layout", HERE.parent / "timing_begin/inspect_capture.py")
_layout = importlib.util.module_from_spec(_layout_spec)
_layout_spec.loader.exec_module(_layout)
REPORT_NAMES, FRAME_NAMES, INPUT_NAMES = _layout.REPORT_NAMES, _layout.FRAME_NAMES, _layout.INPUT_NAMES

U32 = 0xffffffff
EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
CANONICAL_C_SHA = "41d18bfb78ddc9df46896c70d8c335742a55866078b567b84ef73739e53ba2ab"
STATS = {"starts": 2, "continues": 6, "maximum_player_duration": 10,
         "minimum_player_duration": 14, "accumulated_player_duration": 18,
         "session_duration": 22}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def infer_single_close(now, stamp, duration, context_valid):
    """Conservative clock reconstruction; no invented call timestamp."""
    if not context_valid:
        return {"available": False, "reason": "single-interval context is not established"}
    if not 0 < duration < 0x80000000:
        return {"available": False, "reason": "duration is zero or outside the bounded non-overflowing profile"}
    final_delta = (now - stamp) & U32
    if final_delta >= 0x80000000 or duration > final_delta:
        return {"available": False, "reason": "stored interval does not fit before the captured final clock"}
    call_clock = (stamp + duration) & U32
    return {"available": True, "inferred_sampled_clock": call_clock,
            "final_clock": now, "duration": duration,
            "counter_ticks_between_inferred_close_and_capture": (now - call_clock) & U32,
            "evidence_kind": "conditional reconstruction from timestamp and stored duration; not a logged call clock"}


def read_capture(run_dir, manifest, kernel):
    receipt_path = run_dir / "run.json"
    receipt = json.loads(receipt_path.read_text())
    candidates = list((run_dir / "emulator_state").rglob("*.mca"))
    if len(candidates) != 1:
        raise ValueError("Exactly one actual MCA is required")
    stored, _, fields, _ = load_state(candidates[0])
    _, ram = memory_bytes(fields, "WorkRAMH")
    symbols = manifest["kernel_symbols"]

    def memory(address, size):
        offset = address - 0x06000000
        if offset < 0 or size < 0 or offset > len(ram) - size:
            raise ValueError("Read outside high work RAM")
        return ram[offset:offset + size]

    def u32(address):
        return int.from_bytes(memory(address, 4), "big")

    def block(name, names):
        if symbols[name]["bytes"] < 4 * len(names):
            raise ValueError("Unexpected recorded structure size")
        return dict(zip(names, struct.unpack(">" + str(len(names)) + "I",
                        memory(symbols[name]["address"], 4 * len(names)))))

    frame = block("_twc_native_frame_state", FRAME_NAMES)
    inp = block("_twc_native_input_state", INPUT_NAMES)
    report, profile = decode_report(memory(symbols["_twc_kernel_report"]["address"],
                                          symbols["_twc_kernel_report"]["bytes"]), manifest)
    backup_address = symbols["_twc_native_backup_state"]["address"]
    stats_address = backup_address + 512
    stats = {name: u32(stats_address + offset) for name, offset in STATS.items()}
    stamp = {"player1": u32(0x06003f30), "player2": u32(0x06003f34), "session": u32(0x06003f40)}
    actual_sha = sha(stored)
    input_images = [x for x in receipt.get("input_images_before_run", [])
                    if x.get("role") == "CUE-referenced emulator input"]
    cpu = {}
    for cpu_name in ("SH2-M", "SH2-S"):
        regs = struct.unpack("<16I", fields[(cpu_name, "R")][1])
        sr, gbr, vbr = struct.unpack("<3I", fields[(cpu_name, "CtrlRegs")][1])
        _, _, pr = struct.unpack("<3I", fields[(cpu_name, "SysRegs")][1])
        cpu[cpu_name] = {"pc": struct.unpack("<I", fields[(cpu_name, "PC")][1])[0],
                         "pr": pr, "sp": regs[15], "sr": sr, "gbr": gbr, "vbr": vbr}
    sample = {
        "capture": run_dir.name, "state_sha256": actual_sha, "receipt_sha256": sha(receipt_path.read_bytes()),
        "state_matches_receipt": len(receipt.get("autosaves", [])) == 1
            and receipt["autosaves"][0]["sha256"] == actual_sha,
        "clean_exit_unchanged_inputs": receipt.get("exit_code") == 0 and receipt.get("inputs_unchanged_during_run") is True,
        "executed_disc_sha256": input_images[0]["sha256"] if len(input_images) == 1 else None,
        "resume_requested": bool(receipt.get("resume_requested")), "resume_verified": bool(receipt.get("resume_verified")),
        "source_autosave_sha256": receipt.get("source_autosave_sha256"),
        "live_kernel_sha256": sha(memory(0x06000d00, len(kernel))),
        "live_kernel_matches": memory(0x06000d00, len(kernel)) == kernel,
        "report": report, "report_profile": profile, "frame": frame, "input": inp, "cpu": cpu,
        "backup_address": backup_address, "stats_address": stats_address,
        "stats_hex": memory(stats_address, 32).hex(), "stats": stats,
        "stats_id": memory(stats_address, 2).hex(), "game_scores_sha256": sha(memory(backup_address, 512)),
        "elapsed_total": u32(backup_address + 544), "backup_error": u32(backup_address + 548),
        "timestamps": stamp, "slot": memory(0x06003d50, 1)[0], "dirty": memory(0x06003d53, 1)[0],
        "live_slot640": u32(0x06003d40), "live_slot688": u32(0x06003d88),
        "selected_players": int.from_bytes(memory(0x06097148, 2), "big"),
    }
    return sample, memory


def inspect(args):
    manifest_path = args.build_dir / "payload_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    symbols = manifest["kernel_symbols"]
    kernel = (args.build_dir / "build/kernel.bin").read_bytes()
    disc_sha = file_sha(args.build_dir / "game.bin")
    sample, memory = read_capture(args.run_dir, manifest, kernel)
    report, frame, inp = sample["report"], sample["frame"], sample["input"]
    source = args.epr.read_bytes()
    checks, expectations = [], []

    def check(name, passed, detail=None):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    def expect(name, passed, detail=None):
        expectations.append({"name": name, "passed": bool(passed), "detail": detail})

    check("full timing and transient boot profile explicitly enabled", manifest.get("timing_full_enabled") is True
          and manifest.get("transient_boot_enabled") is True
          and manifest.get("timing_full_supported_commands") == [0, 1, 16, 17, 32, 33])
    check("actual state matches a clean unchanged-input receipt", sample["state_matches_receipt"]
          and sample["clean_exit_unchanged_inputs"])
    check("executed disc matches the selected local frozen build", sample["executed_disc_sha256"] == disc_sha, disc_sha)
    check("all initialized resident bytes match the frozen image", sample["live_kernel_matches"]
          and len(kernel) == manifest["kernel_image_bytes"] and sha(kernel) == manifest["kernel_sha256"])
    check("resident and private boundaries remain fixed", symbols["_kernel_binary_end"]["address"]
          <= symbols["_kernel_end"]["address"] <= 0x06003d00
          and report["window_address"] == 0x06003d00 and report["window_bytes"] == 0x300)
    check("versioned input report agrees with manifest and retains208 bytes",
          report["version"] in (4, 5) and report["bytes"] == 208, sample["report_profile"])
    clock = symbols["_twc_native_frame_state"]["address"] + 36
    error = symbols["_twc_native_backup_state"]["address"] + 548
    check("canonical state layouts are unchanged", symbols["_twc_native_frame_state"]["bytes"] == 48
          and symbols["_twc_native_backup_state"]["bytes"] == 552
          and manifest.get("timing_full_clock_address") == clock
          and manifest.get("timing_full_backup_error_address") == error
          and int.from_bytes(memory(clock, 4), "big") == frame["clock_counter"]
          and int.from_bytes(memory(error, 4), "big") == sample["backup_error"],
          {"clock_address": clock, "backup_error_address": error})
    target = symbols.get("_full_timing_service", {})
    timing = symbols.get("_twc_backup_timing", {})
    clock_wrapper = symbols.get("_native_clock_service", {})
    check("live688 binds the declared full handler and live640 the canonical clock wrapper",
          bool(target) and bool(timing) and bool(clock_wrapper)
          and sample["live_slot688"] == target.get("address") == manifest.get("timing_full_target_address")
          and manifest.get("timing_full_target_symbol") == "_full_timing_service"
          and manifest.get("timing_full_slot_address") == 0x06003d88
          and sample["live_slot640"] == clock_wrapper.get("address"),
          {"handler": target, "canonical_timing_body": timing, "clock_wrapper": clock_wrapper})
    canonical = args.build_dir / "backup/twc_native_backup.c"
    check("selected native timing C is the audited canonical source", canonical.is_file()
          and file_sha(canonical) == CANONICAL_C_SHA, CANONICAL_C_SHA)
    check("supplied EPR matches the audited source and build", sha(source) == EPR_SHA == manifest["source_epr_sha256"])
    failed_patches, patch_count = [], 0
    for patch in manifest["patches"]:
        if patch["raw_offset"] >= 0x764d0:
            continue
        replacement = (bytes.fromhex(patch["replacement_hex"]) if "replacement_hex" in patch
                       else patch["replacement_be32"].to_bytes(4, "big"))
        patch_count += 1
        if memory(0x06000000 + patch["raw_offset"], len(replacement)) != replacement:
            failed_patches.append(patch["raw_offset"])
    check("all declared surviving program patches match actual RAM", patch_count > 0 and not failed_patches,
          {"count": patch_count, "failed_offsets": failed_patches})
    spans = [("observed_player1_close_call", 0x5d60, 0x5d6e),
             ("player2_close_call", 0x5e74, 0x5e80),
             ("session_close_call", 0x6378, 0x6380)]
    span_report = [{"name": name, "raw_start": lo, "raw_end_exclusive": hi,
                    "sha256": sha(source[lo:hi]), "live_matches": memory(0x06000000 + lo, hi - lo) == source[lo:hi]}
                   for name, lo, hi in spans]
    check("original player/session close call instructions remain intact", all(x["live_matches"] for x in span_report), span_report)
    check("native input frame backup and report contain no error", report["error"] == frame["last_error"]
          == inp["last_error"] == sample["backup_error"] == 0 and inp["magic"] == 0x54494e31)
    check("selected slot and dirty publication state are valid", sample["slot"] == 0 and sample["dirty"] in (0, 1))
    check("selected statistics retain the source profile ID", sample["stats_id"] == "1a01")
    check("credit ledger remains balanced", inp["credits_awarded"] >= inp["starts0"] + inp["starts1"]
          and inp["credits"] == inp["credits_awarded"] - inp["starts0"] - inp["starts1"])

    stats = sample["stats"]
    context = (inp["starts0"] == 1 and inp["starts1"] == 0 and inp["continues0"] == inp["continues1"] == 0
               and stats["accumulated_player_duration"] == stats["maximum_player_duration"] == stats["minimum_player_duration"])
    player_close = infer_single_close(frame["clock_counter"], sample["timestamps"]["player1"],
                                      stats["accumulated_player_duration"], context)
    player_close["single_interval_conditions"] = {
        "one_P1_start_no_P2_start_or_continue": inp["starts0"] == 1 and inp["starts1"] == 0
            and inp["continues0"] == inp["continues1"] == 0,
        "total_equals_maximum_equals_minimum": stats["accumulated_player_duration"]
            == stats["maximum_player_duration"] == stats["minimum_player_duration"],
    }
    session_close = infer_single_close(frame["clock_counter"], sample["timestamps"]["session"],
                                       stats["session_duration"], context and sample["elapsed_total"] == stats["session_duration"])
    baseline = None
    comparison = None
    if args.baseline_run is not None:
        baseline, _ = read_capture(args.baseline_run, manifest, kernel)
        direct = sample["resume_requested"] and sample["resume_verified"]
        direct = direct and sample["source_autosave_sha256"] == baseline["state_sha256"]
        check("baseline is the verified direct resume source", direct)
        check("baseline uses the same intact build and valid receipt", baseline["live_kernel_matches"]
              and baseline["executed_disc_sha256"] == disc_sha and baseline["state_matches_receipt"]
              and baseline["clean_exit_unchanged_inputs"])
        check("baseline timestamps and selected profile remain unchanged", baseline["timestamps"] == sample["timestamps"]
              and baseline["slot"] == sample["slot"] == 0 and baseline["stats_id"] == sample["stats_id"])
        baseline_clean = all(baseline["stats"][k] == 0 for k in
                             ("maximum_player_duration", "minimum_player_duration", "accumulated_player_duration", "session_duration"))
        baseline_clean = baseline_clean and baseline["elapsed_total"] == 0
        comparison = {"direct_resume": direct, "baseline_duration_fields_zero": baseline_clean,
                      "clock_delta_modulo_u32": (frame["clock_counter"] - baseline["frame"]["clock_counter"]) & U32,
                      "frame_delta": frame["frames"] - baseline["frame"]["frames"],
                      "completed_read_delta": report["completed_reads"] - baseline["report"]["completed_reads"],
                      "stats_before": baseline["stats"], "stats_after": stats}
        check("native counters progress within the direct continuation", comparison["frame_delta"] >= 0
              and comparison["completed_read_delta"] >= 0 and comparison["clock_delta_modulo_u32"] < 0x80000000)
        for name, inference in (("player1", player_close), ("session", session_close)):
            if inference["available"]:
                since_baseline = (inference["inferred_sampled_clock"] - baseline["frame"]["clock_counter"]) & U32
                inference["lies_between_baseline_and_capture"] = (
                    comparison["clock_delta_modulo_u32"] < 0x80000000
                    and since_baseline <= comparison["clock_delta_modulo_u32"])
                inference["direct_zero_baseline_supports_this_reconstruction"] = (
                    direct and baseline_clean and inference["lies_between_baseline_and_capture"])
        if args.require_player1_close or args.require_session_close:
            expect("required first-close baseline has no previous durations", baseline_clean)
    if args.require_active:
        expect("original engine is active beyond a terminal service stop", report["phase"] in (4, 5)
               and sample["cpu"]["SH2-M"]["pc"] not in (0x06005d64, 0x06005d68))
    if args.require_player1_close:
        expect("player1 duration close is represented by a bounded single interval", player_close["available"], player_close)
        if baseline is not None:
            expect("player1 close lies within the verified direct continuation",
                   player_close.get("direct_zero_baseline_supports_this_reconstruction") is True)
    if args.require_session_close:
        expect("session duration close updated both selected and global totals", session_close["available"], session_close)
        if baseline is not None:
            expect("session close lies within the verified direct continuation",
                   session_close.get("direct_zero_baseline_supports_this_reconstruction") is True)
    return {"schema": 1, "passed": all(x["passed"] for x in checks + expectations),
            "integrity_passed": all(x["passed"] for x in checks),
            "checks": checks, "expectations": expectations, "observed": sample,
            "baseline": baseline, "comparison": comparison,
            "player1_close_clock_inference": player_close, "session_close_clock_inference": session_close,
            "manifest_sha256": sha(manifest_path.read_bytes()), "verifier_sha256": sha(Path(__file__).read_bytes()),
            "required_observations": {"active": args.require_active, "player1_close": args.require_player1_close,
                                      "session_close": args.require_session_close},
            "scope": "Read-only full688 binding, native statistics and progress inspection. Required closure observations are explicit options.",
            "limits": [
                "The final clock is observed directly; a closing clock is reconstructed conditionally, not read from a hidden trace field.",
                "A nonzero total equal to maximum and minimum is single-interval-consistent; without a direct zero baseline this does not independently count calls.",
                "Clock values are native counter units. Wrap and large/saturated or repeated intervals are not forced into this bounded inference.",
                "Dirty may be cleared by the next native tick after successful service publication.",
                "No statistics are backfilled from accepted-start diagnostic counters.",
                "No emulator, controller injection, image rebuild or state mutation is performed.",
                "Successful integrity inspection alone does not establish a completed close; use the explicit required-observation options."
            ]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--baseline-run", type=Path)
    parser.add_argument("--build-dir", type=Path, default=ROOT / "native_cd_r03/original_boot")
    parser.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    parser.add_argument("--require-active", action="store_true")
    parser.add_argument("--require-player1-close", action="store_true")
    parser.add_argument("--require-session-close", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]),
                      "expectations": len(result["expectations"]), "phase": result["observed"]["report"]["phase"],
                      "final_clock": result["observed"]["frame"]["clock_counter"],
                      "player1_close": result["player1_close_clock_inference"],
                      "session_close": result["session_close_clock_inference"],
                      "failed": [x["name"] for x in result["checks"] + result["expectations"] if not x["passed"]],
                      "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
