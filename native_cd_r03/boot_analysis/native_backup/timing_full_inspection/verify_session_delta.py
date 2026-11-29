#!/usr/bin/env python3
"""Verify one repeated P1 start or its timing closure across a direct MCA resume.

The first-session inspector remains unchanged. This verifier checks differences
against retained nonzero history. Reconstructed call clocks are conditional
source interpretations, never a trace of individual service invocations.
"""
import argparse
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
_spec = importlib.util.spec_from_file_location("full_timing_delta_base", HERE / "inspect_capture.py")
full = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(full)

U32 = 0xffffffff
HALF = 0x80000000
INPUT_C_SHA = "225a8e6e57116625ac8b3f0a1ef92d528340ae45b51c621626d79256eedc3f35"
LEDGER = ("coins0", "coins1", "coins_processed", "credits_awarded", "starts0", "starts1",
          "continues0", "continues1", "credits", "remainder", "dropped_notifications")
DURATIONS = ("maximum_player_duration", "minimum_player_duration",
             "accumulated_player_duration", "session_duration")


def bios_add(old, delta):
    """Exact audited ROM0ecc rule, including its non-generic overflow behavior."""
    result = (old + delta) & U32
    return U32 if old & HALF and not result & HALF else result


def infer_delta_close(before_clock, after_clock, stamp, old_total, new_total):
    """Conservative inverse of one bounded, unsaturated accumulator update.

Two positive closes after the baseline each contribute at least the elapsed
interval already reached there. Requiring delta < twice that lower bound
excludes two such calls within this source model. This needs a late baseline;
an early snapshot is rejected rather than treated as invocation evidence.
"""
    duration = new_total - old_total
    elapsed_before = (before_clock - stamp) & U32
    elapsed_after = (after_clock - stamp) & U32
    span = (after_clock - before_clock) & U32
    failures = []
    if not (0 <= old_total < U32 and 0 <= new_total < U32 and 0 < duration < HALF
            and bios_add(old_total, duration) == new_total):
        failures.append("accumulator delta is absent, saturated, wrapped, or not uniquely bounded")
    if not (0 < span < HALF and 0 < elapsed_before <= elapsed_after < HALF):
        failures.append("timestamp and capture clocks do not establish a bounded ordered interval")
    if not (elapsed_before <= duration <= elapsed_after):
        failures.append("inferred closing clock does not lie between baseline and final capture")
    if not (duration < 2 * elapsed_before):
        failures.append("two positive closes cannot be excluded from this baseline")
    result = {"available": not failures, "duration_delta": duration,
              "old_total": old_total, "new_total": new_total,
              "elapsed_at_baseline": elapsed_before, "elapsed_at_capture": elapsed_after,
              "excludes_two_positive_closes_under_source_model": duration < 2 * elapsed_before,
              "evidence_kind": "conditional reconstruction from cumulative delta and unchanged begin; not a logged call clock"}
    if failures:
        result["reasons"] = failures
    else:
        result.update(inferred_sampled_clock=(stamp + duration) & U32,
                      ticks_before_final_capture=elapsed_after - duration)
    return result


