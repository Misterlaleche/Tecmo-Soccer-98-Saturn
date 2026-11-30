#!/usr/bin/env python3
"""Read-only ancestor observer of frozen Mednafen high work RAM.

Runs the existing audited capture helper unchanged. Finds high RAM only when
the exact frozen resident and the original main-loop span both match. Reads
/proc/PID/mem O_RDONLY; never writes emulator memory or suspends emulation.
Live observations are asynchronous and bracket events; final MCA is authority.
"""
import argparse, hashlib, json, math, os, struct, subprocess, sys, time
from pathlib import Path

BASE=0x06000000
ip=None

def swapped(b):
    a=bytearray(len(b));a[0::2]=b[1::2];a[1::2]=b[0::2];return bytes(a)

def children(root):
    family={root};todo=True
    while todo:
        todo=False
        for p in Path('/proc').iterdir():
            if not p.name.isdigit() or int(p.name) in family: continue
            try:
                par=int(next(x.split()[1] for x in (p/'status').read_text().splitlines() if x.startswith('PPid:')))
            except (OSError,StopIteration,ValueError): continue
            if par in family:family.add(int(p.name));todo=True
    return family-{root}

def find_ram(pid,build,hint=None):
    try:
        fd=os.open(f'/proc/{pid}/mem',os.O_RDONLY)
        maps=Path(f'/proc/{pid}/maps').read_text().splitlines()
    except OSError:return None
    needle=swapped(build.kernel)
    def matches(candidate):
        try:
            if os.pread(fd,len(needle),candidate+build.start-BASE)!=needle:return False
            original=swapped(os.pread(fd,0x28,candidate+0x417c))
            report=swapped(os.pread(fd,12,candidate+build.address('_twc_kernel_report')-BASE))
            return ip.sha(original)==ip.ORIGINAL_SPANS[0][3] and struct.unpack('>3I',report)==(0x54574b34,5,208)
        except (OSError,struct.error):return False
    if hint:
        candidates=[]
        for line in maps:
            parts=line.split();lo,hi=[int(x,16) for x in parts[0].split('-')]
            if parts[1]==hint['mapping_permissions'] and bool(len(parts)>5)==hint['mapping_has_path']:
                # Anonymous VMAs may merge with neighbors under ASLR. Probe
                # both preserved end offsets, then validate actual bytes.
                offsets=(lo+hint['ram_offset_from_mapping_start'],
                         hi-(hint['mapping_bytes']-hint['ram_offset_from_mapping_start']))
                for candidate in set(offsets):
                    if lo<=candidate and candidate+0x100000<=hi and matches(candidate):candidates.append(candidate)
        if len(candidates)==1:return fd,candidates[0],hint,True
        os.close(fd)
        return None
    found=[]
    for line in maps:
        parts=line.split();perms=parts[1]
        if not perms.startswith('rw'):continue
        lo,hi=[int(x,16) for x in parts[0].split('-')]
        if hi-lo>128*1024*1024:continue
        try:data=os.pread(fd,hi-lo,lo)
        except OSError:continue
        at=0
        while True:
            at=data.find(needle,at)
            if at<0:break
            candidate=lo+at-(build.start-BASE);at+=1
            try:
                raw=os.pread(fd,0x100000,candidate)
                if len(raw)!=0x100000:continue
                original=swapped(raw[0x417c:0x41a4])
                if ip.sha(original)!=ip.ORIGINAL_SPANS[0][3]:continue
                report=swapped(raw[build.address('_twc_kernel_report')-BASE:build.address('_twc_kernel_report')-BASE+12])
                if struct.unpack('>3I',report)!=(0x54574b34,5,208):continue
                found.append((candidate,{'mapping_bytes':hi-lo,'mapping_permissions':perms,'mapping_has_path':bool(len(parts)>5),'ram_offset_from_mapping_start':candidate-lo}))
            except OSError:continue
    if len(found)==1:return fd,found[0][0],found[0][1],False
    os.close(fd);return None

