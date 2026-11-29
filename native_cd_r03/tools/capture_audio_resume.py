#!/usr/bin/env python3
"""Record PCM from a short verified continuation, without changing its source.

The WAV is retained. A temporary real MOV provides the recorded-frame count for
the existing continuation check; it is removed only after successful analysis
unless --keep-movie is set. Silence is a valid recording result, not proof that
music or sound effects work. This utility does not inject controller input.
"""
import argparse
from array import array
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import wave

import capture_resume as base

ROOT = base.ROOT
RATE = 44100


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_run", type=Path)
    parser.add_argument("cue", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=2)
    parser.add_argument("--bios", type=Path,
                        default=ROOT / "project_sources/02-mpr-17933-2-.bin")
    parser.add_argument("--mednafen", type=Path,
                        default=ROOT / "cd_environment/mednafen/AppDir/AppRun")
    parser.add_argument("--movie-dir", type=Path, default=Path("/tmp"))
    parser.add_argument("--keep-movie", action="store_true")
    args = parser.parse_args(argv)
    if not math.isfinite(args.seconds) or not 1 <= args.seconds <= 5:
        parser.error("Audio continuations must be between 1 and 5 seconds")
    return args


def make_command(mednafen, bios, cue, wav_path, movie):
    state = wav_path.parent / "emulator_state"
    return [str(mednafen), "-video.driver", "softfb", "-sound", "1",
            "-sound.driver", "sdl", "-sound.device", "default",
            "-sound.rate", str(RATE), "-sound.volume", "100", "-ss.forcemono", "0",
            "-autosave", "1", "-ss.region_autodetect", "0", "-ss.region_default", "na",
            "-ss.bios_na_eu", str(bios), "-ss.cart", "none",
            "-filesys.path_state", str(state / "mcs"),
            "-filesys.path_sav", str(state / "sav"),
            "-filesys.path_savbackup", str(state / "b"),
            "-filesys.path_pgconfig", str(state / "pgconfig"),
            "-soundrecord", str(wav_path), "-qtrecord.vcodec", "cscd",
            "-qtrecord", str(movie), str(cue)]


def inspect_wav(path, *, max_pcm_bytes=16 * 1024 * 1024):
    """Read actual PCM; no signal synthesis, normalization or audio repair."""
    with wave.open(str(path), "rb") as reader:
        channels, width, rate, frames, compression, _ = reader.getparams()
        if (channels, width, rate, compression) != (2, 2, RATE, "NONE"):
            raise ValueError(f"Expected PCM16 stereo at {RATE} Hz; got {reader.getparams()}")
        expected_bytes = frames * channels * width
        if frames <= 0 or expected_bytes > max_pcm_bytes:
            raise ValueError("PCM sample count is empty or exceeds the capture bound")
        pcm = reader.readframes(frames)
        if len(pcm) != expected_bytes:
            raise ValueError("WAV data is shorter than its declared sample count")
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    stats = []
    for channel in range(channels):
        values = samples[channel::channels]
        count = len(values)
        mean = sum(values) / count
        mean_square = sum(value * value for value in values) / count
        peak = max(abs(value) for value in values)
        # Windows reveal an isolated click without labeling its cause.
        window_size = RATE // 10
        windows = [values[i:i + window_size] for i in range(0, count, window_size)]
        stats.append(dict(channel=channel, samples=count, minimum=min(values),
                          maximum=max(values), mean=mean, peak_absolute=peak,
                          peak_normalized=peak / 32768, rms=math.sqrt(mean_square),
                          rms_ac=math.sqrt(max(0, mean_square - mean * mean)),
                          zero_samples=sum(value == 0 for value in values),
                          nonzero_samples=sum(value != 0 for value in values),
                          full_scale_samples=sum(value in (-32768, 32767) for value in values),
                          windows_100ms=len(windows),
                          windows_with_nonzero_pcm=sum(any(window) for window in windows)))
    nonzero = any(item["nonzero_samples"] for item in stats)
    varying = any(item["minimum"] != item["maximum"] for item in stats)
    return dict(path=str(path), sha256=base.digest(path), bytes=path.stat().st_size,
                format_valid=True, format="pcm_s16le", channels=channels, sample_width=width,
                sample_rate=rate, sample_frames=frames, pcm_bytes=len(pcm),
                pcm_sha256=hashlib.sha256(pcm).hexdigest(), duration_seconds=frames / rate,
                channels_statistics=stats, nonzero_pcm_detected=nonzero,
                signal_classification=("varying_pcm" if varying else
                                       "constant_nonzero" if nonzero else "digital_silence"),
                musical_correctness_evaluated=False,
                interpretation="PCM measurements only; no claim about correct music, voices, effects or hardware audio")


