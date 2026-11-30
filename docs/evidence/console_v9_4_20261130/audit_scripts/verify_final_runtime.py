#!/usr/bin/env python3
"""Read-only final image/chain/native/WAV audit. No emulator, capture or build."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import subprocess
import wave

ROOT = Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
WORK = Path('/tmp/tecmo-v94-runs')
DIAG = ROOT/'native_cd_r03/original_boot/diagnostics'
sys.path[:0] = [str(DIAG/'final_review'), str(DIAG)]
import verify_chain as chain
import verify_console_controls as controls

PARENTS = {
    'title': None, 'menu': 'title', 'select': 'menu', 'view_ready': 'select',
    'match_ready': 'view_ready', 'pause': 'match_ready', 'pause_hold': 'pause',
    'resume': 'pause_hold', 'return': 'pause_hold', 'chord_title': 'resume', 'bios': 'chord_title',
    'cold_video': None, 'select_video': 'menu', 'view_video': 'select', 'match_video': 'view_ready',
    'title_idle': 'title', 'demo_mid': 'title_idle', 'demo_start_exit': 'demo_mid',
    'extra_p2_join': 'match_ready', 'extra_p2_confirm': 'extra_p2_join',
}
CONTROLS = [
    ('pause-enter','match_ready','pause'), ('pause-hold','pause','pause_hold'),
    ('resume','pause_hold','resume'), ('title-menu','pause_hold','return'),
    ('title-chord','resume','chord_title'), ('p2-join','match_ready','extra_p2_join'),
]
VIDEO = {'bios','cold_video','select_video','view_video','match_video'}
EVENTS = ROOT.parent/'tecmo-v9-work/events'
EVENT_FOR = {'menu':'start.events','pause':'accept_p1_start.events','resume':'accept_p1_start.events',
             'return':'accept_pause_return_menu.events','chord_title':'accept_p1_chord_hold.events',
             'bios':'accept_p1_chord_bios.events','extra_p2_join':'accept_p2_start.events',
             'extra_p2_confirm':'accept_both_confirm.events','extra_p2_view_confirm':'accept_both_confirm.events',
             'demo_start_exit':'accept_p1_start.events'}
for name in ('select','view_ready','match_ready','select_video','view_video','match_video'):
    EVENT_FOR[name] = 'confirm.events'
MOTION = ROOT/'native_cd_r03/assets/filesystem/MOTION.DAT'
MOTION_SHA = 'fa90cc203f727ecca1c07508625c7da18f264bff9b349896569dfbd7d508a24e'
DRIVER = ROOT/'native_cd_r03/assets/filesystem/SG_DRV.DAT'
DRIVER_SHA = '5e7f7b6b2275afaffe351267fbd382a949b12250a6feabfb36f53b030b2d3000'
require = chain.require


def write_json(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2)+'\n')
    tmp.replace(path)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_pcm(run, receipt):
    row = receipt['audio']
    wav = chain.contained(run, row['path'])
    chain.checked_file(wav, row['sha256'], row['bytes'])
    with wave.open(str(wav), 'rb') as f:
        require((f.getframerate(), f.getnchannels(), f.getsampwidth(), f.getcomptype()) ==
                (44100, 2, 2, 'NONE'), 'Unexpected WAV format at '+str(wav))
        frames = f.getnframes()
        data = f.readframes(frames)
    require(receipt.get('audio_recording_validated') is True and row['format_valid'] is True
            and frames > 0 and frames == row['sample_frames'] and len(data) == frames*4
            and sha(data) == row['pcm_sha256'], 'PCM receipt differs at '+str(wav))
    last_byte = len(data.rstrip(b'\x00'))
    last_signal_frame = (last_byte+3)//4
    return dict(wav_sha256=row['sha256'], pcm_sha256=row['pcm_sha256'], frames=frames,
                signal=bool(last_byte), zero_tail_frames=frames-last_signal_frame)


def bind_reviewed_bios_frames(run, review):
    from PIL import Image
    from fractions import Fraction
    video = run/'capture.mp4'
    probe = subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
        'stream=nb_frames,avg_frame_rate','-of','json',str(video)],text=True)
    stream = json.loads(probe)['streams'][0]
    count = int(stream['nb_frames'])
    fps = float(Fraction(stream['avg_frame_rate']))
    result = {}
    for role in ('initial_title', 'final_bios'):
        frame = review['frames'][role]
        number = frame['frame']
        require(type(number) is int and (number==0 if role=='initial_title' else
                0 <= number < count and count-1-number <= fps), 'Invalid BIOS frame index '+role)
        with Image.open(chain.contained(run,frame['path'])) as png:
            pixels = png.convert('RGB').tobytes()
        decoded = subprocess.check_output(['ffmpeg','-v','error','-threads','1','-i',str(video),
            '-vf',f'select=eq(n\\,{number})','-frames:v','1','-threads','1','-f','rawvideo','-pix_fmt','rgb24','-'])
        require(pixels == decoded, 'Reviewed image differs from source video pixels: '+role)
        result[role] = dict(frame=number, png_sha256=frame['sha256'], rgb_sha256=sha(decoded))
    return result


def audit(args, out, report):
    tag = args.tag
    build = WORK/f'build_{tag}_raw'
    frozen, manifest = chain.verify_freeze(build, build/'freeze_manifest.json', args.bin_sha256)
    report['freeze'] = frozen
    target = 'CD_MODE' if tag == 'cd' else 'SAROO'
    config = chain.read_json(build/'build_report.json')
    inventory = chain.read_json(build/'freeze_manifest.json')
    disc = chain.read_json(build/'disc_verification.json')
    require(inventory['static_passed'] is True and inventory['runtime_eligible'] is True and
            config['completed'] is True and config['target'] == manifest['target'] == target and
            config['console_boot_jolz_enabled'] is False and config['console_cd_compression_enabled'] is True
            and 'boot_program_transport' not in manifest, 'Wrong freeze/profile/boot transport')
    entries = {row['iso_path']:row for row in disc['files']}
    raw = entries['/PROGRAM.BIN;1']
    require(disc['passed'] is True and disc['checks'] and all(disc['checks'].values()) and
            not any(path.split(';')[0] == '/BOOTPG.BIN' for path in entries) and
            raw['matches_source'] is True and raw['sha256'] == manifest['program_sha256'] and
            raw['bytes'] == manifest['copied_bytes'], 'Raw PROGRAM identity/inventory differs')
    report['raw_program'] = raw
    parents = dict(PARENTS)
    p2_extra = WORK/f'{tag}_extra_p2_view_confirm'
    dual = 'extra_p2_confirm'
    if p2_extra.exists():
        parents['extra_p2_view_confirm'] = dual
        dual = 'extra_p2_view_confirm'
    names = {key:f'{tag}_{key}' for key in parents}
    if args.bios_run:
        require(Path(args.bios_run).name == args.bios_run and args.bios_run.startswith(tag+'_bios_'), 'Invalid explicit BIOS retry name')
        names['bios'] = args.bios_run
    if args.title_idle_run:
        require(Path(args.title_idle_run).name == args.title_idle_run and
                args.title_idle_run.startswith(tag+'_title_idle_'), 'Invalid explicit title-idle retry name')
        names['title_idle'] = args.title_idle_run
    vis = chain.read_json(args.bios_review) if args.bios_review else {}
    auditor = chain.Audit(build, WORK, manifest, frozen, [names['bios']], vis,
                          [v for k,v in names.items() if k not in VIDEO])
    rows = {key:auditor.visit(WORK/name) for key,name in names.items()}
    statuses = {row['status'] for row in rows.values()}
    chain_status = 'fail' if 'fail' in statuses else 'pending' if 'pending' in statuses else 'pass'
    identity = dict(schema=1, script_sha256=chain.digest(Path(chain.__file__)), build=str(build),
                    scope='Read-only immutable freeze, image, MCA, input and parent check',
                    status=chain_status, freeze=frozen, runs=list(auditor.runs.values()),
                    endpoints=list(names.values()), gameplay_acceptance=None)
    write_json(out/'identity.json', identity)
    report['identity_audit'] = {'path':str(out/'identity.json'), 'sha256':chain.digest(out/'identity.json')}
    report['required_runs'] = list(names.values())
    report['pending'] = {k:v.get('reason') for k,v in rows.items() if v['status']=='pending'}
    report['failures'] = {k:v.get('reason') for k,v in rows.items() if v['status']=='fail'}
    motion = MOTION.read_bytes()
    require(len(motion)==547512 and sha(motion)==MOTION_SHA and chain.digest(DRIVER)==DRIVER_SHA,
            'Original MOTION or SG driver identity differs')
    driver_prefix = DRIVER.read_bytes()[:32]
    symbols = manifest['kernel_symbols']
    code = {}
    for symbol in ('_twc_motion_unpredict','_twc_cd_find_root','_twc_pad_init','_twc_audio_reuse'):
        at = symbols[symbol]['address']
        length = symbols[symbol]['bytes']
        if symbol == '_twc_pad_init':
            base = manifest['memory']['original_program_destination'][0]
            carrier = build/'cd/PROGRAM.BIN'
        elif symbol == '_twc_audio_reuse':
            base = symbols['_console_runtime_start']['address']
            carrier = build/'build/console_runtime.bin'
        else:
            base = manifest['memory']['resident_kernel'][0]
            carrier = build/'build/kernel.bin'
        data = carrier.read_bytes()[at-base:at-base+length]
        require(at>=base and length>0 and len(data)==length, 'Symbol outside its carrier: '+symbol)
        code[symbol] = at,data
    report['code'] = {k:dict(address=hex(a),bytes=len(b),sha256=sha(b)) for k,(a,b) in code.items()}
    states = {}
    report['snapshots'] = {}
    for key,row in rows.items():
        if row['status'] != 'pass':
            continue
        parent = parents[key]
        require(row.get('source_run') == (names[parent] if parent else None), 'Wrong parent: '+key)
        schedule = EVENT_FOR.get(key)
        require(row['input']['requested']==bool(schedule) and (not schedule or
                row['input']['script_sha256']==chain.digest(EVENTS/schedule)), 'Input schedule differs in '+key)
        if key=='bios':
            report['bios_frames'] = bind_reviewed_bios_frames(WORK/names[key],vis[names[key]])
        if key in VIDEO:
            require(row.get('video_sha256'), 'Unrecorded video '+key)
            continue
        run = WORK/names[key]
        if key.startswith('extra_p2_'):
            wrapper = chain.read_json(run/'emulator_state/two_pad_launcher.json')
            require(not wrapper['command_collisions'] and wrapper['second_pad_scancodes']['start']==105 and
                    wrapper['second_pad_scancodes']['a']==106 and
                    wrapper['real_executable_sha256']==chain.digest(ROOT/'cd_environment/mednafen/AppDir/AppRun') and
                    wrapper['wrapper_sha256']==chain.digest(ROOT/'native_cd_r03/boot_analysis/input_injection/mednafen_two_pads.py'),
                    'Two-pad binding differs in '+key)
        state = controls.snapshot(run, build, manifest, identity, chain)
        states[key] = state
        receipt = chain.read_json(run/'run.json')
        saved = chain.contained(run, receipt['autosaves'][0]['path'])
        mem, fields = chain.mca_memories(saved)
        require(not any(state['input'][k] for k in ('coins0','coins1','coins_processed','credits_awarded','credits'))
                and not (state['frame']['error'] or state['input']['error'] or state['sound']['error']),
                'Nonzero credit or runtime error in '+key)
        modes = state['native']['runtime_state_u32']
        require(len(modes)==8 and all(modes[i]==0 for i in (0,2,3,4,5,6,7)), 'Native overlay active in '+key)
        for symbol,(addr,data) in code.items():
            require(chain.memory(mem,addr,len(data))==data, 'Wrong code for '+symbol+' in '+key)
        scsp = fields['SCSP','RAM']
        restored = bytearray(len(scsp))
        restored[::2], restored[1::2] = scsp[1::2], scsp[::2]
        require(restored[:32]==driver_prefix, 'SCSP driver differs in '+key)
        seq = list(restored[0x780:0x790:2])
        pcm = read_pcm(run, receipt)
        snap = dict(mca_sha256=row['autosave_sha256'], frames=state['frame']['frames'],
                    screen=state['screen'], scene=state['scene'], players=state['players'],
                    match_active=state['match_active'], task2=hex(state['task2']['entry']),
                    match_timer=state['match_timer'], clock=state['frame']['clock'],
                    native_clock_gate=state['clock_gate'], sequence_status=seq, audio=pcm)
        report['snapshots'][key] = snap
        if key in ('select','match_ready',dual):
            data = chain.memory(mem,0x00200000,len(motion))
            ptr = chain.memory(mem,0x060764f8,4)
            require(data==motion and ptr==data[8:12], 'Wrong full MOTION bytes or pointer in '+key)
            snap['motion'] = dict(bytes=len(data),sha256=sha(data),pointer=ptr.hex())
        if key in ('match_ready','pause','pause_hold','resume',dual):
            require(pcm['signal'] and seq[7]==1, 'Expected match PCM and active sequence 7 in '+key)
        if key in ('return', 'chord_title', 'demo_start_exit'):
            require(pcm['zero_tail_frames']>=44100 and seq==[0]*8, 'Expected stopped sequences and quiet tail in '+key)
    criteria = {'title':(1,0,0),'menu':(1,1,0),'select':(5,0,1),'view_ready':(5,0,1),
                'match_ready':(5,0,1),'demo_mid':(3,0,0),'demo_start_exit':(1,1,0),dual:(5,0,3)}
    for key,(scene,screen,players) in criteria.items():
        s=states.get(key)
        if s:
            require((s['scene'],s['screen'],s['players'])==(scene,screen,players),'Unexpected scene/screen/players at '+key)
    for key, entry in [('select',0x060085e6),('view_ready',0x060086f4),('match_ready',0x0600d114),(dual,0x0600d114)]:
        if key in states:
            s=states[key]
            require(s['task2']['entry']==entry and s['task2']['packed']>>16!=0 and
                    (entry!=0x0600d114 or s['match_active']==1 and s['runtime']['paused']==0),
                    'Native task or match state differs in '+key)
    report['control_checks'] = {}
    for case,before,after in CONTROLS+[('dual-ready',None,dual)]:
        if after not in states or before is not None and before not in states:
            continue
        checks=controls.compare(case,states.get(before),states[after],2 if case in ('p2-join','dual-ready') else 1)
        report['control_checks'][case]=checks
        require(checks and all(checks.values()), case+': '+str([k for k,v in checks.items() if not v]))
    report['status'] = chain_status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tag',choices=('cd','saroo'))
    parser.add_argument('--bin-sha256',required=True)
    parser.add_argument('--title-idle-run',help='Explicit fresh title-idle retry; original resume flag is preserved')
    parser.add_argument('--bios-run',help='Explicit fresh retry name; preserves failed capture receipts')
    parser.add_argument('--bios-review',type=Path,help='Independent v9.3 verify_chain BIOS review JSON for this exact video')
    parser.add_argument('--out-dir',type=Path)
    args = parser.parse_args()
    out = args.out_dir or Path(__file__).parent/'runtime'/args.tag
    out.mkdir(parents=True,exist_ok=True)
    report = dict(schema=1,tag=args.tag,status='pending',script_sha256=chain.digest(Path(__file__)),
                  scope='Emulated runtime identity, controls, MOTION, PCM, reviewed terminal BIOS transition.',
                  physical_saturn_tested=False, visual_loading_acceptance='Separate frame-by-frame review',
                  audio_scope='PCM capture and native sequence state; no listening or long attract-loop certification')
    try:
        audit(args,out,report)
    except chain.EvidenceError as e:
        report.update(status=e.status,reason=str(e))
    except (OSError,ValueError,TypeError,KeyError,IndexError,subprocess.CalledProcessError) as e:
        report.update(status='fail',reason=str(e))
    write_json(out/'runtime_index.json',report)
    print(json.dumps({k:report[k] for k in ('tag','status','reason','pending','failures') if k in report}))
    return {'pass':0,'fail':1,'pending':2}[report['status']]


if __name__ == '__main__':
    raise SystemExit(main())
