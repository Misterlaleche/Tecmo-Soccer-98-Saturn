#!/usr/bin/env python3
"""Capture additional v9.3 routes using the project's audited state runner.

This coordinator never edits sources, freezes, source captures or run receipts.
It launches Mednafen only after a normal invocation (not --preflight-only).
Reports describe native state and recorded PCM; visual/hardware acceptance is
separate. Exit codes: 0 pass/preflight, 1 contradiction, 2 incomplete evidence.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys


REPO = Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
WORK = Path('/tmp/tecmo-v93-runs')
EVENTS = Path('/workspace/scratch/2f91e6fc1137/tecmo-v9-work/events')
INJECTION = REPO / 'native_cd_r03/boot_analysis/input_injection'
RUNNER = REPO / 'native_cd_r03/original_boot/run_state_extended.py'
EMU = REPO / 'cd_environment/mednafen/AppDir/AppRun'
BIOS = REPO.parent / 'project_sources/02-mpr-17933-2-.bin'
CREDIT_FIELDS = ('coins0', 'coins1', 'coins_processed', 'credits_awarded', 'credits')


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHAIN = None
CONTROLS = None


class RoutePending(Exception):
    """The captured window did not establish the requested endpoint."""


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def expect(condition, reason):
    if not condition:
        raise RoutePending(reason)


def read_json(path):
    return json.loads(path.read_text())


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def state_summary(state):
    return dict(run=state['run'], scene=state['scene'], screen=state['screen'],
                selected_players=state['players'], match_active=state['match_active'],
                task2=state['task2'], native_frames=state['frame']['frames'],
                credits={name: state['input'][name] for name in CREDIT_FIELDS},
                errors=state['native']['errors'], selector_countdown=state['selector_countdown'])


def is_match(state, players):
    return (state['scene'] == 5 and state['screen'] == 0 and state['players'] == players
            and state['match_active'] == 1 and state['task2']['entry'] == 0x0600d114
            and state['task2']['packed'] >> 16 != 0 and state['runtime']['paused'] == 0)


def is_selector(state, players):
    return (state['scene'] == 5 and state['screen'] == 0 and state['players'] == players
            and state['task2']['entry'] == 0x060085e6 and state['task2']['packed'] >> 16 != 0)


def is_view(state, players):
    return (state['scene'] == 5 and state['screen'] == 0 and state['players'] == players
            and state['task2']['entry'] == 0x060086f4 and state['task2']['packed'] >> 16 != 0)


class CaptureRoutes:
    def __init__(self, tag, phase, build_dir=None):
        self.tag, self.phase = tag, phase
        self.build = (build_dir or WORK / ('build_' + tag + '_reuse')).resolve(strict=True)
        self.freeze, self.manifest = CHAIN.verify_freeze(
            self.build, self.build / 'freeze_manifest.json', None)
        self.report = dict(schema=1, tag=tag, phase=phase, status='pending',
            build=str(self.build), freeze=self.freeze,
            coordinator_sha256=CHAIN.digest(Path(__file__)),
            runner_sha256=CHAIN.digest(RUNNER),
            real_mednafen=str(EMU.resolve(strict=True)),
            real_mednafen_sha256=CHAIN.digest(EMU.resolve(strict=True)),
            scope=('Native capture provenance, live control state and PCM recording. '
                   'No video, audible-quality or physical Saturn acceptance.'),
            captures=[])

    def audit(self, run):
        run = run.resolve(strict=True)
        require(run.is_relative_to(WORK), 'Capture is outside the reviewed work directory')
        # Audit every real ancestor; state-only exemption is explicit for each
        # discovered node, and does not imply any visual acceptance.
        names, active = [], set()
        node = run
        while True:
            require(node.is_relative_to(WORK), 'Source chain escapes the work directory')
            require(node not in active, 'Source chain contains a cycle')
            active.add(node)
            names.append(node.name)
            receipt = read_json(node / 'run.json')
            if not receipt.get('resume_requested'):
                break
            node = Path(receipt['source_run']).resolve(strict=True)
        audit = CHAIN.Audit(self.build, WORK, self.manifest, self.freeze, [], {}, names)
        endpoint = audit.visit(run)
        if endpoint['status'] != 'pass':
            reason = endpoint.get('reason', 'Unsuccessful frozen-chain audit')
            if endpoint['status'] == 'pending':
                raise RoutePending(reason)
            raise ValueError(reason)
        chain = dict(status='pass', build=str(self.build), freeze=self.freeze,
                     runs=list(audit.runs.values()))
        state = CONTROLS.snapshot(run, self.build, self.manifest, chain, CHAIN)
        require(all(value == 0 for value in state['native']['errors'].values()),
                run.name + ': native error is nonzero')
        require(not state['frame']['error'] and not state['input']['error']
                and not state['sound']['error'], run.name + ': input/frame/audio error')
        require(all(state['input'][name] == 0 for name in CREDIT_FIELDS),
                run.name + ': a coin or credit counter is nonzero')
        runtime = state['native']['runtime_state_u32']
        require(len(runtime) == 8 and all(runtime[i] == 0 for i in (0, 2, 3, 4, 5, 6, 7)),
                run.name + ': retired loading renderer has nonzero state')
        return state, chain

    def take(self, source, suffix, seconds, event=None, two=False):
        destination = WORK / (self.tag + '_extra_' + suffix)
        logpath = WORK / (destination.name + '.capture.log')
        inspection = WORK / (destination.name + '.inspection.json')
        require(not any(p.exists() for p in (destination, logpath, inspection)),
                'Refusing to overwrite an existing extra capture: ' + destination.name)
        before, source_chain = self.audit(source)
        command = [sys.executable, str(RUNNER), str(self.build / 'game.cue'),
                   '--resume-run', str(source), '--out-dir', str(destination),
                   '--seconds', str(seconds), '--bios', str(BIOS), '--audio',
                   '--mednafen', str(INJECTION / 'mednafen_two_pads.py' if two else EMU)]
        if event:
            command += ['--input-preload', str(INJECTION / 'build/libtwc_sdl_input.so'),
                        '--input-script', str(EVENTS / event)]
        env = os.environ.copy()
        env.pop('TWC_TWO_PAD_BASE_CONFIG', None)
        env.pop('TWC_MEDNAFEN_REAL', None)
        if two:
            env['TWC_MEDNAFEN_REAL'] = str(EMU.resolve(strict=True))
        item = dict(destination=str(destination), source=str(source), seconds=seconds,
                    event=event, two_pads=two, argv=command, status='pending',
                    source_state=state_summary(before), log=str(logpath))
        self.report['captures'].append(item)
        print(json.dumps(dict(starting=destination.name, source=source.name,
                              seconds=seconds, two_pads=two)), flush=True)
        with logpath.open('x') as stream:
            result = subprocess.run(command, cwd=REPO, env=env,
                                    stdout=stream, stderr=subprocess.STDOUT)
        item['runner_returncode'] = result.returncode
        item['capture_preserved'] = destination.exists()
        require(result.returncode == 0,
                destination.name + ': capture runner failed; retained output and ' + str(logpath))
        after, final_chain = self.audit(destination)
        # Independently re-read the parent after execution, in addition to the
        # runner's copied-file immutability and direct-resume checks.
        after_source, _ = self.audit(source)
        require(before == after_source, destination.name + ': source inspection changed')
        require(after['source'] is not None and Path(after['source']).resolve() == source.resolve(),
                destination.name + ': source is not the requested direct parent')
        require(after['frame']['frames'] > before['frame']['frames'],
                destination.name + ': native frames did not advance')
        receipt = read_json(destination / 'run.json')
        require(receipt.get('audio_recording_validated') is True,
                destination.name + ': PCM capture was not validated')
        item.update(status='pass', final_state=state_summary(after),
                    audio=receipt.get('audio'), inspection=str(inspection))
        write_new(inspection, dict(source=before, final=after,
                                 source_chain=source_chain, final_chain=final_chain))
        print(json.dumps(dict(finished=destination.name, **state_summary(after))), flush=True)
        return destination, after

    def execute(self):
        if self.phase == 'p2':
            source = WORK / (self.tag + '_match_ready')
            original, _ = self.audit(source)
            expect(is_match(original, 1), 'P2 source is not a live one-player match')
            join, state = self.take(source, 'p2_join', 12, 'accept_p2_start.events', two=True)
            checks = CONTROLS.compare('p2-join', original, state, 2)
            self.report['p2_join_checks'] = checks
            require(checks and all(checks.values()), 'P2 join checks failed: ' +
                    ', '.join(name for name, passed in checks.items() if not passed))
            final, state = self.take(join, 'p2_confirm', 18, 'accept_both_confirm.events', two=True)
            if not is_match(state, 3) and is_view(state, 3):
                final, state = self.take(final, 'p2_view_confirm', 12,
                                         'accept_both_confirm.events', two=True)
            expect(is_match(state, 3), 'P2 confirmation did not reach a live match with '
                   'selected_players=3 and task2=0600d114; last capture retained at ' + str(final))
            checks = CONTROLS.compare('dual-ready', None, state, 2)
            self.report['dual_ready_checks'] = checks
            require(checks and all(checks.values()), 'Dual-ready native checks failed')
        elif self.phase == 'reentry':
            source = WORK / (self.tag + '_return')
            original, _ = self.audit(source)
            expect(original['scene'] == 1 and original['screen'] == 0
                   and original['players'] == 0 and original['match_active'] == 0,
                   'Reentry source has not returned to the native title')
            current, state = self.take(source, 'reentry_menu', 4, 'start.events')
            expect(state['scene'] == 1 and state['screen'] == 1 and state['players'] == 0,
                   'Start did not open the title menu; capture retained')
            require(state['menu_opens'] == original['menu_opens'] + 1,
                    'Reentry did not register exactly one menu opening')
            current, state = self.take(current, 'reentry_select', 12, 'confirm.events')
            expect(is_selector(state, 1), 'New Game did not reach the live one-player selector')
            require(state['new_games'] == original['new_games'] + 1,
                    'Reentry did not register exactly one new game')
            current, state = self.take(current, 'reentry_right', 3, 'right.events')
            expect(is_selector(state, 1), 'Selector navigation did not remain in the selector')
            current, state = self.take(current, 'reentry_view', 12, 'confirm.events')
            expect(is_view(state, 1), 'Confirmation did not establish the live VIEW selector; '
                   'capture retained at ' + str(current))
            final, state = self.take(current, 'reentry_match', 12, 'confirm.events')
            expect(is_match(state, 1), 'Reentry did not reach a live one-player match; '
                   'last capture retained at ' + str(final))
        else:
            source = WORK / (self.tag + '_select')
            original, _ = self.audit(source)
            expect(is_selector(original, 1), 'Timeout source is not the live one-player selector')
            # The audited runner deliberately rejects a long resume when its
            # source counter is smaller than the capture's fresh-boot bound.
            # Two neutral chained windows retain that check and the original
            # 40-second budget without editing a state or receipt.
            final, state = self.take(source, 'timeout_wait', 20)
            if not is_match(state, 1):
                final, state = self.take(final, 'timeout_match', 20)
            expect(is_match(state, 1), 'No live match was established within the 40-second '
                   'host-time capture window. The selection/VIEW timeout may need longer; '
                   'this route is PENDING, not passed. Capture retained at ' + str(final))
        self.report.update(status='pass', final_run=str(final), final_state=state_summary(state))


def main(argv=None):
    global REPO, WORK, EVENTS, INJECTION, RUNNER, EMU, BIOS, CHAIN, CONTROLS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', choices=('ae', 'af'), required=True)
    parser.add_argument('--phase', choices=('p2', 'reentry', 'timeout'), required=True)
    parser.add_argument('--repo', type=Path, default=REPO)
    parser.add_argument('--work', type=Path, default=WORK)
    parser.add_argument('--build-dir', type=Path,
                        help='Frozen build; default WORK/build_TAG_reuse')
    parser.add_argument('--events', type=Path,
                        help='Audited event schedules; default REPO-with-suffix(-work)/events')
    parser.add_argument('--bios', type=Path,
                        help='Default REPO.parent/project_sources/02-mpr-17933-2-.bin')
    parser.add_argument('--mednafen', type=Path,
                        help='Real executable; default REPO/cd_environment/mednafen/AppDir/AppRun')
    parser.add_argument('--preflight-only', action='store_true',
                        help='Read and verify the base state/freeze; never start Mednafen or write reports')
    args = parser.parse_args(argv)
    REPO, WORK = args.repo.resolve(), args.work.resolve()
    EVENTS = (args.events or REPO.with_name(REPO.name + '-work') / 'events').resolve()
    INJECTION = REPO / 'native_cd_r03/boot_analysis/input_injection'
    RUNNER = REPO / 'native_cd_r03/original_boot/run_state_extended.py'
    EMU = (args.mednafen or REPO / 'cd_environment/mednafen/AppDir/AppRun').resolve()
    BIOS = (args.bios or REPO.parent / 'project_sources/02-mpr-17933-2-.bin').resolve()
    coordinator = None
    output = WORK / (args.tag + '_extra_' + args.phase + '_review.json')
    if not args.preflight_only and output.exists():
        print(json.dumps(dict(status='fail', reason='Refusing to overwrite ' + str(output))))
        return 1
    try:
        CHAIN = load_module('extra_routes_chain', REPO /
            'native_cd_r03/original_boot/diagnostics/final_review/verify_chain.py')
        CONTROLS = load_module('extra_routes_controls', REPO /
            'native_cd_r03/original_boot/diagnostics/verify_console_controls.py')
        coordinator = CaptureRoutes(args.tag, args.phase, args.build_dir)
        suffix = {'p2': 'match_ready', 'reentry': 'return', 'timeout': 'select'}[args.phase]
        state, _ = coordinator.audit(WORK / (args.tag + '_' + suffix))
        for path in (RUNNER, EMU, BIOS, INJECTION / 'mednafen_two_pads.py',
                     INJECTION / 'build/libtwc_sdl_input.so'):
            require(path.is_file(), 'Missing required tool/input: ' + str(path))
        for event in ('accept_p2_start.events', 'accept_both_confirm.events',
                      'start.events', 'confirm.events', 'right.events'):
            require((EVENTS / event).is_file(), 'Missing event schedule: ' + event)
        if args.preflight_only:
            print(json.dumps(dict(preflight='pass', tag=args.tag, phase=args.phase,
                                  source=state_summary(state), emulator_launched=False)), flush=True)
            return 0
        coordinator.execute()
    except (RoutePending, FileNotFoundError) as error:
        if args.preflight_only:
            print(json.dumps(dict(preflight='pending', reason=str(error), emulator_launched=False)))
            return 2
        report = coordinator.report if coordinator else dict(tag=args.tag, phase=args.phase)
        report.update(status='pending', reason=str(error))
    except Exception as error:
        if args.preflight_only:
            print(json.dumps(dict(preflight='fail', reason=str(error), emulator_launched=False)))
            return 1
        report = coordinator.report if coordinator else dict(tag=args.tag, phase=args.phase)
        report.update(status='fail', reason=str(error))
    else:
        report = coordinator.report
    # A new derived report only: no existing run.json or source is rewritten.
    write_new(output, report)
    print(json.dumps(dict(status=report['status'], report=str(output),
                          reason=report.get('reason'))), flush=True)
    return {'pass': 0, 'fail': 1, 'pending': 2}[report['status']]


if __name__ == '__main__':
    raise SystemExit(main())