def probe_movie(path):
    result = subprocess.run([
        "ffprobe", "-v", "error", "-count_frames", "-show_entries",
        "format=duration:stream=codec_type,codec_name,sample_rate,channels,nb_frames,nb_read_frames,duration,duration_ts,time_base",
        "-of", "json", str(path)], capture_output=True, text=True, check=True, timeout=30)
    metadata = json.loads(result.stdout)
    videos = [s for s in metadata.get("streams", []) if s.get("codec_type") == "video"]
    audio = [s for s in metadata.get("streams", []) if s.get("codec_type") == "audio"]
    if len(videos) != 1:
        raise ValueError("The MOV must contain exactly one recorded video stream")
    frames = int(videos[0].get("nb_read_frames", videos[0].get("nb_frames", 0)))
    if frames <= 0:
        raise ValueError("The MOV has no counted video frames for continuation verification")
    valid_audio = len(audio) == 1 and audio[0].get("codec_name") == "pcm_s16be" \
        and int(audio[0].get("sample_rate", 0)) == RATE and audio[0].get("channels") == 2
    audio_frames = 0
    if valid_audio:
        try:
            samples = Fraction(str(audio[0]["duration_ts"])) * Fraction(audio[0]["time_base"]) * RATE
            if samples <= 0 or samples.denominator != 1:
                raise ValueError("PCM duration does not describe a positive whole sample count")
            audio_frames = samples.numerator
        except (KeyError, ValueError, TypeError, ZeroDivisionError) as error:
            raise ValueError(f"Cannot obtain exact MOV PCM sample duration: {error}") from error
    return dict(video_frames=frames, has_audio=valid_audio,
                audio_sample_frames=audio_frames, metadata=metadata)


def verify_audio_duration(wav_analysis, movie_analysis):
    wav_frames, movie_frames = wav_analysis["sample_frames"], movie_analysis["audio_sample_frames"]
    delta = wav_frames - movie_frames
    # An explicit 1/60-second bound, not a claim about the Saturn frame rate.
    tolerance = 735
    return dict(verified=wav_frames > 0 and movie_frames > 0 and abs(delta) <= tolerance,
                wav_sample_frames=wav_frames, mov_sample_frames=movie_frames,
                sample_delta=delta, difference_seconds=delta / RATE,
                allowed_difference_samples=tolerance,
                scope="Recorded PCM durations agree within 735 samples at 44100 Hz; payload equality is not asserted")


def state_inventory(directory):
    return {str(p.relative_to(directory)): base.digest(p)
            for p in sorted(directory.rglob("*")) if p.is_file()}


def write_receipt(out, report):
    # Atomic replacement leaves the earlier execution receipt if analysis fails.
    temporary = out / "run.json.tmp"
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    temporary.replace(out / "run.json")


