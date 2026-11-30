#!/usr/bin/env python3
"""Execute one fresh audio-enabled capture, with exact frozen-disc native checks."""
import argparse,json,subprocess,sys
from pathlib import Path
R=Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
A=Path('/tmp/tecmo-v94-runs')
W=Path('/tmp/tecmo-v94-runs')
P=R/'native_cd_r03/boot_analysis/input_injection'
sys.path.insert(0,str(R/'native_cd_r03/original_boot/diagnostics/final_review'))
from verify_chain import verify_native_state,mca_memories,memory,words
p=argparse.ArgumentParser();p.add_argument('tag',choices=['ag','cd','saroo']);p.add_argument('name');p.add_argument('--source');p.add_argument('--seconds',type=float,required=True);p.add_argument('--event');p.add_argument('--av',action='store_true');p.add_argument('--observe',action='store_true');p.add_argument('--expect-screen',type=int);p.add_argument('--expect-scene',type=int);a=p.parse_args()
b=A/('build_'+a.tag+'_raw');out=W/(a.tag+'_'+a.name);manifest=json.loads((b/'payload_manifest.json').read_text())
common=['--bios',str(R.parent/'project_sources/02-mpr-17933-2-.bin'),'--mednafen',str(R/'cd_environment/mednafen/AppDir/AppRun'),'--out-dir',str(out),'--seconds',str(a.seconds)]
if a.av:
 assert a.source and not a.event
 mov=W/'movies';mov.mkdir(exist_ok=True,parents=True)
 cmd=[sys.executable,str(R/'native_cd_r03/tools/capture_audio_resume.py'),str(W/(a.tag+'_'+a.source)),str(b/'game.cue'),*common,'--movie-dir',str(mov),'--keep-movie']
elif a.observe:
 cmd=[sys.executable,str(Path(__file__).parent/'observe_audio_loading.py'),*common,'--audio','--interval','.01','--build-dir',str(b),'--repo',str(R)]
 if a.source:cmd+=['--source',str(W/(a.tag+'_'+a.source))]
 if a.event:cmd+=['--input-preload',str(P/'build/libtwc_sdl_input.so'),'--script',str(R.parent/'tecmo-v9-work/events'/a.event)]
else:
 cmd=[sys.executable,str(R/'native_cd_r03/original_boot/run_state_extended.py'),str(b/'game.cue'),*common,'--audio']
 if a.source:cmd+=['--resume-run',str(W/(a.tag+'_'+a.source))]
 if a.event:cmd+=['--input-preload',str(P/'build/libtwc_sdl_input.so'),'--input-script',str(R.parent/'tecmo-v9-work/events'/a.event)]
log=W/(a.tag+'_'+a.name+'.capture.log');log.parent.mkdir(exist_ok=True,parents=True)
with log.open('x') as f:status=subprocess.run(cmd,cwd=R,stdout=f,stderr=subprocess.STDOUT).returncode
if status:print(log.read_text()[-8000:]);raise SystemExit(status)
r=json.loads((out/'run.json').read_text());mca=Path(r['autosaves'][0]['path']);facts=verify_native_state(mca,b,manifest)
mem,fields=mca_memories(mca)
def num(addr,size=4):return int.from_bytes(memory(mem,addr,size),'big')
facts['match_active']=num(0x060792af,1);facts['task2']={'packed':num(0x06078058),'entry':num(0x06078060)}
facts['sound_bridge_words']=words(mem,manifest['kernel_symbols'],'_twc_game_adapter_report')
facts['match_timer']=num(0x0607654e,2);facts['main_iterations']=num(0x060764d8);facts['clock_gate']=num(0x06003f00)
(out/'native_facts.json').write_text(json.dumps(facts,indent=2)+'\n')
print(json.dumps({'run':out.name,'native':facts,'audio_format_valid':r.get('audio',{}).get('format_valid'),'signal':r.get('audio',{}).get('signal_classification'),'capture_validated':r.get('capture_validated',r.get('audio_recording_validated'))}),flush=True)
if a.expect_screen is not None:assert facts['screen']==a.expect_screen,facts
if a.expect_scene is not None:assert facts['scene']==a.expect_scene,facts
