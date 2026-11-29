#!/usr/bin/env python3
"""Read-only independent review of run28_audio; never launches an emulator.

Uses stdlib WAV/state readers and ffmpeg's endian conversion, not the audio
capture utility's PCM analyzer or its continuation-verification function.
Only the requested JSON report is written; all recording inputs are read-only.
"""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import runpy
import struct
import subprocess
import wave

ROOT = Path(__file__).resolve().parents[4]


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def inventory(directory):
    return {str(p.relative_to(directory)): digest(p)
            for p in sorted(directory.rglob("*")) if p.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=Path("/tmp/tecmo_port_artifacts/full_timing_evidence/run28_audio"))
    parser.add_argument("--movie", type=Path, default=Path("/dev/shm/twc_audio_ygsn40vr/capture.mov"))
    parser.add_argument("--build", type=Path, default=ROOT / "native_cd_r03/original_boot")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("run28_audio_independent_review.json"))
    args = parser.parse_args()
    receipt_path = args.run / "run.json"
    receipt = json.loads(receipt_path.read_text())
    source = Path(receipt["source_run"])
    wav = args.run / "capture.wav"
    source_state = next((source / "emulator_state/mcs").glob("*.mca"))
    result_state = Path(receipt["autosaves"][0]["path"])
    records, checks = {}, []

    def check(name, result, detail=None):
        checks.append(dict(name=name, passed=bool(result), detail=detail))

    evidence = [receipt_path, wav, args.movie, source_state, result_state]
    initial_hashes = {str(p): digest(p) for p in evidence}
    check("WAV and MOV identities match execution receipt",
          digest(wav) == receipt["recorded_wav"]["sha256"]
          and digest(args.movie) == receipt["source_movie"]["sha256"])
    check("WAV identity is the independently reviewed run28 recording",
          digest(wav) == "060343d8e274430a8389e2e797abb945879c0f1e45ef35b502f96fdf13637a45")
    check("Source and resulting state identities match receipt",
          digest(source_state) == receipt["source_autosave_sha256"]
          and digest(result_state) == receipt["autosaves"][0]["sha256"])
    original_files = inventory(source / "emulator_state")
    check("Entire original emulator-state directory still matches before and after inventories",
          original_files == receipt["source_emulator_state_before"] == receipt["source_emulator_state_after"],
          {"files": len(original_files)})
    image_checks = []
    for item in receipt["input_images_before_run"]:
        path = Path(item["path"])
        good = path.stat().st_size == item["bytes"] and digest(path) == item["sha256"]
        image_checks.append(dict(path=str(path), matches=good, sha256=digest(path)))
    check("BIN and analysis ISO still match both execution inventories",
          all(x["matches"] for x in image_checks)
          and receipt["input_images_before_run"] == receipt["input_images_after_run"], image_checks)
    argv = receipt["argv"]
    cue, bios = Path(argv[-1]), Path(argv[argv.index("-ss.bios_na_eu") + 1])
    check("CUE and retail BIOS still match", digest(cue) == receipt["cue_sha256"]
          and digest(bios) == receipt["bios_sha256"])
    log = (args.run / "mednafen.log").read_text()
    check("Execution log identifies Mednafen and opened SDL PCM output",
          "Starting Mednafen 1.32.1" in log and 'Using "SDL" audio driver' in log
          and "Rate: 44100" in log and "Channels: 2" in log
          and "Sound: Disabled" not in log)
    check("Receipt and log agree on graceful successful stop",
          receipt["exit_code"] == 0 and receipt["stop_method"] == "SIGINT"
          and "Signal has been caught and dealt with: SIGINT" in log)
    check("Capture and continuation helpers are unchanged",
          digest(ROOT / "native_cd_r03/tools/capture_audio_resume.py") == receipt["tool_sha256"]
          and digest(ROOT / "native_cd_r03/tools/capture_resume.py") == receipt["continuity_helper_sha256"])

    with wave.open(str(wav), "rb") as reader:
        params = reader.getparams()
        pcm = reader.readframes(params.nframes)
    check("WAV is complete PCM16 stereo at44100Hz",
          (params.nchannels, params.sampwidth, params.framerate, params.comptype) == (2, 2, 44100, "NONE")
          and len(pcm) == params.nframes * 4 and params.nframes > 0)
    probe = json.loads(subprocess.run([
        "ffprobe", "-v", "error", "-count_frames", "-show_entries",
        "format=duration:stream=index,codec_type,codec_name,sample_rate,channels,bits_per_sample,duration,duration_ts,time_base,nb_frames,nb_read_frames",
        "-of", "json", str(args.movie)], check=True, capture_output=True, text=True, timeout=30).stdout)
    sound = [x for x in probe["streams"] if x["codec_type"] == "audio"]
    videos = [x for x in probe["streams"] if x["codec_type"] == "video"]
    check("MOV has one PCM16 big-endian stereo track", len(sound) == 1 and
          (sound[0]["codec_name"], sound[0]["sample_rate"], sound[0]["channels"], sound[0]["bits_per_sample"])
          == ("pcm_s16be", "44100", 2, 16))
    movie_samples = Fraction(sound[0]["duration_ts"]) * Fraction(sound[0]["time_base"]) * 44100
    check("WAV and MOV sample durations are exactly equal", movie_samples == params.nframes,
          {"wav_samples": params.nframes, "mov_samples": str(movie_samples)})
    decoded = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(args.movie), "-map", "0:a:0",
        "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"], check=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30).stdout
    check("Every decoded MOV PCM byte equals the WAV PCM", decoded == pcm,
          {"wav_pcm_sha256": hashlib.sha256(pcm).hexdigest(),
           "mov_decoded_pcm_sha256": hashlib.sha256(decoded).hexdigest(), "pcm_bytes": len(pcm)})
    pairs = list(struct.iter_unpack("<hh", pcm))
    channel_stats = []
    for channel in range(2):
        values = [pair[channel] for pair in pairs]
        lo, hi = min(values), max(values)
        mean = sum(values) / len(values)
        square = sum(value * value for value in values) / len(values)
        windows = [values[n:n + 4410] for n in range(0, len(values), 4410)]
        channel_stats.append(dict(channel=channel, minimum=lo, maximum=hi,
                                  mean=mean, rms=math.sqrt(square),
                                  ac_rms=math.sqrt(max(0, square - mean * mean)),
                                  nonzero_samples=sum(value != 0 for value in values),
                                  zero_samples=sum(value == 0 for value in values),
                                  minimum_count=values.count(lo), maximum_count=values.count(hi),
                                  full_pcm16_rail_count=sum(value in (-32768, 32767) for value in values),
                                  windows_100ms=len(windows), nonzero_windows=sum(any(x) for x in windows)))
    check("Both channels contain varying nonzero PCM throughout the short recording",
          all(x["minimum"] < x["maximum"] and x["nonzero_samples"] > 0
              and x["nonzero_windows"] == x["windows_100ms"] for x in channel_stats))
    check("Independent statistics agree with the capture receipt",
          all(x["minimum"] == y["minimum"] and x["maximum"] == y["maximum"]
              and x["nonzero_samples"] == y["nonzero_samples"] and abs(x["rms"] - y["rms"]) < 1e-9
              for x, y in zip(channel_stats, receipt["audio"]["channels_statistics"])))

    state_reader = runpy.run_path(str(ROOT / "cd_environment/read_state_memory.py"))
    manifest = json.loads((args.build / "payload_manifest.json").read_text())
    kernel = (args.build / "build/kernel.bin").read_bytes()
    syms = manifest["kernel_symbols"]
    report_offset = syms["_twc_kernel_report"]["address"] - 0x06000000
    frame_offset = syms["_twc_native_frame_state"]["address"] - 0x06000000
    states = []
    for path in (source_state, result_state):
        _, _, fields, _ = state_reader["load_state"](path)
        _, high = state_reader["memory_bytes"](fields, "WorkRAMH")
        report = struct.unpack_from(">42I", high, report_offset)
        frame = struct.unpack_from(">12I", high, frame_offset)
        states.append(dict(state_sha256=digest(path), kernel_matches=high[0xd00:0xd00 + len(kernel)] == kernel,
                           report_identity=list(report[:3]), phase=report[3], error=report[4], trap_slot=report[5],
                           completed_reads=report[29], native_frames=frame[8], clock=frame[9]))
    video_frames = int(videos[0]["nb_read_frames"])
    check("Initialized resident image remains exact in both states", all(x["kernel_matches"] for x in states)
          and hashlib.sha256(kernel).hexdigest() == manifest["kernel_sha256"]
          == "37156de7313be88cc4c46a7cd00377aa17152ff4a026bb27f503efae3431bf41")
    check("Both states retain active reportv4 without recorded terminal error",
          all(x["report_identity"] == [0x54574b34, 4, 208]
              and x["phase"] in (4, 5) and x["error"] == 0 and x["trap_slot"] == 0 for x in states))
    check("Native frame increment equals all98 recorded video frames",
          states[1]["native_frames"] - states[0]["native_frames"] == video_frames == 98,
          {"source": states[0]["native_frames"], "final": states[1]["native_frames"], "video": video_frames})
    check("Completed read baseline is retained and excludes a short fresh boot",
          states[0]["completed_reads"] > 0 and states[1]["completed_reads"] >= states[0]["completed_reads"]
          and states[0]["native_frames"] > video_frames + 120)
    check("Audit did not alter recordings, receipt, source or resulting state",
          all(digest(Path(path)) == value for path, value in initial_hashes.items())
          and inventory(source / "emulator_state") == original_files)
    records.update(scope="Independent read-only review of actual run28_audio; no emulator execution or image rebuild",
                   verified=all(x["passed"] for x in checks), checks=checks,
                   evidence_hashes=initial_hashes, manifest_sha256=digest(args.build / "payload_manifest.json"),
                   sample_frames=params.nframes, sample_rate=44100, duration_seconds=params.nframes / 44100,
                   video_frames=video_frames, channels_identical=all(a == b for a, b in pairs),
                   channels_statistics=channel_stats, states=states,
                   pcm_sha256=hashlib.sha256(pcm).hexdigest(),
                   musical_correctness_evaluated=False,
                   limits=["Only this approximately1.635-second continued scene is covered.",
                           "Identical left/right channels are observed; stereo separation is not established.",
                           "No listening/reference-music comparison was performed.",
                           "Zero samples at the final PCM16 rails do not prove absence of clipping earlier in the emulated mixer.",
                           "No claim of physical Saturn/MODE audio or full-game sound coverage."])
    args.output.write_text(json.dumps(records, indent=2) + "\n")
    print(json.dumps(dict(verified=records["verified"], passed=sum(x["passed"] for x in checks),
                          total=len(checks), output=str(args.output), pcm_sha256=records["pcm_sha256"])))
    raise SystemExit(0 if records["verified"] else 1)


if __name__ == "__main__":
    main()
