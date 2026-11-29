#!/usr/bin/env python3
"""Read-only audit of the frozen v8 build C match close and optional return branches.

No emulator is launched. The only persistent output is a NEW JSON file; the
existing integrity helper runs on temporary copies, never in a historical run.
Pass --followup-run repeatedly for a tree rooted at --after (order is immaterial).
The audited inputs are the exact build C and c_result3/c_return20 state identities.
"""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

BUILD_HASHES = {
    "game.bin": "b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15",
    "game.iso": "ada5acc862666be9c6802247cdd1a5507e41f17cdb0230a0595117b3f60cc4fa",
    "game.cue": "a963ecf449a707428122f1b2d06917b37334f1f523c2512b2da5b508b61424c8",
    "payload_manifest.json": "62077372abfa2c8a7ce800724bf529380bef4ff761c7c56927196d13f3635546",
    "build/kernel.bin": "c4a0d6be5d26bf3b0dee457ff011ae5b30b4122e7afa98d60547319aff162018",
}
EPR_SHA = "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c"
BIOS_SHA = "96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f"
BEFORE_SHA = "3b424fb037975ec35513b96e45783b663c03111033ab5c8481e14ad86f76e49d"
AFTER_SHA = "ce23199e801ef216cd7a41be688b250a7596d3eae031b9b1a47a65aa20eef89e"
AUDITED_SOURCES = {
    "native_cd_r03/original_boot/backup/twc_native_backup.c": "41d18bfb78ddc9df46896c70d8c335742a55866078b567b84ef73739e53ba2ab",
    "native_cd_r03/original_boot/input/twc_stv_clock.c": "c7793d6ec429798a0dc0923f404258b427e8e802af9b0c300e2182a28842499d",
    "native_cd_r03/original_boot/input/twc_stv_bridge.c": "300bdae392911eaa907a87d198033a2d577b06e0d5b79ca63564cc8ef21fe4c8",
}
CALL_SPANS = [
    (0x5D60, "d1806312430be420d37f430b0009", 0x20, "P1 close"),
    (0x5E74, "d13b6312430be421b7b90009", 0x21, "P2 close"),
    (0x6378, "d3136232420be401", 0x01, "session close"),
]
# These annotations come from a separate human review of these exact PNGs.
# Rerunning the script checks their identity; it does not perform image OCR.
VISUAL_REVIEWS = {
    "646436f9802e9ca5d556e70db84ae61c08f53996e0ce959e71da3904f7d07811": "CONTINUE? 5; no Credits caption visible",
    "8c6ebd8c2b09dcd228ece5dcce7bd04ed4e61479fb39cd8cfdb394e1e3d41ce9": "Title with PRESS START BUTTON; despite the provisional c_return_menu5 directory name, no New Game menu is displayed",
    "d7e2f1aa9526702dce10da5be5118e1dccf78056ba9ef87a7650c7bda85d9ebb": "Title with New Game / Options and A/Start Select, B Back; manual START reopened the menu",
    "f75f604966930403628fe26203e2054f7eaf4a0f5f3a8c96af790599b048e6c5": "Attract card TRADITION SYSTEM / EUROPE / PRESS START; no Credits caption visible",
}
REPORT_NAMES = ("magic version bytes phase error trap_slot trap_return_pc trap_call_pc "
                "trap_sr trap_sp trap_gbr trap_vbr trap_r4 trap_r5 trap_r6 trap_r7 "
                "trap_r0 trap_r1 trap_r2 trap_r3 original_entry reset_enabled reset_calls "
                "reset_result config634_enabled fs_init_calls fs_ready ordinary_reads "
                "protected_reads completed_reads log_sequence last_destination last_size "
                "last_lba last_fnv1a32 last_caller preserved_retail_before "
                "preserved_retail_before_original copied_program_fnv1a32 window_address "
                "window_bytes window_seed").split()
