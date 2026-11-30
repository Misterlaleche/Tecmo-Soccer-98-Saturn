#!/usr/bin/env python3
"""Capture a short real video from a verified copy of an earlier Mednafen state.

This is resumed execution, not a fresh boot. The source state is never modified.
Image and BIOS identities must match the source run before the emulator starts.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cd_environment"))
from run_headless import disc_inputs
from read_state_memory import load_state, memory_bytes


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def identity(records):
    return [(r["cue_type"], r["bytes"], r["sha256"])
            for r in records if "cue_type" in r]


def validate_injection(record):
    """A requested schedule is not evidence until its actual event log agrees."""
    try:
        expected = [tuple(map(int, line.split()))
                    for line in Path(record["script"]).read_text().splitlines()
                    if line.strip() and not line.lstrip().startswith("#")]
        entries = [json.loads(line) for line in Path(record["log"]).read_text().splitlines()
                   if line.strip()]
        starts = [x for x in entries if x.get("type") == "injector_started"]
        events = [x for x in entries if x.get("type") == "key_event"]
        ends = [x for x in entries if x.get("type") == "script_complete"]
        observed = [(x["scheduled_ms"], x["scancode"], x["down"]) for x in events]
        checks = {
            "one_injector_started": len(starts) == 1 and starts[0]["events"] == len(expected),
            "no_injector_errors": all(x.get("type") != "injector_error" for x in entries),
            "exact_schedule_submitted": bool(expected) and observed == expected,
            "ordered_successful_SDL_queue_events": all(
                x["index"] == i and x["push_result"] == 1
                and x["elapsed_ms"] >= x["scheduled_ms"] for i, x in enumerate(events)),
            "script_completed_with_keys_released": len(ends) == 1
                and ends[0].get("all_scheduled_keys_released") is True,
            "injector_and_script_unchanged": record["inputs_unchanged"],
        }
        record["validation"] = checks
        record["validated"] = all(checks.values())
    except (OSError, ValueError, KeyError, TypeError) as error:
        record["validated"] = False
        record["validation_error"] = str(error)
    record["validation_scope"] = "Requested host events entered SDL's queue; emulated game response requires separate state/video verification"


def verify_resume(source_state, result_state, build_dir, video_frames):
    """Check project-specific counter continuity, including a fresh-boot bound."""
    manifest = json.loads((build_dir / "payload_manifest.json").read_text())
    symbols = manifest["kernel_symbols"]
    memories = []
    for state_file in (source_state, result_state):
        _, _, fields, _ = load_state(state_file)
        _, high = memory_bytes(fields, "WorkRAMH")
        memories.append(high)
    report_offset = symbols["_twc_kernel_report"]["address"] - 0x06000000
    frame_offset = symbols["_twc_native_frame_state"]["address"] - 0x06000000
    reports = [struct.unpack_from(">42I", high, report_offset) for high in memories]
    frames = [struct.unpack_from(">12I", high, frame_offset) for high in memories]
    kernel = (build_dir / "build/kernel.bin").read_bytes()
    checks = {
        "new_autosave_replaced_the_copied_source": digest(source_state) != digest(result_state),
        "same_initialized_kernel_in_both_states": hashlib.sha256(kernel).hexdigest()
            == manifest["kernel_sha256"] and all(high[0xd00:0xd00 + len(kernel)] == kernel
                                                 for high in memories),
        "same_resident_report_identity": reports[0][:3] == reports[1][:3]
            and reports[0][0] == 0x54574b34,
        "retained_completed_read_baseline": reports[0][29] > 0
            and reports[1][29] >= reports[0][29],
        "native_frames_continue_consistently": (frames[1][8] >= frames[0][8]
            if reports[0][3] == 255 else frames[1][8] > frames[0][8]),
        "source_frame_count_exceeds_short_fresh_boot": frames[0][8] > video_frames + 120,
    }
    return dict(verified=all(checks.values()), checks=checks,
                source_native_frames=frames[0][8], final_native_frames=frames[1][8],
                source_completed_reads=reports[0][29], final_completed_reads=reports[1][29],
                recorded_video_frames=video_frames,
                scope="Continuation of this mature native-engine checkpoint, checked against a short fresh-boot counter bound")


def validate_output_directory(out, source):
    """Reject destinations that would modify or recursively copy the source."""
    out, source = out.resolve(), source.resolve()
    if out.exists() or out.is_relative_to(source):
        raise ValueError("Use a new output directory outside the source run")


def validate_resume_overrides(source_home):
    """Require standard filenames and reject overrides that can redirect writes.

    Mednafen loads module/game overrides after CLI settings. The primary
    mednafen.cfg is safe to override by argv; these later files are not.
    """
    protected = {"filesys.path_" + name for name in ("state", "sav", "savbackup", "pgconfig")}
    protected.update(("path_state", "path_sav"))
    filenames = {"filesys.fname_state": "%f.%M%X", "filesys.fname_sav": "%f.%M%x",
                 "filesys.fname_savbackup": "%f.%m%z%p.%x"}
    primary = source_home / "mednafen.cfg"
    candidates = [primary, source_home / "ss.cfg", *(source_home / "pgconfig").rglob("*.cfg")]
    for path in candidates:
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            words = line.split(None, 1)
            if not words:
                continue
            key, value = words[0], words[1] if len(words) > 1 else ""
            if key in filenames and value != filenames[key]:
                raise ValueError(f"Capture requires the standard filename template: {path}: {key}")
            if path != primary and key in protected:
                raise ValueError(f"Copied override can redirect capture files: {path}: {words[0]}")


def make_command(mednafen, bios, cue, movie, state):
    command = [str(mednafen), "-video.driver", "softfb", "-sound", "0",
               "-autosave", "1", "-ss.region_autodetect", "0", "-ss.region_default",
               "na", "-ss.bios_na_eu", str(bios), "-ss.cart", "none"]
    # A copied config can contain absolute paths from an earlier audio run.
    # Every writable state destination belongs to this new capture.
    for setting, folder in (("state", "mcs"), ("sav", "sav"),
                            ("savbackup", "b"), ("pgconfig", "pgconfig")):
        command += ["-filesys.path_" + setting, str(state / folder)]
    return command + ["-qtrecord.vcodec", "cscd", "-qtrecord", str(movie), str(cue)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_run", type=Path)
    p.add_argument("cue", type=Path)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--seconds", type=float, default=2)
    p.add_argument("--bios", type=Path,
                   default=ROOT / "project_sources/02-mpr-17933-2-.bin")
    p.add_argument("--mednafen", type=Path,
                   default=ROOT / "cd_environment/mednafen/AppDir/AppRun")
    p.add_argument("--input-preload", type=Path,
                   help="Audited SDL event injector shared library; requires --input-script")
    p.add_argument("--input-script", type=Path,
                   help="Explicit millisecond/scancode/down schedule; requires --input-preload")
    p.add_argument("--movie-dir", type=Path, default=Path("/tmp"),
                   help="Temporary raw movie filesystem; final compressed evidence stays in --out-dir")
    a = p.parse_args()
    # Long loading transitions need more than five seconds of actual video.
    # The independent native-counter age bound in verify_resume still rejects
    # every capture whose source is too young to prove continued execution.
    if not 1 <= a.seconds <= 30:
        p.error("Resumed captures must be between 1 and 30 seconds")
    if bool(a.input_preload) != bool(a.input_script):
        p.error("Provide both --input-preload and --input-script")
    source, cue, out, bios = (x.resolve() for x in
                              (a.source_run, a.cue, a.out_dir, a.bios))
    try:
        validate_output_directory(out, source)
        validate_resume_overrides(source / "emulator_state")
    except ValueError as error:
        p.error(str(error))
    prior = json.loads((source / "run.json").read_text())
    before = disc_inputs(cue)
    if not prior["inputs_unchanged_during_run"] or prior["exit_code"]:
        p.error("Source run did not finish with unchanged verified inputs")
    if digest(cue) != prior["cue_sha256"] or digest(bios) != prior["bios_sha256"]:
        p.error("CUE or BIOS differs from the source run")
    if identity(before) != identity(prior["input_images_before_run"]):
        p.error("Disc image differs from the source run")
    saves = list((source / "emulator_state" / "mcs").glob("*.mca"))
    if len(saves) != 1 or len(prior["autosaves"]) != 1:
        p.error("Exactly one source autosave is required")
    saved = saves[0]
    state_hash = digest(saved)
    if state_hash != prior["autosaves"][0]["sha256"]:
        p.error("Source autosave does not match its recorded digest")
    if not saved.name.startswith(cue.stem + "."):
        p.error("CUE basename must match the source autosave basename")
    state = out / "emulator_state"
    state.mkdir(parents=True)
    injected = None
    if a.input_preload:
        preload = a.input_preload.resolve(strict=True)
        script = a.input_script.resolve(strict=True)
        copied_script = out / "input_schedule.txt"
        shutil.copy2(script, copied_script)
        injected = dict(preload=str(preload), preload_sha256=digest(preload),
                        script=str(copied_script), script_sha256=digest(copied_script),
                        log=str(out / "input_events.jsonl"),
                        mechanism="SDL keyboard events consumed by Mednafen's normal input path; no game RAM writes")
    for name in ("mcs", "sav", "pgconfig"):
        old = source / "emulator_state" / name
        if old.exists():
            shutil.copytree(old, state / name)
    for name in ("mednafen.cfg", "ss.cfg"):
        old = source / "emulator_state" / name
        if old.exists():
            shutil.copy2(old, state / name)
    for folder in ("mcs", "sav", "b", "pgconfig"):
        (state / folder).mkdir(exist_ok=True)
    movie_folder = Path(tempfile.mkdtemp(prefix="twc_capture_", dir=a.movie_dir.resolve(strict=True)))
    movie, frame, clip = movie_folder / "capture.mov", out / "frame.png", out / "capture.mp4"
    command = make_command(a.mednafen.resolve(), bios, cue, movie, state)
    env = dict(os.environ, MEDNAFEN_HOME=str(state), SDL_VIDEODRIVER="dummy",
               SDL_AUDIODRIVER="dummy")
    if injected:
        env.update(LD_PRELOAD=injected["preload"],
                   SHARUN_ALLOW_LD_PRELOAD="1",
                   TWC_SDL_EVENT_SCRIPT=injected["script"],
                   TWC_SDL_EVENT_LOG=injected["log"])
        injected["launcher_env"] = {"SHARUN_ALLOW_LD_PRELOAD": "1"}
    start = time.monotonic()
    with (out / "mednafen.log").open("w") as log:
        process = subprocess.Popen(command, cwd=out, env=env, stdout=log,
                                   stderr=subprocess.STDOUT)
        try:
            process.wait(timeout=a.seconds)
        except subprocess.TimeoutExpired:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=5)
    report = dict(capture_mode="Actual Mednafen video with a copied-state resume requested",
                  resume_requested=True, resume_verified=False,
                  source_run=str(source), source_autosave_sha256=state_hash,
                  argv=command, wall_seconds=round(time.monotonic() - start, 3),
                  exit_code=process.returncode, cue_sha256=prior["cue_sha256"],
                  bios_sha256=prior["bios_sha256"], input_images_before_run=before,
                  input_images_after_run=disc_inputs(cue),
                  original_autosave_unchanged=digest(saved) == state_hash,
                  input_injection=injected,
                  limitations="Emulator only; sound disabled; resumed execution")
    if injected:
        log_path = Path(injected["log"])
        injected["log_sha256"] = digest(log_path) if log_path.exists() else None
        injected["inputs_unchanged"] = (digest(Path(injected["preload"])) == injected["preload_sha256"]
                                        and digest(Path(injected["script"])) == injected["script_sha256"])
        validate_injection(injected)
    report["inputs_unchanged_during_run"] = (before == report["input_images_after_run"]
                                            and digest(cue) == prior["cue_sha256"]
                                            and digest(bios) == prior["bios_sha256"])
    report["autosaves"] = [dict(path=str(s), bytes=s.stat().st_size, sha256=digest(s))
                            for s in state.rglob("*.mca")]
    # Preserve execution evidence before conversion, which can fail separately.
    report["capture_finalized"] = False
    (out / "run.json").write_text(json.dumps(report, indent=2) + "\n")
    if process.returncode == 0 and movie.exists():
        report["source_movie"] = dict(path=str(movie), bytes=movie.stat().st_size,
                                      sha256=digest(movie), retained=True)
        try:
            probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                "format=duration:stream=codec_name,width,height,nb_frames",
                                "-of", "json", str(movie)], capture_output=True,
                               text=True, check=True)
            report["video_metadata"] = json.loads(probe.stdout)
            subprocess.run(["ffmpeg", "-v", "error", "-threads", "1", "-filter_threads", "1", "-sseof", "-0.1", "-i", str(movie),
                        "-frames:v", "1", "-vf", "scale=640:480:flags=neighbor",
                        "-y", str(frame)], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-threads", "1", "-filter_threads", "1", "-i", str(movie),
                        "-vf", "scale=640:480:flags=neighbor", "-c:v", "libx264",
                        "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p", "-threads", "1",
                        "-an", "-movflags", "+faststart", "-y", str(clip)], check=True)
            report["frame"] = dict(path=str(frame), sha256=digest(frame))
            report["mp4"] = dict(path=str(clip), bytes=clip.stat().st_size, sha256=digest(clip))
            movie.unlink()
            movie_folder.rmdir()
            report["source_movie"]["retained"] = False
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            report["capture_conversion_error"] = str(error)
    frame_ready = frame.is_file() and frame.stat().st_size > 0
    if frame_ready and len(report["autosaves"]) == 1:
        try:
            count = int(report["video_metadata"]["streams"][0]["nb_frames"])
            continuity = verify_resume(saved, Path(report["autosaves"][0]["path"]), cue.parent, count)
            report["resume_continuity"] = continuity
            report["resume_verified"] = continuity["verified"]
            if report["resume_verified"]:
                report["capture_mode"] = "Actual Mednafen video resumed from a verified copied checkpoint; not a fresh boot"
        except (OSError, ValueError, KeyError, struct.error) as error:
            report["resume_verification_error"] = str(error)
    report["capture_finalized"] = True
    (out / "run.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(dict(report=str(out / "run.json"), exit_code=process.returncode,
                          frame=str(frame) if frame_ready else None)))
    raise SystemExit(0 if process.returncode == 0 and frame_ready
                     and "capture_conversion_error" not in report
                     and report["inputs_unchanged_during_run"]
                     and report["original_autosave_unchanged"]
                     and report["resume_verified"]
                     and (not injected or injected["validated"]) else 1)


if __name__ == "__main__":
    main()
