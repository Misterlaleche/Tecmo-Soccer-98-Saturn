#!/usr/bin/env python3
"""Read-only, sparse contacts tied to an existing capture receipt and frozen BIN."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024*1024), b''):
            h.update(data)
    return h.hexdigest()


def review(work, tag):
    run_dir = work/tag
    receipt = run_dir/'run.json'
    run = json.loads(receipt.read_text())
    assert run['capture_finalized'] and run['exit_code'] == 0
    assert run['inputs_unchanged_during_run'] and run['resume_verified']
    assert run['resume_continuity']['verified']
    assert all(run['resume_continuity']['checks'].values())
    video = run_dir/'capture.mp4'
    assert digest(video) == run['mp4']['sha256']
    for field in ('input_images_before_run', 'input_images_after_run'):
        images = [r for r in run[field] if r['role'] == 'CUE-referenced emulator input']
        assert len(images) == 1
        frozen = Path(images[0]['path'])
        assert frozen.stat().st_size == images[0]['bytes']
        assert digest(frozen) == images[0]['sha256']
    image_identity = images[0]
    assert digest(Path(run['source_run'])/'emulator_state/mcs'/Path(run['autosaves'][0]['path']).name) == run['source_autosave_sha256']
    for row in run['autosaves']:
        assert digest(Path(row['path'])) == row['sha256']
    metadata = json.loads(subprocess.check_output([
        'ffprobe','-v','error','-select_streams','v:0','-show_entries',
        'stream=width,height,avg_frame_rate,nb_frames:format=duration','-of','json',str(video)], text=True))
    stream = metadata['streams'][0]
    num,den = map(int,stream['avg_frame_rate'].split('/'))
    count = int(stream['nb_frames'])
    assert count == run['resume_continuity']['recorded_video_frames']
    stride = round(num/den)
    chosen = sorted(set(range(0,count,stride)) | {count-1})
    out = work/'loading_scope_fix'/('visual_review_'+tag)
    out.mkdir(exist_ok=False)
    command = ['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(video),
        '-vf',f"select='not(mod(n,{stride}))+eq(n,{count-1})',scale=320:240:flags=neighbor",
        '-vsync','0','-threads','1',str(out/'sample_%04d.png')]
    subprocess.run(command,check=True)
    frames = sorted(out.glob('sample_*.png'))
    assert len(frames) == len(chosen)
    sheet = Image.new('RGB',(1280,262*math.ceil(len(frames)/4)),'#101722')
    for i,(path,number) in enumerate(zip(frames,chosen)):
        frame = Image.open(path).convert('RGB')
        tile = Image.new('RGB',(320,262),'#101722')
        tile.paste(frame,(0,0))
        ImageDraw.Draw(tile).text((5,244),f'{tag}  frame {number}  {number*den/num:.3f}s',fill='white')
        sheet.paste(tile,((i%4)*320,(i//4)*262))
    sheet.save(out/'contact.png')
    summary = dict(schema=1,tag=tag,video_sha256=run['mp4']['sha256'],
        run_sha256=digest(receipt),bin_sha256=image_identity['sha256'],
        frozen_bin=str(frozen),source_run=run['source_run'],resume_verified=True,
        original_evidence_unchanged=digest(video)==run['mp4']['sha256'],
        native_frames=[run['resume_continuity']['source_native_frames'],run['resume_continuity']['final_native_frames']],
        completed_reads=[run['resume_continuity']['source_completed_reads'],run['resume_continuity']['final_completed_reads']],
        recorded_frames=count,frame_rate=stream['avg_frame_rate'],
        samples=[dict(frame=f,seconds=f*den/num,file=p.name) for f,p in zip(chosen,frames)],
        sampling_gap_seconds=stride*den/num,command=command,
        scope='Sparse visual review. Intervening frames are not visually certified by this contact sheet.',
        observations=None,hardware_tested=False)
    (out/'review.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({k:summary[k] for k in ('tag','recorded_frames','native_frames','completed_reads','bin_sha256')}),flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('tags',nargs='+')
    args=parser.parse_args()
    for tag in args.tags:
        review(args.work.resolve(),tag)
