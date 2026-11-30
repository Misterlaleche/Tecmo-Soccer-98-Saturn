#!/usr/bin/env python3
"""Boot a supplied Saturn diagnostic CUE with Mednafen and capture real output.

Creates an isolated emulator state directory, records video, interrupts cleanly,
then extracts a frame and a compact MP4. No desktop/display settings are changed.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
import time

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def disc_inputs(cue):
    records = []
    for match in re.finditer(r'^\s*FILE\s+(?:"([^"]+)"|(\S+))\s+(\S+)', cue.read_text(), re.MULTILINE | re.IGNORECASE):
        path = (cue.parent / (match.group(1) or match.group(2))).resolve()
        records.append({"path": str(path), "role": "CUE-referenced emulator input", "cue_type": match.group(3),
                        "bytes": path.stat().st_size, "sha256": digest(path)})
    if not records:
        raise ValueError("CUE contains no readable FILE records")
    iso = cue.with_suffix(".iso")
    if iso.exists():
        records.append({"path": str(iso), "role": "Corresponding ISO for analysis; emulator reads the CUE-referenced image",
                        "bytes": iso.stat().st_size, "sha256": digest(iso)})
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cue", type=Path)
    parser.add_argument("--bios", type=Path, default=ROOT.parent / "project_sources/02-mpr-17933-2-.bin")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=15.0)
    parser.add_argument("--mednafen", type=Path, default=ROOT / "mednafen/squashfs-root/AppRun")
    parser.add_argument("--keep-movie", action="store_true")
    args = parser.parse_args()
    cue, bios, out = args.cue.resolve(), args.bios.resolve(), args.out_dir.resolve()
    input_images_before = disc_inputs(cue)
    cue_hash_before, bios_hash_before = digest(cue), digest(bios)
    if not 1 <= args.seconds <= 60:
        raise SystemExit("Choose a capture between 1 and 60 seconds")
    state = out / "emulator_state"
    if state.exists():
        raise SystemExit("Use a fresh output directory; existing autosave state would change the boot")
    state.mkdir(parents=True)
    movie_folder = Path("/tmp/tecmo-v92-cold-movies")
    movie_folder.mkdir(exist_ok=True)
    movie = movie_folder / (out.name + ".mov")
    if movie.exists():
        raise SystemExit("Refusing to replace raw capture: " + str(movie))
    frame, mp4, log = out / "frame.png", out / "capture.mp4", out / "mednafen.log"
    env = os.environ.copy()
    overrides = {"MEDNAFEN_HOME": str(state), "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy"}
    env.update(overrides)
    command = [str(args.mednafen.resolve()), "-video.driver", "softfb", "-sound", "0", "-autosave", "1",
               "-ss.region_autodetect", "0", "-ss.region_default", "na", "-ss.bios_na_eu", str(bios),
               "-ss.cart", "none", "-qtrecord", str(movie), str(cue)]
    began, reason = time.monotonic(), "exited"
    with log.open("w") as f:
        process = subprocess.Popen(command, cwd=out, env=env, stdout=f, stderr=subprocess.STDOUT)
        try:
            process.wait(timeout=args.seconds)
        except subprocess.TimeoutExpired:
            reason = f"SIGINT after {args.seconds:g} seconds"
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                reason += "; SIGTERM needed"
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    reason += "; SIGKILL needed"
                    process.kill()
                    process.wait()
    input_images_after = disc_inputs(cue)
    inputs_unchanged = input_images_before == input_images_after and cue_hash_before == digest(cue) and bios_hash_before == digest(bios)
    report = {"argv": command, "env_overrides": overrides, "cue": str(cue), "cue_sha256": cue_hash_before,
              "bios_sha256": bios_hash_before, "input_images_before_run": input_images_before,
              "input_images_after_run": input_images_after, "inputs_unchanged_during_run": inputs_unchanged,
              "exit_code": process.returncode, "end_reason": reason,
              "wall_seconds": round(time.monotonic() - began, 3), "log": str(log),
              "capture_mode": "Actual Mednafen software-framebuffer video; display normalized to 640x480 for inspection",
              "emulator_limitations": "Emulation evidence, not a real Saturn/MODE hardware test; sound disabled; default data-only CPU cache emulation"}
    result = out / "run.json"
    if movie.exists():
        report["source_movie"] = {"bytes": movie.stat().st_size, "sha256": digest(movie), "retained": args.keep_movie}
        try:
            probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                    "format=duration:stream=codec_name,width,height,avg_frame_rate,nb_frames", "-of", "json", str(movie)],
                                   capture_output=True, text=True, check=True)
            report["video_metadata"] = json.loads(probe.stdout)
            subprocess.run(["ffmpeg", "-v", "error", "-sseof", "-1", "-i", str(movie), "-frames:v", "1",
                            "-vf", "scale=640:480:flags=neighbor", "-y", str(frame)], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(movie), "-vf", "scale=640:480:flags=neighbor",
                            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p", "-an",
                            "-movflags", "+faststart", "-y", str(mp4)], check=True)
            report["frame"] = {"path": str(frame), "width": 640, "height": 480, "sha256": digest(frame)}
            report["mp4"] = {"path": str(mp4), "bytes": mp4.stat().st_size, "sha256": digest(mp4)}
            frames_probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames", "-show_entries",
                "frame=pts_time,best_effort_timestamp_time,width,height,interlaced_frame,top_field_first", "-of", "json", str(movie)],
                capture_output=True, text=True, check=True)
            raw_metadata = json.loads(frames_probe.stdout)
            raw_metadata.update(source_movie_sha256=report["source_movie"]["sha256"],
                scope="Software qtrecord raster timing/geometry before MP4 normalization. Not physical Saturn sync or native field timing.")
            (out / "raw_frame_metadata.json").write_text(json.dumps(raw_metadata, indent=2) + "\n")
            if not args.keep_movie:
                movie.unlink()
        except subprocess.CalledProcessError as error:
            report["capture_conversion_error"] = str(error)
    report["autosaves"] = [{"path": str(p), "bytes": p.stat().st_size, "sha256": digest(p)} for p in state.rglob("*.mca")]
    result.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"report": str(result), "exit_code": process.returncode,
                      "frame": str(frame) if frame.exists() else None, "autosaves": len(report["autosaves"])}))
    raise SystemExit(0 if process.returncode == 0 and frame.exists() and report["autosaves"] and inputs_unchanged else 1)


if __name__ == "__main__":
    main()
