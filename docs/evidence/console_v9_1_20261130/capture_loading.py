#!/usr/bin/env python3
"""Capture scoped-loading regression flows against one immutable candidate."""
import argparse, json, os, subprocess, sys
from pathlib import Path
R=Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
W=R.parent/'tecmo-v9-work'
P=R/'native_cd_r03/boot_analysis/input_injection'
BIOS=R.parent/'project_sources/02-mpr-17933-2-.bin'
EMU=R/'cd_environment/mednafen/AppDir/AppRun'
sys.path.insert(0,str(R/'native_cd_r03/original_boot/diagnostics/final_review'))
from verify_chain import verify_native_state
p=argparse.ArgumentParser();p.add_argument('--build',required=True);p.add_argument('--tag',required=True);p.add_argument('--phase',choices=['cold','attract','main','p2','controls'],required=True)
a=p.parse_args();B=W/a.build;T=a.tag
manifest=json.loads((B/'payload_manifest.json').read_text())
def facts(name):
    r=json.loads((W/name/'run.json').read_text())
    return verify_native_state(Path(r['autosaves'][0]['path']),B,manifest)
def invoke(name,cmd,two=False):
    print(json.dumps({'starting':name}),flush=True)
    env=os.environ.copy()
    if two:env['TWC_MEDNAFEN_REAL']=str(EMU)
    logfile=W/'loading_scope_fix'/(name+'_capture.log')
    with logfile.open('x') as log:
        result=subprocess.run([str(x) for x in cmd],cwd=R,env=env,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:
        print(logfile.read_text()[-5000:],flush=True);raise SystemExit(result.returncode)
    s=facts(name)
    print(json.dumps({'finished':name,**{k:s[k] for k in ['scene','screen','selected_players','native_frames','completed_reads','runtime_state_u32','errors']}}),flush=True)
    return s

def take(src,dst,seconds,event=None,two=False):
    name=T+'_'+dst
    cmd=[sys.executable,R/'native_cd_r03/tools/capture_resume.py',W/(T+'_'+src),B/'game.cue','--bios',BIOS,'--out-dir',W/name,'--seconds',seconds,'--mednafen',P/'mednafen_two_pads.py' if two else EMU,'--movie-dir','/tmp/tecmo-v9-movies']
    if event:cmd+=['--input-preload',P/'build/libtwc_sdl_input.so','--input-script',W/'events'/event]
    return invoke(name,cmd,two)
def quiet(s,base):
    assert s['runtime_state_u32'][0]==0,s
    assert s['runtime_state_u32'][2:4]==base['runtime_state_u32'][2:4],(s,base)
if a.phase=='cold':
    s=invoke(T+'_cold35',[sys.executable,R/'cd_environment/run_headless.py',B/'game.cue','--bios',BIOS,'--out-dir',W/(T+'_cold35'),'--seconds',35,'--mednafen',EMU])
    assert s['scene']==1 and s['screen']==0 and s['selected_players']==0
    assert s['runtime_state_u32'][0]==0 and s['runtime_state_u32'][2]>0
elif a.phase=='attract':
    base=facts(T+'_cold35')
    quiet(take('cold35','attract12',12),base)
    quiet(take('attract12','attract20',20),base)
elif a.phase=='main':
    base=facts(T+'_cold35')
    s=take('cold35','menu',4,'start.events');assert s['screen']==1;quiet(s,base)
    s=take('menu','select',15,'confirm.events');assert s['scene']==5 and s['selected_players']==1;quiet(s,base)
    quiet(take('select','hover',8,'hover_repeat.events'),base)
    s=take('select','confirm',16,'confirm.events');quiet(s,base)
    quiet(take('confirm','view_hover',4,'view_hover.events'),base)
    s=take('confirm','match',15,'confirm.events')
    assert s['scene']==5 and s['screen']==0 and s['selected_players']==1
    assert s['runtime_state_u32'][0]==0 and s['runtime_state_u32'][2]>base['runtime_state_u32'][2]
elif a.phase=='p2':
    base=facts(T+'_match')
    s=take('match','p2_join',12,'accept_p2_start.events',True);quiet(s,base);assert s['selected_players']==3
    quiet(take('p2_join','p2_selector_start',3,'accept_p1_start.events',True),base)
    s=take('p2_join','p2_confirm',16,'accept_both_confirm.events',True)
    assert s['scene']==5 and s['screen']==0 and s['selected_players']==3
    assert s['runtime_state_u32'][0]==0 and s['runtime_state_u32'][2]>base['runtime_state_u32'][2]
elif a.phase=='controls':
    base=facts(T+'_match')
    s=take('match','pause',3,'accept_p1_start.events');assert s['screen']==4
    s=take('pause','resume',3,'accept_p1_start.events');assert s['screen']==0
    s=take('pause','return',5,'accept_pause_return_menu.events');assert s['scene']==1 and s['screen']==0 and s['selected_players']==0;quiet(s,base)
    s=take('resume','chord_title',6,'accept_p1_chord_hold.events');assert s['scene']==1 and s['screen']==0 and s['selected_players']==0;quiet(s,base)
print(json.dumps({'phase_passed':a.phase,'tag':T}),flush=True)
