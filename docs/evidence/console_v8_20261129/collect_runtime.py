#!/usr/bin/env python3
"""Revalidate closed frozen-C captures without changing historical evidence.

Usage:
  python3 -B collect_runtime.py --repo /path/to/source --work /path/to/work \
      --output-dir /a/new/output/directory

The same command works after relocation: capture parents are resolved by
autosave SHA-256, never by the old absolute paths in run.json. BIOS identity
is checked against the audited execution receipts; BIOS is not distributed.
No emulator is started. Both inspectors receive temporary copies of each
MCA and receipt. The output contains small JSON/input evidence only, no MCA,
images or movies. The two documented invalid attempts remain in the index.
"""
from pathlib import Path, PurePosixPath
import argparse
import collections
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile


C_BIN = 'b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15'
C_CUE = 'a963ecf449a707428122f1b2d06917b37334f1f523c2512b2da5b508b61424c8'
C_ISO = 'ada5acc862666be9c6802247cdd1a5507e41f17cdb0230a0595117b3f60cc4fa'
C_MANIFEST = '62077372abfa2c8a7ce800724bf529380bef4ff761c7c56927196d13f3635546'
BIOS = '96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f'
PATTERNS = ('c_*/run.json', 'crt_validation/c_*/run.json',
            'attract_validation/c_*/run.json')
KNOWN_INVALID = {
    'c_boot_continue8': 'Historical resume continuity was not verified; the source-frame bound failed.',
    'crt_validation/c_pp5': 'The SDL injector rejected equal timestamps; requested pad events were not submitted.',
}
SOURCE_PREFIX = PurePosixPath('native_cd_r03/original_boot')


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


def safe_relative(name):
    p = PurePosixPath(name)
    if not name or p.is_absolute() or '..' in p.parts or '\\' in name:
        raise ValueError('Unsafe relative path: ' + repr(name))
    return p


def child(root, name):
    p = root.joinpath(*safe_relative(name).parts)
    if not p.resolve().is_relative_to(root.resolve()):
        raise ValueError('Path escapes its evidence root: ' + str(p))
    return p


def check(checks, name, value, detail=None):
    checks.append({'name': name, 'passed': value is True, 'detail': detail})


def passed(checks):
    return bool(checks) and all(c['passed'] for c in checks)


def file_record(path, relative_name):
    return {'path': relative_name, 'bytes': path.stat().st_size,
            'sha256': digest(path)}


def verify_build(repo, work):
    build = work/'build_c'
    checks, artifacts = [], []
    for name, expected in (('game.bin', C_BIN), ('game.cue', C_CUE),
                           ('game.iso', C_ISO), ('payload_manifest.json', C_MANIFEST)):
        path = build/name
        actual = digest(path) if path.is_file() else None
        check(checks, name + ' is frozen C', actual == expected,
              {'expected': expected, 'actual': actual})
    manifest = read_json(build/'payload_manifest.json')
    report = read_json(build/'build_report.json')
    verification = read_json(build/'disc_verification.json')
    check(checks, 'console ABI and mode', manifest.get('console_mode_enabled') is True
          and manifest.get('console', {}).get('abi') == 1)
    check(checks, 'historical disc verification passed',
          verification.get('passed') is True and
          all(v is True for v in verification.get('checks', {}).values()))
    listed = set()
    for item in report['artifacts']:
        name = item['name']
        if name in listed:
            raise ValueError('Duplicate frozen artifact: ' + name)
        listed.add(name)
        path = child(build, name)
        actual = file_record(path, name) if path.is_file() else None
        ok = actual is not None and actual['bytes'] == item['bytes'] and actual['sha256'] == item['sha256']
        check(checks, 'build artifact ' + name, ok)
        artifacts.append({'path': name, 'expected_sha256': item['sha256'],
                          'actual': actual, 'matches': ok})
    aux = build/'build/console_aux.bin'
    aux_expected = manifest['console']['auxiliary_sha256']
    check(checks, 'console auxiliary image', aux.is_file() and digest(aux) == aux_expected)
    for name, value in verification['images'].items():
        path = child(build, name)
        check(checks, 'disc-verification identity ' + name,
              path.is_file() and path.stat().st_size == value['bytes'] and digest(path) == value['sha256'])
    inspectors = []
    for name in ('native_cd_r03/tools/inspect_original.py',
                 'native_cd_r03/original_boot/inspect_state.py'):
        inspectors.append(file_record(child(repo, name), name))
    return {'path': 'build_c', 'bin_sha256': C_BIN, 'cue_sha256': C_CUE,
            'iso_sha256': C_ISO, 'bios_sha256': BIOS,
            'manifest_sha256': digest(build/'payload_manifest.json'),
            'build_report_sha256': digest(build/'build_report.json'),
            'disc_verification_sha256': digest(build/'disc_verification.json'),
            'bios_scope': 'Audited BIOS hash in execution receipts; no BIOS file required or archived.',
            'artifacts': artifacts, 'inspectors': inspectors, 'checks': checks,
            'passed': passed(checks)}