CONSOLE_NAMES = ("auto_open module_loads menu_opens new_games save_status save_writes "
                 "load_status last_action version scene_returns crt_applies reserved").split()


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Audit:
    def __init__(self):
        self.checks = []
        self.tracked = {}

    def read(self, path):
        path = Path(path).resolve()
        data = path.read_bytes()
        identity = {"path": str(path), "bytes": len(data), "sha256": sha(data)}
        if path in self.tracked and self.tracked[path] != identity:
            raise ValueError(f"Input changed while reading: {path}")
        self.tracked[path] = identity
        return data

    def check(self, name, passed, detail=None):
        self.checks.append({"name": name, "passed": bool(passed), "detail": detail})

    def unchanged(self):
        for path, identity in self.tracked.items():
            self.check("input unchanged: " + str(path), sha(path.read_bytes()) == identity["sha256"])


def be32(data, offset):
    return struct.unpack_from(">I", data, offset)[0]


def read_run(path, audit, symbols, load_state, memory_bytes, epr):
    receipt_bytes = audit.read(path / "run.json")
    receipt = json.loads(receipt_bytes)
    saves = sorted((path / "emulator_state").rglob("*.mca"))
    if len(saves) != 1:
        raise ValueError(f"Expected one MCA in {path}, found {len(saves)}")
    stored_bytes = audit.read(saves[0])
    stored, _, fields, _ = load_state(saves[0])
    _, ram = memory_bytes(fields, "WorkRAMH")
    label = path.name
    audit.check(label + ": parser received the tracked MCA", stored == stored_bytes)

    def block(symbol, count):
        start = symbols[symbol]["address"] - 0x06000000
        audit.check(label + ": ABI size " + symbol, symbols[symbol]["bytes"] == count)
        return ram[start:start + count]

    inp = struct.unpack(">22I", block("_twc_native_input_state", 88))
    frame = struct.unpack(">12I", block("_twc_native_frame_state", 48))
    backup = block("_twc_native_backup_state", 552)
    report = dict(zip(REPORT_NAMES, struct.unpack(">42I", block("_twc_kernel_report", 208)[:168])))
    cb = ram[0x9480:0x94C0]
    console = dict(zip(CONSOLE_NAMES, struct.unpack_from(">12I", cb, 16)))
    console.update(config=list(cb[4:12]), x=struct.unpack_from("b", cb, 12)[0],
                   y=struct.unpack_from("b", cb, 13)[0], screen=cb[14], requested_players=cb[15])
    stats = backup[512:544]
    stat_names = ["starts", "continues", "player_max", "player_min", "player_total", "session_total"]
    result = {
        "name": label, "path": str(path), "state_relative_path": str(saves[0].relative_to(path)),
        "state_sha256": sha(stored), "state_bytes": len(stored), "receipt_sha256": sha(receipt_bytes),
        "source_state_sha256": receipt.get("source_autosave_sha256"),
        "source_run_recorded": receipt.get("source_run"),
        "native_frames": frame[8], "clock_counter": frame[9], "clock_fraction": be32(ram, 0x3E58),
        "clock_gate": be32(ram, 0x3F00), "system_word": be32(ram, 0x3E98),
        "private_commits": frame[11], "frame_error": frame[10],
        "input": {"magic": f"{inp[0]:08x}", "poll_sequence": inp[1], "credited_sequence": inp[2],
                  "error": inp[3], "raw_ports": list(inp[4:10]), "coins": list(inp[10:12]),
                  "coins_processed": inp[12], "credits_awarded": inp[13], "starts": list(inp[14:16]),
                  "continues": list(inp[16:18]), "dropped_notifications": inp[18],
                  "credit_limit": inp[19], "credits": inp[20], "remainder": inp[21]},
        "window": {"credits": ram[0x3E40], "remainder": ram[0x3E41],
                   "eligibility": [ram[0x3E43], ram[0x3E47]], "stats_slot": ram[0x3D50],
                   "dirty": ram[0x3D53], "config": list(ram[0x3E9E:0x3EA6])},
        "timestamps": {"p1": be32(ram, 0x3F30), "p2": be32(ram, 0x3F34), "session": be32(ram, 0x3F40)},
        "stats_hex": stats.hex(), "stats": dict(zip(stat_names, [be32(stats, n) for n in [2, 6, 10, 14, 18, 22]])),
        "elapsed_total": be32(backup, 544), "backup_error": be32(backup, 548),
        "game_checksum_stored": be32(backup, 424),
        "game_checksum_computed": (0x1234 + sum(struct.unpack(">106I", backup[:424]))) & 0xFFFFFFFF,
        "game_duration_fields": [be32(backup, 16), be32(backup, 24)],
        "backup_sha256": sha(backup), "console": console, "scene": ram[0x792A5],
        "selected_players": struct.unpack_from(">H", ram, 0x97148)[0],
        "report": report, "receipt_continuity": receipt.get("resume_continuity"), "media": [],
    }
    audit.check(label + ": clean execution and unchanged inputs", receipt.get("exit_code") == 0 and receipt.get("inputs_unchanged_during_run") is True)
    audit.check(label + ": exact audited BIOS", receipt.get("bios_sha256") == BIOS_SHA)
    argv = receipt.get("argv", [])
    audit.check(label + ": no expansion cartridge", "-ss.cart" in argv and argv[argv.index("-ss.cart") + 1] == "none")
    audit.check(label + ": state matches receipt", len(receipt.get("autosaves", [])) == 1 and receipt["autosaves"][0]["sha256"] == sha(stored))
    for key in ["input_images_before_run", "input_images_after_run"]:
        images = receipt.get(key, [])
        for name in ["game.bin", "game.iso"]:
            matches = [item for item in images if Path(item["path"]).name == name]
            audit.check(label + ": exact C " + key + " " + name, len(matches) == 1 and matches[0]["sha256"] == BUILD_HASHES[name])
    audit.check(label + ": C cue", receipt.get("cue_sha256") == BUILD_HASHES["game.cue"])
    audit.check(label + ": native identities and no errors", inp[0] == 0x54494E31 and cb[:4] == b"TCC8" and console["version"] == 1 and
                all(v == 0 for v in [inp[3], frame[10], result["backup_error"], report["error"]]))
    audit.check(label + ": no coins, credits, continues or notification drops", all(v == 0 for v in [*inp[10:14], *inp[16:19], inp[20], inp[21], ram[0x3E40], ram[0x3E41]]))
    audit.check(label + ": one accepted P1 start and one New Game", list(inp[14:16]) == [1, 0] and console["new_games"] == 1)
    audit.check(label + ": no repeat boot or filesystem init", report["reset_calls"] == 1 and report["reset_result"] == 0 and report["fs_init_calls"] == 1)
    audit.check(label + ": original score checksum valid", result["game_checksum_stored"] == result["game_checksum_computed"])
    audit.check(label + ": custom configuration and CRT retained", console["config"] == result["window"]["config"] == [2, 2, 1, 1, 2, 2, 0, 0] and [console["x"], console["y"]] == [4, -3])
    audit.check(label + ": eligible without credits", result["window"]["eligibility"] == [2, 2])
    audit.check(label + ": original call spans retained", all(ram[off:off + len(bytes.fromhex(h))] == epr[off:off + len(bytes.fromhex(h))] == bytes.fromhex(h) for off, h, _, _ in CALL_SPANS))
    for pool in [0x5F64, 0x63C8]:
        audit.check(label + f": redirected timing pool {pool:08x}", be32(ram, pool) == 0x06003D88)
    audit.check(label + ": actual timing and clock dispatch targets", be32(ram, 0x3D88) == symbols["_full_timing_service"]["address"] and be32(ram, 0x3D40) == symbols["_native_clock_service"]["address"])
    for kind in ["frame", "mp4"]:
        item = receipt.get(kind)
        if item:
            local = path / Path(item["path"]).name
            data = audit.read(local)
            digest = sha(data)
            audit.check(label + ": media identity " + kind, digest == item["sha256"])
            result["media"].append({"kind": kind, "relative_path": local.name, "sha256": digest,
                                    "bytes": len(data), "human_visual_review": VISUAL_REVIEWS.get(digest)})
    injection = receipt.get("input_injection")
    result["input_injection"] = None
    if injection:
        schedule = audit.read(path / Path(injection["script"]).name)
        log = audit.read(path / Path(injection["log"]).name)
        events = [json.loads(line) for line in log.splitlines()]
        keys = [event for event in events if event.get("type") == "key_event"]
        audit.check(label + ": input provenance", sha(schedule) == injection["script_sha256"] and sha(log) == injection["log_sha256"] and
                    injection.get("inputs_unchanged") is True and injection.get("validated") is True and
                    bool(injection.get("validation")) and all(injection["validation"].values()))
        audit.check(label + ": one ordinary START press and release", schedule.decode().split() == ["100", "40", "1", "450", "40", "0"] and
                    [(e["scancode"], e["down"], e["push_result"]) for e in keys] == [(40, 1, 1), (40, 0, 1)])
        result["input_injection"] = {"schedule_sha256": sha(schedule), "log_sha256": sha(log),
                                      "mechanism": injection["mechanism"], "key_events": keys}
    return {"observation": result, "receipt": receipt, "path": path, "state_path": saves[0]}