def compare_inspections(mode, before_inspection, after_inspection):
    """Evaluate actual decoded snapshots; caller supplies independent source checks."""
    if mode not in ("start", "close"):
        raise ValueError("Mode must be start or close")
    before, after = before_inspection["observed"], after_inspection["observed"]
    checks = []

    def check(name, passed, detail=None):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    for label, inspected in (("baseline", before_inspection), ("final", after_inspection)):
        original_checks = inspected["checks"] + inspected["expectations"]
        check(label + " source, image, resident and active-state inspection passes",
              inspected["passed"] and inspected["integrity_passed"] and bool(original_checks)
              and all(item["passed"] for item in original_checks),
              {"checks": len(original_checks),
               "failed": [item["name"] for item in original_checks if not item["passed"]]})
    check("final MCA is the verified direct continuation of this exact baseline",
          before["state_sha256"] != after["state_sha256"]
          and after["resume_requested"] and after["resume_verified"]
          and after["source_autosave_sha256"] == before["state_sha256"])
    check("both captures retain clean receipts and the same intact disc and kernel",
          all(x["state_matches_receipt"] and x["clean_exit_unchanged_inputs"]
              and x["live_kernel_matches"] for x in (before, after))
          and before["executed_disc_sha256"] == after["executed_disc_sha256"]
          and before["live_kernel_sha256"] == after["live_kernel_sha256"])
    check("both samples are active with valid native states and no recorded error",
          all(x["report"]["phase"] in (4, 5) and x["input"]["magic"] == 0x54494e31
              and x["report"]["error"] == x["frame"]["last_error"]
              == x["input"]["last_error"] == x["backup_error"] == 0 for x in (before, after)))
    check("selected slot and statistics profile remain unchanged",
          before["slot"] == after["slot"] == 0 and before["stats_id"] == after["stats_id"] == "1a01"
          and before["dirty"] in (0, 1) and after["dirty"] in (0, 1))
    clock_span = (after["frame"]["clock_counter"] - before["frame"]["clock_counter"]) & U32
    frame_span = (after["frame"]["frames"] - before["frame"]["frames"]) & U32
    check("clock, frame, polling and read counters progress without a new boot",
          0 < clock_span < HALF and 0 < frame_span < HALF
          and before["report"]["reset_calls"] == after["report"]["reset_calls"] == 1
          and before["report"]["fs_init_calls"] == after["report"]["fs_init_calls"] == 1
          and after["report"]["completed_reads"] >= before["report"]["completed_reads"]
          and all(x["input"]["poll_sequence"] == x["input"]["credited_sequence"]
                  == x["frame"]["frames"] == x["frame"]["pad_samples"]
                  and x["frame"]["pad_busy"] == x["frame"]["pad_unsupported"] == 0
                  for x in (before, after)))
    check("both shared-credit ledgers balance within the same supported profile",
          before["input"]["credit_limit"] == after["input"]["credit_limit"]
          and all(x["input"]["credit_limit"] in (9, 24) and x["input"]["remainder"] == 0
                  and 0 <= x["input"]["credits"] <= x["input"]["credit_limit"]
                  and x["input"]["credits_awarded"] - x["input"]["starts0"] - x["input"]["starts1"]
                  == x["input"]["credits"] for x in (before, after)))
    cumulative_input = tuple(name for name in LEDGER if name not in ("credits", "remainder"))
    check("cumulative input counters are unsaturated so their deltas retain transaction counts",
          all(0 <= x["input"][name] < U32 for x in (before, after) for name in cumulative_input))
    check("session history is exclusively P1 with no continue or dropped notification",
          all(x["input"]["starts1"] == x["input"]["continues0"] == x["input"]["continues1"]
              == x["input"]["coins1"] == x["input"]["dropped_notifications"] == 0 for x in (before, after)))
    check("baseline retains a completed positive timing history",
          before["input"]["starts0"] >= 1
          and 0 < before["stats"]["minimum_player_duration"] <= before["stats"]["maximum_player_duration"]
          <= before["stats"]["accumulated_player_duration"] < U32
          and 0 < before["stats"]["session_duration"] == before["elapsed_total"] < U32)
    check("unlinked cabinet start and continue statistics remain zero",
          all(x["stats"]["starts"] == x["stats"]["continues"] == 0 for x in (before, after)))
    delta_input = {name: after["input"][name] - before["input"][name] for name in LEDGER}
    delta_stats = {name: after["stats"][name] - before["stats"][name] for name in DURATIONS}
    inferences = {}
    if mode == "start":
        expected = {name: int(name in ("coins0", "coins_processed", "credits_awarded", "starts0")) for name in LEDGER}
        check("exactly one P1 coin release and accepted start change the native ledger",
              delta_input == expected, {"expected_deltas": expected, "observed_deltas": delta_input})
        check("a new start retains all prior duration statistics and global time",
              before["stats"] == after["stats"] and before["elapsed_total"] == after["elapsed_total"])
        offsets = {name: (after["timestamps"][name] - before["frame"]["clock_counter"]) & U32
                   for name in ("session", "player1")}
        check("new session then P1 begin timestamps lie inside this continuation",
              all(before["timestamps"][name] != after["timestamps"][name] for name in ("session", "player1"))
              and 0 <= offsets["session"] <= offsets["player1"] <= clock_span,
              {"native_clock_offsets_from_baseline": offsets, "clock_span": clock_span})
        check("P2 timestamp stays unchanged and original selected-player mask is P1",
              before["timestamps"]["player2"] == after["timestamps"]["player2"]
              and after["selected_players"] == 1)
    else:
        check("closure belongs to a repeated P1 session with no new coin or start",
              before["input"]["starts0"] >= 2 and all(delta == 0 for delta in delta_input.values()), delta_input)
        check("every begin timestamp stays unchanged across the closing interval",
              before["timestamps"] == after["timestamps"])
        check("both closing samples retain the exclusively P1 selected and begin profile",
              all(x["selected_players"] == 1 and x["timestamps"]["player2"] == 0 for x in (before, after)))
        for name, field in (("player1", "accumulated_player_duration"), ("session", "session_duration")):
            inference = infer_delta_close(before["frame"]["clock_counter"], after["frame"]["clock_counter"],
                                          before["timestamps"][name], before["stats"][field], after["stats"][field])
            inferences[name] = inference
            check(name + " cumulative difference identifies one bounded positive interval under the source model",
                  inference["available"], inference)
        check("session begin precedes or shares a clock tick with P1 begin",
              all(inferences[name]["available"] for name in ("player1", "session"))
              and inferences["session"]["elapsed_at_baseline"] >= inferences["player1"]["elapsed_at_baseline"])
        duration = inferences["player1"]["duration_delta"]
        p2_candidate = (before["timestamps"]["player2"] + duration) & U32
        p2_fits = ((p2_candidate - before["frame"]["clock_counter"]) & U32) <= clock_span
        inferences["alternative_player2"] = {"candidate_clock_from_same_player_total_delta": p2_candidate,
                                               "fits_capture_interval": p2_fits}
        check("unchanged P2 timestamp cannot explain the shared player-total difference",
              inferences["player1"]["available"] and not p2_fits, inferences["alternative_player2"])
        expected_maximum = max(before["stats"]["maximum_player_duration"], duration)
        old_minimum = before["stats"]["minimum_player_duration"]
        expected_minimum = min(old_minimum, duration) if old_minimum else duration
        check("player maximum and minimum follow the second interval and retained history",
              inferences["player1"]["available"]
              and after["stats"]["maximum_player_duration"] == expected_maximum
              and after["stats"]["minimum_player_duration"] == expected_minimum,
              {"expected_maximum": expected_maximum, "expected_minimum": expected_minimum})
        session_delta = inferences["session"]["duration_delta"]
        check("session close applies the same exact increment to selected and global totals",
              inferences["session"]["available"] and before["elapsed_total"] < U32
              and bios_add(before["elapsed_total"], session_delta) == after["elapsed_total"]
              == after["stats"]["session_duration"])
        p_clock = inferences["player1"].get("inferred_sampled_clock")
        s_clock = inferences["session"].get("inferred_sampled_clock")
        check("source P1 close precedes or shares a clock tick with session close",
              p_clock is not None and s_clock is not None and ((s_clock - p_clock) & U32) <= clock_span)
    return {"schema": 1, "mode": mode, "passed": all(item["passed"] for item in checks), "checks": checks,
            "deltas": {"input": delta_input, "statistics": delta_stats, "clock_modulo_u32": clock_span,
                       "frames_modulo_u32": frame_span,
                       "completed_reads": after["report"]["completed_reads"] - before["report"]["completed_reads"]},
            "inferences": inferences, "baseline": before, "observed": after,
            "scope": "Read-only direct-resume repeated P1 coin/start and begin evidence" if mode == "start"
                     else "Read-only repeated P1 and session timing accumulation, conditionally interpreted from paired states",
            "limits": [
                "No invocation log is added. Closing clocks are reconstructed conditionally from verified source behavior, cumulative deltas, and unchanged begin timestamps.",
                "The late baseline must exclude two positive closes under the bounded monotonic-clock source model; a baseline too early is rejected.",
                "Small canonical-clock wrap is supported. Saturated or wrapped accumulators and half-range-ambiguous intervals are rejected rather than assigned a call count.",
                "Saturated cumulative input counters are rejected because additional starts or credits would no longer change their recorded values.",
                "Player timing totals are shared. Closure attribution additionally requires an exclusively P1 selected/begin profile and excludes the same interval reconstructed from the P2 stamp.",
                "Start mode covers exactly one new P1 coin release and start; P2, continue transactions and reused prepaid credits are outside this profile.",
                "Current snapshots and immutable code do not supply an instruction-by-instruction history of intervening execution.",
                "No audio quality, controller action, physical Saturn result, or persistence across cold boots is established.",
            ]}


