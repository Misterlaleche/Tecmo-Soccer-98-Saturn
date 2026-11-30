#!/usr/bin/env python3
"""Read-only independent WAV/MOV and native-counter audit. Never runs Mednafen."""
import argparse
from array import array
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import runpy
import struct
import subprocess
import sys
import wave

sys.dont_write_bytecode = True
MAX_PCM_BYTES = 128 * 1024 * 1024


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(1048576), b""):
            result.update(data)
    return result.hexdigest()


def wav_pcm(path):
    try:
        with wave.open(str(path), "rb") as source:
            params = source.getparams()
            if (params.nchannels, params.sampwidth, params.framerate, params.comptype) != (2, 2, 44100, "NONE"):
                raise ValueError("Expected uncompressed PCM16 stereo at 44100 Hz")
            if not 0 < params.nframes * 4 <= MAX_PCM_BYTES:
                raise ValueError("Empty or oversized PCM")
            pcm = source.readframes(params.nframes)
            if len(pcm) != params.nframes * 4:
                raise ValueError("Truncated WAV PCM payload")
    except (wave.Error, EOFError) as error:
        raise ValueError("Invalid WAV: " + str(error)) from error
    values = array("h")
    values.frombytes(pcm)
    if sys.byteorder != "little":
        values.byteswap()
    channels = []
    for index in range(2):
        channel = values[index::2]
        count = len(channel)
        mean = sum(channel) / count
        square = sum(x * x for x in channel) / count
        minimum, maximum = min(channel), max(channel)
        longest_zero = longest_rail = zero_run = rail_run = 0
        for value in channel:
            zero_run = zero_run + 1 if value == 0 else 0
            rail_run = rail_run + 1 if value in (-32768, 32767) else 0
            longest_zero = max(longest_zero, zero_run)
            longest_rail = max(longest_rail, rail_run)
        windows = [channel[i:i + 4410] for i in range(0, count, 4410)]
        channels.append(dict(channel=index, samples=count, minimum=minimum, maximum=maximum,
            minimum_occurrences=channel.count(minimum), maximum_occurrences=channel.count(maximum),
            mean=mean, rms=math.sqrt(square), rms_ac=math.sqrt(max(0, square - mean * mean)),
            peak_absolute=max(abs(minimum), abs(maximum)),
            peak_normalized=max(abs(minimum), abs(maximum)) / 32768,
            zero_samples=channel.count(0), nonzero_samples=count - channel.count(0),
            pcm16_rail_samples=channel.count(-32768) + channel.count(32767),
            longest_zero_run_samples=longest_zero, longest_pcm16_rail_run_samples=longest_rail,
            windows_100ms=len(windows), windows_with_nonzero_pcm=sum(any(x) for x in windows)))
    nonzero = any(x["nonzero_samples"] for x in channels)
    varying = any(x["minimum"] != x["maximum"] for x in channels)
    info = dict(path=str(Path(path).resolve()), sha256=digest(path), bytes=Path(path).stat().st_size,
        format="pcm_s16le", sample_rate=44100, channels=2, sample_frames=params.nframes,
        pcm_bytes=len(pcm), pcm_sha256=hashlib.sha256(pcm).hexdigest(),
        duration_seconds=params.nframes / 44100, duration_exact=str(Fraction(params.nframes, 44100)),
        channels_statistics=channels, channels_identical=values[0::2] == values[1::2],
        signal_classification="varying_pcm" if varying else "constant_nonzero" if nonzero else "digital_silence",
        upstream_clipping_evaluated=False,
        clipping_scope="Counts at final PCM16 rails and observed extrema only; upstream mixer saturation is not determined")
    return info, pcm