def verify_sources(repo, work):
    build = work/'build_c'
    path = build/'source_snapshot.json'
    entries = read_json(path)
    checks, rows, names = [], [], set()
    check(checks, 'exactly 96 frozen source entries', len(entries) == 96)
    for item in entries:
        name = item['path']
        relative = safe_relative(name)
        if name in names:
            raise ValueError('Duplicate source snapshot entry: ' + name)
        names.add(name)
        stripped = relative.relative_to(SOURCE_PREFIX)
        actual_path = child(repo, name)
        frozen_path = child(build/'source_snapshot', stripped.as_posix())
        actual = digest(actual_path) if actual_path.is_file() else None
        frozen = digest(frozen_path) if frozen_path.is_file() else None
        ok = actual == frozen == item['sha256']
        check(checks, name, ok)
        rows.append({'path': name, 'expected_sha256': item['sha256'],
                     'repo_sha256': actual, 'snapshot_sha256': frozen,
                     'matches': ok})
    return {'index_path': 'build_c/source_snapshot.json', 'index_sha256': digest(path),
            'expected_entries': 96, 'entries': rows, 'checks': checks,
            'passed': passed(checks),
            'scope': 'Only the 96 frozen files are compared. New README/documentation files absent from that list are outside this comparison.'}


def inventory(work):
    captures, ignored = [], []
    receipts = sorted({p for pattern in PATTERNS for p in work.glob(pattern)})
    for path in receipts:
        run = path.parent
        relative = run.relative_to(work).as_posix()
        if not run.resolve().is_relative_to(work):
            raise ValueError('Capture escapes work root: ' + relative)
        receipt = read_json(path)
        images = [r for r in receipt.get('input_images_before_run', []) if 'cue_type' in r]
        if images and any(r.get('sha256') != C_BIN for r in images):
            ignored.append({'path': relative, 'reason': 'Receipt belongs to a build other than frozen C.'})
            continue
        saves = list((run/'emulator_state').rglob('*.mca'))
        state = saves[0] if len(saves) == 1 else None
        if state is not None and not state.resolve().is_relative_to(run.resolve()):
            raise ValueError('MCA escapes capture directory: ' + relative)
        captures.append({'path': relative, 'run': run, 'receipt': receipt,
                         'receipt_sha256': digest(path), 'state': state,
                         'state_count': len(saves),
                         'state_relative_path': state.relative_to(run).as_posix() if state else None,
                         'state_sha256': digest(state) if state else None})
    return captures, ignored