def run_capture(args):
    source, cue, out, bios = (p.resolve() for p in
                             (args.source_run, args.cue, args.out_dir, args.bios))
    mednafen = args.mednafen.resolve(strict=True)
    movie_dir = args.movie_dir.resolve(strict=True)
    if not math.isfinite(args.seconds) or not 1 <= args.seconds <= 5:
        raise ValueError("Audio continuations must be between 1 and 5 seconds")
    if out.exists() or out.is_relative_to(source):
        raise ValueError("Use a new output directory outside the source run")
    base.validate_resume_overrides(source / "emulator_state")
    prior = json.loads((source / "run.json").read_text())
    before = base.disc_inputs(cue)
    if prior.get("exit_code") != 0 or not prior.get("inputs_unchanged_during_run"):
        raise ValueError("The source run did not finish with unchanged verified inputs")
    if base.digest(cue) != prior["cue_sha256"] or base.digest(bios) != prior["bios_sha256"]:
        raise ValueError("CUE or BIOS differs from the source run")
    if base.identity(before) != base.identity(prior["input_images_before_run"]):
        raise ValueError("Disc image differs from the source run")
    source_state_dir = source / "emulator_state"
    saves = list((source_state_dir / "mcs").glob("*.mca"))
    if len(saves) != 1 or len(prior["autosaves"]) != 1:
        raise ValueError("Exactly one source autosave is required")
    saved = saves[0]
    state_hash = base.digest(saved)
    if state_hash != prior["autosaves"][0]["sha256"] or not saved.name.startswith(cue.stem + "."):
        raise ValueError("Source autosave identity or CUE basename mismatch")
    source_inventory = state_inventory(source_state_dir)

    state = out / "emulator_state"
    state.mkdir(parents=True)
    for name in ("mcs", "sav", "pgconfig"):
        original = source_state_dir / name
        if original.exists():
            shutil.copytree(original, state / name)
    for name in ("mednafen.cfg", "ss.cfg"):
        original = source_state_dir / name
        if original.exists():
            shutil.copy2(original, state / name)
    for name in ("mcs", "sav", "b", "pgconfig"):
        (state / name).mkdir(exist_ok=True)
    movie_folder = Path(tempfile.mkdtemp(prefix="twc_audio_", dir=movie_dir))
    movie, wav_path = movie_folder / "capture.mov", out / "capture.wav"
    command = make_command(mednafen, bios, cue, wav_path, movie)
    env = dict(os.environ)
    # This diagnostic is neutral; do not inherit an earlier injection schedule.
    for name in ("LD_PRELOAD", "SHARUN_ALLOW_LD_PRELOAD", "TWC_SDL_EVENT_SCRIPT", "TWC_SDL_EVENT_LOG"):
        env.pop(name, None)
    env.update(MEDNAFEN_HOME=str(state), SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    report = dict(schema_version=1, capture_mode="Audio/video continuation requested from a copied checkpoint",
                  resume_requested=True, resume_verified=False, analysis_finalized=False,
                  capture_validated=False, source_run=str(source), source_autosave_sha256=state_hash,
                  source_emulator_state_before=source_inventory, argv=command,
                  requested_seconds=args.seconds, exit_code=None,
                  cue_sha256=prior["cue_sha256"], bios_sha256=prior["bios_sha256"],
                  input_images_before_run=before, autosaves=[],
                  requested_sound=dict(enabled=True, driver="sdl", rate=RATE, channels=2,
                                       host_sink="SDL dummy", controller_input_injection=False),
                  tool_sha256=base.digest(Path(__file__)),
                  continuity_helper_sha256=base.digest(Path(base.__file__)),
                  limitations="Emulator continuation only; PCM activity does not establish correct music, voices or physical Saturn audio")
    write_receipt(out, report)
    start = time.monotonic()
    try:
        with (out / "mednafen.log").open("w") as log:
            process = subprocess.Popen(command, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                process.wait(timeout=args.seconds)
                report["stop_method"] = "process exited before requested timeout"
            except subprocess.TimeoutExpired:
                process.send_signal(signal.SIGINT)
                report["stop_method"] = "SIGINT"
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    report["stop_method"] = "forced termination after SIGINT timeout"
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=2)
                        report["stop_method"] = "forced kill after termination timeout"
            report["exit_code"] = process.returncode
    except (OSError, subprocess.TimeoutExpired) as error:
        report["execution_error"] = str(error)
    report["wall_seconds"] = round(time.monotonic() - start, 3)
    report["source_emulator_state_after"] = state_inventory(source_state_dir)
    report["original_emulator_state_unchanged"] = source_inventory == report["source_emulator_state_after"]
    report["original_autosave_unchanged"] = base.digest(saved) == state_hash
    report["input_images_after_run"] = base.disc_inputs(cue)
    report["inputs_unchanged_during_run"] = (before == report["input_images_after_run"]
        and base.digest(cue) == prior["cue_sha256"] and base.digest(bios) == prior["bios_sha256"])
    report["autosaves"] = [dict(path=str(p), bytes=p.stat().st_size, sha256=base.digest(p))
                           for p in state.rglob("*.mca")]
    for key, path in (("source_movie", movie), ("recorded_wav", wav_path)):
        report[key] = dict(path=str(path), exists=path.is_file(), retained=path.is_file())
        if path.is_file():
            report[key].update(bytes=path.stat().st_size, sha256=base.digest(path))
    # Durable execution receipt precedes WAV parsing, ffprobe and state decoding.
    write_receipt(out, report)
    try:
        report["audio"] = inspect_wav(wav_path)
    except (OSError, ValueError, EOFError, wave.Error) as error:
        report["audio_analysis_error"] = str(error)
    try:
        report["movie_analysis"] = probe_movie(movie)
        if len(report["autosaves"]) != 1:
            raise ValueError("Exactly one resulting autosave is required")
        continuity = base.verify_resume(saved, Path(report["autosaves"][0]["path"]),
                                        cue.parent, report["movie_analysis"]["video_frames"])
        report["resume_continuity"] = continuity
        report["resume_verified"] = continuity["verified"]
    except (OSError, ValueError, KeyError, TypeError, struct.error,
            subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        report["continuity_analysis_error"] = str(error)
    if "audio" in report and "movie_analysis" in report:
        report["audio_duration_concordance"] = verify_audio_duration(report["audio"], report["movie_analysis"])
    report["capture_validated"] = bool(
        report["exit_code"] == 0 and report["inputs_unchanged_during_run"]
        and report["original_emulator_state_unchanged"] and report["original_autosave_unchanged"]
        and report["resume_verified"] and report.get("audio", {}).get("format_valid")
        and report.get("movie_analysis", {}).get("has_audio")
        and report.get("audio_duration_concordance", {}).get("verified")
        and "execution_error" not in report)
    if report["capture_validated"]:
        report["capture_mode"] = "Recorded PCM from a verified copied-state continuation"
        if not args.keep_movie:
            try:
                movie.unlink()
                movie_folder.rmdir()
                report["source_movie"]["retained"] = False
            except OSError as error:
                report["movie_cleanup_error"] = str(error)
    report["analysis_finalized"] = True
    write_receipt(out, report)
    return report


def main():
    args = parse_args()
    try:
        report = run_capture(args)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Audio capture refused: {error}", file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps(dict(report=str(args.out_dir.resolve() / "run.json"),
                          capture_validated=report["capture_validated"],
                          signal_classification=report.get("audio", {}).get("signal_classification"),
                          wav=report["recorded_wav"]["path"])))
    raise SystemExit(0 if report["capture_validated"] else 1)


if __name__ == "__main__":
    main()
