#!/usr/bin/env python3
"""Extended state-only execution of a frozen original-program CD; no movie is recorded."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import shutil
import signal
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
from run_headless import disc_inputs
sys.path.insert(0, str(ROOT / "native_cd_r03/tools"))
from capture_resume import identity, verify_resume, validate_injection


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resume_inputs(source, cue, bios, before):
    """Validate a frozen checkpoint without creating or changing output files."""
    source = source.resolve()
    prior_path = source / "run.json"
    prior = json.loads(prior_path.read_text())
    if not prior["inputs_unchanged_during_run"] or prior["exit_code"] != 0:
        raise ValueError("Source run did not finish with unchanged verified inputs")
    if prior.get("resume_requested") and not prior.get("resume_verified"):
        raise ValueError("Source requested a resume but did not verify continuity")
    if digest(cue) != prior["cue_sha256"] or digest(bios) != prior["bios_sha256"]:
        raise ValueError("CUE or BIOS differs from the source run")
    if identity(before) != identity(prior["input_images_before_run"]):
        raise ValueError("Disc image differs from the source run")
    source_home = source / "emulator_state"
    saves = list((source_home / "mcs").glob("*.mca"))
    if len(saves) != 1 or len(prior["autosaves"]) != 1:
        raise ValueError("Exactly one source autosave is required")
    saved = saves[0]
    if digest(saved) != prior["autosaves"][0]["sha256"]:
        raise ValueError("Source autosave does not match its recorded digest")
    if not saved.name.startswith(cue.stem + "."):
        raise ValueError("CUE basename must match the source autosave basename")
    if not (source_home / "mednafen.cfg").is_file():
        raise ValueError("Source Mednafen configuration is required for resume")
    files = []
    for name in ("mcs", "sav", "pgconfig"):
        folder = source_home / name
        if folder.exists():
            files.extend(path for path in folder.rglob("*") if path.is_file())
    files.extend(source_home / name for name in ("mednafen.cfg", "ss.cfg")
                 if (source_home / name).is_file())
    records = [dict(relative_path=str(path.relative_to(source_home)),
                    source_path=str(path), bytes=path.stat().st_size,
                    sha256=digest(path)) for path in sorted(files)]
    return dict(source_run=str(source), source_run_report_sha256=digest(prior_path),
                source_autosave_path=str(saved), source_autosave_sha256=digest(saved),
                copied_resume_files=records)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cue", type=Path)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--seconds", type=float, default=30)
    p.add_argument("--resume-run", type=Path,
                   help="Resume a verified copy of this earlier run; omit for a fresh boot")
    p.add_argument("--bios", type=Path, default=ROOT / "project_sources/02-mpr-17933-2-.bin")
    p.add_argument("--mednafen", type=Path, default=ROOT / "cd_environment/mednafen/AppDir/AppRun")
    p.add_argument("--input-preload", type=Path)
    p.add_argument("--input-script", type=Path)
    a = p.parse_args()
    if not 1 <= a.seconds <= 180:
        p.error("Use 1..180 seconds")
    if bool(a.input_preload) != bool(a.input_script):
        p.error("Provide both --input-preload and --input-script")
    cue, out, bios = a.cue.resolve(), a.out_dir.resolve(), a.bios.resolve()
    before, cue_hash, bios_hash = disc_inputs(cue), digest(cue), digest(bios)
    resume = None
    if a.resume_run:
        if out.exists():
            p.error("Use a new output directory for resume")
        try:
            resume = resume_inputs(a.resume_run, cue, bios, before)
        except (OSError, ValueError, KeyError, TypeError) as error:
            p.error(str(error))
    state = out / "emulator_state"
    state.mkdir(parents=True, exist_ok=False)
    if resume:
        for item in resume["copied_resume_files"]:
            destination = state / item["relative_path"]
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item["source_path"], destination)
            item["copied_path"] = str(destination)
            item["copied_sha256_before_run"] = digest(destination)
            if item["copied_sha256_before_run"] != item["sha256"]:
                p.error("Resume input changed while copying: " + item["relative_path"])
    command = [str(a.mednafen.resolve()), "-video.driver", "softfb", "-sound", "0", "-autosave", "1",
               "-ss.region_autodetect", "0", "-ss.region_default", "na", "-ss.bios_na_eu", str(bios),
               "-ss.cart", "none", str(cue)]
    env = dict(os.environ, MEDNAFEN_HOME=str(state), SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    injected = None
    if a.input_preload:
        preload = a.input_preload.resolve(strict=True)
        script = a.input_script.resolve(strict=True)
        copied_script = out / "input_schedule.txt"
        shutil.copy2(script, copied_script)
        injected = dict(preload=str(preload), preload_sha256=digest(preload),
                        script=str(copied_script), script_sha256=digest(copied_script),
                        log=str(out / "input_events.jsonl"),
                        launcher_env={"SHARUN_ALLOW_LD_PRELOAD": "1"},
                        mechanism="SDL keyboard events consumed by Mednafen's normal input path; no game RAM writes")
        env.update(SHARUN_ALLOW_LD_PRELOAD="1", LD_PRELOAD=str(preload),
                   TWC_SDL_EVENT_SCRIPT=str(copied_script),
                   TWC_SDL_EVENT_LOG=injected["log"])
    start = time.monotonic()
    reason = "exited"
    with (out / "mednafen.log").open("w") as log:
        process = subprocess.Popen(command, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = start + a.seconds
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, a.seconds)
                try:
                    process.wait(timeout=min(10.0, remaining))
                    break
                except subprocess.TimeoutExpired:
                    if time.monotonic() >= deadline:
                        raise
        except subprocess.TimeoutExpired:
            reason = f"SIGINT after {a.seconds:g} seconds"
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                reason += "; SIGTERM required"
                process.terminate()
                process.wait(timeout=5)
    after = disc_inputs(cue)
    saves = [dict(path=str(s), bytes=s.stat().st_size, sha256=digest(s)) for s in state.rglob("*.mca")]
    same = before == after and cue_hash == digest(cue) and bios_hash == digest(bios)
    result = dict(argv=command, wall_seconds=round(time.monotonic() - start, 3), exit_code=process.returncode,
                  end_reason=reason, cue_sha256=cue_hash, bios_sha256=bios_hash,
                  input_images_before_run=before, input_images_after_run=after,
                  inputs_unchanged_during_run=same, autosaves=saves,
                  capture_mode="Actual Mednafen machine-state capture, no video recorder",
                  scope="Emulator execution only. Independent state verification is a separate step. Sound disabled.")
    if injected:
        log_path = Path(injected["log"])
        injected["log_sha256"] = digest(log_path) if log_path.exists() else None
        injected["inputs_unchanged"] = (digest(Path(injected["preload"])) == injected["preload_sha256"]
                                        and digest(Path(injected["script"])) == injected["script_sha256"])
        validate_injection(injected)
        result["input_injection"] = injected
    if resume:
        result.update(resume)
        result.update(resume_requested=True, resume_verified=False,
                      capture_mode="Actual Mednafen state-only execution with a copied-state resume requested")
        for item in result["copied_resume_files"]:
            item["source_unchanged_after_run"] = digest(Path(item["source_path"])) == item["sha256"]
        result["original_autosave_unchanged"] = digest(Path(resume["source_autosave_path"])) == resume["source_autosave_sha256"]
        result["source_resume_files_unchanged"] = all(item["source_unchanged_after_run"]
                                                      for item in result["copied_resume_files"])
        result["source_run_report_unchanged"] = digest(Path(resume["source_run"]) / "run.json") == resume["source_run_report_sha256"]
        if process.returncode == 0 and len(saves) == 1:
            try:
                bound = math.ceil(a.seconds * 61)
                continuity = verify_resume(Path(resume["source_autosave_path"]),
                                           Path(saves[0]["path"]), cue.parent, bound)
                # This argument bounds a possible fresh boot; it is not a video measurement.
                continuity.pop("recorded_video_frames", None)
                continuity["state_only_fresh_boot_frame_bound"] = bound
                continuity["frame_bound_basis"] = "ceil(requested wall seconds * 61); conservative surrogate, no frames were recorded"
                result["resume_continuity"] = continuity
                result["resume_verified"] = (continuity["verified"]
                    and result["source_resume_files_unchanged"]
                    and result["source_run_report_unchanged"]
                    and result["original_autosave_unchanged"] and same)
                if result["resume_verified"]:
                    result["capture_mode"] = "Actual Mednafen state-only execution resumed from a verified copied checkpoint; not a fresh boot"
            except (OSError, ValueError, KeyError, struct.error) as error:
                result["resume_verification_error"] = str(error)
    (out / "run.json").write_text(json.dumps(result, indent=2) + "\n")
    summary = dict(report=str(out / "run.json"), exit_code=process.returncode,
                   autosaves=len(saves), inputs_unchanged=same)
    if resume:
        summary["resume_verified"] = result["resume_verified"]
    if injected:
        summary["input_events_verified"] = injected["validated"]
    print(json.dumps(summary))
    raise SystemExit(0 if process.returncode == 0 and saves and same
                     and (not resume or result["resume_verified"])
                     and (not injected or injected["validated"]) else 1)


if __name__ == "__main__":
    main()
