#!/usr/bin/env python3
"""Read existing AF videos; write analysis and explicitly authorized frame extracts."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path('/workspace/scratch/925ea4057de6/reviews/visual_af')
RUNS = Path('/tmp/tecmo-v93-runs')
EXISTING = Path('/workspace/scratch/2f91e6fc1137/tecmo-v93-work/analysis_video')
TAGS = ('af_cold_video', 'af_select_video', 'af_view_video', 'af_match_video', 'af_bios')
PICKS = {'af_cold_video': [680,
                   685,
                   686,
                   687,
                   706,
                   707,
                   708,
                   718,
                   778,
                   838,
                   895,
                   896,
                   897,
                   966,
                   967,
                   968,
                   969,
                   1220,
                   1221,
                   1222,
                   1223,
                   1224,
                   1233,
                   1234,
                   1258],
 'af_select_video': [0, 90, 98, 99, 100, 545, 546, 547, 550, 600, 706],
 'af_view_video': [0,
                   180,
                   224,
                   228,
                   229,
                   230,
                   281,
                   282,
                   283,
                   320,
                   360,
                   391,
                   392,
                   583,
                   584,
                   585,
                   600,
                   720,
                   945],
 'af_match_video': [0,
                    100,
                    120,
                    123,
                    124,
                    125,
                    503,
                    504,
                    505,
                    510,
                    540,
                    570,
                    590,
                    610,
                    615,
                    616,
                    620,
                    630,
                    640,
                    650,
                    660,
                    670,
                    680,
                    690,
                    692],
 'af_bios': [0, 28, 29, 103, 104, 119, 239, 348]}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def probe(video):
    cmd = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
           'stream=width,height,avg_frame_rate,nb_frames,duration:frame=best_effort_timestamp_time',
           '-of', 'json', str(video)]
    result = json.loads(subprocess.check_output(cmd))
    return result['streams'][0], [float(f['best_effort_timestamp_time']) for f in result['frames']]


def intervals(values, pts, duration):
    out = []
    start = None
    for i, value in enumerate([*values, False]):
        if value and start is None:
            start = i
        if not value and start is not None:
            end_time = pts[i] if i < len(pts) else duration
            out.append(dict(first_frame=start, last_frame=i - 1, frames=i - start,
                            start_seconds=pts[start], end_exclusive_seconds=end_time,
                            seconds=round(end_time - pts[start], 6)))
            start = None
    return out


def contact(tag, rows):
    width, height, cols = 320, 264, 4
    canvas = Image.new('RGB', (width * cols, height * ((len(rows) + cols - 1) // cols)), '#101720')
    draw = ImageDraw.Draw(canvas)
    for i, row in enumerate(rows):
        x, y = (i % cols) * width, (i // cols) * height
        picture = Image.open(row['path']).convert('RGB')
        canvas.paste(picture.resize((320, 240), Image.Resampling.NEAREST), (x, y))
        draw.text((x + 5, y + 244), f"{row['frame']} / {row['seconds']:.6f}s", fill='white')
    target = ROOT / tag / 'boundaries_contact.png'
    canvas.save(target)
    return {'path': str(target), 'sha256': sha(target)}


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    ref_path = EXISTING / 'af_cold_video/frame_00718.png'
    reference = np.asarray(Image.open(ref_path).convert('RGB'), dtype=np.int16)[170:245, 160:480]
    report = dict(schema=1, script_sha256=sha(Path(__file__)), videos={},
                  loader_template=dict(path=str(ref_path), sha256=sha(ref_path),
                                       roi_xywh=[160, 170, 320, 75],
                                       threshold_mean_absolute_rgb_difference=2.0),
                  scope='Existing normalized MP4s only. No emulator or build. Frame indices are zero-based.')
    scoreboard_frames = []
    for tag in TAGS:
        run = RUNS / tag
        video = run / 'capture.mp4'
        receipt_path = run / 'run.json'
        receipt = json.loads(receipt_path.read_text())
        original_video_sha = sha(video)
        original_receipt_sha = sha(receipt_path)
        assert receipt['mp4']['sha256'] == original_video_sha
        meta, pts = probe(video)
        assert meta['width'] == 640 and meta['height'] == 480
        assert len(pts) == int(meta['nb_frames'])
        duration = float(meta['duration'])
        directory = ROOT / tag
        directory.mkdir(parents=True, exist_ok=True)
        command = ['ffmpeg', '-nostdin', '-v', 'error', '-threads', '2', '-i', str(video),
                   '-vsync', '0', '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1']
        process = subprocess.Popen(command, stdout=subprocess.PIPE)
        rows, extracts = [], []
        for index, timestamp in enumerate(pts):
            data = process.stdout.read(640 * 480 * 3)
            assert len(data) == 640 * 480 * 3, (tag, index, len(data))
            frame = np.frombuffer(data, dtype=np.uint8).reshape(480, 640, 3)
            lit = int(np.count_nonzero(frame.max(axis=2) > 12))
            mae = float(np.abs(frame[170:245, 160:480].astype(np.int16) - reference).mean())
            rows.append(dict(frame=index, seconds=timestamp, nonblack_pixels=lit,
                             max_channel=int(frame.max()), strict_black=lit == 0,
                             near_black=lit <= 25, loader_template_mae=mae,
                             loader_match=mae <= 2.0,
                             decoded_rgb_sha256=hashlib.sha256(data).hexdigest()))
            if tag == 'af_match_video' and index >= 600:
                scoreboard_frames.append(frame[14:86, 50:160].copy())
            if index in PICKS[tag]:
                path = directory / f'frame_{index:05}.png'
                Image.fromarray(frame).save(path)
                extracts.append(dict(frame=index, seconds=timestamp, path=str(path), sha256=sha(path)))
            # BIOS run-local extracts belong to the independent BIOS reviewer.
        assert process.stdout.read(1) == b''
        assert process.wait() == 0
        assert sha(video) == original_video_sha and sha(receipt_path) == original_receipt_sha
        previous_rows = list(csv.DictReader((EXISTING / tag / 'frame_metrics.csv').open()))
        assert len(previous_rows) == len(rows)
        for expected, actual in zip(previous_rows, rows):
            assert expected['decoded_rgb_sha256'] == actual['decoded_rgb_sha256'], (tag, actual['frame'])
            assert int(expected['nonblack_pixels']) == actual['nonblack_pixels']
        with (directory / 'frame_metrics.csv').open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
        report['videos'][tag] = dict(video=str(video), video_sha256=original_video_sha,
            receipt_sha256=original_receipt_sha, inputs_unchanged=True, frame_count=len(rows),
            metadata=meta, timing='Decoded MP4 best_effort_timestamp_time; endpoint from stream duration',
            strict_black_intervals=intervals([r['strict_black'] for r in rows], pts, duration),
            near_black_intervals=intervals([r['near_black'] for r in rows], pts, duration),
            loader_template_intervals=intervals([r['loader_match'] for r in rows], pts, duration),
            best_loader_template_difference=min(r['loader_template_mae'] for r in rows),
            compared_all_decoded_rgb_hashes_with_existing_metrics=True,
            extracts=extracts, contact=contact(tag, extracts))
    # Same ROI and search as the historical scoreboard script, but keep the
    # tentative interval for visual selection before calling it a stable interval.
    frames = np.asarray(scoreboard_frames, dtype=np.int16)
    reference = frames[-1, 16:48, 8:98]
    probe_rows = []
    for index, frame in enumerate(frames):
        scores = {dy: float(np.abs(frame[16+dy:48+dy, 8:98] - reference).mean()) for dy in range(-8, 9)}
        best = min(scores, key=scores.get)
        probe_rows.append(dict(frame=600+index, best_vertical_offset_pixels=best,
                               mean_absolute_rgb_difference=scores[best],
                               zero_offset_difference=scores[0],
                               next_best_difference=sorted(scores.values())[1]))
    (ROOT / 'scoreboard_probe.json').write_text(json.dumps(dict(schema=1,
        video=str(RUNS / 'af_match_video/capture.mp4'),
        video_sha256=report['videos']['af_match_video']['video_sha256'],
        analyzed_full_frame_roi_xywh=[58, 30, 90, 32], search_vertical_offsets=[-8, 8],
        reference='Last decoded frame; fixed Brazil badge in scoreboard',
        status='Probe only; start-frame acceptance requires visual review', rows=probe_rows), indent=2)+'\n')
    (ROOT / 'visual_metrics.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({tag: {k: v for k, v in data.items() if k in
        ('frame_count', 'strict_black_intervals', 'near_black_intervals', 'loader_template_intervals',
         'best_loader_template_difference')} for tag, data in report['videos'].items()}, indent=2))
    print('Scoreboard probe:', json.dumps(probe_rows[::5], indent=2))


if __name__ == '__main__':
    main()
