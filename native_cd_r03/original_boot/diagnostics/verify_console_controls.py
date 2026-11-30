#!/usr/bin/env python3
"""Read-only control-state checks after the independent frozen-chain audit.

This never launches Mednafen or edits an MCA. A passing result covers native
state only; video, audible output and physical Saturn acceptance stay separate.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct

DEFAULT_REPO = Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
CONTROL_NAMES = 'last_keys chord_latched timing_active pauses resumes returns bios_exits pause_players'.split()
FRAME_NAMES = 'raw_p1 raw_p2 samples busy connected unsupported last_sf last_sr frames clock error commits'.split()
INPUT_NAMES = ('magic poll_sequence credited_sequence error raw_port0 raw_port1 raw_port2 raw_port3 '
               'raw_port4 raw_port5 coins0 coins1 coins_processed credits_awarded starts0 starts1 '
               'continues0 continues1 dropped_notifications credit_limit credits remainder').split()
SOUND_NAMES = 'magic error calls off_calls on_calls last_shadow last_command last_response'.split()
RUNTIME_NAMES = 'active paused shows ticks start_bytes sequence done total'.split()
SCOPED_RUNTIME_NAMES = 'active paused shows ticks start_bytes loading_scope done total'.split()
RETIRED_RUNTIME_NAMES = ('reserved_active paused reserved_shows reserved_ticks reserved_start_bytes '
                         'reserved_loading_scope reserved_done reserved_total').split()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def load_chain_module(repo):
    path = repo / 'native_cd_r03/original_boot/diagnostics/final_review/verify_chain.py'
    spec = importlib.util.spec_from_file_location('twc_controls_chain', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def snapshot(run, build, manifest, chain, audit):
    matches = [row for row in chain['runs'] if Path(row['path']).resolve() == run]
    require(len(matches) == 1 and matches[0]['status'] == 'pass',
            'Run is absent or unsuccessful in the supplied independent chain audit')
    row = matches[0]
    require(row.get('endpoint') == 'native game', 'BIOS is a terminal visual endpoint, not native state')
    require(sha(run / 'run.json') == row['receipt_sha256'], 'Receipt changed since the chain audit')
    receipt = json.loads((run / 'run.json').read_text())
    saves = list((run / 'emulator_state').rglob('*.mca'))
    require(len(saves) == 1 and sha(saves[0]) == row['autosave_sha256'],
            'MCA changed since the chain audit')
    facts = audit.verify_native_state(saves[0], build, manifest)
    mem, fields = audit.mca_memories(saves[0])
    symbols = manifest['kernel_symbols']
    if manifest.get('console',{}).get('loading_presentation',{}).get('native_renderer') is False:
        runtime_names = RETIRED_RUNTIME_NAMES
    else:
        runtime_names = (SCOPED_RUNTIME_NAMES if '_twc_console_loading_mode' in symbols
                         else RUNTIME_NAMES)
    def raw(at, size): return audit.memory(mem, at, size)
    def number(at, size=4): return int.from_bytes(raw(at, size), 'big')
    def native(name, names):
        values = audit.words(mem, symbols, name)
        require(len(values) >= len(names), 'Native structure is shorter than its declared fields')
        return dict(zip(names, values))
    def task(index):
        packed, sp, entry, low = struct.unpack('>4I', raw(0x06078038 + index * 16, 16))
        result = dict(packed=packed, saved_sp=sp, entry=entry, stack_low=low)
        if 0x06000000 <= sp <= 0x060fffff - 31 and not sp % 4:
            result['frame'] = dict(zip('pr r14 r13 r12 r11 r10 r9 r8'.split(),
                                      struct.unpack('>8I', raw(sp, 32))))
        return result
    def actor(index):
        if not 0 <= index < 23:
            return dict(index=index, available=False)
        at = 0x06076f48 + 0xb0 * index
        flags = number(at, 2)
        return dict(index=index, available=True, flags=flags, human=bool(flags & 4), port=flags & 3,
                    coordinates=list(struct.unpack('>3i', raw(at + 0x14, 12))))
    console = raw(0x06009480, 64)
    injection = receipt.get('input_injection')
    events = []
    if injection:
        audit.verify_injection(injection, run)
        log = Path(injection['log'])
        if not log.is_absolute(): log = run / log
        events = [r for r in map(json.loads, log.read_text().splitlines()) if r['type'] == 'key_event']
    scsp = fields.get(('SCSP', 'RAM'))
    return dict(run=run.name, path=str(run), receipt_sha256=row['receipt_sha256'],
                mca_sha256=row['autosave_sha256'], source=receipt.get('source_run'), native=facts,
                controls=native('_twc_console_controls_state', CONTROL_NAMES),
                runtime=native('_twc_console_runtime_state', runtime_names),
                frame=native('_twc_native_frame_state', FRAME_NAMES),
                input=native('_twc_native_input_state', INPUT_NAMES),
                sound=native('_twc_game_adapter_report', SOUND_NAMES),
                screen=console[14], menu_opens=int.from_bytes(console[24:28], 'big'),
                new_games=int.from_bytes(console[28:32], 'big'),
                last_action=int.from_bytes(console[44:48], 'big'),
                scene=number(0x060792a5, 1), players=number(0x06097148, 2),
                match_active=number(0x060792af, 1), clock_gate=number(0x06003f00),
                main_iterations=number(0x060764d8), match_timer=number(0x0607654e, 2),
                actors_sha256=hashlib.sha256(raw(0x06076f48, 23 * 0xb0)).hexdigest(),
                task_table_sha256=hashlib.sha256(raw(0x06078038, 37 * 16)).hexdigest(),
                controlled_actors=[actor(number(0x06076584 + p, 1)) for p in range(2)],
                task2=task(2), task3=task(3), selector_countdown=number(0x060970c4, 2),
                rtc_task=task(13), sound_task=task(12),
                m68k_pc=int.from_bytes(fields.get(('M68K', 'PC'), b''), 'little'),
                scsp_serialized_ram_sha256=hashlib.sha256(scsp).hexdigest() if scsp else None,
                events=events)


def compare(case, before, after, player):
    checks = {}
    def check(name, value): checks[name] = bool(value)
    def counter_delta(name): return after['controls'][name] - before['controls'][name]
    def is_match(s):
        # Original match_active may remain1 in the later two-player selector.
        return (s['scene'] == 5 and s['match_active'] == 1 and s['players'] in (1, 2, 3)
                and s['task2']['entry'] == 0x0600d114 and s['task2']['packed'] >> 16 != 0)
    def paused(s):
        return (is_match(s) and s['screen'] == 4 and s['clock_gate'] == 1 and s['runtime']['paused'] == 1
                and s['controls']['pause_players'] == s['players'])
    def running(s): return is_match(s) and s['screen'] == 0 and s['runtime']['paused'] == 0
    schedule = [(r['scancode'], r['down']) for r in after['events']]
    start_code = 40 if player == 1 else 105
    if case == 'snapshot':
        return checks
    if case == 'dual-ready':
        check('both_players_in_live_match', running(after) and after['players'] == 3)
        check('two_native_start_transactions', after['input']['starts0'] + after['input']['starts1'] >= 2)
        check('console_still_has_no_coins_or_credits', all(after['input'][k] == 0 for k in
              ('coins0', 'coins1', 'coins_processed', 'credits_awarded', 'credits')))
        # During kickoff countdown the original can use actor-index63 for a
        # player with no current assignment. Keep actual actor observations;
        # configured dual readiness is not a claim of both players moving.
        return checks
    require(before is not None, 'This case requires --before')
    check('direct_verified_resume', after['source'] is not None and Path(after['source']).resolve() == Path(before['path']))
    check('native_frames_advance', after['frame']['frames'] > before['frame']['frames'])
    check('native_input_sampling_continues', after['frame']['samples'] > before['frame']['samples'])
    check('no_native_or_sound_error', not after['frame']['error'] and not after['input']['error'] and not after['sound']['error'])
    if case in ('pause-enter', 'resume'):
        check('only_selected_pad_start_was_submitted', schedule == [(start_code, 1), (start_code, 0)])
        check('same_active_players', after['players'] == before['players'])
        check('no_return_or_bios', counter_delta('returns') == 0 and counter_delta('bios_exits') == 0)
    if case == 'pause-enter':
        check('live_match_before_pause', running(before))
        check('selected_pad_was_active', bool(before['players'] & (1 << (player - 1))))
        check('native_pause_state', paused(after))
        check('one_new_pause_no_resume', counter_delta('pauses') == 1 and counter_delta('resumes') == 0)
    elif case == 'pause-hold':
        check('paused_through_interval', paused(before) and paused(after))
        check('no_host_input', not schedule)
        for field in ('clock',): check(field + '_frozen', after['frame'][field] == before['frame'][field])
        for field in ('main_iterations', 'match_timer', 'actors_sha256', 'task_table_sha256'):
            check(field + '_frozen', after[field] == before[field])
        check('controls_counters_unchanged', all(counter_delta(k) == 0 for k in
              ('pauses', 'resumes', 'returns', 'bios_exits')))
        check('no_cd_transfer', after['native']['cd_status_u32'] == before['native']['cd_status_u32'])
        check('no_new_sound_control_commands', after['sound'] == before['sound'])
    elif case == 'resume':
        check('paused_before', paused(before))
        check('native_match_resumed', running(after) and after['clock_gate'] == 0 and after['controls']['pause_players'] == 0)
        check('one_resume_no_extra_pause', counter_delta('resumes') == 1 and counter_delta('pauses') == 0)
        check('clock_and_main_loop_advance', after['frame']['clock'] > before['frame']['clock']
              and after['main_iterations'] > before['main_iterations'])
    elif case in ('title-chord', 'title-menu'):
        check('gameplay_origin', is_match(before))
        check('original_title_endpoint', after['scene'] == 1 and after['screen'] == 0
              and after['players'] == 0 and after['match_active'] == 0)
        check('one_return_no_bios_cascade', counter_delta('returns') == 1 and counter_delta('bios_exits') == 0)
        check('menu_or_game_not_reopened', after['menu_opens'] == before['menu_opens']
              and after['new_games'] == before['new_games'])
        check('native_start_counts_unchanged', all(after['input'][k] == before['input'][k] for k in ('starts0','starts1')))
        check('pause_and_timing_closed', after['controls']['pause_players'] == 0
              and after['controls']['timing_active'] == 0 and after['runtime']['paused'] == 0)
        check('latch_cleared_after_complete_release', after['controls']['chord_latched'] == 0)
        if case == 'title-chord':
            check('single_same_pad_chord', schedule == [(89,1),(90,1),(91,1),(40,1),(89,0),(90,0),(91,0),(40,0)])
            check('all_four_held_at_least_three_seconds', len(after['events']) == 8 and
                  after['events'][4]['elapsed_ms'] - after['events'][3]['elapsed_ms'] >= 3000)
        else:
            check('return_selected_with_down_then_A', paused(before) and schedule == [(22,1),(22,0),(89,1),(89,0)])
    elif case == 'p2-join':
        check('p1_live_match_before_join', running(before) and before['players'] == 1)
        check('only_p2_start_was_submitted', schedule == [(105,1),(105,0)])
        # Original8c0a can pass R4=0 even after reading P2 Start at8bfc.
        check('one_additional_native_start_transaction',
              sum(after['input'][k] - before['input'][k] for k in ('starts0','starts1')) == 1
              and all(after['input'][k] >= before['input'][k] for k in ('starts0','starts1')))
        check('both_players_selected_after_P2_input', after['players'] == 3)
        check('inactive_start_did_not_pause', counter_delta('pauses') == 0 and after['screen'] != 4)
        check('join_created_no_credit', all(after['input'][k] == 0 for k in
              ('coins0','coins1','coins_processed','credits_awarded','credits')))
    elif case == 'dual-cycle':
        check('two_players_live_at_both_ends', running(before) and running(after) and before['players'] == after['players'] == 3)
        check('P1_Start_then_P2_Start', schedule == [(40,1),(40,0),(105,1),(105,0)])
        check('one_pause_one_resume', counter_delta('pauses') == 1 and counter_delta('resumes') == 1)
        check('no_return_or_bios', counter_delta('returns') == 0 and counter_delta('bios_exits') == 0)
        check('clock_and_main_loop_advance', after['frame']['clock'] > before['frame']['clock']
              and after['main_iterations'] > before['main_iterations'])
    return checks


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=DEFAULT_REPO)
    p.add_argument('--build', type=Path, required=True)
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--chain', type=Path, required=True, help='Passing verify_chain.py JSON for this exact build and runs')
    p.add_argument('--case', choices=('snapshot','dual-ready','pause-enter','pause-hold','resume','title-chord','title-menu','p2-join','dual-cycle'), required=True)
    p.add_argument('--before')
    p.add_argument('--after', required=True)
    p.add_argument('--player', type=int, choices=(1,2), default=1)
    p.add_argument('--live', type=Path, help='Optional existing O_RDONLY observer log for held-title proof')
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = dict(schema=1, scope='Native controls checks, relying on a separately audited immutable capture chain',
               script_sha256=sha(Path(__file__)), status='fail', case=a.case,
               visual_acceptance='separate review required', sound_audibility='not established',
               physical_Saturn_MODE='not tested', chain=str(a.chain.resolve()), chain_sha256=sha(a.chain))
    try:
        build, work = a.build.resolve(), a.work.resolve()
        chain = json.loads(a.chain.read_text())
        require(chain.get('status') == 'pass' and Path(chain['build']).resolve() == build,
                'Chain audit is unsuccessful or belongs to another frozen build')
        require(sha(build/'payload_manifest.json') == chain['freeze']['manifest_sha256'], 'Frozen manifest changed')
        manifest = json.loads((build/'payload_manifest.json').read_text())
        audit = load_chain_module(a.repo.resolve())
        def get(name):
            run = (work/name).resolve()
            require(run.is_relative_to(work), 'Run escapes work directory')
            return snapshot(run, build, manifest, chain, audit)
        before = get(a.before) if a.before else None
        after = get(a.after)
        checks = compare(a.case, before, after, a.player)
        if a.live:
            require(a.case == 'title-chord', '--live is defined only for title-chord')
            meta_path = a.live.with_name(a.live.stem + '_meta.json')
            meta = json.loads(meta_path.read_text())
            require(meta.get('observer_success') is True and meta['log_sha256'] == sha(a.live),
                    'Live observer did not complete or its log changed')
            require(Path(meta['build']['directory']).resolve() == build
                    and meta['build']['kernel_sha256'] == manifest['kernel_sha256'],
                    'Live observations belong to another build')
            argv = meta['helper_argv']
            require(Path(argv[argv.index('--out-dir') + 1]).resolve() == Path(after['path'])
                    and Path(argv[argv.index('--resume-run') + 1]).resolve() == Path(before['path']),
                    'Live observer belongs to another capture pair')
            rows = [json.loads(line) for line in a.live.read_text().splitlines()]
            held = [r for r in rows if r['display']['scene'] == 1 and r['selected'] == 0
                    and r['display']['console_screen'] == 0 and r['error'] == 0
                    and (~r['native_raw'][0] & 0x0f00) == 0x0f00]
            span = held[-1]['frames'] - held[0]['frames'] if held else 0
            checks['title_remained_native_while_same_pad_chord_held'] = span >= 30
            out['held_title_observation'] = dict(log_sha256=sha(a.live), meta_sha256=sha(meta_path),
                samples=len(held), first_native_frame=held[0]['frames'] if held else None,
                last_native_frame=held[-1]['frames'] if held else None, native_frame_span=span,
                scope='Asynchronous O_RDONLY samples; no claim of an exact transition frame')
        out.update(before=before, after=after, checks=checks, status='pass' if all(checks.values()) else 'fail')
        if before:
            out['deltas'] = dict(native_frames=after['frame']['frames']-before['frame']['frames'],
                                 native_clock=after['frame']['clock']-before['frame']['clock'],
                                 main_iterations=after['main_iterations']-before['main_iterations'])
    except (ValueError, KeyError, OSError, struct.error, audit.EvidenceError if 'audit' in locals() else ValueError) as error:
        out['reason'] = str(error)
    with a.output.open('x') as stream:
        json.dump(out, stream, indent=2); stream.write('\n')
    print(json.dumps({k:out[k] for k in ('status','case','checks','deltas','reason') if k in out}))
    return 0 if out['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