def injection_checks(capture, checks):
    receipt, run = capture['receipt'], capture['run']
    record = receipt.get('input_injection')
    files = []
    if not record:
        return files
    check(checks, 'receipt validates injected pad events', record.get('validated') is True)
    check(checks, 'injection inputs remained unchanged', record.get('inputs_unchanged') is True)
    for key, fallback, hash_key in (('script', 'input_schedule.txt', 'script_sha256'),
                                    ('log', 'input_events.jsonl', 'log_sha256')):
        name = Path(record.get(key, fallback)).name
        path = child(run, name)
        files.append(name)
        check(checks, 'injection ' + key + ' hash',
              path.is_file() and digest(path) == record.get(hash_key))
    script, event_log = [child(run, name) for name in files]
    if not script.is_file() or not event_log.is_file():
        return files
    try:
        expected = [tuple(map(int, line.split())) for line in script.read_text().splitlines()
                    if line.strip() and not line.lstrip().startswith('#')]
        events = [json.loads(line) for line in event_log.read_text().splitlines() if line.strip()]
        starts = [e for e in events if e.get('type') == 'injector_started']
        keys = [e for e in events if e.get('type') == 'key_event']
        ends = [e for e in events if e.get('type') == 'script_complete']
        balanced, held, previous = True, {}, -1
        for event in expected:
            if len(event) != 3:
                balanced = False
                break
            at, key, down = event
            if at <= previous or down not in (0, 1) or held.get(key, 0) == down:
                balanced = False
            previous, held[key] = at, down
        balanced = balanced and bool(expected) and not any(held.values())
        check(checks, 'schedule ordered and balanced', balanced)
        check(checks, 'one matching injector start', len(starts) == 1 and starts[0].get('events') == len(expected))
        check(checks, 'no injector error', all(e.get('type') != 'injector_error' for e in events))
        observed = [(e['scheduled_ms'], e['scancode'], e['down']) for e in keys]
        check(checks, 'actual SDL event sequence equals schedule', observed == expected and bool(expected))
        check(checks, 'successful ordered SDL queue events', all(e['index'] == i and e['push_result'] == 1
              and e['elapsed_ms'] >= e['scheduled_ms'] for i, e in enumerate(keys)))
        check(checks, 'script completed with keys released', len(ends) == 1
              and ends[0].get('all_scheduled_keys_released') is True)
    except (ValueError, KeyError, TypeError) as error:
        check(checks, 'readable injection evidence', False, str(error))
    return files


def receipt_checks(capture, build):
    r, checks = capture['receipt'], []
    check(checks, 'closed execution', r.get('exit_code') == 0)
    check(checks, 'exactly one actual and recorded MCA', capture['state_count'] == 1
          and len(r.get('autosaves', [])) == 1)
    if capture['state'] is not None and len(r.get('autosaves', [])) == 1:
        saved = r['autosaves'][0]
        check(checks, 'MCA identity equals receipt', capture['state_sha256'] == saved.get('sha256')
              and capture['state'].stat().st_size == saved.get('bytes'))
    check(checks, 'frozen CUE identity', r.get('cue_sha256') == build['cue_sha256'])
    check(checks, 'audited BIOS identity', r.get('bios_sha256') == BIOS)
    check(checks, 'inputs unchanged during execution', r.get('inputs_unchanged_during_run') is True)
    for label in ('input_images_before_run', 'input_images_after_run'):
        items = r.get(label, [])
        binaries = [v for v in items if 'cue_type' in v]
        check(checks, label + ': one frozen binary', len(binaries) == 1
              and binaries[0].get('cue_type') == 'BINARY'
              and binaries[0].get('sha256') == C_BIN
              and binaries[0].get('bytes') == 19206432)
        iso = [v for v in items if Path(v.get('path', '')).suffix.lower() == '.iso']
        check(checks, label + ': corresponding ISO identity', len(iso) == 1
              and iso[0].get('sha256') == C_ISO and iso[0].get('bytes') == 16723968)
    check(checks, 'before/after receipt identities agree',
          r.get('input_images_before_run') == r.get('input_images_after_run'))
    if 'capture_finalized' in r:
        check(checks, 'capture finalized', r['capture_finalized'] is True)
        check(checks, 'no video conversion error', 'capture_conversion_error' not in r)
    if r.get('resume_requested') or r.get('source_run'):
        check(checks, 'resume was requested and declared verified',
              r.get('resume_requested') is True and r.get('resume_verified') is True)
        continuity = r.get('resume_continuity', {})
        check(checks, 'all declared continuity checks passed', continuity.get('verified') is True
              and bool(continuity.get('checks')) and all(v is True for v in continuity['checks'].values()))
        check(checks, 'original source autosave unchanged', r.get('original_autosave_unchanged') is True)
        for flag in ('source_resume_files_unchanged', 'source_run_report_unchanged'):
            if flag in r:
                check(checks, flag, r[flag] is True)
    if r.get('cold_boot_with_backup'):
        check(checks, 'cold backup copy verified', r.get('backup_copy_verified') is True)
        check(checks, 'cold backup did not copy MCA', r.get('source_mca_copied') is False)
    return checks


