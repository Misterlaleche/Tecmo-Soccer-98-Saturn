#!/usr/bin/env python3
"""Verify original team confirmation before its timeout, from two actual states.

This reads captures and source bytes. It never launches an emulator, injects
events, or changes emulated memory. An expired countdown deliberately fails.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import sys
_bootstrap = argparse.ArgumentParser(add_help=False)
_bootstrap.add_argument("--repo", type=Path, required=True)
_bootstrap_args, _ = _bootstrap.parse_known_args()
sys.path.insert(0, str(_bootstrap_args.repo / "native_cd_r03/boot_analysis/input_injection"))
sys.path.insert(0, str(_bootstrap_args.repo / "cd_environment"))
from inspect_input_path import ROOT, snapshot
from read_state_memory import load_state, memory_bytes

EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
BLOCK_SHA = "bde8278aa80f071f0d572484c2f9c42d78a43f55bbb87490db6db44714004b0a"
TEAM_GRID_OFFSET = 0x75b3c
TEAM_GRID_COLUMNS = 6
TEAM_GRID_ROWS = 3
SOURCE_SPANS = (("confirm_input", 0x51a0c, 0x51a40),
                ("timer_predicate", 0x51a4e, 0x51ab8),
                ("wait_exit_and_first_postconfirm_yield", 0x51bb4, 0x51c14),
                ("timer_and_confirm_literals", 0x51aec, 0x51b08))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def selector_state(run_dir):
    files = list((run_dir / "emulator_state").rglob("*.mca"))
    if len(files) != 1:
        raise ValueError("Exactly one actual state is required")
    _, _, fields, _ = load_state(files[0])
    _, ram = memory_bytes(fields, "WorkRAMH")
    packed, sp, entry, low = struct.unpack_from(">4I", ram, 0x78058)
    offset = sp - 0x06000000
    if not 0 <= offset <= len(ram) - 40:
        raise ValueError("Task2 saved frame is outside high RAM")
    frame = dict(zip(("pr", "r14", "r13", "r12", "r11", "r10", "r9", "r8"),
                     struct.unpack_from(">8I", ram, offset)))
    return {"task2_address": 0x06078058, "packed_status_count": packed,
            "remaining_wait": packed & 0xffff, "saved_sp": sp,
            "entry": entry, "stack_low": low, "frame": frame,
            "cursor": list(ram[offset + 32:offset + 34]),
            "countdown_address": 0x060970c4,
            "countdown": int.from_bytes(ram[0x970c4:0x970c6], "big"),
            "subcounter_address": 0x06099fd6,
            "subcounter": int.from_bytes(ram[0x99fd6:0x99fd8], "big")}, ram


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--boot", type=Path, default=ROOT / "native_cd_r03/original_boot")
    parser.add_argument("--epr", type=Path, default=ROOT / "intake_r02/recovered/epr20819.24")
    parser.add_argument("--player", type=int, choices=(1, 2), default=1,
                        help="Original player selector; default1 preserves the historical P1 check")
    parser.add_argument("--expect-team", type=lambda value: int(value, 0), choices=range(16), default=1,
                        help="Expected original team index; default1 preserves the historical Japan check")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    player_index = args.player - 1
    team_key = "p%d_team" % args.player
    team_address = 0x06076552 + 2 * player_index
    wait_return = 0x06051bb8 if args.player == 1 else 0x06051d30
    confirmed_return = 0x06051c14 if args.player == 1 else 0x06051d8c
    host_a = 89 if args.player == 1 else 106
    source_spans = list(SOURCE_SPANS)
    if args.player == 2:
        source_spans[0] = ("p2_shared_input_helper", 0x518b8, 0x51a40)
        source_spans[2] = ("p2_wait_exit_and_first_postconfirm_yield", 0x51d2c, 0x51d8c)
        source_spans.append(("p2_team_literal", 0x51c80, 0x51c84))
    manifest_path = args.boot / "payload_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    kernel = (args.boot / "build/kernel.bin").read_bytes()
    source = args.epr.read_bytes()
    before, after = [snapshot(run, manifest, kernel) for run in (args.before, args.after)]
    old, old_ram = selector_state(args.before)
    new, new_ram = selector_state(args.after)
    grid_end = TEAM_GRID_OFFSET + TEAM_GRID_COLUMNS * TEAM_GRID_ROWS
    team_grid = source[TEAM_GRID_OFFSET:grid_end]
    matching_cells = [i for i, team in enumerate(team_grid) if team == args.expect_team]
    expected_cursor = ([matching_cells[0] % TEAM_GRID_COLUMNS, matching_cells[0] // TEAM_GRID_COLUMNS]
                       if len(matching_cells) == 1 else None)
    spans = [{"name": name, "raw_start": lo, "raw_end_exclusive": hi,
              "sha256": digest(source[lo:hi]),
              "before_matches_source": old_ram[lo:hi] == source[lo:hi],
              "after_matches_source": new_ram[lo:hi] == source[lo:hi]}
             for name, lo, hi in source_spans]
    checks = []

    def check(name, result):
        checks.append({"name": name, "passed": bool(result)})

    check("verified supplied EPR is the source", digest(source) == EPR_SHA)
    check("original selector initialization sets the audited20-count limit",
          source[0x521d6:0x521d8].hex() == "e314"
          and source[0x5227c:0x52280].hex() == "060970c4")
    check("live confirmation, timer and exit instructions match original source in both states",
          all(x["before_matches_source"] and x["after_matches_source"] for x in spans))
    check("source literals identify the countdown, subcounter and original confirm mask",
          source[0x51b00:0x51b08].hex() == "060970c406099fd6"
          and source[0x51aec:0x51aee].hex() == "0e00")
    if args.player == 2:
        check("original P2 branch selects player1 index and the second team word",
              source[0x51c80:0x51c84].hex() == "06076554"
              and source[0x51d48:0x51d4c].hex() == "bdb6e401")
        configs = []
        for run in (args.before, args.after):
            values = {}
            for line in (run / "emulator_state/mednafen.cfg").read_text().splitlines():
                key, _, value = line.partition(" ")
                values[key] = value
            configs.append(values)
        check("both captured configurations bind P2 A to the verified independent key",
              all(cfg.get("ss.input.port2") == "gamepad"
                  and cfg.get("ss.input.port2.gamepad.a") == "keyboard 0x0 106"
                  and cfg.get("ss.input.sport1.multitap") == cfg.get("ss.input.sport2.multitap") == "0"
                  for cfg in configs))
    check("expected cursor derives from the intact original6x3 team table in both states",
          len(team_grid) == TEAM_GRID_COLUMNS * TEAM_GRID_ROWS and expected_cursor is not None
          and source[0x519cc:0x519d0].hex() == "06075b3c"
          and old_ram[0x519cc:0x519d0] == new_ram[0x519cc:0x519d0] == source[0x519cc:0x519d0]
          and old_ram[TEAM_GRID_OFFSET:grid_end] == new_ram[TEAM_GRID_OFFSET:grid_end] == team_grid)
    check("both actual states match their capture receipts",
          all(x["receipt"]["state_hash_in_receipt"] for x in (before, after)))
    check("after is a verified direct resume of the actual baseline",
          after["receipt"]["resume_requested"] and after["receipt"]["resume_verified"]
          and after["receipt"]["source_autosave_sha256"] == before["actual_mca_sha256"])
    check("same unchanged disc was used and both emulators exited cleanly",
          before["receipt"]["executed_disc_sha256"] == after["receipt"]["executed_disc_sha256"]
          and all(x["receipt"]["exit_code"] == 0
                  and x["receipt"]["inputs_unchanged_during_run"] for x in (before, after)))
    check("live resident and reviewed VBlank block match in both states",
          all(x["frozen_resident_matches"] and x["vblank_input_block_sha256"] == BLOCK_SHA
              for x in (before, after)))
    events = after["events"]
    check("a complete A-only press/release reached the real SDL path",
          after["receipt"]["input_injection_validated"] and events.get("script_complete")
          and not events.get("injector_error") and not events.get("held_scancodes_at_log_end")
          and [(e["scancode"], e["down"], e["push_result"]) for e in events.get("events", [])]
          == [(host_a, 1, 1), (host_a, 0, 1)])
    delta = {key: after["frame"][key] - before["frame"][key]
             for key in ("frames", "samples", "busy")}
    check("normal native samples progressed on every added frame with no input error",
          delta["frames"] > 0 and delta["samples"] == delta["frames"] and delta["busy"] == 0
          and all(x["native_input_error"] == x["frame"]["last_error"] == x["error"] == 0
                  for x in (before, after)))
    check("same original task and frame remain bound to P%d team selection" % args.player,
          all(x["entry"] == 0x060085e6 and x["saved_sp"] == 0x060c77a8
              and x["stack_low"] == 0x060c7400 and x["frame"]["r14"] == team_address
              and x["frame"]["r9"] == 0x06005634 for x in (old, new)))
    check("task advanced from unconfirmed wait to the original first postconfirmation wait",
          old["frame"]["pr"] == wait_return and old["frame"]["r11"] == 0xffffffff
          and new["frame"]["pr"] == confirmed_return and new["frame"]["r11"] == 0
          and 0 < new["remaining_wait"] <= 60)
    check("countdown remains positive, excluding the original timeout return",
          0 < new["countdown"] <= old["countdown"] <= 20
          and old["subcounter"] <= 61 and new["subcounter"] <= 61)
    minimum_calls = ((62 - old["subcounter"]) + 62 * (old["countdown"] - 1)
                     if old["countdown"] > 0 and old["subcounter"] <= 61 else 0)
    timer_calls = 62 * (old["countdown"] - new["countdown"]) + new["subcounter"] - old["subcounter"]
    postconfirm_frames = 60 - new["remaining_wait"]
    check("observed interval is too short for timeout from the captured baseline",
          0 < delta["frames"] < minimum_calls)
    check("timer progress plus original postconfirmation wait equals actual frame progress",
          old["remaining_wait"] == 1 and timer_calls > 0
          and 0 <= postconfirm_frames < 60 and timer_calls + postconfirm_frames == delta["frames"])
    check("selected team, cursor, player and credit ledger stayed consistent",
          before[team_key] == after[team_key] == args.expect_team
          and old["cursor"] == new["cursor"] == expected_cursor
          and before["native_credit_ledger"] == after["native_credit_ledger"]
          and before["selected_players"] == after["selected_players"] == (1 << player_index))
    check("actual peripheral, native and SGL samples returned to released state",
          after["frame"]["raw_p%d" % args.player] == 0xffff
          and after["physical_gamepad_serialization"]["port%d" % player_index]
              == before["physical_gamepad_serialization"]["port%d" % player_index]
          and after["sgl_players"][player_index]["current_active_low"] == 0xffff)
    result = {"schema": 3, "passed": all(x["passed"] for x in checks), "checks": checks,
              "derived_from_original_verifier_sha256": "ae4a0e4d6a3f9ea015d9ba71ec0289455262f885efc19c5833cbfffdeef5f51d",
              "profile_extension": "Only the historical upper countdown bound10 is extended to the original program initializer20; the initializer is now explicitly checked. Repo location is a required CLI argument.",
              "player": args.player, "host_a_scancode": host_a,
              "expected_team": args.expect_team, "expected_cursor": expected_cursor,
              "scope": "Actual original-game team confirmation by A before timeout, inferred from source-verified control flow, real input and capture continuity",
              "before": before, "after": after, "selector_before": old, "selector_after": new,
              "frame_delta": delta, "chronology": {"timer_calls_observed": timer_calls,
                  "minimum_timer_calls_to_timeout_from_baseline": minimum_calls,
                  "postconfirmation_wait_length": 60,
                  "postconfirmation_frames_elapsed": postconfirm_frames,
                  "observed_total_frames": delta["frames"]},
              "source": {"epr_sha256": digest(source), "runtime_base": 0x06000000,
                  "spans": spans,
                  "team_grid": {"raw_start": TEAM_GRID_OFFSET, "raw_end_exclusive": grid_end,
                      "runtime_address": 0x06000000 + TEAM_GRID_OFFSET,
                      "columns": TEAM_GRID_COLUMNS, "rows": TEAM_GRID_ROWS,
                      "bytes_hex": team_grid.hex(), "sha256": digest(team_grid),
                      "expected_team_cells": matching_cells,
                      "index_contract": "Original519de..519ee addresses table[row*6+column]; ff cells are skipped by5196e..519d6."},
                  "timer_contract": "At051a4e, return0 only if970c4 already0 or decrement reaches0; otherwise return-1.99fd6 is incremented but its old unsigned value is tested>60, giving62 calls per decrement from0.",
                  "confirmation_contract": "At051a12, the selected player's pressed word masked0e00 yields return0 for a fresh accepted action; the caller storesR11 and leaves the wait. Native A maps0400. Only timer return0 or this action result supplies the observed exit.",
                  "player_selection": {"index": player_index, "team_address": team_address,
                      "game_pressed_address": 0x06077f6c + 2 * player_index,
                      "unconfirmed_return": wait_return, "first_postconfirmation_return": confirmed_return}},
              "verifier_sha256": digest(Path(__file__).read_bytes()),
              "manifest_sha256": digest(manifest_path.read_bytes()),
              "limits": ["Acceptance is established by the combined source and before/after evidence; this is not an instruction-by-instruction execution trace.",
                         "The expired countdown case is deliberately rejected, even if A was also queued near timeout.",
                         "This proves one original team confirmation. It does not claim a completed match or physical Saturn validation.",
                         "No emulator execution, input injection, image modification or emulated-memory write is performed."]}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(checks),
                      "expected_team": args.expect_team, "expected_cursor": expected_cursor,
                      "chronology": result["chronology"],
                      "failed": [x["name"] for x in checks if not x["passed"]],
                      "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
