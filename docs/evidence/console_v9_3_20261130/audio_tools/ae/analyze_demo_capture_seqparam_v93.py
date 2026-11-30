#!/usr/bin/env python3
"""Read only: exact PCM intervals and observed RAM progression of one frozen run.
No emulator, build, test runner, recorder mutation, or expected-audio model.
V9.3 audit correction: command sequence is record byte2 &7, not byte1.
SG_DRV 1.30 skips the command word at132c..1330, reads the control number
at18f2/1910, then selects the sequence with ANDI #7 at4108.
"""
from pathlib import Path
import argparse,collections,csv,datetime,hashlib,importlib.util,json,math,struct,sys,wave
from fractions import Fraction
import numpy as np
sys.dont_write_bytecode=True
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo',type=Path,required=True)
parser.add_argument('--build',type=Path,required=True)
parser.add_argument('--run',type=Path,required=True)
parser.add_argument('--out',type=Path,required=True)
parser.add_argument('--expected-bin-sha256',required=True)
parser.add_argument('--compare',type=Path,help='Earlier post-reset timing.json; exact source identities remain separate')
args=parser.parse_args()
R=args.repo.resolve(); B=args.build.resolve(); RUN=args.run.resolve(); O=args.out.resolve()
if O.exists(): raise SystemExit('Use a new output directory; prior evidence is never overwritten')
O.mkdir(parents=True)
ANALYZER_BYTES=Path(__file__).read_bytes()
(O/'analyzer_snapshot.py').write_bytes(ANALYZER_BYTES)
RATE=44100; FPS=Fraction(60000,1001)
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return h.hexdigest()
def readjson(p):return json.loads(Path(p).read_text())
def writejson(p,d):Path(p).write_text(json.dumps(d,indent=2)+'\n')
def csvwrite(p,rows):
 if not rows:
  Path(p).write_text('');return
 with Path(p).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