def check_edge(parent, child, audit):
    p, c, receipt = parent["observation"], child["observation"], child["receipt"]
    label = p["name"] + " -> " + c["name"]
    audit.check(label + ": exact source-state hash", receipt.get("source_autosave_sha256") == p["state_sha256"])
    audit.check(label + ": receipt confirms resumed unchanged source", receipt.get("resume_requested") is True and receipt.get("resume_verified") is True and receipt.get("original_autosave_unchanged") is True)
    if "source_run_report_sha256" in receipt:
        audit.check(label + ": exact source receipt", receipt["source_run_report_sha256"] == p["receipt_sha256"] and receipt.get("source_run_report_unchanged") is True)
    if "copied_resume_files" in receipt:
        copies = receipt["copied_resume_files"]
        mca = [item for item in copies if item["relative_path"].endswith(".mca")]
        audit.check(label + ": copied MCA agrees with real parent", len(mca) == 1 and mca[0]["sha256"] == mca[0]["copied_sha256_before_run"] == p["state_sha256"])
        audit.check(label + ": all copied source files unchanged", receipt.get("source_resume_files_unchanged") is True and all(item["source_unchanged_after_run"] and item["sha256"] == item["copied_sha256_before_run"] for item in copies))
    cont = receipt.get("resume_continuity") or {}
    audit.check(label + ": receipt counters agree with raw states", cont.get("verified") is True and cont.get("source_native_frames") == p["native_frames"] and cont.get("final_native_frames") == c["native_frames"] and
                cont.get("source_completed_reads") == p["report"]["completed_reads"] and cont.get("final_completed_reads") == c["report"]["completed_reads"])
    df, dc = c["native_frames"] - p["native_frames"], c["clock_counter"] - p["clock_counter"]
    audit.check(label + ": bounded monotone frames and clock", 0 < df < 1000000 and 0 <= dc <= 3 * df and
                0 <= p["clock_counter"] < 0x80000000 and 0 <= c["clock_counter"] < 0x80000000 and c["report"]["completed_reads"] >= p["report"]["completed_reads"])
    frac, clock = p["clock_fraction"], p["clock_counter"]
    if 0 < df < 1000000:
        for _ in range(df):
            nxt = (frac + 0x55929FAD) & 0xFFFFFFFF
            if (~frac & nxt & 0x80000000) != 0:
                clock = min(clock + 3, 0xFFFFFFFF)
            frac = nxt
    audit.check(label + ": fractional clock consistent with each intervening frame", clock == c["clock_counter"] and frac == c["clock_fraction"] and p["clock_gate"] == c["clock_gate"] == 0)
    video_frames = cont.get("recorded_video_frames")
    if video_frames is not None:
        audit.check(label + ": recorded video frame count agrees", video_frames == df)
    return {"parent": p["name"], "child": c["name"], "parent_state_sha256": p["state_sha256"],
            "child_state_sha256": c["state_sha256"], "frames_delta": df, "clock_delta": dc,
            "recorded_video_frames": video_frames, "independent_video_frame_bound": video_frames is not None,
            "scope": "State hashes, receipt provenance and counter consistency; state-only host-time bounds are not independent frame evidence"}


