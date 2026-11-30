"""Read raw short captures after their independent identity/PCM audit.

No emulator/build. Only --output is written. Sequence command decoding uses
record byte2 &7, as verified against the exact SG_DRV 1.30 handlers.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import wave

import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument('--repo', required=True, type=Path)
parser.add_argument('--audits-dir', required=True, type=Path)
parser.add_argument('--output', required=True, type=Path)
args = parser.parse_args()
sys.dont_write_bytecode = True
sys.path.insert(0, str(args.repo/'cd_environment'))
from read_state_memory import load_state, memory_bytes

driver = (args.repo/'native_cd_r03/assets/filesystem/SG_DRV.DAT').read_bytes()
assert hashlib.sha256(driver).hexdigest() == \
    '5e7f7b6b2275afaffe351267fbd382a949b12250a6feabfb36f53b030b2d3000'


def snapshot(info):
    p = Path(info['path'])
    assert hashlib.sha256(p.read_bytes()).hexdigest() == info['sha256']
    _, _, fields, _ = load_state(p)
    _, high = memory_bytes(fields, 'WorkRAMH')
    raw = fields[('SCSP', 'RAM')][1]
    scsp = bytearray(len(raw))
    scsp[::2], scsp[1::2] = raw[1::2], raw[::2]
    assert scsp[:32] == driver[:32]
    def u(at, size=4):
        return int.from_bytes(high[at-0x06000000:at-0x06000000+size], 'big')
    index = int.from_bytes(scsp[0x41a:0x41c], 'big')
    assert 0 <= index < 0x800 and index % 16 == 0
    records = [bytes(scsp[x:x+16]) for x in range(0x800, 0x1000, 16)]
    prefix = all(not any(x) for x in records[index//16:])
    ordered = records[:index//16] if prefix else records[index//16:]+records[:index//16]
    history = [dict(hex=x.hex(), command_id=x[0],
                    sequence_parameter=(x[2] & 7) if x[0] in (1, 2) else None)
               for x in ordered if any(x)]
    return dict(path=str(p), sha256=info['sha256'],
        scene=u(0x060792a5, 1), screen=u(0x0600948e, 1),
        match_active=u(0x060792af, 1), montage_busy=u(0x06095684, 1),
        timer=u(0x0607654e, 2), frames=info['native_frames'],
        clock=info['native_clock'], sequence_status=[scsp[0x780+2*i] for i in range(8)],
        history_next_offset=index, history_zero_suffix=prefix, history=history,
        driver_prefix_matches=True)


rows = {}
for name in ('pause', 'pause_hold', 'resume', 'return', 'chord_title', 'demo_start_exit'):
    audit_path = args.audits_dir/(name+'_independent.json')
    audit = json.loads(audit_path.read_text())
    before, after = [snapshot(audit['snapshots'][k]) for k in ('before', 'after')]
    wav = audit['media']['wav']
    p = Path(wav['path'])
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    with wave.open(str(p), 'rb') as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (44100, 2, 2)
        pcm = w.readframes(w.getnframes())
    a = np.frombuffer(pcm, dtype='<i2').reshape(-1, 2)
    nz = np.flatnonzero(np.any(a != 0, axis=1))
    end = int(nz[-1])+1 if len(nz) else 0
    history_retained = after['history'][:len(before['history'])] == before['history']
    added = after['history'][len(before['history']):] if history_retained else []
    stopped = [x['sequence_parameter'] for x in added if x['command_id'] == 2]
    checks = dict(independent_audit_verified=audit['verified'],
        wav_pcm_hashes_reverified=digest == wav['sha256']
            and hashlib.sha256(pcm).hexdigest() == wav['pcm_sha256']
            and hashlib.sha256(p.read_bytes()).hexdigest() == digest,
        source_history_prefix_retained=history_retained,
        native_frames_advance=after['frames'] > before['frames'],
        pcm_has_signal=bool(len(nz)))
    if name in ('pause', 'pause_hold', 'resume'):
        checks.update(signal_reaches_last_sample=end == len(a),
                      sequence7_remains_active=after['sequence_status'][7] == 1)
        if name == 'pause':
            checks['enters_pause'] = before['screen'] == 0 and after['screen'] == 4
        if name == 'pause_hold':
            checks['pause_clock_and_timer_hold'] = before['screen'] == after['screen'] == 4 \
                and before['clock'] == after['clock'] and before['timer'] == after['timer']
        if name == 'resume':
            checks['resume_clock_advances'] = before['screen'] == 4 and after['screen'] == 0 \
                and after['clock'] > before['clock']
    else:
        checks.update(returns_to_title=after['scene'] == 1 and after['match_active'] == 0,
            all_eight_sequences_stopped=after['sequence_status'] == [0]*8,
            final_zero_tail_at_least_one_second=len(a)-end >= 44100
                and bool(np.all(a[end:] == 0)))
        if name == 'demo_start_exit':
            checks['demo_was_running'] = before['scene'] == 3 and before['montage_busy'] == 1 \
                and before['sequence_status'][0] == 1
            checks['demo_stop_processed_and_menu_open'] = 0 in stopped \
                and after['montage_busy'] == 0 and after['screen'] == 1
        else:
            checks['sequence7_stop_processed'] = 7 in stopped
    rows[name] = dict(independent_audit=str(audit_path),
        independent_audit_sha256=hashlib.sha256(audit_path.read_bytes()).hexdigest(),
        checks=checks, passed=all(checks.values()), before=before, after=after,
        new_processed_commands=added,
        pcm=dict(wav_sha256=digest, pcm_sha256=hashlib.sha256(pcm).hexdigest(),
            sample_frames=len(a), duration_seconds=len(a)/44100,
            first_nonzero_seconds=int(nz[0])/44100 if len(nz) else None,
            final_signal_end_seconds=end/44100, zero_tail_seconds=(len(a)-end)/44100,
            rms_channels=[float(np.sqrt(np.mean(a[:, i].astype(float)**2))) for i in range(2)]))

report = dict(schema='twc98-short-audio-behavior-v1',
    script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    passed=all(x['passed'] for x in rows.values()), captures=rows,
    limits=['No listening or synchronized video; generated emulator PCM only.',
            'Command history is circular; additions are attributed only when the full source prefix survives.',
            'Sequence control number is byte2 low3 bits, never the reserved header byte1.',
            'A stop in history establishes processing by the endpoint, not an exact PCM stop timestamp.',
            'Pause actor/control validation beyond recorded fields is separate.'])
args.output.write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(dict(output=str(args.output), passed=report['passed'],
    captures={k:dict(passed=v['passed'], seconds=v['pcm']['duration_seconds'],
                    zero_tail=v['pcm']['zero_tail_seconds'],
                    new_stops=[x['sequence_parameter'] for x in v['new_processed_commands']
                               if x['command_id'] == 2]) for k, v in rows.items()}), indent=2))
