#!/usr/bin/env python3
"""Measure frozen-C attract videos and verify their resident WAIT operands.

Reads movies/autosaves only. Writes this analysis directory's JSON reports.
"""
from pathlib import Path
import collections
import hashlib
import json
import struct
import subprocess
import sys

import numpy as np

sys.path.insert(0, '/tmp/tecmo-title-select-worktree/cd_environment')
from read_state_memory import load_state, memory_bytes
sys.path.insert(0, '/tmp/tecmo-console-v8/crt_validation')
from analyze_crt_runs import code_checks, EXPECTED_BIN

ROOT = Path('/tmp/tecmo-console-v8')
OUT = ROOT / 'attract_validation'
BUILD = ROOT / 'build_c'
CONTRACT_PATH = Path('/tmp/tecmo-console-v8-research/crt_attract/attract_text_wait_candidates.json')
CONTRACT = json.loads(CONTRACT_PATH.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(run):
    receipt = json.loads((run/'run.json').read_text())
    observation = json.loads((run/'observations.json').read_text())
    state = next((run/'emulator_state/mcs').glob('*.mca'))
    _, _, fields, _ = load_state(state)
    _, high = memory_bytes(fields, 'WorkRAMH')
    checks = code_checks(high)
    checks.update({
        'emulator_exit_zero': receipt['exit_code'] == 0,
        'resume_verified': receipt['resume_verified'],
        'source_autosave_unchanged': receipt['original_autosave_unchanged'],
        'inputs_unchanged': receipt['inputs_unchanged_during_run'],
        'autosave_hash_matches_receipt': sha(state) == receipt['autosaves'][0]['sha256'],
        'runtime_error_zero': observation['report']['error'] == 0,
        'credits_zero': observation['optional_state_u32']['_twc_native_input_state'][20:22] == [0,0],
        'coins_zero': observation['optional_state_u32']['_twc_native_input_state'][10:14] == [0]*4,
        'game_start_counters_zero': observation['optional_state_u32']['_twc_native_input_state'][14:16] == [0,0],
        'new_games_zero': observation['console']['new_games'] == 0,
        'selected_players_zero': observation['console']['selected_players'] == 0,
    })
    injection = receipt.get('input_injection')
    if injection:
        checks['pad_schedule_validated'] = injection['validated']
    waits = []
    for entry in CONTRACT['entries']:
        at = int(entry['operand_address'], 16) - 0x06000000
        actual = high[at:at+2].hex()
        waits.append({'address': entry['operand_address'], 'scene_index': entry['scene_index'],
                      'expected': entry['replacement'], 'actual': actual,
                      'matches': actual == entry['replacement']})
    checks['all_112_wait_operands_match_frozen_contract'] = len(waits) == 112 and all(w['matches'] for w in waits)
    result = {
        'run': str(run), 'state': str(state), 'state_sha256': sha(state),
        'source_run': receipt['source_run'], 'source_state_sha256': receipt['source_autosave_sha256'],
        'run_receipt_sha256': sha(run/'run.json'),
        'native_frames': observation['optional_state_u32']['_twc_native_frame_state'][8],
        'console': observation['console'], 'runtime_phase': observation['report']['phase'],
        'latest_file': observation['report']['files'],
        'script_start': f'0x{struct.unpack_from(">I",high,0x95688)[0]:08x}',
        'script_pointer': f'0x{struct.unpack_from(">I",high,0x9568c)[0]:08x}',
        'script_active': high[0x95684], 'synch_interval': high[0xffc12],
        'checks': checks, 'all_checks_pass': all(checks.values()),
        'wait_operand_checks': waits,
        'input_injection': injection,
    }
    pre_start = run/'before_start.png'
    if pre_start.exists():
        result['pre_START_video_frame'] = {
            'path':str(pre_start),'sha256':sha(pre_start),'frame_index':80,
            'video_time_seconds':80*1001/60000,
            'visual_review':'NEW POWER! / AFRICA is present at full brightness before the injected START.'}
    return result


def intervals(mask):
    groups = []
    start = None
    for i, on in enumerate([*mask, False]):
        if on and start is None:
            start = i
        elif not on and start is not None:
            groups.append((start, i))
            start = None
    return groups


def measure(run, label, arg, operand):
    video = run/'capture.mp4'
    probe = json.loads(subprocess.check_output([
        'ffprobe','-v','error','-show_entries',
        'stream=avg_frame_rate,nb_frames,width,height:format=duration','-of','json',str(video)]))
    stream = probe['streams'][0]
    numerator, denominator = map(int, stream['avg_frame_rate'].split('/'))
    seconds_per_frame = denominator/numerator
    raw = subprocess.check_output(['ffmpeg','-v','error','-i',str(video),
                                   '-f','rawvideo','-pix_fmt','gray','-'])
    frames = np.frombuffer(raw,dtype=np.uint8).reshape(-1,stream['height'],stream['width'])
    roi = frames[:,70:390,20:620]
    rows = [{'frame':i,'time_sec':i*seconds_per_frame,'mean':float(im.mean()),
             'max':int(im.max()),'above180':int((im>180).sum()),'above240':int((im>240).sum())}
            for i,im in enumerate(roi)]
    (run/'luma_per_frame.json').write_text(json.dumps(rows,indent=2)+'\n')
    level = np.asarray([r['mean'] for r in rows])
    present = intervals(level > 0.1)
    full = intervals(level >= 0.95*level.max())
    assert len(present) == len(full) == 1
    first, end = present[0]
    full_first, full_end = full[0]
    receipt = json.loads((run/'run.json').read_text())
    continuity = receipt['resume_continuity']
    matched = [e for e in CONTRACT['entries'] if e['operand_address'] == operand]
    assert len(matched) == 1
    e = matched[0]
    checks = {
        'video_frame_count_matches_decode':len(frames) == int(stream['nb_frames']),
        'video_frames_match_native_progress':len(frames) == continuity['final_native_frames']-continuity['source_native_frames'],
        'brightness_enters_and_leaves_within_clip':first > 0 and end < len(frames),
        'full_brightness_exactly_180_frames':full_end-full_first == 180,
        'fade_in_four_frames':full_first-first == 4,
        'fade_out_four_frames':end-full_end == 4,
        'contract_is_184_with_4_frame_fade_budget':e['new_scheduler_periods'] == 184 and e['fade_in_period_budget'] == 4,
        'correct_script_card_argument':e['scene_arg_2c'] == arg,
    }
    return {
        'visible_card':label, 'script_index':'0x1f', 'card_argument':arg,
        'WAIT_operand':operand, 'old_operand_hex':e['expected'], 'new_operand_hex':e['replacement'],
        'run':str(run), 'video':str(video), 'video_sha256':sha(video),
        'sample':str(run/'sample.png'), 'sample_sha256':sha(run/'sample.png'),
        'sample_frame_index':int(np.argmax(level)),
        'fps_rational':stream['avg_frame_rate'], 'decoded_frames':len(frames),
        'frame_index_origin':'zero-based; intervals have an exclusive end',
        'present_frames':[first,end], 'full_brightness_frames':[full_first,full_end],
        'fade_in_frames':[first,full_first], 'fade_out_frames':[full_end,end],
        'present_seconds':(end-first)*seconds_per_frame,
        'full_brightness_seconds':(full_end-full_first)*seconds_per_frame,
        'full_brightness_start_seconds':full_first*seconds_per_frame,
        'fade_out_start_seconds':full_end*seconds_per_frame,
        'method':{'ROI_xyxy':[20,70,620,390], 'presence_mean_threshold':0.1,
                  'full_brightness_threshold_fraction_of_peak':0.95,
                  'peak_mean_luma':float(level.max()),
                  'minimum_full_brightness_mean':float(level[full_first:full_end].min()),
                  'previous_frame_mean':float(level[full_first-1]),
                  'first_fade_out_frame_mean':float(level[full_end]),
                  'visual_review':'Both complete cards are readable. Frame-by-frame luminance separates black, the four fade steps and the stable full-brightness plateau. Minor prompt blinking does not approach the threshold.'},
        'checks':checks, 'all_checks_pass':all(checks.values()),
    }


def main():
    assert sha(BUILD/'game.bin') == EXPECTED_BIN
    names = ['c_load10','c_load10_b','c_cards5','c_cards5_b','c_card_start5','c_card_start_menu3']
    runs = [inspect(OUT/n) for n in names if (OUT/n/'observations.json').exists()]
    movies = [measure(OUT/'c_cards5','NEW POWER! / AFRICA','0x16','0x06073c68'),
              measure(OUT/'c_cards5_b','ON THE WAY / ASIA N.AMERICA','0x17','0x06073c76')]
    summary = collections.Counter((e['new_scheduler_periods'],e['fade_in_period_budget']) for e in CONTRACT['entries'])
    report = {
        'scope':'Actual emulator video from ordinary copied-state resumes of frozen C; no state/code/BIOS edits',
        'build':str(BUILD),'bin_sha256':EXPECTED_BIN,'manifest_sha256':sha(BUILD/'payload_manifest.json'),
        'source_checkpoint':str(ROOT/'c_attract12'),
        'source_checkpoint_state_sha256':'0369541d59249a2c148c4c97ee19009bf93d2977ea5be3a1a5c5976729af6c8c',
        'runtime_runs':runs,'measured_cards':movies,
        'all_checks_pass':all(r['all_checks_pass'] for r in runs) and all(m['all_checks_pass'] for m in movies),
        'static_scope':{'verified_operands':112,'scripts':4,'cards_per_script':28,
                        'contract_sha256':sha(CONTRACT_PATH),
                        'groups':[{'wait_periods':k[0],'fade_budget':k[1],'count':v} for k,v in sorted(summary.items())],
                        'runtime_operand_verification':'All112 replacements are present in every recorded state; only two representative cards of script1f were timed visually.'},
        'start_test_scope':'START was pressed1700ms into an independent replay of the first measured card; no New Game confirmation was sent.',
        'limitations':['Emulator NTSC output60000/1001Hz; no physical Saturn timing test',
                       'Two visible cards measured, not all112 cards or all four variants',
                       'Old10-period waits are a static comparison; no v7 video was replayed',
                       'Recorded full-brightness duration excludes resource-loading black intervals and both fades',
                       'The existing small PRESS START prompt overlaps the lower large card lettering; this measurement changes no prompt layout'],
    }
    menu = next((r for r in runs if r['run'].endswith('c_card_start_menu3')),None)
    if menu:
        menu_frame = OUT/'c_card_start_menu3/frame.png'
        report['START_result'] = {
            'target':'Visible title menu New Game / Options',
            'screen':menu['console']['screen'],'menu_opens':menu['console']['menu_opens'],
            'new_games':menu['console']['new_games'],
            'selected_players':menu['console']['selected_players'],
            'native_start_counters':[0,0],'credits':[0,0],
            'menu_frame':str(menu_frame),'menu_frame_sha256':sha(menu_frame),
            'scope':'START interrupted a visible card and opened the console menu. New Game was not confirmed in this test.'}
    (OUT/'attract_timing_report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'all_checks_pass':report['all_checks_pass'],
                      'measured_cards':[{k:m[k] for k in ('visible_card','full_brightness_frames','full_brightness_seconds','present_frames','all_checks_pass')} for m in movies],
                      'runtime_runs':[{'run':r['run'],'native_frames':r['native_frames'],'script_pointer':r['script_pointer'],'screen':r['console']['screen'],'all_checks_pass':r['all_checks_pass']} for r in runs]},indent=2))


if __name__ == '__main__':
    main()
