#!/usr/bin/env python3
"""Extract two unmodified RGB frames or record an explicit visual review after inspection."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

WORK = Path('/tmp/tecmo-v94-runs')
LOCAL = Path(__file__).resolve().parent


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def receipt_for(name):
    run = WORK/name
    receipt = json.loads((run/'run.json').read_bytes())
    movie = run/'capture.mp4'
    require(receipt['exit_code']==0 and receipt['capture_finalized'] is True
            and not receipt.get('capture_conversion_error') and receipt['resume_requested'] is True
            and receipt['resume_verified'] is False and receipt['input_injection']['validated'] is True
            and receipt['original_autosave_unchanged'] is True and receipt['inputs_unchanged_during_run'] is True
            and Path(receipt['source_run']).resolve()==WORK/(name.split('_')[0]+'_chord_title'),
            'Expected the successfully recorded terminal chord from this profile')
    require(Path(receipt['mp4']['path']).resolve()==movie and movie.stat().st_size==receipt['mp4']['bytes']
            and sha(movie)==receipt['mp4']['sha256'], 'Recorded MP4 identity differs')
    return run, movie, receipt


def extract(name, offset):
    run, movie, receipt = receipt_for(name)
    # The receipt's video_metadata may describe the intermediate MOV. Query the final MP4.
    probe = subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
        'stream=nb_frames,avg_frame_rate','-of','json',str(movie)],text=True)
    stream = json.loads(probe)['streams'][0]
    count = int(stream['nb_frames'])
    fps = Fraction(stream['avg_frame_rate'])
    require(count>1 and 0<=offset<=fps and offset<count-1,'Choose a frame within the final second')
    directory = run/'review_frames'
    directory.mkdir(exist_ok=True)
    frames = {}
    for role, index in [('initial_title',0),('final_bios',count-1-offset)]:
        path = directory/(role+'.png')
        # A pair of sequential single-threaded decodes emits only a single PNG per process.
        # Temporary file plus atomic install keeps an interrupted decode retryable.
        with tempfile.TemporaryDirectory(dir=directory) as spool:
            new = Path(spool)/'frame.png'
            subprocess.run(['ffmpeg','-nostdin','-v','error','-threads','1','-filter_threads','1',
                '-filter_complex_threads','1','-i',str(movie),'-map','0:v:0','-an','-sn','-dn',
                '-vf',f'select=eq(n\\,{index}),format=rgb24','-frames:v','1','-c:v','png',
                '-threads','1','-update','1',str(new)],check=True)
            require(new.is_file() and new.stat().st_size>0,'Frame missing at '+str(index))
            if path.exists():
                require(sha(new)==sha(path), 'An existing reviewed image has different bytes at '+str(path))
            else:
                new.replace(path)
        frames[role]=dict(path=str(path),sha256=sha(path),frame=index,
            source='RGB pixels decoded from the verified final MP4 with no resize or crop')
    draft = {name:dict(video_sha256=receipt['mp4']['sha256'], reviewer=None, reviewed=False,
        visual_endpoint=None, game_title_visible_at_start=False, bios_cdplayer_visible_at_end=False,
        frames=frames, run_receipt_sha256=sha(run/'run.json'))}
    dest = LOCAL/'runtime'/name/'bios_pending.json'
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(draft,indent=2)+'\n')
    print(json.dumps({'pending_review':str(dest),'frames':frames},indent=2))


def attest(name, reviewer, title_observation, bios_observation):
    run, _, receipt = receipt_for(name)
    folder=LOCAL/'runtime'/name
    draft=json.loads((folder/'bios_pending.json').read_bytes())
    row=draft[name]
    require(not row['reviewed'] and row['run_receipt_sha256']==sha(run/'run.json') and
            row['video_sha256']==receipt['mp4']['sha256'], 'Stale or altered review draft')
    for role in ('initial_title','final_bios'):
        frame=row['frames'][role]
        require(Path(frame['path']).resolve()==run/'review_frames'/(role+'.png') and
                sha(Path(frame['path']))==frame['sha256'], 'Changed PNG '+role)
    require(all(v.strip() for v in (reviewer,title_observation,bios_observation)), 'Reviewer and both observations required')
    row.update(reviewed=True,reviewer=reviewer,visual_endpoint='Saturn CD player',
        game_title_visible_at_start=True,bios_cdplayer_visible_at_end=True,
        observations=dict(initial_title=title_observation,final_bios=bios_observation))
    path=folder/'bios_visual_review.json'
    with path.open('x') as out:
        out.write(json.dumps(draft,indent=2)+'\n')
    print(path)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='operation',required=True)
    first=sub.add_parser('extract')
    first.add_argument('run',choices=('cd_bios_retry2','saroo_bios'))
    first.add_argument('--offset-from-last',type=int,default=0)
    second=sub.add_parser('attest',help='Use only after personally viewing the two extracted PNGs')
    second.add_argument('run',choices=('cd_bios_retry2','saroo_bios'))
    second.add_argument('--reviewer',required=True)
    second.add_argument('--title-observation',required=True)
    second.add_argument('--bios-observation',required=True)
    args=parser.parse_args()
    if args.operation=='extract':
        extract(args.run,args.offset_from_last)
    else:
        attest(args.run,args.reviewer,args.title_observation,args.bios_observation)


if __name__=='__main__':
    main()
