#!/usr/bin/env python3
"""Independently audit frozen Saturn captures without executing the emulator.

Missing evidence is pending, contradictory evidence fails. BIOS exits require
an explicit video review and never claim continued native-game execution.
"""
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import struct


BIOS_SHA='96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f'
EPR_SHA='01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c'


def sha(data): return hashlib.sha256(data).hexdigest()


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


class EvidenceError(Exception):
    def __init__(self,message,status='fail'):
        super().__init__(message); self.status=status


def require(condition,message):
    if not condition: raise EvidenceError(message)


def read_json(path):
    if not path.is_file(): raise EvidenceError('Missing '+str(path),'pending')
    try: return json.loads(path.read_text())
    except (UnicodeError,ValueError) as exc: raise EvidenceError(str(path)+': '+str(exc)) from exc


def checked_file(path,expected,size=None):
    if not path.is_file(): raise EvidenceError('Missing '+str(path),'pending')
    require(isinstance(expected,str) and len(expected)==64,'Missing valid SHA256 for '+str(path))
    if size is not None: require(path.stat().st_size==size,'Wrong file size: '+str(path))
    actual=digest(path)
    require(actual==expected,'SHA256 differs: '+str(path))
    return dict(path=str(path),bytes=path.stat().st_size,sha256=actual)


def contained(root,declared):
    path=Path(declared)
    path=(root/path).resolve() if not path.is_absolute() else path.resolve()
    require(path.is_relative_to(root.resolve()),'Evidence path escapes its owner: '+str(path))
    return path


def mca_memories(path):
    """Parse section lengths independently; restore serialized16bit words."""
    if not path.is_file(): raise EvidenceError('Missing autosave '+str(path),'pending')
    stored=path.read_bytes()
    try: data=gzip.decompress(stored) if stored[:2]==b'\x1f\x8b' else stored
    except (OSError,EOFError) as exc: raise EvidenceError('Invalid compressed MCA: '+str(exc)) from exc
    require(len(data)>=32 and data[:8]==b'MDFNSVST','Invalid MCA header')
    require(struct.unpack_from('<I',data,20)[0]==len(data),'MCA declared length differs')
    require(not any(data[24:32]),'Preview-bearing state is outside this autosave audit')
    fields={}; pos=32
    while pos<len(data):
        require(pos+36<=len(data),'Truncated MCA section')
        try: section=data[pos:pos+32].split(b'\0',1)[0].decode('ascii')
        except UnicodeError as exc: raise EvidenceError('Invalid MCA section name') from exc
        end=pos+36+struct.unpack_from('<I',data,pos+32)[0]; cursor=pos+36
        require(end<=len(data),'MCA section length escapes file')
        while cursor<end:
            n=data[cursor];cursor+=1
            require(cursor+n+4<=end,'Truncated MCA field header')
            try: name=data[cursor:cursor+n].decode('ascii')
            except UnicodeError as exc: raise EvidenceError('Invalid MCA field name') from exc
            cursor+=n; size=struct.unpack_from('<I',data,cursor)[0];cursor+=4
            require(cursor+size<=end,'MCA field length escapes section')
            key=(section,name)
            require(key not in fields,'Duplicate MCA field '+str(key))
            fields[key]=data[cursor:cursor+size];cursor+=size
        require(cursor==end,'MCA section has a partial field');pos=end
    memories={}
    for name,base in [('WorkRAMH',0x06000000),('WorkRAML',0x00200000)]:
        require(('MAIN',name) in fields,'Missing '+name+' in MCA')
        raw=fields['MAIN',name]
        require(len(raw)==0x100000,'Wrong '+name+' size')
        restored=bytearray(len(raw));restored[0::2]=raw[1::2];restored[1::2]=raw[0::2]
        memories[base]=bytes(restored)
    return memories,fields


def memory(memories,address,size):
    address &= 0x1fffffff
    require(size>=0,'Negative memory span')
    for base,data in memories.items():
        if base<=address and address+size<=base+len(data):
            return data[address-base:address-base+size]
    raise EvidenceError('Memory span outside work RAM: '+hex(address))