def inspect_temporary(repo, work, capture):
    """The inspectors may write only beneath this disposable directory."""
    with tempfile.TemporaryDirectory(prefix='twc_v8_collect_') as directory:
        temp = Path(directory)
        destination = temp/'emulator_state/mcs'
        destination.mkdir(parents=True)
        copied = destination/capture['state'].name
        shutil.copyfile(capture['state'], copied)
        shutil.copyfile(capture['run']/'run.json', temp/'run.json')
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        commands = [
            [sys.executable, '-B', str(repo/'native_cd_r03/tools/inspect_original.py'),
             str(temp), '--build-dir', str(work/'build_c')],
            [sys.executable, '-B', str(repo/'native_cd_r03/original_boot/inspect_state.py'),
             str(copied), '--manifest', str(work/'build_c/payload_manifest.json'),
             '--output', str(temp/'observations.json')],
        ]
        processes = [subprocess.run(command, capture_output=True, text=True,
                                    cwd=temp, env=environment, timeout=120) for command in commands]
        independent_path, observed_path = temp/'independent_validation.json', temp/'observations.json'
        independent = read_json(independent_path) if independent_path.is_file() else None
        observed = read_json(observed_path) if observed_path.is_file() else None
        diagnostics = [{'inspector': Path(command[2]).name, 'exit_code': process.returncode,
                        'stdout': process.stdout, 'stderr': process.stderr}
                       for command, process in zip(commands, processes)]
    # These are newly generated reports. Make their references portable; the
    # historical run.json is copied byte-for-byte, with its old paths intact.
    relative = capture['path']
    if independent is not None:
        independent['execution_receipt'] = relative + '/run.json'
        independent['build_manifest'] = 'build_c/payload_manifest.json'
        independent['collector_path_base'] = 'work root supplied with --work'
    if observed is not None:
        observed['state'] = relative + '/' + capture['state_relative_path']
        observed['manifest'] = 'build_c/payload_manifest.json'
        observed['collector_path_base'] = 'work root supplied with --work'
    return independent, observed, diagnostics


def observation_summary(observed, checks):
    if observed is None:
        return {'console': None, 'native_frames': None, 'phase': None, 'error': None,
                'input_summary': None, 'clock_summary': None}
    report = observed['report']
    optional = observed.get('optional_state_u32', {})
    inputs = optional.get('_twc_native_input_state', [])
    frame = optional.get('_twc_native_frame_state', [])
    check(checks, 'runtime error is zero', report.get('error') == 0)
    check(checks, 'input/frame ABI sizes', len(inputs) == 22 and len(frame) == 12)
    check(checks, 'coins and credit accounting remain zero', len(inputs) == 22
          and inputs[10:14] == [0]*4 and inputs[20:22] == [0, 0])
    check(checks, 'console state is initialized', observed.get('console', {}).get('magic') == 'TCC8')
    check(checks, 'runtime did not enter terminal trap', observed.get('report_profile', {}).get('terminal') is False)
    input_summary = None
    clock_summary = None
    if len(inputs) == 22:
        input_summary = {'poll_sequence': inputs[1], 'credited_sequence': inputs[2],
                         'last_error': inputs[3], 'raw_ports': inputs[4:10],
                         'coins': inputs[10:12], 'coins_processed': inputs[12],
                         'credits_awarded': inputs[13], 'starts': inputs[14:16],
                         'continues': inputs[16:18], 'dropped_notifications': inputs[18],
                         'credit_limit': inputs[19], 'credits': inputs[20], 'remainder': inputs[21]}
    if len(frame) == 12:
        clock_summary = {'native_frames': frame[8], 'clock_counter': frame[9],
                         'frame_last_error': frame[10], 'private_commits': frame[11],
                         'rtc_rebases': report.get('rtc_rebases'),
                         'pending_action_edges': report.get('pending_action_edges'),
                         'backup_elapsed_total': observed.get('native_backup', {}).get('elapsed_total')}
    return {'console': observed.get('console'), 'native_frames': frame[8] if len(frame) == 12 else None,
            'phase': report.get('phase'), 'error': report.get('error'),
            'input_summary': input_summary, 'clock_summary': clock_summary,
            'completed_reads': report.get('completed_reads'), 'latest_files': report.get('files', [])}