def review_media(wav, movie=None):
    info, pcm = wav_pcm(wav)
    result = dict(wav=info, movie=None, comparison=None, media_integrity_verified=True,
        cross_recorder_pcm_equality_established=False, listening_performed=False,
        musical_correctness_evaluated=False)
    if movie is None:
        return result
    before = digest(movie)
    raw = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
        "stream=codec_type,codec_name,sample_rate,channels,duration_ts,time_base,nb_frames,nb_read_frames",
        "-of", "json", str(movie)], check=True, capture_output=True, text=True, timeout=60)
    metadata = json.loads(raw.stdout)
    video = [x for x in metadata["streams"] if x.get("codec_type") == "video"]
    audio = [x for x in metadata["streams"] if x.get("codec_type") == "audio"]
    if len(video) != 1 or len(audio) != 1:
        raise ValueError("MOV must contain exactly one video and one audio stream")
    track = audio[0]
    if (track.get("codec_name"), int(track.get("sample_rate", 0)), track.get("channels")) != ("pcm_s16be", 44100, 2):
        raise ValueError("MOV must contain PCM16 big-endian stereo at 44100 Hz")
    count = Fraction(str(track["duration_ts"])) * Fraction(track["time_base"]) * 44100
    if count.denominator != 1 or not 0 < count * 4 <= MAX_PCM_BYTES:
        raise ValueError("MOV PCM duration is invalid or oversized")
    frames = int(video[0].get("nb_read_frames", video[0].get("nb_frames", 0)))
    if frames <= 0:
        raise ValueError("MOV contains no counted video frames")
    decoded = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(movie),
        "-map", "0:a:0", "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60).stdout
    first = next((i for i, (a, b) in enumerate(zip(pcm, decoded)) if a != b), None)
    if first is None and len(pcm) != len(decoded):
        first = min(len(pcm), len(decoded))
    checks = dict(whole_sample_duration=int(count) == info["sample_frames"],
        decoded_length_matches_declared=len(decoded) == int(count) * 4,
        complete_pcm_payload_equal=pcm == decoded, movie_unchanged=digest(movie) == before)
    result.update(movie=dict(path=str(Path(movie).resolve()), sha256=before,
        bytes=Path(movie).stat().st_size, video_frames=frames, audio_sample_frames=int(count),
        decoded_pcm_sha256=hashlib.sha256(decoded).hexdigest(), metadata=metadata),
        comparison=dict(checks=checks, sample_delta=info["sample_frames"] - int(count),
            first_different_pcm_byte=first),
        media_integrity_verified=all(checks.values()),
        cross_recorder_pcm_equality_established=all(checks.values()))
    return result


def read_snapshot(repo, build, state):
    reader = runpy.run_path(str(Path(repo) / "cd_environment/read_state_memory.py"))
    _, _, fields, _ = reader["load_state"](Path(state))
    _, high = reader["memory_bytes"](fields, "WorkRAMH")
    manifest = json.loads((Path(build) / "payload_manifest.json").read_text())
    symbols = manifest["kernel_symbols"]
    def words(name, count):
        symbol = symbols[name]
        offset = symbol["address"] - 0x06000000
        if offset < 0 or offset + count * 4 > len(high) or symbol["bytes"] < count * 4:
            raise ValueError("Native symbol bounds are invalid: " + name)
        return list(struct.unpack_from(">" + str(count) + "I", high, offset))
    report = words("_twc_kernel_report", 42)
    frame = words("_twc_native_frame_state", 12)
    kernel = (Path(build) / "build/kernel.bin").read_bytes()
    kernel_matches = (hashlib.sha256(kernel).hexdigest() == manifest["kernel_sha256"]
        and high[0xd00:0xd00 + len(kernel)] == kernel)
    wanted = ["RAM", "SlotRegs", "Slots->CurrentAddr", "Slots->EnvLevel", "MasterVolume", "MVOL"]
    scsp = {}
    for name in wanted:
        item = fields.get(("SCSP", name))
        if item is not None:
            payload = item[1]
            scsp[name] = dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
    pc = fields.get(("M68K", "PC"))
    sound = words("_twc_game_adapter_report", 8) if "_twc_game_adapter_report" in symbols else None
    return dict(path=str(Path(state).resolve()), sha256=digest(state),
        initialized_kernel_matches=kernel_matches, report_identity=report[:3],
        report_matches_manifest=report[:3] == [0x54574b34, manifest["report_version"], manifest["report_bytes"]],
        phase=report[3], error=report[4], trap_slot=report[5], completed_reads=report[29],
        native_frames=frame[8], native_clock=frame[9], frame_error=frame[10],
        sound_port_adapter_words=sound, scsp_fields=scsp,
        m68k_pc=int.from_bytes(pc[1], "little") if pc else None)


