#!/usr/bin/env python3
"""Serial exact-image acceptance. Never runs two emulators concurrently."""
import argparse
import json
from pathlib import Path
import subprocess

R=Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
N=Path(__file__).resolve().parent
T=Path('/tmp/tecmo-v94-runs')
P=R/'native_cd_r03/boot_analysis/input_injection'
p=argparse.ArgumentParser()
p.add_argument('tag',choices=['ag','cd','saroo'])
p.add_argument('phase',choices=['flow','demo','controls','video','demo_exit'])
a=p.parse_args()
B=T/f'build_{a.tag}_raw'

def run(name,cmd,expected=0):
    with (T/(a.tag+'_'+name+'.flow.log')).open('x') as log:
        status=subprocess.run(cmd,cwd=R,stdout=log,stderr=subprocess.STDOUT).returncode
    print(json.dumps({'run':a.tag+'_'+name,'exit':status}),flush=True)
    if expected is not None and status!=expected:
        raise RuntimeError('Unexpected helper status: '+name)

def capture(name,source,seconds,event=None,screen=None,scene=None,observe=False):
    cmd=['python3',str(N/'capture_audio_flow.py'),a.tag,name,'--seconds',str(seconds)]
    if source:cmd+=['--source',source]
    if event:cmd+=['--event',event]
    if screen is not None:cmd+=['--expect-screen',str(screen)]
    if scene is not None:cmd+=['--expect-scene',str(scene)]
    if observe:cmd+=['--observe']
    run(name,cmd)

def video(name,source,seconds,event=None,terminal=False):
    (T/'movies').mkdir(exist_ok=True)
    cmd=['python3',str(R/'native_cd_r03/tools/capture_resume.py'),str(T/f'{a.tag}_{source}'),str(B/'game.cue'),
        '--bios',str(R.parent/'project_sources/02-mpr-17933-2-.bin'),'--mednafen',str(R/'cd_environment/mednafen/AppDir/AppRun'),
        '--out-dir',str(T/f'{a.tag}_{name}'),'--seconds',str(seconds),'--movie-dir',str(T/'movies')]
    if event:cmd+=['--input-preload',str(P/'build/libtwc_sdl_input.so'),'--input-script',str(R.parent/'tecmo-v9-work/events'/event)]
    # A genuine terminal BIOS state cannot pass the native-resume check.
    run(name,cmd,expected=1 if terminal else 0)
    report=json.loads((T/f'{a.tag}_{name}/run.json').read_text())
    assert report['exit_code']==0 and report['inputs_unchanged_during_run'] and report['original_autosave_unchanged']
    assert report['capture_finalized'] and 'capture_conversion_error' not in report
    if event:assert report['input_injection']['validated']
    if terminal:assert not report['resume_verified']
    out=N/'analysis_video'/f'{a.tag}_{name}'
    run(name+'_video_review',['python3',str(R/'native_cd_r03/original_boot/diagnostics/final_review/review_video.py'),
        str(T/f'{a.tag}_{name}/capture.mp4'),'--out',str(out),'--step','2'])

def cold_video():
    name='cold_video'
    run(name,['python3',str(R/'cd_environment/run_headless.py'),str(B/'game.cue'),
        '--bios',str(R.parent/'project_sources/02-mpr-17933-2-.bin'),'--mednafen',str(R/'cd_environment/mednafen/AppDir/AppRun'),
        '--out-dir',str(T/f'{a.tag}_{name}'),'--seconds','28'])
    run(name+'_video_review',['python3',str(R/'native_cd_r03/original_boot/diagnostics/final_review/review_video.py'),
        str(T/f'{a.tag}_{name}/capture.mp4'),'--out',str(N/'analysis_video'/f'{a.tag}_{name}'),'--step','1'])

if a.phase=='flow':
    capture('title',None,28,screen=0,scene=1,observe=True)
    capture('menu','title',4,'start.events',screen=1,observe=True)
    capture('select','menu',12,'confirm.events',scene=5,observe=True)
    capture('view_ready','select',12,'confirm.events',observe=True)
    capture('match_ready','view_ready',12,'confirm.events',scene=5,screen=0,observe=True)
elif a.phase=='demo':
    cmd=['python3',str(N/'observe_audio_loading.py'),'--source',str(T/f'{a.tag}_title'),'--out-dir',str(T/f'{a.tag}_demo'),
        '--seconds','180','--interval','.01','--audio','--build-dir',str(B),'--repo',str(R),
        '--bios',str(R.parent/'project_sources/02-mpr-17933-2-.bin'),'--mednafen',str(R/'cd_environment/mednafen/AppDir/AppRun')]
    run('demo',cmd,expected=None)
    # Do not overwrite the long-resume helper's conservative false flag.
    # Independent live-counter/MCA/PCM evidence is required before acceptance.
    report=json.loads((T/f'{a.tag}_demo/run.json').read_text())
    assert report['exit_code']==0 and report['inputs_unchanged_during_run'] and report['audio']['format_valid']
elif a.phase=='controls':
    capture('pause','match_ready',3,'accept_p1_start.events',screen=4)
    capture('pause_hold','pause',3,screen=4)
    capture('resume','pause_hold',3,'accept_p1_start.events',screen=0)
    capture('return','pause_hold',5,'accept_pause_return_menu.events',scene=1,screen=0)
    capture('chord_title','resume',6,'accept_p1_chord_hold.events',scene=1,screen=0,observe=True)
    video('bios','chord_title',6,'accept_p1_chord_bios.events',terminal=True)
elif a.phase=='video':
    cold_video()
    video('select_video','menu',12,'confirm.events')
    video('view_video','select',16,'confirm.events')
    video('match_video','view_ready',12,'confirm.events')
elif a.phase=='demo_exit':
    capture('title_idle','title',8,observe=True)
    capture('demo_mid','title_idle',12,observe=True)
    capture('demo_start_exit','demo_mid',5,'accept_p1_start.events',scene=1,observe=True)