def collect_capture(repo, work, output, capture, build_ok, build):
    checks = receipt_checks(capture, build)
    files = injection_checks(capture, checks)
    destination = output/'captures'/capture['path']
    destination.mkdir(parents=True)
    shutil.copyfile(capture['run']/'run.json', destination/'run.json')
    copied = [file_record(destination/'run.json', 'run.json')]
    for name in sorted(set(files + ['input_schedule.txt', 'input_events.jsonl'])):
        source = child(capture['run'], name)
        if source.is_file():
            shutil.copyfile(source, destination/name)
            copied.append(file_record(destination/name, name))
    independent = observed = None
    diagnostics = []
    if capture['state'] is not None and capture['receipt'].get('exit_code') is not None and build_ok:
        try:
            independent, observed, diagnostics = inspect_temporary(repo, work, capture)
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
            check(checks, 'temporary inspectors completed', False, str(error))
    else:
        check(checks, 'temporary inspectors have closed C inputs', False)
    if independent is not None:
        write_json(destination/'independent_validation.json', independent)
    if observed is not None:
        write_json(destination/'observations.json', observed)
    if diagnostics:
        # Temporary absolute paths in stdout are diagnostic provenance only;
        # structured generated reports above contain portable references.
        write_json(destination/'inspector_processes.json', diagnostics)
    validations = (independent or {}).get('checks', [])
    check(checks, 'all 15 independent checks passed', independent is not None
          and independent.get('passed') is True and len(validations) == 15
          and len({c.get('name') for c in validations}) == 15
          and all(c.get('passed') is True for c in validations))
    check(checks, 'both inspectors exited successfully', len(diagnostics) == 2
          and all(p['exit_code'] == 0 for p in diagnostics))
    check(checks, 'generated observations identify actual MCA', observed is not None
          and observed.get('state_sha256') == capture['state_sha256'])
    check(checks, 'historical MCA and receipt remain unchanged',
          (capture['state'] is None or digest(capture['state']) == capture['state_sha256'])
          and digest(capture['run']/'run.json') == capture['receipt_sha256'])
    summary = observation_summary(observed, checks)
    for name in ('observations.json', 'independent_validation.json', 'inspector_processes.json'):
        if (destination/name).is_file():
            copied.append(file_record(destination/name, name))
    return {'path': capture['path'], 'state_relative_path': capture['state_relative_path'],
            'state_sha256': capture['state_sha256'], 'run_receipt_sha256': capture['receipt_sha256'],
            'source_state_sha256': capture['receipt'].get('source_autosave_sha256'),
            'included_in_verified_results': False, 'reason': None,
            'known_invalid_attempt': capture['path'] in KNOWN_INVALID,
            'checks': checks, 'independent_check_count': len(validations),
            'evidence_files': copied, **summary}