def review_continuity(before, after, video_frames=None):
    states = [after] if before is None else [before, after]
    checks = dict(initialized_kernels_exact=all(s["initialized_kernel_matches"] for s in states),
        reports_match_manifest=all(s["report_matches_manifest"] for s in states),
        active_native_reports=all(s["phase"] in (4, 5) for s in states),
        no_reported_native_errors=all(s["error"] == s["trap_slot"] == s["frame_error"] == 0 for s in states))
    if before is not None:
        checks.update(stable_report_identity=before["report_identity"] == after["report_identity"],
            native_frames_advance=after["native_frames"] > before["native_frames"],
            completed_read_baseline_retained=0 < before["completed_reads"] <= after["completed_reads"])
    age = bool(before and video_frames and before["native_frames"] > video_frames + 120)
    return dict(checks=checks, state_consistency_verified=all(checks.values()),
        resume_source_available=before is not None, video_frames=video_frames,
        native_frames_delta=after["native_frames"] - before["native_frames"] if before else None,
        native_clock_delta=after["native_clock"] - before["native_clock"] if before else None,
        native_frames_delta_equals_video_frames=(after["native_frames"] - before["native_frames"] == video_frames)
            if before and video_frames is not None else None,
        independent_fresh_boot_exclusion_established=age and all(checks.values()),
        scope="Independent kernel/report/counter observations; WAV-only has no recorded-frame age bound. No scene or auditory correctness is inferred.")


