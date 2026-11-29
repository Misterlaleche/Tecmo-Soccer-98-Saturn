#!/usr/bin/env python3
"""Read frozen v8-C autosaves; never modify emulator state or game inputs."""
from pathlib import Path
import hashlib
import json
import struct
import sys

from PIL import Image

sys.path.insert(0, '/tmp/tecmo-title-select-worktree/cd_environment')
from read_state_memory import load_state, memory_bytes

ROOT = Path('/tmp/tecmo-console-v8')
OUT = ROOT / 'crt_validation'
BUILD = ROOT / 'build_c'
MANIFEST = json.loads((BUILD / 'payload_manifest.json').read_text())
SYMS = MANIFEST['kernel_symbols']
EXPECTED_BIN = 'b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def swapped(raw):
    result = bytearray(len(raw))
    result[0::2], result[1::2] = raw[1::2], raw[0::2]
    return bytes(result)


def u32(data, offset):
    return struct.unpack_from('>I', data, offset)[0]


def pair(data, offset):
    return list(struct.unpack_from('>hh', data, offset))


def clamp_pair(values, dx, dy):
    return [max(0, min(703, values[0] + dx)),
            max(0, min(447, values[1] + dy))]


def sprite_pair_expected(values, dx, dy):
    return [values[0] + dx, values[1] + dy]


def code_checks(high):
    checks = {}
    kernel = (BUILD / 'build/kernel.bin').read_bytes()
    checks['kernel_exact'] = high[0xd00:0xd00+len(kernel)] == kernel
    aux = (BUILD / 'build/console_aux.bin').read_bytes()
    start = SYMS['_console_aux_start']['address'] - 0x06000000
    checks['console_aux_exact'] = high[start:start+len(aux)] == aux
    resident = (BUILD / 'build/console_resident.bin').read_bytes()
    start = SYMS['_console_resident_start']['address'] - 0x06000000
    excluded = set()
    for first, end in (
        (MANIFEST['console']['state_address'],
         MANIFEST['console']['state_address'] + MANIFEST['console']['state_bytes']),
        MANIFEST['console']['crt_command_buffers_span'],
    ):
        excluded.update(range(first - 0x06000000, end - 0x06000000))
    assert len(excluded) == 128
    checks['console_resident_exact_except_two_audited_64byte_states'] = all(
        high[start+i] == byte for i, byte in enumerate(resident)
        if start+i not in excluded)
    return checks