def parents_and_verdicts(captures, results):
    by_sha = collections.defaultdict(list)
    by_path = {c['path']: c for c in captures}
    result_by_path = {r['path']: r for r in results}
    for item in results:
        if item['state_sha256']:
            by_sha[item['state_sha256']].append(item)
    for item in results:
        receipt = by_path[item['path']]['receipt']
        if not (receipt.get('resume_requested') or receipt.get('source_run')):
            item['parent_capture_paths'] = []
            continue
        source = item['source_state_sha256']
        parents = [p for p in by_sha.get(source, []) if p['path'] != item['path']]
        item['parent_capture_paths'] = [p['path'] for p in parents]
        check(item['checks'], 'resume parent present by actual MCA SHA', bool(parents))
        expected_receipt = receipt.get('source_run_report_sha256')
        if expected_receipt is not None:
            check(item['checks'], 'parent receipt SHA matches recorded provenance',
                  any(p['run_receipt_sha256'] == expected_receipt for p in parents))
        continuity = receipt.get('resume_continuity', {})
        check(item['checks'], 'continuity source counter matches decoded parent', any(
            p['native_frames'] == continuity.get('source_native_frames')
            and p.get('completed_reads') == continuity.get('source_completed_reads') for p in parents))
        check(item['checks'], 'continuity final counter matches decoded capture',
              item['native_frames'] == continuity.get('final_native_frames')
              and item.get('completed_reads') == continuity.get('final_completed_reads'))
        check(item['checks'], 'actual parent-to-child progress', any(
            isinstance(p['native_frames'], int) and isinstance(item['native_frames'], int)
            and item['native_frames'] > p['native_frames']
            and isinstance(item.get('completed_reads'), int)
            and isinstance(p.get('completed_reads'), int)
            and item['completed_reads'] >= p['completed_reads'] for p in parents))
    # A cycle or an invalid predecessor cannot silently form a verified chain.
    visiting, finished = set(), set()
    def decide(path):
        item = result_by_path[path]
        if path in finished:
            return item['included_in_verified_results']
        if path in visiting:
            return False
        visiting.add(path)
        parents = item.get('parent_capture_paths', [])
        if parents:
            parent_ok = any(decide(p) for p in parents)
            check(item['checks'], 'at least one parent belongs to verified evidence', parent_ok)
        if path in KNOWN_INVALID:
            item['reason'] = KNOWN_INVALID[path]
        elif passed(item['checks']):
            item['included_in_verified_results'] = True
            item['reason'] = 'Verified frozen-C capture: receipt, parent continuity, 15 independent checks and console accounting passed.'
        else:
            item['reason'] = '; '.join(c['name'] for c in item['checks'] if not c['passed'])
        visiting.remove(path)
        finished.add(path)
        return item['included_in_verified_results']
    for item in results:
        decide(item['path'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    repo, work, output = args.repo.resolve(), args.work.resolve(), args.output_dir.resolve()
    if output.exists():
        parser.error('Use a new output directory; historical evidence is immutable.')
    if output == work or output.is_relative_to(work/'build_c'):
        parser.error('Output must not overwrite or enter the frozen build.')
    captures, ignored = inventory(work)
    if any(output.is_relative_to(c['run']) for c in captures):
        parser.error('Output must be outside every historical capture.')
    build = verify_build(repo, work)
    sources = verify_sources(repo, work)
    output.mkdir(parents=True, exist_ok=False)
    write_json(output/'build_identity.json', build)
    write_json(output/'source_snapshot_comparison.json', sources)
    build_ok = build['passed'] and sources['passed']
    results = [collect_capture(repo, work, output, c, build_ok, build) for c in captures]
    parents_and_verdicts(captures, results)
    invalid = [r for r in results if not r['included_in_verified_results']]
    valid = [r for r in results if r['included_in_verified_results']]
    unexpected = [r['path'] for r in invalid if not r['known_invalid_attempt']]
    hashes = {r['state_sha256'] for r in results if r['state_sha256']}
    valid_hashes = {r['state_sha256'] for r in valid}
    totals = {'captures': len(results), 'valid': len(valid), 'invalid': len(invalid),
              'distinct': len(hashes), 'distinct_valid_states': len(valid_hashes),
              'known_invalid': sum(r['known_invalid_attempt'] for r in invalid),
              'unexpected_invalid': len(unexpected), 'ignored_non_c': len(ignored)}
    index = {'schema': 1, 'build': build, 'frozen_bin_sha256': C_BIN,
             'source_snapshot': {'path': 'source_snapshot_comparison.json',
                                 'passed': sources['passed'], 'entries': len(sources['entries']),
                                 'index_sha256': sources['index_sha256']},
             'captures': results, 'totals': totals, 'ignored_non_c': ignored,
             'unexpected_invalid_captures': unexpected,
             'passed': build_ok and bool(valid) and not unexpected,
             'collector': {'path': Path(__file__).name, 'sha256': digest(Path(__file__))},
             'scope': 'Revalidation of existing emulator evidence only; no emulator or physical hardware run. File paths in captures are relative to --work; state_relative_path is relative to its capture.',
             'interpretation': 'Scene/menu/gameplay conclusions must use decoded console fields and visual evidence, not capture directory names.',
             'output_omits': ['MCA', 'images', 'movies', 'BIOS', 'ROM chips']}
    write_json(output/'capture_index.json', index)
    print(json.dumps({'passed': index['passed'], 'output': str(output), 'totals': totals,
                      'unexpected_invalid_captures': unexpected}))
    return 0 if index['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