def integrity_on_temporary_copy(run, repo, build, audit):
    with tempfile.TemporaryDirectory(prefix="twc_console_close_") as tmp:
        target = Path(tmp) / "capture"
        state_dir = target / "emulator_state" / "mcs"
        state_dir.mkdir(parents=True)
        shutil.copyfile(run["path"] / "run.json", target / "run.json")
        shutil.copyfile(run["state_path"], state_dir / run["state_path"].name)
        proc = subprocess.run([sys.executable, "-B", str(repo / "native_cd_r03/tools/inspect_original.py"), str(target), "--build-dir", str(build)],
                              capture_output=True, text=True, timeout=60, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        report_path = target / "independent_validation.json"
        result = json.loads(report_path.read_text()) if report_path.exists() else {}
        audit.check(run["path"].name + ": current integrity helper on TEMP", proc.returncode == 0 and result.get("passed") is True,
                    {"exit_code": proc.returncode, "stderr": proc.stderr[-2000:]})
        return {"name": run["path"].name, "exit_code": proc.returncode, "passed": result.get("passed", False),
                "state_sha256": result.get("state_sha256"), "checks": result.get("checks", []),
                "historical_run_written": False, "temporary_copy_removed": True}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--build-dir", type=Path, required=True)
    ap.add_argument("--before", type=Path, required=True)
    ap.add_argument("--after", type=Path, required=True)
    ap.add_argument("--followup-run", type=Path, action="append", default=[])
    ap.add_argument("--epr", type=Path)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    repo, build, before, after = [p.resolve() for p in [args.repo, args.build_dir, args.before, args.after]]
    followups = [p.resolve() for p in args.followup_run]
    output = args.output.resolve()
    if output.exists() or any(output.is_relative_to(p) for p in [build, before, after, *followups]):
        ap.error("--output must be a NEW file outside all input runs and the frozen build")
    epr_path = (args.epr or repo / "intake_r02/recovered/epr20819.24").resolve()
    audit = Audit()
    result = {"schema": "twc.console-v8.match-close.readonly.v1", "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "invocation": [sys.executable, *sys.argv], "emulator_launched": False, "physical_hardware_test": False,
              "build_directory": str(build), "epr_path": str(epr_path), "checks": audit.checks}
    try:
        sys.path.insert(0, str(repo / "cd_environment"))
        from read_state_memory import load_state, memory_bytes
        for name, expected in BUILD_HASHES.items():
            audit.check("frozen C identity: " + name, sha(audit.read(build / name)) == expected)
        manifest = json.loads(audit.read(build / "payload_manifest.json"))
        epr = audit.read(epr_path)
        audit.check("verified World Cup EPR identity", sha(epr) == EPR_SHA and manifest["source_epr_sha256"] == EPR_SHA)
        for path, expected in AUDITED_SOURCES.items():
            audit.check("audited timing source identity: " + path, sha(audit.read(repo / path)) == expected)
        for path in ["native_cd_r03/tools/inspect_original.py", "cd_environment/read_state_memory.py", "native_cd_r03/report_profile.py"]:
            audit.read(repo / path)
        audit.read(Path(__file__).resolve())
        audit.check("console and full timing profile", manifest["console_mode_enabled"] is True and manifest["timing_full_enabled"] is True and
                    manifest["timing_record_start_enabled"] is False and manifest["timing_full_supported_commands"] == [0, 1, 16, 17, 32, 33])
        spans = []
        for off, expected, command, meaning in CALL_SPANS:
            opcode = struct.unpack_from(">H", epr, off)[0]
            pool = ((off + 4) & ~3) + 4 * (opcode & 255)
            audit.check(meaning + ": exact EPR bytes", epr[off:off + len(bytes.fromhex(expected))].hex() == expected)
            audit.check(meaning + ": original 688 literal", be32(epr, pool) == 0x06000688)
            spans.append({"meaning": meaning, "command": command, "address": f"{off + 0x06000000:08x}",
                          "end_exclusive": f"{off + 0x06000000 + len(bytes.fromhex(expected)):08x}", "bytes": expected,
                          "pool_address": f"{pool + 0x06000000:08x}", "original_target_slot": "06000688", "live_target_slot": "06003d88"})
        result["original_call_spans"] = spans
        runs = [read_run(p, audit, manifest["kernel_symbols"], load_state, memory_bytes, epr) for p in [before, after, *followups]]
        b, a = [run["observation"] for run in runs[:2]]
        audit.check("exact closure baseline state", b["state_sha256"] == BEFORE_SHA)
        audit.check("exact post-close state", a["state_sha256"] == AFTER_SHA)
        edges = [check_edge(runs[0], runs[1], audit)]
        indexed = {run["observation"]["state_sha256"]: run for run in runs}
        audit.check("unique captures in this audit", len(indexed) == len(runs))
        for run in runs[2:]:
            child = run["observation"]
            parent = indexed.get(child["source_state_sha256"])
            if parent is None:
                audit.check(child["name"] + ": parent supplied", False)
                continue
            edges.append(check_edge(parent, run, audit))
            cursor, seen = child, set()
            while cursor["state_sha256"] != a["state_sha256"] and cursor["state_sha256"] not in seen:
                seen.add(cursor["state_sha256"])
                previous = indexed.get(cursor["source_state_sha256"])
                if previous is None:
                    break
                cursor = previous["observation"]
            audit.check(child["name"] + ": branch rooted at closed match", cursor["state_sha256"] == a["state_sha256"])
            audit.check(child["name"] + ": timings and backup unchanged after close", child["backup_sha256"] == a["backup_sha256"] and child["timestamps"] == a["timestamps"])
            audit.check(child["name"] + ": no second gameplay start or scene return", child["console"]["scene_returns"] == 1 and child["console"]["new_games"] == 1 and child["input"]["starts"] == [1, 0])
        audit.check("zero duration baseline and unchanged begin stamps", all(v == 0 for v in b["stats"].values()) and b["elapsed_total"] == 0 and b["timestamps"] == a["timestamps"] == {"p1": 1710, "p2": 0, "session": 1710})
        audit.check("exact bounded player and session close", a["stats"] == {"starts": 0, "continues": 0, "player_max": 19878, "player_min": 19878, "player_total": 19878, "session_total": 19881} and a["elapsed_total"] == 19881 and a["game_duration_fields"] == [19878, 19878])
        audit.check("original game returned once without automatic New Game", b["scene"] == 5 and a["scene"] == 0 and b["console"]["scene_returns"] == 0 and a["console"]["scene_returns"] == 1 and a["console"]["last_action"] == 6 and a["console"]["auto_open"] == 0)
        audit.check("no injected input during close", b["input_injection"] is None and a["input_injection"] is None)
        lower = b["clock_counter"] - b["timestamps"]["p1"]
        p1_close = a["timestamps"]["p1"] + a["stats"]["player_total"]
        session_close = a["timestamps"]["session"] + a["stats"]["session_total"]
        p2_candidate = a["timestamps"]["p2"] + a["stats"]["player_total"]
        audit.check("conditional inferred close clocks lie inside interval", b["clock_counter"] <= p1_close < session_close <= a["clock_counter"])
        audit.check("two positive closes with the unchanged stamp cannot fit", 0 < lower <= a["stats"]["player_total"] < 2 * lower and lower <= a["stats"]["session_total"] < 2 * lower)
        audit.check("unused P2 timestamp cannot explain player close in interval", p2_candidate < b["clock_counter"])
        result["closure_inference"] = {"status": "conditional inference, not an instruction or call trace", "clock_unit": "native BIOS-derived ticks; no conversion to seconds",
            "begin_timestamps": a["timestamps"], "interval": [b["clock_counter"], a["clock_counter"]],
            "p1_duration": a["stats"]["player_total"], "session_duration": a["stats"]["session_total"],
            "inferred_p1_close_clock": p1_close, "inferred_session_close_clock": session_close,
            "separation_ticks": session_close - p1_close, "minimum_positive_close_duration": lower,
            "two_close_lower_bound": 2 * lower, "unused_p2_candidate_clock": p2_candidate,
            "assumptions": ["Audited timing implementation, intact linked kernel and original caller bytes", "No hidden intervening reinitialization or begin timestamp rewrite followed by restoration; endpoints and native counters are consistent with this", "Small positive, monotone, non-overflow clock interval"],
            "interpretation": "Under these conditions, one P1 close and one session close explain the sole accumulated durations; exact clocks are reconstructed from begin plus duration, not logged calls",
            "statistics_start_count": "Zero is intentional because timing_record_start_enabled=false; the separate native-input accepted-start counter is [1,0]",
            "console_credit_equation": "All coin/credit values must be zero independently of accepted starts; no credits_awarded-minus-starts equation is used"}
        menu_returns, attract_returns, title_returns = [], [], []
        for run in runs[2:]:
            obs = run["observation"]
            cc = obs["console"]
            if obs["scene"] == 1 and cc["screen"] == 1:
                audit.check(obs["name"] + ": manual menu reopen preserves one New Game", obs["input_injection"] is not None and cc["module_loads"] == a["console"]["module_loads"] + 1 and cc["menu_opens"] == a["console"]["menu_opens"] + 1 and cc["last_action"] == 3)
                menu_returns.append(obs["name"])
            elif obs["scene"] == 3:
                audit.check(obs["name"] + ": automatic attract without gameplay restart", obs["input_injection"] is None and cc["screen"] == 0 and cc["module_loads"] == a["console"]["module_loads"] and cc["menu_opens"] == a["console"]["menu_opens"])
                attract_returns.append(obs["name"])
            elif obs["scene"] == 1 and cc["screen"] == 0:
                title_returns.append(obs["name"])
        result["return_branches"] = {"edges": edges, "title_states": title_returns, "manually_reopened_menu_states": menu_returns, "automatic_attract_states": attract_returns,
            "image_review_method": "Exact PNGs were separately viewed by the auditing agent; this script preserves the hash-linked annotations and does not infer visible content from scene IDs or directory names"}
        result["observations"] = [run["observation"] for run in runs]
        result["integrity_helper_results"] = [integrity_on_temporary_copy(run, repo, build, audit) for run in runs]
    except Exception as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc)}
        audit.check("audit completed without exception", False, result["error"])
    audit.unchanged()
    result["input_identity"] = list(audit.tracked.values())
    result["limitations"] = [
        "Read-only reinspection of existing emulator captures. No new Mednafen execution and no Saturn hardware test was performed by this audit.",
        "The elapsed-close inference is conditional; no instruction log or service-call log exists for this interval.",
        "State-only resume steps provide copied-state hashes and monotone-counter evidence. Their host-time frame bounds do not independently exclude a fresh boot; the report retains that limitation.",
        "Recorded video frames are checked only where available. The native fractional clock is not identical to the frame counter.",
        "The supplied chain begins at c_result3; its earlier parent receipt is recorded but earlier gameplay ancestry is outside this audit.",
        "This is the single-P1, unchanged configuration, small-clock build C case. It does not establish two-player or arbitrary long-session closure behavior.",
        "Current audited source hashes and the exact frozen linked kernel are checked separately; the frozen build directory itself does not contain a full C-source snapshot.",
        "Temporary helper outputs are removed. Historical receipts, states, media, source files and frozen build inputs are checked unchanged.",
    ]
    result["passed"] = all(item["passed"] for item in audit.checks)
    result["checks_total"] = len(audit.checks)
    result["failed_checks"] = [item["name"] for item in audit.checks if not item["passed"]]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "checks": result["checks_total"], "failed": result["failed_checks"], "output": str(output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