def words(memories,symbols,name):
    require(name in symbols,'Missing ELF symbol '+name)
    s=symbols[name];size=s['bytes']
    require(size and not size%4,'Invalid word symbol '+name)
    data=memory(memories,s['address'],size)
    return list(struct.unpack('>'+str(size//4)+'I',data))


def normalized_inventory(freeze):
    rows=freeze.get('files')
    if isinstance(rows,dict):
        rows=[dict(v,path=k) if isinstance(v,dict) else dict(path=k,sha256=v) for k,v in rows.items()]
    require(isinstance(rows,list) and rows,'Freeze needs a nonempty files inventory')
    return rows


def verify_freeze(build,inventory_path,pin):
    freeze=read_json(inventory_path);rows=normalized_inventory(freeze)
    expected={};checked=[]
    for row in rows:
        require(isinstance(row,dict) and 'path' in row,'Malformed freeze entry')
        path=contained(build,row['path']);relative=str(path.relative_to(build))
        require(relative not in expected,'Duplicate freeze entry '+relative)
        expected[relative]=row
        checked.append(checked_file(path,row['sha256'],row.get('bytes')))
    for name in ('game.bin','game.cue','game.iso','payload_manifest.json',
                 'build/kernel.bin','build/console_runtime.bin','cd/KERNEL.BIN','cd/PROGRAM.BIN'):
        require(name in expected,'Required frozen file omitted: '+name)
    require(any(p.startswith('source_snapshot/') for p in expected),
            'Freeze does not include a source snapshot')
    if pin: require(expected['game.bin']['sha256']==pin,'Build differs from external candidate pin')
    manifest=read_json(build/'payload_manifest.json')
    require(manifest.get('source_epr_sha256')==EPR_SHA,'Wrong World Cup source identity')
    require(manifest.get('console_mode_enabled') is True,'Expected console profile')
    checked_file(build/'build/kernel.bin',manifest['kernel_sha256'])
    checked_file(build/'cd/KERNEL.BIN',manifest['kernel_sha256'])
    checked_file(build/'build/console_runtime.bin',manifest['console']['runtime_sha256'],manifest['console']['runtime_bytes'])
    checked_file(build/'cd/PROGRAM.BIN',manifest['program_sha256'])
    return dict(status='pass',inventory_sha256=digest(inventory_path),
                files_checked=len(checked),source_files_checked=sum('source_snapshot/' in p for p in expected),
                bin_sha256=expected['game.bin']['sha256'],cue_sha256=expected['game.cue']['sha256'],
                manifest_sha256=expected['payload_manifest.json']['sha256']),manifest


def verify_native_state(path,build,manifest):
    memories,fields=mca_memories(path);symbols=manifest['kernel_symbols']
    kernel=(build/'build/kernel.bin').read_bytes();runtime=(build/'build/console_runtime.bin').read_bytes()
    require(0<len(kernel)<=0x3000 and symbols['_kernel_end']['address']<=0x06003d00,
            'Kernel exceeds the fixed resident reservation')
    require(memory(memories,0x06000d00,len(kernel))==kernel,'Initialized kernel differs from freeze')
    start=symbols['_console_runtime_start']['address'];end=symbols['_console_runtime_end']['address']
    require(start==0x002f6648 and start+len(runtime)<=end<=0x002f7000,'Runtime extent exceeds fixed reservation')
    require(symbols['_console_runtime_binary_end']['address']==start+len(runtime),
            'Runtime initialized extent differs from frozen export')
    require(memory(memories,start,len(runtime))==runtime,'Initialized runtime differs from freeze')
    report=words(memories,symbols,'_twc_kernel_report')
    require(report[:3]==[0x54574b34,5,208],'Native report ABI differs')
    require(report[3] in range(1,6),'Native execution trapped or report phase invalid')
    require(report[4]==0 and report[23]==0,'Kernel/reset error is nonzero')
    require(report[26]==1,'Native filesystem was not ready')
    cd=words(memories,symbols,'_twc_cd_status')
    adapter=words(memories,symbols,'_twc_game_adapter_report')
    backup=words(memories,symbols,'_twc_native_backup_state')
    require(cd[0]==0,'Native CD error is nonzero')
    require(adapter[1]==0,'Game adapter error is nonzero')
    require(len(backup)==138 and backup[137]==0,'Backup error or ABI differs')
    frame=words(memories,symbols,'_twc_native_frame_state')
    runtime_state=words(memories,symbols,'_twc_console_runtime_state')
    controls=words(memories,symbols,'_twc_console_controls_state')
    native=memory(memories,0x06009480,64)
    require(native[:4]==b'TCC8','Console state magic differs')
    remaining=memory(memories,end,0x002f7000-end)
    program=(build/'cd/PROGRAM.BIN').read_bytes()
    staging=program[end-0x00200000:0x000f7000]
    require(len(staging)==len(remaining) and staging==remaining,
            'Unused runtime suffix differs from untouched PROGRAM staging bytes')
    pc=fields.get(('SH2-M','PC'),b'')
    return dict(kernel_sha256=sha(kernel),runtime_sha256=sha(runtime),
                kernel_bytes=len(kernel),runtime_bytes=len(runtime),runtime_end=f'{end:08x}',
                runtime_unused_bytes=len(remaining),runtime_unused_sha256=sha(remaining),
                phase=report[3],completed_reads=report[29],read_sequence=report[30],
                native_frames=frame[8],native_clock=frame[9],
                scene=memory(memories,0x060792a5,1)[0],
                selected_players=int.from_bytes(memory(memories,0x06097148,2),'big'),
                screen=native[14],runtime_state_u32=runtime_state,controls_u32=controls,
                cd_status_u32=cd,errors=dict(kernel=report[4],reset=report[23],cd=cd[0],adapter=adapter[1],backup=backup[137]),
                master_pc=f'{int.from_bytes(pc,"little"):08x}' if len(pc)==4 else None)


def verify_injection(record,run):
    if record is None: return {'requested':False}
    require(isinstance(record,dict),'Malformed input injection record')
    script=Path(record['script']).resolve();log=contained(run,record['log']);preload=Path(record['preload']).resolve()
    checked_file(script,record['script_sha256']);checked_file(preload,record['preload_sha256'])
    checked_file(log,record['log_sha256'])
    require(record.get('inputs_unchanged') is True,'Input script/preload changed')
    expected=[tuple(map(int,line.split())) for line in script.read_text().splitlines()
              if line.strip() and not line.lstrip().startswith('#')]
    require(expected and all(len(x)==3 and x[2] in (0,1) for x in expected),'Invalid/empty input schedule')
    require(all(x[0]>=0 for x in expected) and all(a[0]<=b[0] for a,b in zip(expected,expected[1:])),
            'Requested input times are unordered or negative')
    entries=[json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    starts=[x for x in entries if x.get('type')=='injector_started']
    events=[x for x in entries if x.get('type')=='key_event']
    ends=[x for x in entries if x.get('type')=='script_complete']
    require(len(starts)==1 and starts[0]['events']==len(expected),'Injector start count differs')
    require(not any(x.get('type')=='injector_error' for x in entries),'Injector error recorded')
    observed=[(x['scheduled_ms'],x['scancode'],x['down']) for x in events]
    require(observed==expected,'Actual SDL event schedule differs')
    require(all(x['index']==i and x['push_result']==1 and x['elapsed_ms']>=x['scheduled_ms']
                for i,x in enumerate(events)),'SDL event was not successfully queued in order')
    require(all(a['elapsed_ms']<=b['elapsed_ms'] for a,b in zip(events,events[1:])),
            'Observed SDL event times went backwards')
    require(len(ends)==1 and ends[0].get('all_scheduled_keys_released') is True,
            'Input sequence did not complete with keys released')
    held=set()
    for _,key,down in expected:
        if down: held.add(key)
        else: held.discard(key)
    require(not held,'Requested script ends with a held key')
    require(record.get('validated') is True,'Capture helper did not validate injection')
    return dict(requested=True,events=len(events),script_sha256=record['script_sha256'],
                log_sha256=record['log_sha256'],scope='SDL queue submission; game response requires state/video')


class Audit:
    def __init__(self,build,work,manifest,freeze,terminal,visual,state_only):
        self.build=build;self.work=work;self.manifest=manifest;self.freeze=freeze
        self.terminal=set(terminal);self.visual=visual;self.state_only=set(state_only)
        self.runs={};self.active=set()

    def visit(self,run):
        run=run.resolve();key=run.name
        if run in self.active: raise EvidenceError('Cycle in source-run chain at '+key)
        if str(run) in self.runs: return self.runs[str(run)]
        result=dict(run=key,path=str(run),status='pending',game_continuity_claimed=False)
        self.active.add(run)
        try:
            require(run.is_relative_to(self.work),'Run/source escapes reviewed workspace')
            report=read_json(run/'run.json');result['receipt_sha256']=digest(run/'run.json')
            require(report.get('exit_code')==0,'Emulator exit was not0')
            require(report.get('inputs_unchanged_during_run') is True,'Capture input immutability failed')
            require(report.get('cue_sha256')==self.freeze['cue_sha256'],'CUE differs from freeze')
            require(report.get('bios_sha256')==BIOS_SHA,'BIOS identity differs')
            argv=report['argv'];require(argv and Path(argv[-1]).resolve()==self.build/'game.cue','Capture did not launch frozen CUE')
            require('-ss.bios_na_eu' in argv,'BIOS launch argument missing')
            checked_file(Path(argv[argv.index('-ss.bios_na_eu')+1]),BIOS_SHA)
            before=report['input_images_before_run'];after=report['input_images_after_run']
            require(before==after,'Before/after input inventories differ')
            for records in (before,after):
                images=[x for x in records if 'cue_type' in x]
                require(len(images)==1,'Expected one CUE-backed image')
                record=images[0]
                require(record['cue_type'].upper()=='BINARY','CUE image is not BINARY')
                require(Path(record['path']).resolve()==self.build/'game.bin','Emulator image is not frozen game.bin')
                require(record['sha256']==self.freeze['bin_sha256'],'BIN identity differs from candidate')
                checked_file(self.build/'game.bin',record['sha256'],record['bytes'])
            saves=report.get('autosaves');require(isinstance(saves,list) and len(saves)==1,'Receipt requires exactly one autosave')
            saved=contained(run,saves[0]['path']);checked_file(saved,saves[0]['sha256'],saves[0].get('bytes'))
            require(list((run/'emulator_state').rglob('*.mca'))==[saved],'Actual autosave inventory differs')
            result['autosave_sha256']=saves[0]['sha256']
            result['input']=verify_injection(report.get('input_injection'),run)
            video=report.get('mp4');frame=report.get('frame')
            if video:
                checked_file(contained(run,video['path']),video['sha256'],video.get('bytes'))
                result['video_sha256']=video['sha256']
                require(frame,'Video receipt omits final frame')
                checked_file(contained(run,frame['path']),frame['sha256'])
            elif key not in self.state_only:
                raise EvidenceError('No recorded MP4 for '+key,'pending')
            else: result['video_scope']='Explicit state-only capture; no visual acceptance'
            require(not report.get('capture_conversion_error'),'Video conversion error recorded')
            parent=None
            if report.get('resume_requested'):
                require(report.get('source_run'),'Resume omits source run')
                parent_path=Path(report['source_run']).resolve()
                parent=self.visit(parent_path);result['source_run']=parent['run']
                require(parent_path.name not in self.terminal,'Cannot resume a terminal BIOS endpoint')
                if parent['status']!='pass': raise EvidenceError('Ancestor '+parent['run']+' is '+parent['status'],parent['status'])
                require(report.get('source_autosave_sha256')==parent['autosave_sha256'],'Copied source MCA hash differs')
                require(report.get('original_autosave_unchanged') is True,'Parent MCA changed during capture')
                require(result['autosave_sha256']!=parent['autosave_sha256'],'Autosave was not advanced')
                if 'source_run_report_sha256' in report:
                    require(report['source_run_report_sha256']==parent['receipt_sha256'],'Parent receipt hash differs')
            else:
                require(not report.get('source_run'),'Source run supplied without requested resume')
            if key in self.terminal:
                mca_memories(saved)  # Format/length only: BIOS may reuse every game byte.
                require(parent is not None,'BIOS endpoint needs a verified parent')
                require(report.get('resume_verified') is False,'BIOS endpoint must not claim native continuity')
                if 'resume_continuity' in report:
                    require(report['resume_continuity'].get('verified') is False,
                            'BIOS receipt contains contradictory native continuity')
                require(video and result['input']['requested'],'BIOS endpoint needs actual video and injected chord')
                review=self.visual.get(key)
                if not review: raise EvidenceError('Missing explicit BIOS video review','pending')
                require(review.get('video_sha256')==video['sha256'],'BIOS review belongs to another video')
                require(review.get('reviewed') is True and review.get('visual_endpoint')=='Saturn CD player',
                        'BIOS video does not verify the terminal CD-player endpoint')
                require(review.get('reviewer') and review.get('game_title_visible_at_start') is True
                        and review.get('bios_cdplayer_visible_at_end') is True,
                        'BIOS review must explicitly identify the initial game and final CD player')
                for role in ('initial_title','final_bios'):
                    frame_review=review.get('frames',{}).get(role)
                    require(frame_review,'Missing reviewed BIOS frame role '+role)
                    checked_file(contained(run,frame_review['path']),frame_review['sha256'])
                result.update(status='pass',endpoint='BIOS terminal',game_continuity_claimed=False,
                              scope='Verified parent/disc/input/video provenance; native kernel/counter continuity ends at BIOS reset')
            else:
                facts=verify_native_state(saved,self.build,self.manifest);result['native']=facts
                if parent:
                    require(report.get('resume_verified') is True,'Capture did not verify resume')
                    previous=parent['native']
                    require(facts['native_frames']>previous['native_frames'],'Native frame counter did not advance')
                    require(facts['completed_reads']>=previous['completed_reads'] and facts['read_sequence']>=previous['read_sequence'],
                            'Native read history went backwards')
                    streams=report.get('video_metadata',{}).get('streams',[])
                    counts=[int(x['nb_frames']) for x in streams if x.get('nb_frames') not in (None,'N/A')]
                    if counts: require(previous['native_frames']>max(counts)+120,'Parent does not exceed short fresh-boot counter bound')
                result.update(status='pass',endpoint='native game',game_continuity_claimed=parent is not None,
                              scope='Exact candidate code and capture provenance; gameplay/visual acceptance remains a separate review')
        except EvidenceError as exc:
            result['status']=exc.status;result['reason']=str(exc)
        except (KeyError,TypeError,ValueError,IndexError,OSError,struct.error) as exc:
            result['status']='fail';result['reason']='Malformed or unreadable evidence: '+str(exc)
        finally:
            self.active.remove(run);self.runs[str(run)]=result
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--freeze',type=Path,required=True)
    parser.add_argument('--bin-sha256')
    parser.add_argument('--run',action='append',required=True)
    parser.add_argument('--terminal-bios',action='append',default=[])
    parser.add_argument('--state-only',action='append',default=[])
    parser.add_argument('--visual-review',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();build=args.build.resolve();work=args.work.resolve()
    output={'schema':1,'script_sha256':digest(Path(__file__)),
            'build':str(build),'scope':'Read-only evidence audit; no emulator launched',
            'status':'pending','gameplay_acceptance':None}
    try:
        frozen,manifest=verify_freeze(build,args.freeze.resolve(),args.bin_sha256)
        output['freeze']=frozen
        visual=read_json(args.visual_review) if args.visual_review else {}
        audit=Audit(build,work,manifest,frozen,args.terminal_bios,visual,args.state_only)
        ends=[audit.visit(work/name) for name in args.run]
        output['runs']=list(audit.runs.values());output['endpoints']=[x['run'] for x in ends]
        statuses=[x['status'] for x in ends]
        output['status']='fail' if 'fail' in statuses else 'pending' if 'pending' in statuses else 'pass'
    except EvidenceError as exc:
        output.update(status=exc.status,reason=str(exc))
    except (OSError,ValueError,KeyError,TypeError) as exc:
        output.update(status='fail',reason='Malformed freeze: '+str(exc))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps({'status':output['status'],'output':str(args.output),'reason':output.get('reason')}))
    return {'pass':0,'fail':1,'pending':2}[output['status']]


if __name__=='__main__': raise SystemExit(main())
