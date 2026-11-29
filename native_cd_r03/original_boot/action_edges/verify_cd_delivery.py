#!/usr/bin/env python3
"""Verify a released P1 A/B/C edge retained across synchronous CD loading.

Three existing captures are required: loading baseline, released-but-pending,
and a neutral direct continuation. No emulator, input injection or memory write
is performed. The historical unblocked-menu verifier remains unchanged.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "native_cd_r03/boot_analysis/input_injection"))
sys.path.insert(0, str(ROOT / "native_cd_r03"))
from inspect_input_path import snapshot
from verify_team_confirm import (selector_state, SOURCE_SPANS, EPR_SHA, BLOCK_SHA,
                                 TEAM_GRID_OFFSET, TEAM_GRID_COLUMNS, TEAM_GRID_ROWS)
from report_profile import decode_report

BUTTONS = {"A": {"scancode": 89, "game_bit": 0x0400},
           "B": {"scancode": 90, "game_bit": 0x0100},
           "C": {"scancode": 91, "game_bit": 0x0200}}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def config_info(run, button):
    path = run / "emulator_state/mednafen.cfg"
    settings = {}
    for line in path.read_text().splitlines():
        if line and not line.startswith(";"):
            key, _, value = line.partition(" ")
            settings[key] = value.strip()
    key = "ss.input.port1.gamepad." + button.lower()
    return {"sha256": file_sha(path), "port_type": settings.get("ss.input.port1"),
            "setting": key, "binding": settings.get(key),
            "expected_binding": "keyboard 0x0 " + str(BUTTONS[button]["scancode"])}


def injection_info(run, receipt, button):
    injection = receipt.get("input_injection") or {}
    log_path, script_path = run / "input_events.jsonl", run / "input_schedule.txt"
    if not log_path.is_file() or not script_path.is_file():
        return {"passed": False, "reason": "local input log or schedule is absent"}
    records = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]
    events = [row for row in records if row["type"] == "key_event"]
    script = [tuple(map(int, line.split())) for line in script_path.read_text().splitlines()
              if line.strip() and not line.lstrip().startswith("#")]
    scancode = BUTTONS[button]["scancode"]
    checks = {
        "receipt_validated": injection.get("validated") is True and injection.get("inputs_unchanged") is True,
        "log_and_schedule_hashes": file_sha(log_path) == injection.get("log_sha256")
            and file_sha(script_path) == injection.get("script_sha256"),
        "one_start_no_error": sum(row["type"] == "injector_started" for row in records) == 1
            and not any(row["type"] == "injector_error" for row in records),
        "only_requested_down_and_up": [(row["scancode"], row["down"], row["push_result"]) for row in events]
            == [(scancode, 1, 1), (scancode, 0, 1)],
        "exact_schedule": [(row["scheduled_ms"], row["scancode"], row["down"]) for row in events] == script,
        "ordered_actual_events": len(events) == 2 and events[0]["elapsed_ms"] < events[1]["elapsed_ms"]
            and all(row["elapsed_ms"] >= row["scheduled_ms"] for row in events),
        "completed_released": bool(records) and records[-1]["type"] == "script_complete"
            and records[-1].get("all_scheduled_keys_released") is True,
    }
    preload = Path(injection.get("preload", "/nonexistent"))
    if preload.is_file():
        checks["available_preload_matches_receipt"] = file_sha(preload) == injection.get("preload_sha256")
    return {"passed": all(checks.values()), "checks": checks, "events": events,
            "schedule": script, "log_sha256": file_sha(log_path), "script_sha256": file_sha(script_path),
            "preload_sha256": injection.get("preload_sha256"), "preload_rehashed": preload.is_file()}


def input_release_evidence(snaps):
    """Separate decoded input neutrality from uninterpreted peripheral equality."""
    def observed(port):
        if not isinstance(port, dict):
            return False
        raw = port.get("serialized_raw_hex")
        if not isinstance(raw, str) or len(raw) != 4:
            return False
        try:
            value = int.from_bytes(bytes.fromhex(raw), "little")
        except ValueError:
            return False
        return value == port.get("serialized_little_endian_unsigned")

    physical = [snap.get("physical_gamepad_serialization", {}) for snap in snaps]
    both_ports = bool(snaps) and all(all(observed(row.get(port)) for port in ("port0", "port1"))
                                    for row in physical)
    equal = both_ports and all(row == physical[0] for row in physical[1:])
    native = bool(snaps) and all(
        snap["frame"]["raw_p1"] == snap["frame"]["raw_p2"] == 0xffff
        and len(snap["sgl_players"]) == len(snap["private_players"]) == 2
        and all(player["current_active_low"] == player["press_active_low"] == 0xffff
                for player in snap["sgl_players"])
        and all(player["current"] == player["pressed"] == 0 for player in snap["private_players"])
        and snap["native_logical_ports"] == [0] * 6 for snap in snaps)
    return {"passed": native and both_ports and equal,
            "native_private_sgl_neutral": native,
            "both_peripheral_ports_observed": both_ports,
            "peripheral_serializations_equal": equal,
            "peripheral_neutral": None,
            "scope": "Native, private and SGL inputs are decoded; peripheral words are compared, not interpreted as a physical-neutral verdict."}


def read_capture(run, manifest, kernel, button):
    snap = snapshot(run, manifest, kernel)
    selector, ram = selector_state(run)
    receipt = json.loads((run / "run.json").read_text())
    symbols = manifest["kernel_symbols"]
    report_at = symbols["_twc_kernel_report"]["address"] - 0x06000000
    report, profile = decode_report(ram[report_at:report_at + symbols["_twc_kernel_report"]["bytes"]], manifest)
    input_at = symbols["_twc_native_input_state"]["address"] - 0x06000000
    inputs = struct.unpack_from(">22I", ram, input_at)
    backup_at = symbols["_twc_native_backup_state"]["address"] - 0x06000000
    adapters_at = symbols["_twc_game_adapter_report"]["address"] - 0x06000000
    current_file = ram[report_at + 196:report_at + 208].split(b"\0", 1)[0].decode("ascii", "replace")
    return {"path": str(run.resolve()), "snapshot": snap, "selector": selector,
            "receipt": receipt, "report": report, "profile": profile,
            "config": config_info(run, button), "native_input_words": list(inputs),
            "backup_error": int.from_bytes(ram[backup_at + 548:backup_at + 552], "big"),
            "adapter_error": int.from_bytes(ram[adapters_at + 4:adapters_at + 8], "big"),
            "current_file": current_file}, ram


def verify(args):
    paths = (args.before, args.pending, args.after)
    if any(args.output.resolve().is_relative_to(path.resolve()) for path in paths):
        raise ValueError("Write the verification report outside all source capture directories")
    manifest_path = args.boot / "payload_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    kernel = (args.boot / "build/kernel.bin").read_bytes()
    disc_sha, cue_sha = file_sha(args.boot / "game.bin"), file_sha(args.boot / "game.cue")
    source = args.epr.read_bytes()
    captures, memories = zip(*(read_capture(path, manifest, kernel, args.button) for path in paths))
    snaps = [item["snapshot"] for item in captures]
    selectors = [item["selector"] for item in captures]
    before, pending, after = snaps
    old, held, new = selectors
    checks = []

    def check(key, name, passed, detail=None):
        checks.append({"id": key, "name": name, "passed": bool(passed), "detail": detail})

    check("profile", "all three reports use the explicit native v5 action profile",
          all(item["profile"]["report_version"] == 5 and item["profile"]["report_bytes"] == 208
              and item["profile"]["pending_mask"] == 0x0f000f00 for item in captures))
    check("source", "verified World Cup EPR matches the manifest",
          len(source) == 0x100000 and digest(source) == EPR_SHA == manifest["source_epr_sha256"])
    check("states", "actual MCAs match one clean unchanged-input receipt each",
          all(len(item["receipt"].get("autosaves", [])) == 1
              and item["receipt"]["autosaves"][0]["sha256"] == item["snapshot"]["actual_mca_sha256"]
              and item["receipt"].get("exit_code") == 0
              and item["receipt"].get("inputs_unchanged_during_run") is True for item in captures))
    check("disc", "all executions used this exact frozen disc and CUE",
          all(item["snapshot"]["receipt"]["executed_disc_sha256"] == disc_sha
              and item["receipt"].get("cue_sha256") == cue_sha for item in captures),
          {"bin_sha256": disc_sha, "cue_sha256": cue_sha})
    check("kernel", "entire initialized resident and reviewed input order remain intact",
          digest(kernel) == manifest["kernel_sha256"]
          and all(s["frozen_resident_matches"] and s["vblank_input_block_sha256"] == BLOCK_SHA for s in snaps))
    reconstructed = bytearray(source)
    source_patches, live_patches = [], []
    for patch in manifest["patches"]:
        offset, size = patch["raw_offset"], patch["bytes"]
        original = (bytes.fromhex(patch["original_hex"]) if "original_hex" in patch
                    else patch["original_be32"].to_bytes(4, "big"))
        replacement = (bytes.fromhex(patch["replacement_hex"]) if "replacement_hex" in patch
                       else patch["replacement_be32"].to_bytes(4, "big"))
        source_patches.append(len(original) == len(replacement) == size
                              and reconstructed[offset:offset + size] == original)
        reconstructed[offset:offset + size] = replacement
        if offset < 0x764d0:
            live_patches.extend(ram[offset:offset + size] == replacement for ram in memories)
    lo, hi = manifest["full_initialized_raw_span"]
    check("patches", "declared source patches reconstruct the payload and match all surviving live sites",
          bool(source_patches) and all(source_patches) and all(live_patches)
          and digest(reconstructed[lo:hi]) == manifest["program_sha256"])
    check("game_core", "original game core is intact except declared port patches",
          all(ram[0x4000:0x5a670] == reconstructed[0x4000:0x5a670] for ram in memories))
    for index, (previous, current) in enumerate(zip(captures, captures[1:]), 1):
        receipt = current["receipt"]
        previous_sha = previous["snapshot"]["actual_mca_sha256"]
        copied = [item for item in receipt.get("copied_resume_files", []) if item["relative_path"].endswith(".mca")]
        check("direct_resume_" + str(index), "verified direct resume link " + str(index),
              receipt.get("resume_requested") is True and receipt.get("resume_verified") is True
              and receipt.get("source_autosave_sha256") == previous_sha
              and receipt.get("source_run_report_sha256") == previous["snapshot"]["receipt"]["sha256"]
              and receipt.get("original_autosave_unchanged") is True
              and receipt.get("source_resume_files_unchanged") is True
              and receipt.get("source_run_report_unchanged") is True
              and len(copied) == 1 and copied[0].get("copied_sha256_before_run") == previous_sha
              and copied[0].get("source_unchanged_after_run") is True
              and current["snapshot"]["actual_mca_sha256"] != previous_sha)
    config_values = [item["config"] for item in captures]
    check("key_configuration", "the copied digital P1 configuration maps only the requested key as declared",
          len({cfg["sha256"] for cfg in config_values}) == 1
          and all(cfg["port_type"] == "gamepad" and cfg["binding"] == cfg["expected_binding"] for cfg in config_values)
          and all(not any(arg.lstrip("-") == cfg["setting"] for arg in item["receipt"]["argv"])
                  for item, cfg in zip(captures, config_values)), config_values)
    for index in (1, 2):
        copies = [item for item in captures[index]["receipt"].get("copied_resume_files", [])
                  if item["relative_path"] == "mednafen.cfg"]
        check("config_resume_" + str(index), "configuration identity retained on resume link " + str(index),
              len(copies) == 1 and copies[0].get("copied_sha256_before_run") == config_values[index - 1]["sha256"]
              and copies[0].get("source_unchanged_after_run") is True)
    injection = injection_info(args.pending, captures[1]["receipt"], args.button)
    check("requested_events", "only the requested down/up pair reached SDL and was released", injection["passed"], injection)
    check("after_neutral", "delivery continuation added no injected input",
          not captures[2]["receipt"].get("input_injection") and not after["events"]["present"])
    check("loading_boundary", "baseline and pending observations are inside CD reads; delivery is active afterward",
          [s["phase"] for s in snaps] == [4, 4, 5]
          and bool(captures[0]["current_file"]) and bool(captures[1]["current_file"]),
          [{"phase": s["phase"], "file": item["current_file"], "completed_reads": s["completed_reads"]}
           for item, s in zip(captures, snaps)])
    expected_pending = BUTTONS[args.button]["game_bit"] << 16
    check("pending_button", "one exact P1 button remains queued after release during CD",
          before["pending_action_edges"] == 0 and pending["pending_action_edges"] == expected_pending,
          {"expected": expected_pending, "before": before["pending_action_edges"], "pending": pending["pending_action_edges"]})
    check("pending_acknowledged", "neutral continuation acknowledges the queued button", after["pending_action_edges"] == 0)
    released = input_release_evidence(snaps)
    check("released", "native/private/SGL inputs are neutral; both peripheral serializations are present and unchanged",
          released["passed"], released)
    deltas = [{key: right["frame"][key] - left["frame"][key] for key in ("frames", "samples", "busy")}
              for left, right in zip(snaps, snaps[1:])]
    check("native_progress", "each link advances real native polling without losing samples",
          all(delta["frames"] > 0 and delta["samples"] == delta["frames"] and delta["busy"] == 0 for delta in deltas), deltas)
    check("no_errors", "input, frame, adapter, backup and report are active without recorded errors",
          all(s["error"] == s["native_input_error"] == s["frame"]["last_error"] == 0
              and item["backup_error"] == item["adapter_error"] == item["report"]["trap_slot"] == 0
              and item["native_input_words"][0] == 0x54494e31
              and item["native_input_words"][1] == item["native_input_words"][2] == s["frame"]["frames"]
              for item, s in zip(captures, snaps)))
    check("read_progress", "completed CD reads advance without resetting the workload",
          before["completed_reads"] <= pending["completed_reads"] < after["completed_reads"])
    spans = [{"name": name, "raw_start": lo, "raw_end_exclusive": hi,
              "sha256": digest(source[lo:hi]), "live_matches": [ram[lo:hi] == source[lo:hi] for ram in memories]}
             for name, lo, hi in SOURCE_SPANS]
    check("original_selector_code", "original confirmation, countdown and exit instructions remain intact",
          all(all(row["live_matches"]) for row in spans)
          and source[0x51b00:0x51b08].hex() == "060970c406099fd6"
          and source[0x51aec:0x51aee].hex() == "0e00", spans)
    grid_end = TEAM_GRID_OFFSET + TEAM_GRID_COLUMNS * TEAM_GRID_ROWS
    grid = source[TEAM_GRID_OFFSET:grid_end]
    cells = [i for i, value in enumerate(grid) if value == args.expect_team]
    cursor = [cells[0] % TEAM_GRID_COLUMNS, cells[0] // TEAM_GRID_COLUMNS] if len(cells) == 1 else None
    check("team_table", "expected cursor comes from the original intact team table",
          cursor is not None and source[0x519cc:0x519d0].hex() == "06075b3c"
          and all(ram[TEAM_GRID_OFFSET:grid_end] == grid and ram[0x519cc:0x519d0] == source[0x519cc:0x519d0]
                  for ram in memories), {"expected_team": args.expect_team, "expected_cursor": cursor})
    check("selector_binding", "the same original P1 selector task and saved frame remain bound",
          all(sel["entry"] == 0x060085e6 and sel["saved_sp"] == 0x060c77a8
              and sel["stack_low"] == 0x060c7400 and sel["frame"]["r14"] == 0x06076552
              and sel["frame"]["r9"] == 0x06005634 and sel["packed_status_count"] >> 16 == 0x80 for sel in selectors))
    check("unconfirmed_during_cd", "both loading checkpoints remain in the identical unconfirmed wait",
          all(sel["frame"]["pr"] == 0x06051bb8 and sel["frame"]["r11"] == 0xffffffff
              and sel["remaining_wait"] == 1 for sel in (old, held))
          and old["frame"] == held["frame"] and old["countdown"] == held["countdown"]
          and old["subcounter"] == held["subcounter"])
    confirms = args.button in ("A", "C")
    check("original_button_result", "original confirm mask accepts A/C while B leaves selection unconfirmed",
          (new["frame"]["pr"] == 0x06051c14 and new["frame"]["r11"] == 0
           and 0 < new["remaining_wait"] <= 60) if confirms else
          (new["frame"]["pr"] == 0x06051bb8 and new["frame"]["r11"] == 0xffffffff
           and new["remaining_wait"] == 1),
          {"button": args.button, "game_bit": BUTTONS[args.button]["game_bit"], "confirm_mask": 0x0e00,
           "confirmation_expected": confirms, "after_pr": new["frame"]["pr"], "after_r11": new["frame"]["r11"]})
    check("positive_timer", "positive source countdown excludes the original timeout path",
          0 < new["countdown"] <= held["countdown"] == old["countdown"] <= 10
          and all(0 <= sel["subcounter"] <= 61 for sel in selectors))
    timer_calls = 62 * (old["countdown"] - new["countdown"]) + new["subcounter"] - old["subcounter"]
    post_wait = 60 - new["remaining_wait"] if confirms else 0
    frame_delta = after["frame"]["frames"] - before["frame"]["frames"]
    unserviced = frame_delta - timer_calls - post_wait
    chronology = {"native_frame_delta": frame_delta, "timer_calls_reconstructed": timer_calls,
                  "postconfirmation_wait_frames_reconstructed": post_wait,
                  "frames_not_accounted_by_selector_timer_or_postwait": unserviced,
                  "loading_checkpoint_frame_delta": deltas[0]["frames"],
                  "kind": "conditional reconstruction; not a per-frame CD trace",
                  "condition": "same identified selector, frozen positive timer during loading, intact original timer/exit code and first postconfirmation wait (or unconfirmed B)"}
    check("blocked_interval", "native frames outnumber selector work across the observed loading interval",
          timer_calls > 0 and 0 <= post_wait < 60 and unserviced > 0
          and unserviced >= deltas[0]["frames"], chronology)
    check("ledger_and_selection", "team, cursor, selected player and credit ledger remain unchanged",
          all(s["p1_team"] == args.expect_team and s["selected_players"] == 1
              and s["native_credit_ledger"] == before["native_credit_ledger"] for s in snaps)
          and all(sel["cursor"] == cursor for sel in selectors))
    ledger = before["native_credit_ledger"]
    check("balanced_ledger", "the unchanged ledger still accounts for every accepted start",
          ledger["awarded"] >= sum(ledger["starts"])
          and ledger["credits"] == ledger["awarded"] - sum(ledger["starts"]))
    result = {"schema": 1, "passed": all(row["passed"] for row in checks), "checks": checks,
              "button": args.button, "expected_team": args.expect_team, "confirmation_expected": confirms,
              "manifest_sha256": file_sha(manifest_path), "kernel_sha256": digest(kernel),
              "disc_sha256": disc_sha, "epr_sha256": digest(source), "verifier_sha256": file_sha(Path(__file__)),
              "before": captures[0], "pending": captures[1], "after": captures[2], "chronology": chronology,
              "scope": "A real released P1 edge retained through CD and acknowledged afterward, with original team-selector outcome checked before timeout",
              "limits": ["B queue acknowledgement with an unchanged selector does not identify a football action or prove a B gameplay consumer.",
                         "Peripheral serialization equality is not a decoded physical-neutral verdict; neutrality is checked at the native/private/SGL layers.",
                         "The extra native frames are reconstructed under the stated selector conditions; they are not an instruction-level or per-frame CD trace.",
                         "The three captures prove this bounded sequence, not every scene transition, held-button duration, P2 or physical Saturn hardware.",
                         "Repeated equal presses may coalesce; no order or expiry policy beyond the next original snapshot is inferred.",
                         "Historical two-state unblocked-menu verification is unchanged."]}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("pending", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--button", choices=BUTTONS, required=True)
    parser.add_argument("--expect-team", type=lambda text: int(text, 0), choices=range(16), default=1)
    parser.add_argument("--boot", type=Path, default=HERE.parent)
    parser.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "button": args.button, "checks": len(result["checks"]),
                      "failed": [row["id"] for row in result["checks"] if not row["passed"]],
                      "chronology": result["chronology"], "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
