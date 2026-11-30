#!/usr/bin/env python3
"""Capture a BIOS reset as a terminal endpoint, without native continuity."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

p = argparse.ArgumentParser()
p.add_argument('--build', required=True)
p.add_argument('--tag', required=True)
a = p.parse_args()
r = Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
w = Path('/tmp/tecmo-v92-final')
out = w / (a.tag + '_bios')
cmd = [sys.executable, r/'native_cd_r03/tools/capture_resume.py',
       w/(a.tag+'_chord_title'), w/a.build/'game.cue',
       '--bios', r.parent/'project_sources/02-mpr-17933-2-.bin',
       '--out-dir', out, '--seconds', '6',
       '--mednafen', r/'cd_environment/mednafen/AppDir/AppRun',
       '--movie-dir', '/tmp/tecmo-v9-movies',
       '--input-preload', r/'native_cd_r03/boot_analysis/input_injection/build/libtwc_sdl_input.so',
       '--input-script', w/'events/accept_p1_chord_bios.events']
with (w/'video_regression_fix'/(a.tag+'_bios_capture.log')).open('x') as log:
    result = subprocess.run([str(x) for x in cmd], cwd=r, stdout=log, stderr=subprocess.STDOUT)
receipt = json.loads((out/'run.json').read_text())
assert result.returncode == 1 and receipt['exit_code'] == 0, receipt
assert receipt['resume_verified'] is False and receipt.get('mp4'), receipt
print(json.dumps(dict(run=out.name, captured=True, visual_review_required=True,
    native_continuity_claimed=False, video_sha256=receipt['mp4']['sha256'])), flush=True)