def decode(raw,b):
    def region(at,size):return swapped(raw[at-BASE:at-BASE+size])
    def u(at,n=4):
        if n==1:return raw[(at-BASE)^1]
        return int.from_bytes(region(at,n),'big')
    def words(at,n):return list(struct.unpack('>'+str(n)+'I',region(at,4*n)))
    report=words(b.address('_twc_kernel_report'),42)
    fr=words(b.address('_twc_native_frame_state'),12)
    cd=words(b.address('_twc_cd_status'),14)
    f=region(b.address('_twc_kernel_report')+168,40)
    record=dict(zip(('caller','destination','bytes','lba','result','fnv','kind'),struct.unpack('>7I',f[:28])))
    record['name']=f[28:].split(b'\0')[0].decode('ascii',errors='replace')
    tasks=[]
    for i in range(14):
        packed,sp,entry,low=words(0x06078038+16*i,4)
        task={'i':i,'status':packed,'sp':sp,'entry':entry}
        if BASE<=sp<BASE+0x100000-32:task['frame']=words(sp,8)
        tasks.append(task)
    adapter=words(b.address('_twc_game_adapter_report'),b.symbols['_twc_game_adapter_report']['bytes']//4)
    private=[list(struct.unpack('>4H',region(b.address('_twc_stv_window')+0x108+8*player,8))) for player in range(2)]
    sgl_base=u(0x0605e130)
    sgl=[list(struct.unpack('>3H',region(sgl_base+24*player+2,6))) for player in range(2)] if BASE<=sgl_base<=BASE+0x100000-48 else None
    return {'frames':fr[8],'samples':fr[2],'clock':fr[9],
      'main':u(0x060764d8),'phase':report[3],'error':report[4],
      'ordinary':report[27],'protected':report[28],'completed':report[29],'sequence':report[30],
      'cd':dict(zip(ip.CD_NAMES,cd)),'file':record,
      'selected':u(0x06097148,2),'teams':[u(0x06076552,2),u(0x06076554,2)],
      'selector_countdown':u(0x060970c4,2),'selector_subcounter':u(0x06099fd6,2),
      'game_held':u(0x06077f68),'game_pressed':u(0x06077f6c),
      'native_raw':fr[:2],'input':words(b.address('_twc_native_input_state'),22),
      'private_players_current_previous_pressed_released':private,
      'sgl_players_current_pressed_released_active_low':sgl,
      'pending_actions':report[17],
      'active_task':u(0x0607828c),'tasks':tasks,'adapter':adapter,
      'demo_audio_gate':{'mode_7650e':u(0x0607650e,1),'enabled_7652c':u(0x0607652c,1),'config_3e98':u(0x06003e98)},
      'montage':{'variant':u(0x060792be,1),'bank':u(0x060764f0,1),'busy':u(0x06095684,1),'script_start':u(0x06095688),'script_cursor':u(0x0609568c),'task7_wait':u(0x060780aa,2)},
      'display':{'font_mode':u(0x060764fc,1),'scene':u(0x060792a5,1),
        'match_active':u(0x060792af,1),'console_screen':u(0x0600948e,1),
        'startup_sync':u(0x060ffc13,1),'publish_block':u(0x060ffc1b,1),
        'tvmd_shadow':u(0x060ffcc0,2),'color_enable':u(0x060ffdd0,2),
        'color_select':u(0x060ffdd2,2),'rgb_offset':[u(0x060ffdd4,2),u(0x060ffdd6,2),u(0x060ffdd8,2)]}}

def main():
    global ip
    ap=argparse.ArgumentParser();ap.add_argument('--audio',action='store_true');ap.add_argument('--source',type=Path);ap.add_argument('--out-dir',type=Path,required=True);ap.add_argument('--seconds',type=float,required=True);ap.add_argument('--script',type=Path);ap.add_argument('--interval',type=float,default=.005)
    ap.add_argument('--build-dir',type=Path,required=True)
    ap.add_argument('--repo',type=Path,required=True)
    ap.add_argument('--bios',type=Path,required=True)
    ap.add_argument('--mednafen',type=Path,required=True)
    ap.add_argument('--input-preload',type=Path)
    ap.add_argument('--ram-hint',type=Path,help='Earlier observer metadata; hint is revalidated against exact resident and original-code bytes')
    a=ap.parse_args();repo=a.repo.resolve();build=a.build_dir.resolve()
    if bool(a.script)!=bool(a.input_preload):ap.error('Provide both --script and --input-preload')
    if not math.isfinite(a.interval) or not .001<=a.interval<=.1:ap.error('Use an observer interval from .001 through .1 host seconds')
    sys.path.insert(0,str(repo/'native_cd_r03/original_boot/diagnostics'))
    import inspect_input_progress as inspector
    ip=inspector
    b=ip.Build(build,repo)
    observer_hash=ip.sha(Path(__file__).read_bytes())
    hint=None
    if a.ram_hint:
        hint_record=json.loads(a.ram_hint.read_text())
        hint=hint_record['ram_mapping_hint']
    if a.out_dir.exists():raise SystemExit('Output exists')
    log=a.out_dir.parent/(a.out_dir.name+'_live.jsonl');meta=a.out_dir.parent/(a.out_dir.name+'_live_meta.json')
    if log.exists() or meta.exists():raise SystemExit('Observer output exists')
    cmd=[sys.executable,str(repo/'native_cd_r03/original_boot/run_state_extended.py'),str(build/'game.cue'),'--out-dir',str(a.out_dir),'--seconds',str(a.seconds),'--bios',str(a.bios.resolve()),'--mednafen',str(a.mednafen.resolve())]
    if a.audio:cmd+=['--audio']
    if a.source:cmd+=['--resume-run',str(a.source)]
    if a.script:cmd+=['--input-preload',str(a.input_preload.resolve()),'--input-script',str(a.script)]
    start=time.monotonic();proc=subprocess.Popen(cmd);fd=None;address=None;pid=None;last=None;rows=0;scans=0;error=None;ram_hint=None;hint_used=False
    with log.open('x') as out:
        while proc.poll() is None:
            if fd is None:
                for candidate in children(proc.pid):
                    try:exe=os.readlink(f'/proc/{candidate}/exe')
                    except OSError:continue
                    if not Path(exe).name.startswith('mednafen'):continue
                    scans+=1;found=find_ram(candidate,b,hint)
                    if found:fd,address,ram_hint,hint_used=found;pid=candidate;print(json.dumps({'observer_attached':True,'pid':pid,'after_host_seconds':round(time.monotonic()-start,3),'validated_hint_used':hint_used}),flush=True);break
                time.sleep(a.interval if fd is not None else .05);continue
            try:
                raw=os.pread(fd,0x100000,address)
                if len(raw)!=0x100000:time.sleep(.01);continue
                r=decode(raw,b)
                signature=json.dumps(r,separators=(',',':'))
                if signature!=last:
                    r['host_elapsed']=round(time.monotonic()-start,6);out.write(json.dumps(r,separators=(',',':'))+'\n');out.flush();last=signature;rows+=1
            except (OSError,struct.error,ValueError) as e:error=str(e);break
            time.sleep(a.interval)
    if fd is not None:os.close(fd)
    code=proc.wait()
    result={'kind':'read-only asynchronous process RAM observations','helper_argv':cmd,'helper_exit':code,'observer_path':str(Path(__file__).resolve()),'observer_sha256':observer_hash,'observer_source_unchanged':ip.sha(Path(__file__).read_bytes())==observer_hash,'build':b.description(),'attached':fd is not None,'rows':rows,'search_scans':scans,'ram_mapping_hint':ram_hint,'ram_hint_validated_and_used':hint_used,'ram_hint_file_sha256':ip.sha(a.ram_hint.read_bytes()) if a.ram_hint else None,'observer_interval_host_seconds':a.interval,'log':str(log),'log_sha256':ip.sha(log.read_bytes()),'read_error':error,'limits':['/proc mem opened O_RDONLY; no process pause, no emulator/game memory writes.','RAM snapshots are asynchronous; boundary times are bracketed, not instrumented exact calls.','Host timestamps locate observations and are never interpreted as emulated elapsed time.','Capture helper final MCA and exact build checks remain independent evidence.']}
    result['observer_success']=bool(code==0 and result['attached'] and rows and result['observer_source_unchanged'])
    meta.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'meta':str(meta),'rows':rows,'attached':result['attached'],'helper_exit':code,'observer_success':result['observer_success']}),flush=True)
    return code if code else (0 if result['observer_success'] else 1)

if __name__=='__main__':raise SystemExit(main())
