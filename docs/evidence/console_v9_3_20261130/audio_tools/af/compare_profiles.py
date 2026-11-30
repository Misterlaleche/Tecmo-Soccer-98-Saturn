"""Compare the two independently audited exact-profile captures; no emulation."""
import hashlib
import json
from pathlib import Path
import struct
import wave

import numpy as np

here = Path(__file__).resolve().parent
ae_dir, af_dir = here.parent/'audio_ae/final', here
audits = [json.loads((x/'timing.json').read_text()) for x in (ae_dir, af_dir)]
behaviors = [json.loads((x/'behavior.json').read_text()) for x in (ae_dir, af_dir)]


def iso_resources(path):
    iso = path.read_bytes()
    pvd = iso[32768:34816]
    assert pvd[:7] == b'\x01CD001\x01'
    lba, size = struct.unpack_from('<I', pvd, 158)[0], struct.unpack_from('<I', pvd, 166)[0]
    directory = iso[lba*2048:lba*2048+size]
    result, at = {}, 0
    while at < len(directory):
        length = directory[at]
        if not length:
            at = (at//2048+1)*2048
            continue
        record = directory[at:at+length]
        name = record[33:33+record[32]].decode('ascii')
        offset = struct.unpack_from('<I', record, 2)[0]*2048
        extent = struct.unpack_from('<I', record, 10)[0]
        if name in ('SG_DRV.DAT;1', 'SE_05.BIN;1', 'SE_05.SEQ;1'):
            result[name] = dict(bytes=extent, sha256=hashlib.sha256(iso[offset:offset+extent]).hexdigest())
        at += length
    assert len(result) == 3
    return result


resources = [iso_resources(Path(x['baseline_build'])/'game.iso') for x in audits]
signals = []
for d in audits:
    with wave.open(d['pcm']['path'], 'rb') as w:
        pcm = w.readframes(w.getnframes())
    assert hashlib.sha256(pcm).hexdigest() == d['pcm']['pcm_sha256']
    signals.append(np.frombuffer(pcm, dtype='<i2').reshape(-1, 2))
correlations = []
for index in range(3):
    passages = [x['passages'][index] for x in behaviors]
    count = min(x['signal_span_samples'] for x in passages)//441*441
    rms = [np.sqrt(np.mean(a[p['start_sample']:p['start_sample']+count]
           .astype(float).reshape(-1, 441, 2)**2, axis=(1, 2)))
           for a, p in zip(signals, passages)]
    correlations.append(dict(passage=index+1, rms_block_ms=10,
        blocks=len(rms[0]), zero_lag_rms_correlation=float(np.corrcoef(*rms)[0, 1])))
ae, af = audits
ab, fb = behaviors
report = dict(schema='twc98-ae-af-audio-comparison-v1',
    script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    inputs=[dict(profile=profile, timing=str(folder/'timing.json'),
        timing_sha256=hashlib.sha256((folder/'timing.json').read_bytes()).hexdigest(),
        bin_sha256=d['expected_bin_sha256'], wav_sha256=d['pcm']['sha256'])
        for profile, folder, d in zip(('AE CD_MODE', 'AF SAROO'), (ae_dir, af_dir), audits)],
    both_identity_audits_pass=all(d['all_independent_checks_pass'] for d in audits),
    both_behavior_audits_pass=all(d['all_behavior_checks_pass'] for d in behaviors),
    demo_resources_identical=resources[0] == resources[1], resources=resources[0],
    final_sequence0_tempo_records_identical=ae['sound_endpoints']['final']['tempo_sequence0'] ==
        af['sound_endpoints']['final']['tempo_sequence0'],
    final_sequence0_event_records_identical=ae['sound_endpoints']['final']['sequence_states'][0] ==
        af['sound_endpoints']['final']['sequence_states'][0],
    processed_command_records_identical=ae['sound_endpoints']['final']['history']['ordered_nonzero_records'] ==
        af['sound_endpoints']['final']['history']['ordered_nonzero_records'],
    ae_period_samples=ab['period_samples'], af_period_samples=fb['period_samples'],
    af_minus_ae_period_samples=[y-x for x, y in zip(ab['period_samples'], fb['period_samples'])],
    ae_gap_samples=[x['sample_frames'] for x in ab['internal_zero_gaps']],
    af_gap_samples=[x['sample_frames'] for x in fb['internal_zero_gaps']],
    cross_profile_rms_correlations=correlations,
    full_pcm_identical=ae['pcm']['pcm_sha256'] == af['pcm']['pcm_sha256'],
    limits=['Separate native runs and separate exact-image identities, no cross-profile savestate transfer.',
            'PCM envelopes and periods are timing evidence, not audition or bit-identical synthesis.',
            'No physical Saturn/MODE/SAROO result is asserted.'])
(here/'profiles_comparison.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(report, indent=2))
