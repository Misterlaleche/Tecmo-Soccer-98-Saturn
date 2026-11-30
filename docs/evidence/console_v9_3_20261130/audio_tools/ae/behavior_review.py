"""Read only source media; supplement the existing identity audit with behavior.

Writes behavior.json only beside this script. Does not emulate or build.
PCM passage landmarks are separate from exact native event-loop instructions.
"""
import hashlib
import json
from pathlib import Path
import wave

import numpy as np

root = Path(__file__).resolve().parent
d = json.loads((root / 'timing.json').read_text())
p = Path(d['pcm']['path'])
before = hashlib.sha256(p.read_bytes()).hexdigest()
with wave.open(str(p), 'rb') as w:
    assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (44100, 2, 2)
    rate = w.getframerate()
    raw = w.readframes(w.getnframes())
a = np.frombuffer(raw, dtype='<i2').reshape(-1, 2)
zero = np.all(a == 0, axis=1)
nz = np.flatnonzero(~zero)
start, end = int(nz[0]), int(nz[-1]) + 1
edge = np.diff(np.r_[False, zero, False].astype(np.int8))
zs, ze = np.flatnonzero(edge == 1), np.flatnonzero(edge == -1)
gaps = [(int(s), int(e)) for s, e in zip(zs, ze)
        if e-s >= rate/10 and start < s < e < end]
starts = [start] + [e for s, e in gaps]
ends = [s for s, e in gaps] + [end]
passages = [dict(index=i+1, start_sample=s, end_exclusive_sample=e,
                 start_seconds=s/rate, end_exclusive_seconds=e/rate,
                 signal_span_samples=e-s, signal_span_seconds=(e-s)/rate,
                 complete=i < len(gaps))
            for i, (s, e) in enumerate(zip(starts, ends))]
periods = [b-a for a, b in zip(starts, starts[1:])]