def inspect_one(run_dir, build_dir, epr):
    """Use the historical inspector only in observation mode, then check full core."""
    options = SimpleNamespace(run_dir=run_dir, build_dir=build_dir, epr=epr,
                              baseline_run=None, require_active=True,
                              require_player1_close=False, require_session_close=False)
    result = full.inspect(options)
    manifest = json.loads((build_dir / "payload_manifest.json").read_text())
    sample, memory = full.read_capture(run_dir, manifest, (build_dir / "build/kernel.bin").read_bytes())

    def check(name, passed, detail=None):
        result["checks"].append({"name": name, "passed": bool(passed), "detail": detail})

    check("MCA remains identical throughout independent reads", sample["state_sha256"] == result["observed"]["state_sha256"])
    source = epr.read_bytes()
    expected = bytearray(source)
    patch_signatures = []
    for patch in manifest["patches"]:
        offset, size = patch["raw_offset"], patch["bytes"]
        original = (bytes.fromhex(patch["original_hex"]) if "original_hex" in patch
                    else patch["original_be32"].to_bytes(4, "big"))
        replacement = (bytes.fromhex(patch["replacement_hex"]) if "replacement_hex" in patch
                       else patch["replacement_be32"].to_bytes(4, "big"))
        patch_signatures.append(len(original) == len(replacement) == size and expected[offset:offset + size] == original)
        expected[offset:offset + size] = replacement
    lo, hi = manifest["full_initialized_raw_span"]
    check("original source patch signatures reconstruct the complete declared payload",
          bool(patch_signatures) and all(patch_signatures)
          and full.sha(expected[lo:hi]) == manifest["program_sha256"])
    core_lo, core_hi = 0x4000, 0x5a670
    check("entire original game core matches source plus the declared patches",
          memory(0x06000000 + core_lo, core_hi - core_lo) == expected[core_lo:core_hi],
          {"raw_start": core_lo, "raw_end_exclusive": core_hi,
           "expected_sha256": full.sha(expected[core_lo:core_hi]),
           "actual_sha256": full.sha(memory(0x06000000 + core_lo, core_hi - core_lo))})
    input_c = build_dir / "input/twc_native_input.c"
    check("native input transaction source is the audited release-credit implementation",
          input_c.is_file() and full.file_sha(input_c) == INPUT_C_SHA, INPUT_C_SHA)
    result["integrity_passed"] = all(item["passed"] for item in result["checks"])
    result["passed"] = result["integrity_passed"] and all(item["passed"] for item in result["expectations"])
    result["observed"]["native_session_flags"] = memory(0x06003f28, 2).hex()
    return result