receipt=readjson(RUN/'run.json');source=Path(receipt['source_run'])
prior=readjson(source/'run.json');manifest=readjson(B/'payload_manifest.json')
log=RUN.parent/(RUN.name+'_live.jsonl');meta_path=RUN.parent/(RUN.name+'_live_meta.json');meta=readjson(meta_path)
rows=[json.loads(line) for line in log.open()]
state_path=Path(receipt['autosaves'][0]['path']);source_state=Path(receipt['source_autosave_path'])
protected=[RUN/'run.json',RUN/'capture.wav',source/'run.json',source_state,state_path,log,meta_path,B/'payload_manifest.json',B/'build/kernel.bin']
protected += [Path(x['path']) for x in receipt['input_images_before_run']]
protected += [Path(receipt['argv'][-1]),Path(receipt['argv'][receipt['argv'].index('-ss.bios_na_eu')+1])]
protected=list(dict.fromkeys(protected));before_hashes={str(p):digest(p) for p in protected}
sys.path.insert(0,str(R/'cd_environment'))
from read_state_memory import load_state,memory_bytes
symbols=manifest['kernel_symbols'];kernel=(B/'build/kernel.bin').read_bytes()
def snapshot(path):
 _,_,fields,_=load_state(path);_,high=memory_bytes(fields,'WorkRAMH')
 def raw(at,n):return high[at-0x06000000:at-0x06000000+n]
 def u(at,n=4):return int.from_bytes(raw(at,n),'big')
 def words(name,n):return list(struct.unpack('>'+str(n)+'I',raw(symbols[name]['address'],n*4)))
 report=words('_twc_kernel_report',42);frame=words('_twc_native_frame_state',12)
 at=symbols['_twc_kernel_report']['address']+168;f=raw(at,40)
 file=dict(zip('caller destination bytes lba result fnv kind'.split(),struct.unpack('>7I',f[:28])));file['name']=f[28:].split(b'\0')[0].decode('ascii','replace')
 cd_names='code last_lba hirq response commands sectors_read batches fifo_bytes bytes_copied display_off_paces read_calls last_command requested_bytes capacity'.split()
 scsp={name:{'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()} for (section,name),(_,payload) in fields.items() if section=='SCSP' and name in ('RAM','SlotRegs','Slots->CurrentAddr','Slots->EnvLevel','MasterVolume','MVOL')}
 pc=fields.get(('M68K','PC'))
 return {'path':str(path),'sha256':digest(path),'kernel_matches':high[0xd00:0xd00+len(kernel)]==kernel,'report_header':report[:3],'frames':frame[8],'samples':frame[2],'clock':frame[9],'frame_error':frame[10],'main':u(0x060764d8),'error':report[4],'phase':report[3],'sequence':report[30],'completed':report[29],'file':file,'cd':dict(zip(cd_names,words('_twc_cd_status',14))),'adapter':words('_twc_game_adapter_report',13),'scene':u(0x060792a5,1),'match_active':u(0x060792af,1),'console_screen':u(0x0600948e,1),'selected':u(0x06097148,2),'demo_audio_gate':{'mode_7650e':u(0x0607650e,1),'enabled_7652c':u(0x0607652c,1),'config_3e98':u(0x06003e98)},'montage':{'variant':u(0x060792be,1),'bank':u(0x060764f0,1),'busy':u(0x06095684,1),'script_start':u(0x06095688),'script_cursor':u(0x0609568c),'task7_wait':u(0x060780aa,2)},'scsp_fields':scsp,'m68k_pc':int.from_bytes(pc[1],'little') if pc else None}
start=snapshot(source_state);end=snapshot(state_path);first,last=rows[0],rows[-1]
def nominal(frame):return float(Fraction(frame-start['frames'],1)/FPS)
def edge(before,current):return {'previous_observed_frame':before['frames'],'first_observed_frame':current['frames'],'nominal_seconds_from_source':[nominal(before['frames']),nominal(current['frames'])]}
with wave.open(str(RUN/'capture.wav'),'rb') as w:
 params=w.getparams();pcm=w.readframes(params.nframes)
assert (params.nchannels,params.sampwidth,params.framerate,params.comptype)==(2,2,RATE,'NONE')
assert len(pcm)==params.nframes*4
a=np.frombuffer(pcm,dtype='<i2').reshape(-1,2);zero=np.all(a==0,axis=1)
edges=np.diff(np.r_[False,zero,False].astype(np.int8));zstart=np.flatnonzero(edges==1);zend=np.flatnonzero(edges==-1)
zero_intervals=[{'first_sample_frame':int(s),'end_exclusive_sample_frame':int(e),'sample_frames':int(e-s),'start_seconds':int(s)/RATE,'end_exclusive_seconds':int(e)/RATE,'seconds':int(e-s)/RATE} for s,e in zip(zstart,zend)]
csvwrite(O/'exact_zero_intervals.csv',zero_intervals)
windows=[]
for s in range(0,len(a),4410):
 e=min(len(a),s+4410);w=a[s:e].astype(np.float64)
 windows.append({'first_sample_frame':s,'end_exclusive_sample_frame':e,'start_seconds':s/RATE,'end_exclusive_seconds':e/RATE,'rms_left':float(np.sqrt(np.mean(w[:,0]**2))),'rms_right':float(np.sqrt(np.mean(w[:,1]**2))),'both_zero_frames':int(zero[s:e].sum()),'any_nonzero_frames':int((~zero[s:e]).sum()),'peak_absolute':int(np.max(np.abs(w)))})
csvwrite(O/'pcm_100ms.csv',windows)
nonzero=np.flatnonzero(~zero);has_signal=len(nonzero)>0;signal_start=int(nonzero[0]) if has_signal else 0;silence_tail=int(nonzero[-1])+1 if has_signal else 0
sound_changes=[];scene_changes=[];gate_changes=[]
for i,x in enumerate(rows):
 prev=rows[i-1] if i else x
 if not i or x['adapter'][:8]!=prev['adapter'][:8]:sound_changes.append({'bracket':edge(prev,x),'adapter_words':x['adapter'][:8],'sequence':x['sequence'],'file':x['file']['name']})
 if not i or (x['display']['scene'],x['display']['match_active'],x['display']['console_screen'])!=(prev['display']['scene'],prev['display']['match_active'],prev['display']['console_screen']):scene_changes.append({'bracket':edge(prev,x),'scene':x['display']['scene'],'match_active':x['display']['match_active'],'console_screen':x['display']['console_screen'],'sequence':x['sequence'],'file':x['file']['name']})
 if not i or x['demo_audio_gate']!=prev['demo_audio_gate']:gate_changes.append({'bracket':edge(prev,x),'gate':x['demo_audio_gate']})
seqgroups=collections.OrderedDict()
for i,x in enumerate(rows):seqgroups.setdefault(x['sequence'],[]).append((i,x))
transactions=[]
for seq,pairs in seqgroups.items():
 if seq<=start['sequence']:continue
 i,head=pairs[0];prev=rows[max(i-1,0)];names=collections.Counter(x['file']['name'] for _,x in pairs);name=names.most_common(1)[0][0]
 explicit=next(((j,x) for j,x in pairs if x['phase']==5 and x['file']['result']==0 and x['completed']>=seq),None)
 completed=next(((j,x) for j,x in enumerate(rows[i:],i) if x['completed']>=seq),None)
 f=(explicit[1] if explicit else pairs[-1][1])['file']
 item={'sequence':seq,'filename':name,'request_bracket':edge(prev,head),'explicit_phase5_completion_observed':explicit is not None,'file_record':f,'observed_phases':sorted(set(x['phase'] for _,x in pairs))}
 if completed:
  j,done=completed;before=rows[max(j-1,0)]
  item.update(completion_counter_bracket=edge(before,done),completion_counter=done['completed'],nominal_duration_bounds_seconds=[max(0,nominal(before['frames'])-nominal(head['frames'])),max(0,nominal(done['frames'])-nominal(prev['frames']))],physical_bytes_copied_counter_delta=done['cd']['bytes_copied']-prev['cd']['bytes_copied'],physical_read_calls_counter_delta=done['cd']['read_calls']-prev['cd']['read_calls'])
 transactions.append(item)
writejson(O/'read_timeline.json',{'scope':'All request sequences observed; times are asynchronous native-counter brackets projected at nominal NTSC rate. Terminal file records absent when phase5 was missed. CD counters may change within a non-atomic RAM sample.','transactions':transactions})
cut_frame=float(Fraction(silence_tail,RATE)*FPS)+start['frames'];near=[x for x in rows if abs(x['frames']-cut_frame)<=4]
cut_rows=[{k:x[k] for k in ['frames','clock','main','phase','completed','sequence','file','adapter','demo_audio_gate','display']} for x in near]
frame_diffs=[b['frames']-a['frames'] for a,b in zip(rows,rows[1:])]
missing_frames=(last['frames']-first['frames']+1)-len(set(x['frames'] for x in rows))
checks={
 'bin_matches_requested_sha256':digest(B/'game.bin')==args.expected_bin_sha256,
 'cue_bios_and_images_match_receipt':digest(Path(receipt['argv'][-1]))==receipt['cue_sha256'] and digest(Path(receipt['argv'][receipt['argv'].index('-ss.bios_na_eu')+1]))==receipt['bios_sha256'] and all(digest(Path(x['path']))==x['sha256'] for x in receipt['input_images_before_run']),
 'source_receipt_hash_matches':digest(source/'run.json')==receipt['source_run_report_sha256'],
 'source_state_hash_matches_both_receipts':start['sha256']==receipt['source_autosave_sha256']==prior['autosaves'][0]['sha256'],
 'source_copy_before_run_matches_source':next(x for x in receipt['copied_resume_files'] if x['relative_path'].endswith('.mca'))['copied_sha256_before_run']==start['sha256'],
 'result_state_hash_matches_receipt':end['sha256']==receipt['autosaves'][0]['sha256'],
 'both_states_exact_initialized_kernel':start['kernel_matches'] and end['kernel_matches'] and digest(B/'build/kernel.bin')==manifest['kernel_sha256'],
 'report_identity_matches_manifest':start['report_header']==end['report_header']==[0x54574b34,manifest['report_version'],manifest['report_bytes']],
 'observer_trace_hash_matches_metadata':digest(log)==meta['log_sha256'],
 'observer_attached_without_read_error':meta['attached'] and meta['read_error'] is None,
 'first_observed_counts_continue_source':first['frames']>=start['frames'] and first['clock']>=start['clock'] and first['main']>=start['main'] and first['completed']==start['completed'] and first['sequence']==start['sequence'],
 'first_observed_file_cd_sound_gate_match_source':all(first[k]==start[k] for k in ['file','cd','adapter','demo_audio_gate']),
 'first_observed_scene_matches_source':first['display']['scene']==start['scene'] and first['selected']==start['selected'],
 'trace_native_frames_monotonic':min(frame_diffs)>=0,
 'trace_completed_sequence_monotonic':all(b['completed']>=a['completed'] and b['sequence']>=a['sequence'] for a,b in zip(rows,rows[1:])),
 'last_observed_frame_read_file_sound_match_result_state':all(last[k]==end[k] for k in ['frames','samples','clock','completed','sequence','file','adapter','demo_audio_gate']),
 'no_observed_error':all(x['error']==0 and x['cd']['code']==0 and x['adapter'][1]==0 for x in rows) and start['error']==end['error']==start['frame_error']==end['frame_error']==0,
 'no_injected_or_observed_controller_press':not receipt.get('input_injection') and all(x['game_held']==0 and x['game_pressed']==0 for x in rows),
 'emulator_exit_zero':receipt['exit_code']==0,
 'pcm_hash_matches_receipt':hashlib.sha256(pcm).hexdigest()==receipt['audio']['pcm_sha256'],
 'wav_hash_matches_receipt':digest(RUN/'capture.wav')==receipt['audio']['sha256']
}
frame_delta=end['frames']-start['frames'];nominal_samples=Fraction(frame_delta,1)/FPS*RATE;sample_difference=Fraction(params.nframes,1)-nominal_samples
checks['pcm_native_frame_delta_agree_within_one_nominal_frame']=abs(sample_difference)<=Fraction(RATE,1)/FPS
short_zeros=[x['sample_frames'] for x in zero_intervals if x['sample_frames']<RATE/10]
summary={'schema':2,'generation':'post_reset','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'analyzer_path':str(Path(__file__).resolve()),'analyzer_sha256':hashlib.sha256(ANALYZER_BYTES).hexdigest(),'expected_bin_sha256':args.expected_bin_sha256,'run':str(RUN),'baseline_build':str(B),'protected_sha256_before_analysis':before_hashes,'original_helper_status':{'emulator_exit_code':receipt['exit_code'],'helper_exit':meta['helper_exit'],'resume_verified':receipt['resume_verified'],'audio_recording_validated':receipt['audio_recording_validated'],'observer_success':meta['observer_success'],'failing_resume_checks':[k for k,v in receipt['resume_continuity']['checks'].items() if not v],'unchanged_by_this_analysis':True},'independent_checks':checks,'all_independent_checks_pass':all(checks.values()),'source':start,'final':end,'first_observed':{k:first[k] for k in ['frames','clock','main','completed','sequence','file','cd','adapter','demo_audio_gate','display','host_elapsed']},'trace':{'rows':len(rows),'first_frame':first['frames'],'last_frame':last['frames'],'distinct_frames':len(set(x['frames'] for x in rows)),'unobserved_native_frame_numbers_between_first_last':missing_frames,'adjacent_frame_deltas':dict(collections.Counter(frame_diffs)),'sequences_first_last':[min(seqgroups),max(seqgroups)],'sequences_observed':len(seqgroups),'sequences_missing':sorted(set(range(min(seqgroups),max(seqgroups)+1))-set(seqgroups)),'new_transactions':len(transactions),'new_transactions_explicit_phase5':sum(x['explicit_phase5_completion_observed'] for x in transactions),'new_transactions_bounded_by_completion_counter':sum('completion_counter_bracket' in x for x in transactions),'scene_changes':scene_changes,'gate_changes':gate_changes,'sound_adapter_changes':sound_changes},'pcm':{'path':str(RUN/'capture.wav'),'sha256':digest(RUN/'capture.wav'),'pcm_sha256':hashlib.sha256(pcm).hexdigest(),'sample_frames':params.nframes,'duration_seconds':params.nframes/RATE,'channels':2,'rate':RATE,'channels_identical':bool(np.array_equal(a[:,0],a[:,1])),'both_zero_sample_frames':int(zero.sum()),'any_nonzero_sample_frames':int((~zero).sum()),'exact_zero_interval_count':len(zero_intervals),'zero_intervals_at_least_100ms':[x for x in zero_intervals if x['sample_frames']>=RATE/10],'short_zero_interval_count':len(short_zeros),'longest_short_zero_samples':max(short_zeros) if short_zeros else 0,'nonzero_signal_detected':has_signal,'first_nonzero_sample_frame':signal_start if has_signal else None,'last_nonzero_sample_frame':silence_tail-1 if has_signal else None,'signal_window_start_seconds':signal_start/RATE if has_signal else None,'signal_window_end_exclusive_seconds':silence_tail/RATE if has_signal else None,'signal_window_duration_seconds':(silence_tail-signal_start)/RATE,'final_pcm16_rail_sample_count':int(((a==-32768)|(a==32767)).sum()),'listening_performed':False,'musical_semantics_evaluated':False},'nominal_alignment':{'formula':'seconds=(native_frame-source_native_frame)/(60000/1001)','fps':'60000/1001','source_frame':start['frames'],'native_frame_delta':frame_delta,'nominal_frame_duration_seconds':float(Fraction(frame_delta,1)/FPS),'pcm_samples_minus_nominal':float(sample_difference),'sample_difference_exact':str(sample_difference),'pcm_cut_projected_native_frame':cut_frame if has_signal else None,'scope':'Counter/PCM duration agreement and a nominal projection from the copied-state source, not independently recorded audiovisual timestamps or exact call timing. Host timestamps are not used for elapsed emulated time.'},'cut_context_observations':cut_rows if has_signal else [],'source_to_final_cd_deltas':{k:end['cd'][k]-start['cd'][k] for k in ['commands','sectors_read','batches','fifo_bytes','bytes_copied','read_calls']},'limits':['No video captured in this run: no new black-pixel durations or audiovisual scene labels.','No true audition or reference soundtrack comparison.','Observed gate/SMPC values do not log every SCSP music command.','RAM observations are asynchronous and contain frame gaps; brackets do not establish exact CPU instruction times.','Montage cursor is a visual-script pointer, not the SCSP musical-event cursor.','The original helper failure is retained. The independent evidence combines early baseline retention, whole-run monotone progression, exact image/kernel identity and PCM/native-frame duration agreement; it does not rewrite the capture receipt.']}

# Additional post-reset evidence. Old reports and lost-raw identities are not reused.
checks.update({
 'observer_build_manifest_matches_exact_build':meta['build']['manifest_sha256']==digest(B/'payload_manifest.json') and Path(meta['build']['directory']).resolve()==B,
 'observer_kernel_matches_exact_build':meta['build']['kernel_sha256']==digest(B/'build/kernel.bin'),
 'source_and_result_disc_identities_match':prior['cue_sha256']==receipt['cue_sha256'] and prior['bios_sha256']==receipt['bios_sha256'] and [(x.get('cue_type'),x['sha256'],x['bytes']) for x in prior['input_images_before_run']]==[(x.get('cue_type'),x['sha256'],x['bytes']) for x in receipt['input_images_before_run']],
 'capture_sound_enabled':receipt['argv'][receipt['argv'].index('-sound')+1]=='1' and receipt.get('sound_enabled') is True,
 'receipt_images_unchanged_during_capture':receipt['input_images_before_run']==receipt['input_images_after_run'] and receipt['inputs_unchanged_during_run'] is True,
})
summary['all_independent_checks_pass']=all(checks.values())
summary['nominal_alignment']['within_one_sample']=abs(sample_difference)<=1
summary['nominal_alignment']['duration_consistency_tolerance_samples']=float(Fraction(RATE,1)/FPS)
summary['nominal_alignment']['duration_consistency_tolerance_note']='One nominal video frame, declared before comparing candidates; exact residual is retained. Sub-sample equality is not required of independent PCM resampling/phase rounding.'
montage_changes=[];busy_windows=[];opened=None
for i,x in enumerate(rows):
 m=x.get('montage');prev=rows[max(i-1,0)];pm=prev.get('montage')
 if m is None:continue
 stablekeys=('variant','bank','busy','script_start','script_cursor')
 if not i or any(m[k]!=pm[k] for k in stablekeys):
  montage_changes.append({'bracket':edge(prev,x),'scene':x['display']['scene'],'montage':m,'sequence':x['sequence'],'file':x['file']['name']})
 if m['busy'] and (not i or not pm['busy']):
  opened={'begin':edge(prev,x),'start_montage':m,'start_scene':x['display']['scene'],'censored_start':i==0}
 if not m['busy'] and i and pm['busy'] and opened is not None:
  opened.update(end=edge(prev,x),end_montage=m,end_scene=x['display']['scene'],censored_end=False)
  busy_windows.append(opened);opened=None
if opened is not None:
 opened.update(end=edge(last,last),end_montage=last['montage'],end_scene=last['display']['scene'],censored_end=True);busy_windows.append(opened)
for w in busy_windows:
 w['duration_frame_bounds']=[max(0,w['end']['previous_observed_frame']-w['begin']['first_observed_frame']),max(0,w['end']['first_observed_frame']-w['begin']['previous_observed_frame'])]
 w['duration_seconds_bounds']=[float(Fraction(v,1)/FPS) for v in w['duration_frame_bounds']]
 w['end_classification']='busy fell on a neutral-input capture' if not w['censored_end'] and checks['no_injected_or_observed_controller_press'] else 'censored or input-driven; see trace'
 lo=w['begin']['nominal_seconds_from_source'][1];hi=w['end']['nominal_seconds_from_source'][1]
 intersections=[]
 for z in zero_intervals if has_signal else []:
  s=max(z['start_seconds'],lo,signal_start/RATE);e=min(z['end_exclusive_seconds'],hi)
  if e-s>=.1:intersections.append({'start_seconds':s,'end_exclusive_seconds':e,'seconds':e-s})
 w['zero_intervals_at_least_100ms_after_first_signal_during_busy_nominal']=intersections
 w['total_seconds_of_those_intervals']=sum(z['seconds'] for z in intersections)
summary['montage']={'changes':montage_changes,'busy_windows':busy_windows,'source':start['montage'],'final':end['montage'],'scope':'Live HWRAM montage states with native-frame brackets. Visual-script cursor changes are distinct from musical-event cursor changes. Busy falling edge with neutral input identifies an observed end of the scripted activity; no rendered-frame assertion.'}
summary['read_service_duration_seconds_bounds']=[sum(t['nominal_duration_bounds_seconds'][i] for t in transactions if 'nominal_duration_bounds_seconds' in t) for i in (0,1)]

# Obtain the exact driver from this frozen build's ISO. This anchors SCSP word serialization.
def iso_file(name):
 iso=(B/'game.iso').read_bytes();pvd=iso[16*2048:17*2048]
 if pvd[:7]!=b'\x01CD001\x01':raise ValueError('Unsupported ISO primary descriptor')
 root=pvd[156:190];lba=int.from_bytes(root[2:6],'little');size=int.from_bytes(root[10:14],'little');directory=iso[lba*2048:lba*2048+size]
 pos=0;found=[]
 while pos<len(directory):
  n=directory[pos]
  if not n:pos=((pos//2048)+1)*2048;continue
  r=directory[pos:pos+n];pos+=n
  if r[25]&2:continue
  actual=r[33:33+r[32]].decode('ascii','replace')
  if actual.split(';')[0]!=name:continue
  at=int.from_bytes(r[2:6],'little')*2048;count=int.from_bytes(r[10:14],'little')
  found.append((actual,iso[at:at+count]))
 if len(found)!=1:raise ValueError('Need exactly one root resource '+name)
 return found[0]
driver_name,driver=iso_file('SG_DRV.DAT');seq_name,seq_asset=iso_file('SE_05.SEQ')
required_driver='5e7f7b6b2275afaffe351267fbd382a949b12250a6feabfb36f53b030b2d3000'
def tempo_state(cpu):
 def u(at,n=4):return int.from_bytes(cpu[at:at+n],'big')
 pointer=u(0x450);base=pointer+0x2100
 if not 0<=base<=len(cpu)-0x60:return {'valid_address':False,'pointer_0450':pointer,'base':base}
 return {'valid_address':True,'pointer_0450':pointer,'base':base,'record_cpu_hex':cpu[base:base+0x60].hex(),'resolution':u(base+6,2),'tempo_microseconds':u(base+8),'last_tempo_delta':u(base+0x0c),'advance_Q8':u(base+0x14),'event_countdown':u(base+0x18),'tempo_countdown':u(base+0x1c),'base_advance_Q8':u(base+0x30),'map':'Sequence0: BE32[SCSP0450]+2100; other sequences have stride60'}

def sound_snapshot(path,tag):
 _,_,fields,_=load_state(path);serialized=fields[('SCSP','RAM')][1]
 cpu=bytearray(len(serialized));cpu[::2]=serialized[1::2];cpu[1::2]=serialized[::2];cpu=bytes(cpu)
 def u(at,n=4):return int.from_bytes(cpu[at:at+n],'big')
 rawring=serialized[0x800:0x1000];ring=cpu[0x800:0x1000];(O/(tag+'_scsp_ring_serialized.bin')).write_bytes(rawring)
 index=u(0x41a,2);valid_index=0<=index<0x800 and index%16==0
 records=[{'slot':i,'address':f'0x{0x800+i*16:05x}','raw_serialized_hex':rawring[i*16:(i+1)*16].hex(),'cpu_big_endian_hex':ring[i*16:(i+1)*16].hex(),'nonzero':any(ring[i*16:(i+1)*16]),'command_id':ring[i*16],'sequence_parameter':(ring[i*16+2] & 7)} for i in range(128)]
 used=[r for r in records if r['nonzero']];prefix_only=valid_index and all(not r['nonzero'] for r in records[index//16:])
 if valid_index:
  order=(records[:index//16] if prefix_only else records[index//16:]+records[:index//16]);order=[r for r in order if r['nonzero']]
 else:order=[]
 starts=[i for i,r in enumerate(order) if r['command_id']==1 and r['sequence_parameter']==0]
 stops_after=[r for i,r in enumerate(order) if starts and i>starts[-1] and r['command_id']==2 and r['sequence_parameter']==0]
 descriptors=[]
 for n in range(8):
  base=0x4d7c+32*n;words=[u(base+k*4) for k in range(6)]
  desc={'sequence':n,'work_address':f'0x{base:05x}','cpu_big_endian_hex':cpu[base:base+32].hex(),'raw_serialized_hex':serialized[base:base+32].hex(),'status_byte_at_0780_plus_2n':u(0x780+2*n,1),'paired_byte':u(0x781+2*n,1),'event_cursor':words[0],'saved_event_loop_start':words[1],'reference_return':words[2],'event_base':words[3],'next_tempo':words[4],'saved_tempo_loop_start':words[5],'reference_counter':u(base+0x18,1)}
  desc['cursor_bytes_hex']=cpu[words[0]:words[0]+16].hex() if 0<=words[0]<=len(cpu)-16 else None
  descriptors.append(desc)
 asset_at=cpu.find(seq_asset);asset_at2=cpu.find(seq_asset,asset_at+1) if asset_at>=0 else -1
 return {'mca_path':str(path),'mca_sha256':digest(path),'serialized_scsp_ram_sha256':hashlib.sha256(serialized).hexdigest(),'word_serialization':{'method':'swap each serialized 16-bit word','serialized_prefix32':serialized[:32].hex(),'cpu_prefix32':cpu[:32].hex(),'frozen_driver_prefix32':driver[:32].hex(),'prefix_matches_exact_driver':cpu[:32]==driver[:32],'driver_sha256':hashlib.sha256(driver).hexdigest(),'known_driver_130_map_applies':hashlib.sha256(driver).hexdigest()==required_driver},'history':{'next_write_offset':index,'valid_index':valid_index,'nonzero_record_count':len(used),'unused_suffix_all_zero':prefix_only,'ordered_nonzero_records':order,'last_start_sequence0_index_in_order':starts[-1] if starts else None,'stop_sequence0_records_after_last_start':stops_after,'ring_raw_file':str(O/(tag+'_scsp_ring_serialized.bin')),'ring_raw_sha256':hashlib.sha256(rawring).hexdigest(),'scope':'Driver circular history only. Prefix with an all-zero suffix is recorded as observed; absence of older/overwritten commands is not independently guaranteed. Current-command buffer is not counted as already processed history.'},'current_command_buffer_0420_hex':cpu[0x420:0x430].hex(),'position_sequence0_raw_07b0':u(0x7b0,2),'sequence_states':descriptors,'tempo_sequence0':tempo_state(cpu),'mvol_raw_byte':fields[('SCSP','MVOL')][1].hex(),'m68k_pc':int.from_bytes(fields[('M68K','PC')][1],'little'),'demo_seq_asset':{'iso_identifier':seq_name,'sha256':hashlib.sha256(seq_asset).hexdigest(),'bytes':len(seq_asset),'full_asset_match_offset':asset_at if asset_at>=0 else None,'full_asset_match_unique':asset_at>=0 and asset_at2<0},'scope':'Endpoint SCSP state, not a live musical-pointer trace. A saved loop pointer proves marker state only; backward references can also reduce event cursor. Loop repetition requires time-series/capture evidence plus static control-flow analysis.'}
summary['sound_endpoints']={'source':sound_snapshot(source_state,'source'),'final':sound_snapshot(state_path,'final')}
summary['sound_map_provenance']={'driver_sha256_required':required_driver,'state_base':'0x4d7c+32*n','status_base':'0x0780+2*n','ring':'0x0800..0x1000','ring_index':'0x041a','reference':str(R.parent/'tecmo-v93-work/analysis_demo/sg_drv_130_linear_disassembly.txt'),'reference_sha256':digest(R.parent/'tecmo-v93-work/analysis_demo/sg_drv_130_linear_disassembly.txt'),'limits':'Map supplied and verified by the independent sound investigation against driver1.30; no pointer semantic inferred from numeric direction alone.'}
summary['observation_status']={'old_pre_reset_evidence_reused':False,'original_helper_false_retained':receipt.get('resume_verified') is False,'independent_continuation_evidence_passes':all(checks.values()),'full_audition_performed':False,'video_frame_timeline_available':False}

if args.compare:
 reference_path=args.compare.resolve();reference=readjson(reference_path)
 if reference.get('generation')!='post_reset':raise ValueError('Comparison requires an explicitly post-reset audit')
 def compact(s,path):
  windows=s['montage']['busy_windows'];f=s['sound_endpoints']['final']
  return {'audit':str(path),'audit_sha256':digest(path) if path.exists() else None,'run':s['run'],'bin_sha256':s['expected_bin_sha256'],'source_mca_sha256':s['source']['sha256'],'final_mca_sha256':s['final']['sha256'],'wav_sha256':s['pcm']['sha256'],'independent_checks_pass':s['all_independent_checks_pass'],'pcm_duration_seconds':s['pcm']['duration_seconds'],'first_signal_seconds':s['pcm']['signal_window_start_seconds'],'last_signal_end_seconds':s['pcm']['signal_window_end_exclusive_seconds'],'signal_span_seconds':s['pcm']['signal_window_duration_seconds'],'long_zero_intervals':s['pcm']['zero_intervals_at_least_100ms'],'busy_windows':[{'duration_seconds_bounds':w['duration_seconds_bounds'],'end_classification':w['end_classification'],'censored_start':w['censored_start'],'censored_end':w['censored_end'],'start_variant':w['start_montage']['variant'],'end_variant':w['end_montage']['variant'],'zero_seconds_after_first_signal_during_busy':w['total_seconds_of_those_intervals']} for w in windows],'read_service_duration_seconds_bounds':s['read_service_duration_seconds_bounds'],'new_logical_requests':s['trace']['new_transactions'],'cd_deltas':s['source_to_final_cd_deltas'],'processed_history_command_ids':[r['command_id'] for r in f['history']['ordered_nonzero_records']],'sequence0_stop_after_start_count':len(f['history']['stop_sequence0_records_after_last_start']),'sequence0_final':f['sequence_states'][0],'sequence0_tempo':f.get('tempo_sequence0'),'demo_asset_sha256':f['demo_seq_asset']['sha256']}
 ref=compact(reference,reference_path);candidate=compact(summary,O/'timing.json')
 if ref['sequence0_tempo'] is None:
  reference_state=Path(reference['final']['path'])
  if reference_state.exists() and digest(reference_state)==reference['final']['sha256']:
   _,_,reference_fields,_=load_state(reference_state);raw=reference_fields[('SCSP','RAM')][1]
   cpu=bytearray(len(raw));cpu[::2]=raw[1::2];cpu[1::2]=raw[::2]
   ref['sequence0_tempo']=tempo_state(bytes(cpu));ref['tempo_supplement_basis']='Read now from the exact reference MCA; prior report was not modified.'

 rb=reference['read_service_duration_seconds_bounds'];cb=summary['read_service_duration_seconds_bounds']
 comparison={'schema':1,'reference':ref,'candidate':candidate,'read_service_reduction_seconds_bounds':[rb[0]-cb[1],rb[1]-cb[0]],'limits':['Different exact frozen builds are kept separate; no state is transferred between builds.','Align by montage boundaries/variant, not requested host duration or PCM zero alone.','PCM activity is not a musical-quality/listening judgement.','Endpoint saved-loop state alone does not count actual event-loop wraps.']}
 writejson(O/'comparison.json',comparison)

summary['protected_inputs_unchanged_after_analysis']=all(digest(Path(p))==h for p,h in before_hashes.items())
writejson(O/'timing.json',summary)
if args.compare:
 comparison['candidate']['audit_sha256']=digest(O/'timing.json')
 writejson(O/'comparison.json',comparison)
print(json.dumps({'independent_checks':checks,'all_independent_checks_pass':summary['all_independent_checks_pass'],'protected_unchanged':summary['protected_inputs_unchanged_after_analysis'],'source_frames':start['frames'],'first_frames':first['frames'],'last_frames':end['frames'],'sample_difference':str(sample_difference),'zero_intervals':len(zero_intervals),'longest_short_zero_samples':summary['pcm']['longest_short_zero_samples'],'phase5_explicit_new':summary['trace']['new_transactions_explicit_phase5'],'completed_counter_bounded':summary['trace']['new_transactions_bounded_by_completion_counter'],'cd_deltas':summary['source_to_final_cd_deltas'],'output':str(O)}))