def review_run(repo, build, run, movie=None, source_override=None, expected_bin=None):
    repo, build, run = map(lambda x: Path(x).resolve(), (repo, build, run))
    receipt_path = run / "run.json"
    receipt = json.loads(receipt_path.read_text())
    cue = Path(receipt["argv"][-1])
    bios = Path(receipt["argv"][receipt["argv"].index("-ss.bios_na_eu") + 1])
    media = review_media(run / "capture.wav", movie)
    protected = [receipt_path, run / "capture.wav", build / "payload_manifest.json",
                 build / "build/kernel.bin", cue, bios]
    checks = dict(process_exit_zero=receipt.get("exit_code") == 0,
        receipt_inputs_unchanged=receipt.get("inputs_unchanged_during_run") is True,
        cue_identity=digest(cue) == receipt["cue_sha256"],
        bios_identity=digest(bios) == receipt["bios_sha256"],
        sound_enabled="-sound" in receipt["argv"] and receipt["argv"][receipt["argv"].index("-sound") + 1] == "1",
        manifest_and_run_cue_share_build=cue.parent.resolve() == build)
    actual_images = []
    for row in receipt["input_images_before_run"]:
        path = Path(row["path"])
        actual = dict(path=str(path), bytes=path.stat().st_size, sha256=digest(path))
        actual_images.append(actual)
        checks["image_identity_" + str(len(actual_images))] = (actual["bytes"], actual["sha256"]) == (row["bytes"], row["sha256"])
        protected.append(path)
    checks["receipt_image_inventories_equal"] = receipt["input_images_before_run"] == receipt["input_images_after_run"]
    cue_rows = [x for x in receipt["input_images_before_run"] if "cue_type" in x]
    cue_files = []
    for match in re.finditer(r'^\s*FILE\s+(?:"([^"]+)"|(\S+))\s+(\S+)', cue.read_text(), re.M | re.I):
        path = (cue.parent / (match.group(1) or match.group(2))).resolve()
        cue_files.append((match.group(3).upper(), path.stat().st_size, digest(path)))
    checks["cue_referenced_inputs_match_receipt"] = cue_files == [
        (x["cue_type"].upper(), x["bytes"], x["sha256"]) for x in cue_rows]
    if expected_bin is not None:
        checks["pinned_bin_present"] = any(x["sha256"] == expected_bin for x in cue_rows)
    saves = list((run / "emulator_state/mcs").glob("*.mca"))
    if len(saves) != 1 or len(receipt["autosaves"]) != 1:
        raise ValueError("Need exactly one resulting autosave")
    checks["result_state_identity"] = digest(saves[0]) == receipt["autosaves"][0]["sha256"]
    checks["result_state_basename"] = saves[0].name.startswith(cue.stem + ".")
    protected.append(saves[0])
    after = read_snapshot(repo, build, saves[0])
    before = None
    source = source_override or receipt.get("source_run")
    if source:
        source = Path(source).resolve()
        prior_path = source / "run.json"
        prior = json.loads(prior_path.read_text())
        prior_saves = list((source / "emulator_state/mcs").glob("*.mca"))
        if len(prior_saves) != 1:
            raise ValueError("Need exactly one source autosave")
        checks["source_state_identity"] = digest(prior_saves[0]) == receipt["source_autosave_sha256"] == prior["autosaves"][0]["sha256"]
        checks["source_image_identity"] = (prior["cue_sha256"] == receipt["cue_sha256"]
            and prior["bios_sha256"] == receipt["bios_sha256"]
            and [(x.get("cue_type"), x["bytes"], x["sha256"]) for x in prior["input_images_before_run"]]
                == [(x.get("cue_type"), x["bytes"], x["sha256"]) for x in receipt["input_images_before_run"]])
        checks["source_operational_receipt"] = prior.get("exit_code") == 0 and prior.get("inputs_unchanged_during_run") is True
        checks["source_verified_if_resumed"] = not prior.get("resume_requested") or prior.get("resume_verified") is True
        if "source_run_report_sha256" in receipt:
            checks["source_receipt_identity"] = digest(prior_path) == receipt["source_run_report_sha256"]
        before = read_snapshot(repo, build, prior_saves[0])
        protected.extend([prior_path, prior_saves[0]])
    if receipt.get("resume_requested"):
        checks["requested_resume_has_source"] = before is not None
        checks["capture_receipt_resume_verified"] = receipt.get("resume_verified") is True
    if receipt.get("input_injection"):
        checks["receipt_input_schedule_validated"] = receipt["input_injection"].get("validated") is True
    if "audio" in receipt:
        checks["wav_hash_matches_receipt"] = media["wav"]["sha256"] == receipt["audio"]["sha256"]
        checks["pcm_hash_matches_receipt"] = media["wav"]["pcm_sha256"] == receipt["audio"]["pcm_sha256"]
    if movie:
        protected.append(Path(movie))
        checks["movie_hash_matches_receipt"] = media["movie"]["sha256"] == receipt.get("source_movie", {}).get("sha256")
    continuity = review_continuity(before, after, media["movie"]["video_frames"] if media["movie"] else None)
    hashes = {str(p): digest(p) for p in protected}
    checks["inputs_still_match_recorded_analysis_hashes"] = all(digest(Path(p)) == value for p, value in hashes.items())
    return dict(schema=1, run=str(run), source=str(source) if source else None,
        build=str(build), manifest_sha256=digest(build / "payload_manifest.json"),
        reviewer_sha256=digest(Path(__file__)), receipt_identity_checks=checks,
        identity_verified=all(checks.values()), media=media, continuity=continuity,
        snapshots=dict(before=before, after=after), evidence_hashes=hashes,
        verified=all(checks.values()) and media["media_integrity_verified"] and continuity["state_consistency_verified"],
        listening_performed=False, musical_correctness_evaluated=False,
        limits=["Generated emulator PCM only; no physical Saturn audio.",
            "Silence or varying PCM describes samples, not musical meaning.",
            "Full native scene/control validation remains separate.",
            "Sound-port counters cover SMPC control, not every SCSP musical command.",
            "SCSP/68000 state may evolve during pause; no frozen sound-RAM requirement."])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--build", type=Path, required=True)
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--movie", type=Path)
    p.add_argument("--source-run", type=Path)
    p.add_argument("--expected-bin-sha256", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a new report path")
    receipt = json.loads((args.run / "run.json").read_text())
    movie = args.movie
    if movie is None and receipt.get("source_movie", {}).get("retained"):
        movie = Path(receipt["source_movie"]["path"])
    result = review_run(args.repo, args.build, args.run, movie, args.source_run, args.expected_bin_sha256)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(dict(report=str(args.output), verified=result["verified"],
        signal=result["media"]["wav"]["signal_classification"],
        exact_pcm=result["media"]["cross_recorder_pcm_equality_established"],
        duration=result["media"]["wav"]["duration_seconds"])))
    return 0 if result["verified"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        raise SystemExit("Audio review failed: " + str(error)) from error