# Equal 10 ms RMS blocks aligned to each first nonzero PCM frame.
# No resampling or modification of the audio is performed.
n = min(e-s for s, e in zip(starts[:-1], ends[:-1]))
n = (n // 441) * 441
rms = [np.sqrt(np.mean(a[s:s+n].astype(float).reshape(-1, 441, 2)**2,
                       axis=(1, 2))) for s in starts[:-1]]
correlations = []
for j in range(1, len(rms)):
    x, y = rms[0], rms[j]
    values = []
    for lag in range(-5, 6):
        xx = x[max(0, lag):len(x)+min(0, lag)]
        yy = y[max(0, -lag):len(y)+min(0, -lag)]
        values.append((float(np.corrcoef(xx, yy)[0, 1]), lag))
    best = max(values)
    correlations.append(dict(reference_passage=1, candidate_passage=j+1,
        blocks=len(x), block_ms=10,
        zero_lag_correlation=float(np.corrcoef(x, y)[0, 1]),
        best_correlation_within_50ms=best[0], best_lag_ms=best[1]*10))

w = d['montage']['busy_windows'][0]
be = w['end']['nominal_seconds_from_source']
f = d['sound_endpoints']['final']
seq, tempo, history = f['sequence_states'][0], f['tempo_sequence0'], f['history']
post_first = a[starts[1]:end].astype(float)
checks = {
    'all_27_identity_and_continuity_checks_pass':
        d['all_independent_checks_pass'] and len(d['independent_checks']) == 27,
    'protected_inputs_unchanged': d['protected_inputs_unchanged_after_analysis'],
    'one_uncensored_complete_montage_with_neutral_input':
        len(d['montage']['busy_windows']) == 1 and not w['censored_start']
        and not w['censored_end']
        and d['independent_checks']['no_injected_or_observed_controller_press'],
    'scene_sequence_title_demo_logo_title':
        [x['scene'] for x in d['trace']['scene_changes']] == [1, 3, 0, 1],
    'three_complete_pcm_periods_and_partial_fourth':
        len(periods) == 3 and len(passages) == 4,
    'nonzero_pcm_after_first_complete_period': np.any(post_first != 0),
    'signal_continues_through_montage_busy_fall': end/rate >= be[1],
    'no_one_second_silence_between_first_signal_and_busy_fall':
        max((max(0, min(int(e), int(be[1]*rate))-max(int(s), start))
             for s, e in zip(zs, ze)), default=0) < rate,
    'period_spread_under_one_nominal_frame':
        (max(periods)-min(periods))/rate < 1001/60000,
    'final_tempo_matches_corrected_repeat':
        tempo['resolution'] == 48 and tempo['tempo_microseconds'] == 410958
        and tempo['last_tempo_delta'] == 6840
        and tempo['advance_Q8'] == tempo['base_advance_Q8'] == 59
        and 0 <= tempo['tempo_countdown'] < 6840*256,
    'final_seq0_loop_pointer_matches_exact_derived_bank':
        seq['saved_event_loop_start'] == 0x6c6a8
        and seq['saved_tempo_loop_start'] == 0x6c69e,
    'derived_bank_complete_unique_in_scsp':
        f['demo_seq_asset']['full_asset_match_unique']
        and f['demo_seq_asset']['full_asset_match_offset'] == 0x6c656
        and f['demo_seq_asset']['sha256'] ==
        '05377dd70972ba04f1ccf1147b859b83bb300a8a3118d43f3dd8e0ae8105c84d',
    'processed_seq0_stop_after_start':
        history['valid_index']
        and len(history['stop_sequence0_records_after_last_start']) == 1,
    'final_seq0_is_stopped': seq['status_byte_at_0780_plus_2n'] == 0,
    'pcm_tail_after_final_signal_is_exact_zero_at_least_one_second':
        len(a)-end >= rate and np.all(a[end:] == 0),
    'wav_and_pcm_hashes_reverified':
        before == d['pcm']['sha256']
        and hashlib.sha256(raw).hexdigest() == d['pcm']['pcm_sha256']
        and hashlib.sha256(p.read_bytes()).hexdigest() == before,
}
checks = {k: bool(v) for k, v in checks.items()}
report = dict(
    schema='twc98-ae-demo-behavior-review-v1',
    scope='Fresh complete AE raw capture, no emulator/build and no audition. '
          'Behavioral checks supplement identity-only analyzer checks.',
    expected_bin_sha256=d['expected_bin_sha256'],
    script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    timing_sha256=hashlib.sha256((root/'timing.json').read_bytes()).hexdigest(),
    wav_sha256=before, pcm_sha256=hashlib.sha256(raw).hexdigest(),
    checks=checks, all_behavior_checks_pass=all(checks.values()),
    passages=passages, period_samples=periods,
    period_seconds=[x/rate for x in periods],
    period_spread_samples=max(periods)-min(periods),
    period_spread_seconds=(max(periods)-min(periods))/rate,
    internal_zero_gaps=[dict(first_sample_frame=s, end_exclusive_sample_frame=e,
                            sample_frames=e-s, seconds=(e-s)/rate)
                        for s, e in gaps],
    sum_internal_zero_gaps_seconds=sum(e-s for s, e in gaps)/rate,
    post_first_period=dict(sample_frames=len(post_first),
        any_nonzero_frames=int(np.count_nonzero(np.any(post_first != 0, axis=1))),
        rms_left=float(np.sqrt(np.mean(post_first[:, 0]**2))),
        rms_right=float(np.sqrt(np.mean(post_first[:, 1]**2)))),
    pcm_envelope_comparison=correlations,
    signal_end_after_busy_fall_seconds_bounds=[end/rate-be[1], end/rate-be[0]],
    zero_tail_seconds=(len(a)-end)/rate,
    first_passage_difference_vs_historical_baseline_samples=
        (ends[0]-starts[0])-2614677,
    original_helper_status=d['original_helper_status'],
    limits=[
        'PCM-defined passage landmarks are not exact event-loop instruction times.',
        'RMS envelope correlations describe repeated temporal structure, not timbre or listening quality.',
        'Endpoint tempo plus period durations do not form a continuous trace of every tempo write.',
        'Processed history is circular and does not provide exact command times.',
        'No synchronized video, full audition, physical Saturn, or final SAROO validation.'])
(root/'behavior.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(report, indent=2))
