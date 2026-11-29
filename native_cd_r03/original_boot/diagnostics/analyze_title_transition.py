#!/usr/bin/env python3
"""Verify and compare a frozen-build title-to-selector RAM observation chain.

Only reads saved states, receipts, live observer logs, ELF/BIN, ISO and resources.
Every event duration is a native VBlank-counter interval with sampled brackets.
Seconds are explicitly approximate at 60 Hz. No host-time speed inference.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def fnv(data):
    value=2166136261
    for byte in data:value=((value^byte)*16777619)&0xffffffff
    return value

def iso_index(path):
    data=path.read_bytes();pvd=data[16*2048:17*2048]
    if pvd[:7]!=b'\x01CD001\x01':raise ValueError('Not a primary ISO9660 volume')
    root=int.from_bytes(pvd[158:162],'little');size=int.from_bytes(pvd[166:170],'little')
    if root!=int.from_bytes(pvd[162:166],'big') or size!=int.from_bytes(pvd[170:174],'big'):raise ValueError('Invalid root endian pairs')
    entries={}
    for sector in range((size+2047)//2048):
        block=data[(root+sector)*2048:(root+sector+1)*2048];pos=0
        while pos<len(block) and block[pos]:
            length=block[pos];record=block[pos:pos+length]
            if length<34 or pos+length>2048 or record[32]>length-33:raise ValueError('Invalid directory record')
            name=record[33:33+record[32]].decode('ascii').removesuffix(';1')
            lba=int.from_bytes(record[2:6],'little');count=int.from_bytes(record[10:14],'little')
            if lba!=int.from_bytes(record[6:10],'big') or count!=int.from_bytes(record[14:18],'big'):raise ValueError('Invalid file endian pairs')
            entries[name]={'lba':lba,'bytes':count,'root_sector_index':sector}
            pos+=length
    return entries,{'lba':root,'bytes':size,'sectors':(size+2047)//2048}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--build-dir',type=Path,required=True)
    p.add_argument('--source-run',type=Path,required=True)
    p.add_argument('--segment-run',type=Path,action='append',required=True)
    p.add_argument('--epr',type=Path,required=True)
    p.add_argument('--batch-sectors',type=int,required=True)
    p.add_argument('--cold-trace',type=Path,action='append',default=[])
    p.add_argument('--right-acceptance',type=Path)
    p.add_argument('--compare',type=Path)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():p.error('Use a new output path')
    if not 1<=a.batch_sectors<=180:p.error('Batch capacity must be 1..180')
    sys.path.insert(0,str(a.repo/'native_cd_r03/original_boot/diagnostics'))
    import inspect_input_progress as ip
    b=ip.Build(a.build_dir,a.repo);kernel_sha=ip.sha(b.kernel)
    epr=a.epr.read_bytes()
    if ip.sha(epr)!=ip.EPR_SHA:raise ValueError('Wrong original program EPR')
    entries,root=iso_index(a.build_dir/'game.iso')
    checks=[]
    def check(label,value):
        checks.append({'name':label,'passed':bool(value)})
    runs=[a.source_run,*a.segment_run]
    snapshots=[ip.inspect_capture(path,b) for path in runs]
    check('Every captured resident and original input-order span matches the frozen build',all(s['frozen_resident_matches'] for s in snapshots))
    check('Every state has its exact successful unchanged-disc receipt',all(s['receipt']['exit_code']==0 and s['receipt']['inputs_unchanged_during_run'] and s['receipt']['state_hash_in_receipt'] for s in snapshots))
    check('Every segment is a verified direct continuation of its actual predecessor',all(after['receipt']['resume_verified'] and after['receipt']['resume_requested'] and after['receipt']['source_autosave_sha256']==before['actual_mca_sha256'] for before,after in zip(snapshots,snapshots[1:])))
    check('All executed disc identities equal the supplied frozen BIN',all(s['receipt']['executed_disc_sha256']==digest(a.build_dir/'game.bin') for s in snapshots))
    check('Input, kernel and CD errors remain zero',all(s['report']['error']==s['frame']['last_error']==s['native_input']['last_error']==s['cd_status']['code']==0 for s in snapshots))
    _,_,fields,_=b.load_state(Path(snapshots[0]['state']));_,source_ram=b.memory_bytes(fields,'WorkRAMH')
    source_tasks={str(i):ip.task_state(source_ram,i) for i in (0,1,2)}
    check('Source is the original title display and its START polling wait',source_tasks['0']['entry']==0x0600528a and source_tasks['1'].get('frame',{}).get('pr')==0x06006c0c and ip.uint(source_ram,0x060792a5,1)==1 and snapshots[0]['game']['selected_players']==0)
    spans=[]
    for label,lo,hi in [('title_loader',0x51d4,0x5228),('title_wait',0x6bcc,0x6c30),('selector_entry',0x85e6,0x8630),('p1_selector_input_loop',0x51ab8,0x51c3e)]:
        matching=source_ram[lo:hi]==epr[lo:hi]
        check('Original EPR span '+label,matching)
        spans.append({'label':label,'start':f'0x{0x06000000+lo:08x}','end_exclusive':f'0x{0x06000000+hi:08x}','sha256':ip.sha(epr[lo:hi]),'captured_memory_matches_epr':matching})
    traces=[];trace_sources=[]
    def load_trace(path):
        meta_path=path.with_name(path.stem+'_meta.json')
        meta=json.loads(meta_path.read_text());rows=[json.loads(x) for x in path.read_text().splitlines() if x.strip()]
        if not rows:raise ValueError('Empty observer trace: '+str(path))
        check('Observer identity and successful capture: '+path.name,meta['attached'] and meta['helper_exit']==0 and meta['build']['kernel_sha256']==kernel_sha and meta['log_sha256']==digest(path))
        check('Native counters and read sequence are monotone: '+path.name,all(x['frames']<=y['frames'] and x['main']<=y['main'] and x['completed']<=y['completed'] and x['sequence']<=y['sequence'] for x,y in zip(rows,rows[1:])))
        trace_sources.append({'path':str(path.resolve()),'sha256':digest(path),'meta_path':str(meta_path.resolve()),'meta_sha256':digest(meta_path),'observer_sha256':meta['observer_sha256'],'rows':len(rows)})
        return rows
    for run,before,after in zip(a.segment_run,snapshots,snapshots[1:]):
        path=run.parent/(run.name+'_live.jsonl');rows=load_trace(path)
        check('Observer rows remain inside the two captured frame endpoints: '+run.name,before['frame']['frames']<=rows[0]['frames']<=rows[-1]['frames']<=after['frame']['frames'])
        for row in rows:row['run']=run.name
        traces.extend(rows)
    def event(label,predicate,rows=traces,required=True):
        index=next((i for i,row in enumerate(rows) if predicate(row)),None)
        if index is None:
            if required:raise ValueError('Event not observed: '+label)
            return None
        if not index and required:raise ValueError('Event not bracketed: '+label)
        old,row=rows[max(0,index-1)],rows[index]
        return {'label':label,'previous_frame':old['frames'],'first_observed_frame':row['frames'],'previous_main':old['main'],'main':row['main'],'cd':row['cd'],'completed_reads':row['completed'],'selected':row['selected'],'teams':row['teams'],'selector_countdown':row['selector_countdown'],'task1':row['tasks'][1],'task2':row['tasks'][2],'row_index':index,'run':row.get('run')}
    events={'native_start_sample':event('native_start_sample',lambda x:not(x['native_raw'][0]&0x800)),
            'original_p1_acceptance':event('original_p1_acceptance',lambda x:x['input'][14]==1 and x['selected']==1),
            'selector_input_wait':event('selector_input_wait',lambda x:x['tasks'][2]['entry']==0x060085e6 and x['tasks'][2].get('frame',[0])[0]==0x06051bb8 and x['selector_countdown']>0)}
    start,end=events['original_p1_acceptance'],events['selector_input_wait'];end_seq=end['completed_reads'];start_seq=start['completed_reads']
    events['last_transition_file_completed']=event('last_transition_file_completed',lambda x:x['completed']>=end_seq)
    check('START accepted while the title source still had no new CD work',start_seq==snapshots[0]['report']['completed_reads'] and start['cd']['read_calls']==snapshots[0]['cd_status']['read_calls'])
    files=[]
    for seq in range(start_seq+1,end_seq+1):
        observed=[x for x in traces if x['sequence']==seq]
        if not observed:raise ValueError('Unobserved file sequence '+str(seq))
        first=observed[0];record=max(observed,key=lambda x:x['file']['bytes'])['file'];expected=entries[record['name']]
        complete=next(x for x in traces if x['completed']>=seq)
        data=(a.build_dir/'cd'/record['name']).read_bytes();expected_fnv=fnv(data)
        seen=sorted({x['file']['fnv'] for x in observed if x['file']['result']==0 and x['file']['name']==record['name']})
        check('ISO, frozen resource and observed file agree: '+record['name'],record['bytes']==expected['bytes']==len(data) and record['lba']==expected['lba'])
        check('Every observed completed FNV matches its frozen resource: '+record['name'],all(value==expected_fnv for value in seen))
        full,tail=divmod(record['bytes'],2048)
        batches=(full+a.batch_sectors-1)//a.batch_sectors+bool(tail) if record['destination']%4==0 else (record['bytes']+2047)//2048
        files.append({'sequence':seq,'name':record['name'],'bytes':record['bytes'],'lba':record['lba'],'destination':record['destination'],'destination_hex':f"0x{record['destination']:08x}",'destination_alignment_mod4':record['destination']%4,'caller':record['caller'],'kind':record['kind'],'root_sector_index':expected['root_sector_index'],'payload_sectors':(record['bytes']+2047)//2048,'payload_batches_at_declared_cap':batches,'first_observed_read_frame':first['frames'],'first_observed_complete_frame':complete['frames'],'observed_duration_periods':complete['frames']-first['frames'],'resource_sha256':ip.sha(data),'expected_fnv1a32':expected_fnv,'completed_record_fnv_observed':bool(seen),'observed_completed_fnvs':seen})
    keys=('commands','sectors_read','batches','fifo_bytes','bytes_copied','read_calls')
    delta={key:end['cd'][key]-start['cd'][key] for key in keys}
    payload_sectors=sum(x['payload_sectors'] for x in files);payload_batches=sum(x['payload_batches_at_declared_cap'] for x in files)
    directory_sectors=delta['sectors_read']-payload_sectors
    single_batch_sizes=[y['cd']['sectors_read']-x['cd']['sectors_read'] for x,y in zip(traces,traces[1:]) if y['cd']['batches']-x['cd']['batches']==1]
    observed_max=max(single_batch_sizes)
    check('Declared cap is observed in a completed single hardware batch',observed_max==a.batch_sectors)
    check('All transition read calls and copied bytes belong to the listed files',delta['read_calls']==len(files) and delta['bytes_copied']==sum(x['bytes'] for x in files))
    check('Observed total batches close as payload batches plus single-sector metadata',directory_sectors>=0 and delta['batches']==payload_batches+directory_sectors)
    check('Observed commands close as sector-count queries plus four per batch',delta['commands']==delta['sectors_read']+4*delta['batches'])
    check('No CD reinitialization occurred',all(s['report']['fs_init_calls']==snapshots[0]['report']['fs_init_calls'] for s in snapshots))
    periods=end['first_observed_frame']-start['first_observed_frame']
    cold=[];previous_cold=None
    for path in a.cold_trace:
        rows=load_trace(path)
        cold_run=path.parent/path.name.removesuffix('_live.jsonl')
        cold_snapshot=ip.inspect_capture(cold_run,b)
        receipt=json.loads((cold_run/'run.json').read_text())
        check('Cold-path capture has its exact successful receipt: '+cold_run.name,cold_snapshot['receipt']['exit_code']==0 and cold_snapshot['receipt']['inputs_unchanged_during_run'] and cold_snapshot['receipt']['state_hash_in_receipt'] and cold_snapshot['receipt']['executed_disc_sha256']==digest(a.build_dir/'game.bin'))
        check('Cold-path native credit and START remain unused: '+cold_run.name,cold_snapshot['native_input']['coins_processed']==cold_snapshot['native_input']['starts0']==cold_snapshot['native_input']['starts1']==0 and not receipt.get('input_injection'))
        if previous_cold is None:
            check('Cold trace begins with a genuine fresh initialization',not receipt.get('resume_requested') and rows[0]['frames']==0)
        else:
            check('Neutral cold-path continuation retains the exact preceding fresh state: '+cold_run.name,receipt.get('resume_verified') and receipt.get('source_autosave_sha256')==previous_cold['actual_mca_sha256'])
        title_done=event('cold_title_file_completed',lambda x:x['file']['name']=='TITLE_W.BIN' and x['file']['result']==0,rows,False)
        title_wait=event('cold_title_input_wait',lambda x:x['tasks'][0]['entry']==0x0600528a and x['tasks'][1].get('frame',[0])[0]==0x06006c0c,rows,False)
        cold.append({'trace':str(path.resolve()),'capture':str(cold_run.resolve()),'state_sha256':cold_snapshot['actual_mca_sha256'],'receipt_sha256':digest(cold_run/'run.json'),'source_state_sha256':receipt.get('source_autosave_sha256'),'first_native_frame':rows[0]['frames'],'last_native_frame':rows[-1]['frames'],'title_file_completed':title_done,'title_input_wait':title_wait,'scope':'Native initialized-engine counter only; excludes BIOS/Jo launcher time. Missing event remains unmeasured.'})
        previous_cold=cold_snapshot
    right=None
    if a.right_acceptance:
        right=json.loads(a.right_acceptance.read_text());check('Existing original-grid Right acceptance passes',right['passed'] and all(x['passed'] for x in right['checks']))
        check('Right acceptance uses this exact final selector state',right['before']['actual_mca_sha256']==snapshots[-1]['actual_mca_sha256'])
        right={'path':str(a.right_acceptance.resolve()),'sha256':digest(a.right_acceptance),'passed':right['passed'],'checks':len(right['checks'])}
    comparison=None
    if a.compare:
        prior=json.loads(a.compare.read_text());fields=('name','bytes','lba','destination','kind','resource_sha256','expected_fnv1a32')
        same=len(prior['files'])==len(files) and all(all(x[k]==y[k] for k in fields) for x,y in zip(prior['files'],files))
        check('Comparison uses the exact same ordered resource workload',same)
        check('Comparison reaches the same player and team selection',prior['events']['selector_input_wait']['teams']==end['teams'] and prior['events']['selector_input_wait']['selected']==end['selected'])
        old_periods=prior['accepted_start_to_input_wait']['central_native_periods']
        comparison={'baseline_path':str(a.compare.resolve()),'baseline_sha256':digest(a.compare),'same_ordered_workload':same,'baseline_native_periods':old_periods,'candidate_native_periods':periods,'saved_native_periods':old_periods-periods,'relative_reduction_percent':100*(old_periods-periods)/old_periods,'cd_delta_change':{k:delta[k]-prior['cd_delta'][k] for k in keys}}
    result={'schema':2,'kind':'verified frozen-build original-title to interactive-selector transition','passed':all(c['passed'] for c in checks),'checks':checks,'generator_sha256':digest(Path(__file__)),'build':b.description(),'disc_sha256':digest(a.build_dir/'game.bin'),'epr_sha256':ip.sha(epr),'source_tasks':source_tasks,'source_spans':spans,'trace_sources':trace_sources,'events':events,'accepted_start_to_input_wait':{'central_native_periods':periods,'conservative_observed_bracket_periods':[end['previous_frame']-start['first_observed_frame'],end['first_observed_frame']-start['previous_frame']],'approx_seconds_at_60hz':periods/60,'scope':'Native counter periods in Mednafen; no physical Saturn or host-wall-clock latency claim.'},'cd_delta':delta,'workload':{'files':len(files),'payload_bytes':sum(x['bytes'] for x in files),'payload_sectors':payload_sectors,'declared_batch_cap':a.batch_sectors,'observed_max_single_batch_sectors':observed_max,'payload_batches':payload_batches,'metadata_sectors_and_batches':directory_sectors,'root':root},'files':files,'snapshots':snapshots,'cold_boot_observations':cold,'right_acceptance':right,'comparison':comparison,'limits':['Observer snapshots are asynchronous and no process pause is used; event timestamps are sampled native-frame brackets.','Each source and segment is independently checked against the exact initialized kernel and capture receipt.','Missing completed-file FNV samples are labelled unobserved; expected FNV is calculated from the exact frozen resource.','The per-file batch model is closed against total observed sectors, batches and commands; directory sectors are inferred by subtraction.','The original main-loop counter can be sampled before or after its within-frame increment.','Approximate seconds use60 Hz solely for readability; all comparisons use native periods.']}
    with a.output.open('x') as out:json.dump(result,out,indent=2);out.write('\n')
    print(json.dumps({'output':str(a.output.resolve()),'passed':result['passed'],'checks':len(checks),'failed':[c['name'] for c in checks if not c['passed']],'native_periods':periods,'workload':result['workload'],'comparison':comparison}))
    return 0 if result['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
