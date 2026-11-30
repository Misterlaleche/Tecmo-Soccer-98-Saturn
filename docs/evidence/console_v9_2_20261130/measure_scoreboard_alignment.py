#!/usr/bin/env python3
"""Measure a fixed scoreboard badge in an existing software-recorded clip.

Choose --start-frame only after visually confirming that the match's opening
camera move has ended and the Brazil badge is present. This estimates image
alignment in that interval; it is not a physical video sync test.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--video', type=Path, required=True)
    p.add_argument('--start-frame', type=int, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--build', required=True)
    p.add_argument('--evidence-role', choices=('intermediate', 'candidate'), required=True)
    a = p.parse_args()
    if a.start_frame < 0:
        p.error('Start frame must be nonnegative')
    before = sha(a.video)
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(a.video),
               '-vf', f'select=gte(n\\,{a.start_frame}),crop=110:72:50:14',
               '-vsync', '0', '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1']
    data = subprocess.check_output(command)
    if not data or len(data) % (72 * 110 * 3):
        raise ValueError('No complete cropped video frames')
    frames = np.frombuffer(data, dtype=np.uint8).reshape(-1, 72, 110, 3).astype(np.int16)
    reference = frames[-1, 16:48, 8:98, :]
    rows = []
    for i, frame in enumerate(frames):
        scores = {dy: float(np.abs(frame[16+dy:48+dy, 8:98, :] - reference).mean())
                  for dy in range(-8, 9)}
        best = min(scores, key=scores.get)
        rows.append(dict(frame=a.start_frame+i, best_vertical_offset_pixels=best,
                         mean_absolute_rgb_difference=scores[best],
                         next_best_difference=sorted(scores.values())[1]))
    if sha(a.video) != before:
        raise ValueError('Video changed during read-only analysis')
    result = dict(schema=1, build=a.build, evidence_role=a.evidence_role,
                  script_sha256=sha(Path(__file__)), video=str(a.video.resolve()),
                  video_sha256=before, command=command, input_unchanged=True,
                  reference='Last decoded frame; fixed Brazil badge in scoreboard',
                  analyzed_full_frame_roi_xywh=[58, 30, 90, 32],
                  search_vertical_offsets=[-8, 8], first_frame=a.start_frame,
                  last_frame=a.start_frame+len(frames)-1, frames_checked=len(frames),
                  best_offset_histogram=dict(collections.Counter(str(r['best_vertical_offset_pixels'])
                                                                  for r in rows)),
                  rows=rows,
                  limitation='Only the selected stable scoreboard interval after the opening camera move, in the normalized software recording. This is not a physical sync measurement.')
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k: result[k] for k in ('first_frame', 'last_frame', 'frames_checked', 'best_offset_histogram')}))


if __name__ == '__main__':
    main()
