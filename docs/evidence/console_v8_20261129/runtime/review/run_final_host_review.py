#!/usr/bin/env python3
"""Run existing v8/legacy boundary tests; write receipts only below research."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path('/tmp/tecmo-title-select-worktree')
BOOT = ROOT / 'native_cd_r03/original_boot'
OUT = Path(__file__).resolve().parent / 'final_host'
OUT.mkdir(exist_ok=True)
COMMON = BOOT / 'common/twc_be.c'
INPUT = BOOT / 'input'
CONSOLE = BOOT / 'console'
BRIDGE_TESTS = ROOT / 'native_cd_r03/asset_tools/stv_services'
FLAGS = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Wshadow', '-Werror']
INCLUDES = ['-I' + str(INPUT), '-I' + str(BOOT / 'common')]
INPUT_IMPL = [INPUT / p for p in ['twc_native_input.c', 'twc_pad.c',
              'twc_stv_bridge.c', 'twc_stv_clock.c']] + [COMMON]
UI_CASES = ['boot_missing', 'boot_load', 'boot_bad_packet',
            'opening_start_is_not_new_game', 'p2_new_game', 'options_cancel',
            'options_save', 'save_error_does_not_apply', 'defaults_cancel',
            'crt_cancel', 'crt_accept_save_clamps']
GATEWAY_CASES = ['boot', 'title_cancel', 'attract_request', 'title_auto_p2',
                 'new_game_both', 'bad_start', 'invalid_ui', 'bad_state',
                 'dispatch_to_title', 'dispatch_cancel', 'dispatch_game_return',
                 'prompt_queue']


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(argv, timeout=25):
    argv = [str(x) for x in argv]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    r = subprocess.run(argv, cwd=ROOT, env=env, text=True, capture_output=True,
                       timeout=timeout)
    return dict(command=argv, exit_code=r.returncode, stdout=r.stdout,
                stderr=r.stderr)


def run_c(name, args, cases=None):
    exe = OUT / name
    compiled = command(FLAGS + args + ['-o', exe])
    runs = []
    if compiled['exit_code'] == 0:
        for case in cases if cases is not None else [None]:
            r = command([exe] + ([case] if case else []))
            r['case'] = case
            runs.append(r)
    return dict(name=name, kind='host_C', compilation=compiled, runs=runs,
                passed=compiled['exit_code'] == 0 and bool(runs)
                and all(r['exit_code'] == 0 for r in runs))


def main():
    groups = [
        ('console_settings', [CONSOLE / 'test_console_settings.c',
                              CONSOLE / 'console_settings.c'], None),
        ('console_storage', ['-DTWC_CONSOLE_STORAGE_HOST_TEST',
                             '-DTWC_CONSOLE_STORAGE_WAIT_LIMIT=32',
                             CONSOLE / 'test_console_storage.c',
                             CONSOLE / 'console_storage.c',
                             CONSOLE / 'console_settings.c'], None),
        ('console_input', INCLUDES + ['-DTWC_CONSOLE_MODE=1',
                           INPUT / 'test_console_input.c'] + INPUT_IMPL, None),
        ('legacy_input_on_v8_source', INCLUDES + [
            ROOT / 'native_cd_r03/boot_analysis/native_input/test_native_input.c',
            INPUT / 'twc_native_input.c', COMMON], None),
        ('legacy_bridge_on_v8_source', INCLUDES + [
            BRIDGE_TESTS / 'test_bridge.c'] + INPUT_IMPL, None),
        ('legacy_pad_on_v8_source', INCLUDES + ['-DTWC_PAD_HOST_TEST',
            BRIDGE_TESTS / 'test_pad.c', INPUT / 'twc_pad.c',
            INPUT / 'twc_pad_hw.c'], None),
        ('console_crt_math', [CONSOLE / 'test_crt_math.c',
                              CONSOLE / 'crt_math.c'], None),
        ('console_ui', ['-Wno-unused-function', CONSOLE / 'tests/test_ui.c',
                        CONSOLE / 'console_settings.c'], UI_CASES),
        ('console_gateway', ['-Wno-unused-function',
                             CONSOLE / 'tests/test_gateway.c'], GATEWAY_CASES),
    ]
    results = [run_c(*group) for group in groups]
    for pattern in ['test_console_payload.py', 'test_cold_backup.py',
                    'test_build_profiles.py']:
        r = command([sys.executable, '-m', 'unittest', 'discover', '-s',
                     BOOT / 'tests', '-p', pattern, '-v'])
        results.append(dict(name=pattern, kind='host_Python', execution=r,
                            passed=r['exit_code'] == 0))
    paths = set()
    for _, args, _ in groups:
        paths.update(x for x in args if isinstance(x, Path))
    for folder in [CONSOLE, INPUT, BOOT / 'common']:
        paths.update(folder.glob('*.h'))
    paths.update(CONSOLE / x for x in ['console_ui.c', 'console_gateway.c'])
    identities = []
    for path in sorted(paths):
        relative = path.relative_to(ROOT)
        frozen = Path('/tmp/tecmo-console-v8/build_c/source_snapshot') / path.relative_to(BOOT) if path.is_relative_to(BOOT) else None
        identities.append(dict(path=str(relative), sha256=digest(path),
            build_c_snapshot_sha256=digest(frozen) if frozen and frozen.is_file() else None,
            matches_build_c_snapshot=digest(path) == digest(frozen) if frozen and frozen.is_file() else None))
    report = dict(schema=1,
        scope='Existing host boundary tests against current v8 production sources. No emulator/SH2 execution, production writes, source-manifest update or full check_sources gate.',
        results=results, source_identities=identities,
        all_groups_pass=all(r['passed'] for r in results),
        all_available_build_c_sources_match=all(r['matches_build_c_snapshot'] is not False for r in identities))
    (OUT / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    for r in results:
        outputs = [v['stdout'].strip() for v in r.get('runs', []) if v['stdout'].strip()]
        if 'execution' in r:
            outputs = [r['execution']['stderr'].strip().splitlines()[-3:]]
        print(json.dumps(dict(name=r['name'], passed=r['passed'],
                              cases=len(r.get('runs', [])), output=outputs)))
    print(json.dumps(dict(report=str(OUT / 'results.json'),
        all_groups_pass=report['all_groups_pass'],
        all_available_build_c_sources_match=report['all_available_build_c_sources_match'])))
    raise SystemExit(0 if report['all_groups_pass'] and report['all_available_build_c_sources_match'] else 1)


if __name__ == '__main__':
    main()
