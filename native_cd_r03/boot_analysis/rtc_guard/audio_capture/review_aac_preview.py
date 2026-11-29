#!/usr/bin/env python3
"""Read-only timing review of the actual AAC/H.264 presentation copy.

This never re-encodes, remuxes or edits a recording and never runs an emulator.
It keeps the original WAV/MOV exact-PCM review separate from preview timing.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import wave

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def atoms(data, start=0, end=None):
    end = len(data) if end is None else end
    result = []
    position = start
    containers = {"moov", "trak", "mdia", "minf", "stbl", "edts"}
    while position + 8 <= end:
        size, tag = struct.unpack_from(">I4s", data, position)
        header = 8
        if size == 1:
            size = struct.unpack_from(">Q", data, position + 8)[0]
            header = 16
        elif size == 0:
            size = end - position
        if size < header or position + size > end:
            raise ValueError("MP4 atom exceeds its parent bounds")
        name = tag.decode("ascii")
        node = dict(type=name, offset=position, payload=position + header, end=position + size)
        if name in containers:
            node["children"] = atoms(data, node["payload"], node["end"])
        result.append(node)
        position += size
    if position != end:
        raise ValueError("Trailing bytes outside parsed MP4 atoms")
    return result


def child(node, name):
    matches = [x for x in node["children"] if x["type"] == name]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {name} child")
    return matches[0]


def media_header(data, node):
    p = node["payload"]
    version = data[p]
    if version not in (0, 1):
        raise ValueError("Unsupported timing-header version")
    cursor = p + (20 if version else 12)
    return dict(offset=node["offset"], version=version,
                timescale=struct.unpack_from(">I", data, cursor)[0],
                duration=struct.unpack_from(">Q" if version else ">I", data, cursor + 4)[0])


def track_timing(data, node):
    mdia = child(node, "mdia")
    handler = child(mdia, "hdlr")["payload"]
    kind = data[handler + 8:handler + 12].decode("ascii")
    mdhd = media_header(data, child(mdia, "mdhd"))
    table = child(child(child(mdia, "minf"), "stbl"), "stts")
    p = table["payload"]
    count = struct.unpack_from(">I", data, p + 4)[0]
    if p + 8 + 8 * count != table["end"]:
        raise ValueError("Unexpected STTS extent")
    entries = [struct.unpack_from(">II", data, p + 8 + 8 * i) for i in range(count)]
    edit = child(child(node, "edts"), "elst")
    p = edit["payload"]
    version, count = data[p], struct.unpack_from(">I", data, p + 4)[0]
    if version not in (0, 1):
        raise ValueError("Unsupported edit-list version")
    width, fmt = (20, ">Qqhh") if version else (12, ">Iihh")
    if p + 8 + width * count != edit["end"]:
        raise ValueError("Unexpected edit-list extent")
    edits = [struct.unpack_from(fmt, data, p + 8 + width * i) for i in range(count)]
    return dict(handler=kind, media_header=mdhd,
                stts=dict(offset=table["offset"], entries=entries,
                          total_ticks=sum(n * d for n, d in entries), samples=sum(n for n, d in entries)),
                edit_list=dict(offset=edit["offset"], version=version, entries=edits))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path,
                        default=ROOT / "deliverables/TecmoWorldCup98_R03_Partido_Audio_20261129.mp4")
    parser.add_argument("--wav", type=Path,
                        default=Path("/tmp/tecmo_port_artifacts/full_timing_evidence/run28_audio/capture.wav"))
    parser.add_argument("--movie", type=Path, default=Path("/dev/shm/twc_audio_ygsn40vr/capture.mov"))
    parser.add_argument("--output", type=Path, default=HERE / "run28_aac_preview_review.json")
    args = parser.parse_args()
    original_review = HERE / "run28_audio_independent_review.json"
    evidence = [args.preview, args.wav, args.movie, original_review]
    initial = {str(p): digest(p) for p in evidence}
    original = json.loads(original_review.read_text())
    checks = []

    def check(name, condition, detail=None):
        checks.append(dict(name=name, passed=bool(condition), detail=detail))

    check("Original exact-PCM review remains the approved20/20 artifact",
          digest(original_review) == "9e2f90cf8a795915385385a247cc9db040b3d6f3132f5e14a93fb4803b8d93cc"
          and original["verified"] and len(original["checks"]) == 20
          and all(x["passed"] for x in original["checks"]))
    check("Original WAV and MOV retain their exact identities",
          digest(args.wav) == "060343d8e274430a8389e2e797abb945879c0f1e45ef35b502f96fdf13637a45"
          and digest(args.movie) == "3a7c1579ad82b162040e4649da23db00c715f7b5c905aeef7d2b60882f9814db")
    check("Preview is the actual delivered MP4",
          digest(args.preview) == "95ccd0df2d9be2e1030d361f7721a8407fffedb9c899f0189f41ec6112ee28f7")
    with wave.open(str(args.wav), "rb") as reader:
        params = reader.getparams()
        pcm = reader.readframes(params.nframes)
    source_duration = Fraction(params.nframes, params.framerate)
    probe = json.loads(subprocess.run([
        "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json",
        str(args.preview)], check=True, capture_output=True, text=True, timeout=30).stdout)
    videos = [s for s in probe["streams"] if s["codec_type"] == "video"]
    sound = [s for s in probe["streams"] if s["codec_type"] == "audio"]
    check("Preview contains98 decoded H264 frames at640x480",
          len(videos) == 1 and (videos[0]["codec_name"], videos[0]["width"], videos[0]["height"],
                              int(videos[0]["nb_read_frames"])) == ("h264", 640, 480, 98))
    check("Presentation audio is AAC-LC stereo at44100Hz",
          len(sound) == 1 and (sound[0]["codec_name"], sound[0]["profile"], sound[0]["channels"],
                             sound[0]["sample_rate"]) == ("aac", "LC", 2, "44100"))
    video_duration = Fraction(videos[0]["duration_ts"]) * Fraction(videos[0]["time_base"])
    audio_duration = Fraction(sound[0]["duration_ts"]) * Fraction(sound[0]["time_base"])
    data = args.preview.read_bytes()
    movie = child(dict(children=atoms(data)), "moov")
    movie_header = media_header(data, child(movie, "mvhd"))
    tracks = [track_timing(data, t) for t in movie["children"] if t["type"] == "trak"]
    audio_track = next(t for t in tracks if t["handler"] == "soun")
    edit = audio_track["edit_list"]["entries"]
    check("AAC timing table and media header agree",
          audio_track["stts"]["entries"] == [(71, 1024), (1, 422)]
          and audio_track["stts"]["total_ticks"] == audio_track["media_header"]["duration"] == 73126)
    check("AAC edit skips1024 priming ticks at unchanged playback rate",
          len(edit) == 1 and tuple(edit[0]) == (1635, 1024, 1, 0)
          and audio_track["media_header"]["timescale"] == 44100)
    media_after_priming = audio_track["stts"]["total_ticks"] - edit[0][1]
    check("AAC source media duration after priming retains exactly72102 source samples",
          media_after_priming == params.nframes == 72102)
    edit_in_audio_ticks = Fraction(edit[0][0], movie_header["timescale"]) * params.framerate
    rounded_edit = (edit_in_audio_ticks + Fraction(1, 2)).numerator // (edit_in_audio_ticks + Fraction(1, 2)).denominator
    check("1000Hz movie edit accounts for the rounded72104-tick presentation duration",
          movie_header["timescale"] == 1000 and movie_header["duration"] == 1635
          and edit_in_audio_ticks == Fraction(144207, 2)
          and rounded_edit == sound[0]["duration_ts"] == 72104)
    check("Reported preview audio difference is exactly two source-rate samples",
          (audio_duration - source_duration) * params.framerate == 2)
    packets = json.loads(subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_packets", "-of", "json",
        str(args.preview)], check=True, capture_output=True, text=True, timeout=30).stdout)["packets"]
    check("Packet metadata records priming and rounded final duration",
          len(packets) == 72 and packets[0]["pts"] == -1024
          and packets[0]["side_data_list"][0]["skip_samples"] == 1024
          and packets[-1]["pts"] == 71680 and packets[-1]["duration"] == 424)
    decoded = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(args.preview), "-map", "0:a:0",
        "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"], check=True,
        capture_output=True, timeout=30).stdout
    check("Raw AAC decode exposes block padding rather than an exact PCM copy",
          len(decoded) // 4 == 72704 and len(decoded) % 4 == 0
          and decoded[:len(pcm)] != pcm)
    check("Audit did not modify preview, originals or their approved review",
          all(digest(Path(p)) == value for p, value in initial.items()))
    result = dict(scope="Existing presentation MP4 timing/container audit; separate from the unchanged exact original PCM review",
                  preview_structure_and_timing_verified=all(x["passed"] for x in checks), checks=checks,
                  evidence_hashes=initial, tool_sha256=digest(Path(__file__)),
                  source_sample_frames=params.nframes, sample_rate=params.framerate,
                  source_duration_seconds=float(source_duration),
                  preview_audio_presentation_ticks=sound[0]["duration_ts"],
                  preview_audio_duration_seconds=float(audio_duration),
                  audio_metadata_delta_samples=2,
                  audio_metadata_delta_microseconds=float((audio_duration - source_duration) * 1000000),
                  video_duration_seconds=float(video_duration),
                  video_delta_microseconds=float((video_duration - source_duration) * 1000000),
                  parsed_movie_header=movie_header, parsed_tracks=tracks,
                  edit_duration_in_audio_ticks_exact=str(edit_in_audio_ticks),
                  media_ticks_after_priming=media_after_priming,
                  raw_aac_decoded_sample_frames=len(decoded) // 4,
                  raw_aac_decoded_extra_frames_over_source=len(decoded) // 4 - params.nframes,
                  raw_aac_decoded_sha256=hashlib.sha256(decoded).hexdigest(),
                  packet_summary=dict(count=len(packets), first=packets[0], last=packets[-1]),
                  ffprobe=probe, original_pcm_equality_claim_unchanged=True,
                  preview_pcm_equality_claim=False, musical_correctness_evaluated=False,
                  conclusion="Keep this MP4 as the lossy presentation copy. Its +2-sample reported endpoint is accounted for by the millisecond movie edit; the underlying source media timing after priming remains72102 samples. No recoding is required for this finding.",
                  future_option="If creating another preview, MP4 movie_timescale8820000 can represent both44100Hz audio and60000Hz video timing integrally. This does not make AAC lossless or remove decoder block padding.")
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(dict(verified=result["preview_structure_and_timing_verified"],
                          passed=sum(x["passed"] for x in checks), total=len(checks),
                          audio_delta_microseconds=result["audio_metadata_delta_microseconds"], output=str(args.output))))
    raise SystemExit(0 if result["preview_structure_and_timing_verified"] else 1)


if __name__ == "__main__":
    main()