def inspect(args):
    before = inspect_one(args.baseline_run, args.build_dir, args.epr)
    after = inspect_one(args.run_dir, args.build_dir, args.epr)
    result = compare_inspections(args.mode, before, after)
    result["source_integrity"] = {"baseline": before["checks"] + before["expectations"],
                                  "final": after["checks"] + after["expectations"]}
    result["artifacts"] = {"baseline_run": str(args.baseline_run.resolve()), "run": str(args.run_dir.resolve()),
                           "build_dir": str(args.build_dir.resolve()), "epr": str(args.epr.resolve()),
                           "manifest_sha256": before["manifest_sha256"],
                           "verifier_sha256": full.sha(Path(__file__).read_bytes()),
                           "observation_inspector_sha256": before["verifier_sha256"]}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("start", "close"))
    parser.add_argument("run_dir", type=Path, help="Final capture; must directly resume --baseline-run")
    parser.add_argument("--baseline-run", type=Path, required=True)
    parser.add_argument("--build-dir", type=Path, default=ROOT / "native_cd_r03/original_boot")
    parser.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    parser.add_argument("--output", type=Path, required=True, help="New report path outside both frozen capture folders")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or any(run.resolve() in output.parents for run in (args.run_dir, args.baseline_run)):
        parser.error("--output must be a new file outside both frozen capture folders")
    try:
        result = inspect(args)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        result = {"schema": 1, "mode": args.mode, "passed": False,
                  "inspection_error": {"type": type(exc).__name__, "message": str(exc)}}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "mode": args.mode, "checks": len(result.get("checks", [])),
                      "failed": [item["name"] for item in result.get("checks", []) if not item["passed"]],
                      "deltas": result.get("deltas"), "inferences": result.get("inferences"),
                      "inspection_error": result.get("inspection_error"), "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