def inspect(run):
    report = json.loads((run / 'run.json').read_text())
    observation = json.loads((run / 'observations.json').read_text())
    state = next((run / 'emulator_state/mcs').glob('*.mca'))
    _, _, fields, _ = load_state(state)
    _, high = memory_bytes(fields, 'WorkRAMH')
    regs = struct.unpack('<256H', fields[('VDP2', 'RawRegs')][1])
    vdp1 = swapped(fields[('VDP1', 'VRAM')][1])
    vdp2 = swapped(fields[('VDP2', 'VRAM')][1])
    c = observation['console']
    x, y = c['x'], c['y']
    dx, dy = 2*x, 2*y
    s = 0xffcc0
    checks = code_checks(high)
    checks.update({
        'run_finished': report['exit_code'] == 0,
        'resume_verified': report['resume_verified'],
        'inputs_unchanged': report['inputs_unchanged_during_run'],
        'source_state_unchanged': report['original_autosave_unchanged'],
        'pad_schedule_validated': report['input_injection']['validated'],
        'state_hash_matches_capture': sha(state) == report['autosaves'][0]['sha256'],
        'runtime_error_zero': observation['report']['error'] == 0,
        'coin_counters_zero': observation['optional_state_u32']['_twc_native_input_state'][10:14] == [0]*4,
        'credit_values_zero': observation['optional_state_u32']['_twc_native_input_state'][20:22] == [0]*2,
    })

    normal = []
    for layer, at in enumerate((0x70, 0x80)):
        actual = [(regs[(at+j)//2] << 16) | regs[(at+j)//2+1] for j in (0, 4)]
        source = [u32(high, s+at+j) for j in (0, 4)]
        scale = [u32(high, s+at+j) & 0x7ff00 for j in (8, 12)]
        expected = [(v & ~0x07ffff00) | ((v - offset*inc) & 0x07ffff00)
                    for v, inc, offset in zip(source, scale, (dx, dy))]
        checks[f'nbg{layer}_scroll_from_original_shadow'] = actual == expected
        normal.append({'layer': layer, 'source': source, 'scale': scale,
                       'expected': expected, 'actual': actual})
        at = 0xa0 + 4*layer
        source_line = u32(high, s+at)
        actual_line = (regs[at//2] << 16) | regs[at//2+1]
        expected_line = (source_line & ~0x7fffe) | ((source_line - 4*y) & 0x7fffe)
        checks[f'nbg{layer}_line_phase'] = actual_line == expected_line
        normal[-1]['line_scroll'] = {'source': source_line, 'actual': actual_line,
                                     'expected': expected_line}

    local = pair(vdp1, 0x4c)
    original_local = pair(high, 0xfff34)
    user_clip = [pair(vdp1, 0x2c), pair(vdp1, 0x34)]
    original_clip = [pair(high, 0xfff08), pair(high, 0xfff10)]
    checks['vdp1_origin_from_original_shadow'] = local == sprite_pair_expected(original_local, dx, dy)
    checks['vdp1_user_clip_from_original_shadow'] = user_clip == [clamp_pair(v, dx, dy) for v in original_clip]
    checks['physical_system_clip_unchanged'] = pair(vdp1, 0x14) == [703, 447]
    clip_at = SYMS['_twc_crt_window1_clip']['address'] - 0x06000000
    local_at = SYMS['_twc_crt_window1_local']['address'] - 0x06000000
    checks['window1_clip_buffer_translated'] = (
        pair(high, clip_at+0x0c) == clamp_pair(pair(high, 0xfff0c), dx, dy)
        and pair(high, clip_at+0x14) == clamp_pair(pair(high, 0xfff14), dx, dy))
    checks['window1_origin_buffer_translated'] = pair(high, local_at+0x0c) == sprite_pair_expected(pair(high, 0xfff38), dx, dy)
    windows = list(regs[0xc0//2:0xd0//2])
    original_windows = list(struct.unpack_from('>8H', high, s+0xc0))
    expected_windows = [max(0, min(448 if i&1 else 704, v + (dy if i&1 else dx)))
                        for i, v in enumerate(original_windows)]
    checks['vdp2_windows_from_original_shadows'] = windows == expected_windows
    if c['screen'] >= 2:
        checks['clean_screen_font_NBG0_only'] = regs[0x20//2] & 0x3f == 1
        checks['clean_screen_sprite_priorities_zero'] = not any(regs[0xf0//2:0xf8//2])

    center = None
    if c['screen'] == 3:
        im = Image.open(run / 'frame.png').convert('RGB')
        points = [(px, py) for py in range(180, 281) for px in range(260, 380)
                  if max(im.getpixel((px, py))) > 128]
        assert points
        box = [min(p[0] for p in points), min(p[1] for p in points),
               max(p[0] for p in points), max(p[1] for p in points)]
        center = {'bbox_pixels': box, 'center_pixels': [(box[0]+box[2])/2, (box[1]+box[3])/2]}

    return {
        'run': str(run), 'state': str(state), 'state_sha256': sha(state),
        'frame': str(run / 'frame.png'), 'frame_sha256': sha(run / 'frame.png'),
        'video': str(run / 'capture.mp4'), 'video_sha256': sha(run / 'capture.mp4'),
        'source': report['source_run'], 'source_state_sha256': report['source_autosave_sha256'],
        'input_log_sha256': report['input_injection']['log_sha256'],
        'console': c, 'native_frames': observation['optional_state_u32']['_twc_native_frame_state'][8],
        'checks': checks, 'all_checks_pass': all(checks.values()),
        'VDP1': {'local': local, 'original_local': original_local,
                 'user_clip': user_clip, 'original_user_clip': original_clip,
                 'system_clip': pair(vdp1, 0x14)},
        'NBG': normal, 'VDP2_windows': windows,
        'original_VDP2_windows': original_windows,
        'RBG_enabled_in_original_shadow': bool(struct.unpack_from('>H', high, s+0x20)[0] & 0x30),
        'center_cross': center,
        'original_shadow_sha256': hashlib.sha256(high[s:s+0x120]).hexdigest(),
    }


def main():
    assert sha(BUILD / 'game.bin') == EXPECTED_BIN
    names = ['c_pp5_staggered', 'c_pn5_staggered', 'c_np5_staggered', 'c_nn5_staggered',
             'c_cancel_crt3', 'c_cancel_options3', 'c_reopen_options3']
    baseline = inspect(ROOT / 'c_crt_zero4')
    runs = [inspect(OUT / n) for n in names if (OUT/n/'observations.json').exists()]
    base_cross = baseline['center_cross']['center_pixels']
    expected_states = {
        'c_pp5_staggered': (16,16,3), 'c_pn5_staggered': (16,-16,3),
        'c_np5_staggered': (-16,16,3), 'c_nn5_staggered': (-16,-16,3),
        'c_cancel_crt3': (0,0,2), 'c_cancel_options3': (0,0,1),
        'c_reopen_options3': (0,0,2),
    }
    for r in runs:
        r['checks']['requested_xy_and_screen_reached'] = tuple(r['console'][k] for k in ('x','y','screen')) == expected_states[Path(r['run']).name]
        r['checks']['applied_preferences_unchanged'] = r['console']['config'] == baseline['console']['config'] and r['console']['private_config'] == baseline['console']['private_config']
        r['checks']['no_save_written_during_cancel_test'] = r['console']['save_writes'] == 0
        if r['center_cross']:
            r['center_cross']['delta_from_baseline_pixels'] = [v-b for v,b in zip(r['center_cross']['center_pixels'], base_cross)]
            measured_x, measured_y = r['center_cross']['delta_from_baseline_pixels']
            r['checks']['visible_center_matches_native_translation'] = (
                abs(measured_x - 2*r['console']['x']*640/704) <= 1
                and measured_y == 2*r['console']['y'])
        r['all_checks_pass'] = all(r['checks'].values())
        r['original_register_shadow_identical_to_baseline'] = r['original_shadow_sha256'] == baseline['original_shadow_sha256']
    report = {
        'scope': 'Frozen build C emulator-only resume validation through ordinary pad events; no RAM/code/BIOS edits',
        'build': str(BUILD), 'bin_sha256': EXPECTED_BIN,
        'manifest_sha256': sha(BUILD / 'payload_manifest.json'),
        'baseline': baseline, 'runs': runs,
        'invalid_attempts': [{'run': str(OUT/'c_pp5'),
                              'reason': 'Injector rejected equal timestamps; no pad events submitted. Excluded from validation.'}],
        'all_included_checks_pass': baseline['all_checks_pass'] and all(r['all_checks_pass'] for r in runs),
        'manual_visual_review': {
            'four_extremes': 'Frame, cross and all text move together. Exposed strips are black. Frame edges outside physical display are clipped.',
            'cancel_CRT': 'Options returns at centered position; its unsaved draft is Hard /120sec /60sec /5Kick&SD.',
            'cancel_Options_and_reopen': 'Draft discarded: Normal /90sec /30sec /SuddenDeath; no backup write.'},
        'limitations': ['Resumed emulator execution; no physical Saturn test',
                        'RBG is disabled in the CRT screen; match-state validation is separate',
                        'Second-window command buffers checked, but this scene does not consume a second window',
                        'Visible CRT scene has black exposed strips; original game-map edge behavior remains scene-dependent'],
    }
    (OUT/'crt_extremes_report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({'checks_pass':report['all_included_checks_pass'],
                      'runs':[{k:r[k] for k in ('run','all_checks_pass','native_frames','center_cross')} for r in runs]}, indent=2))


if __name__ == '__main__':
    main()
