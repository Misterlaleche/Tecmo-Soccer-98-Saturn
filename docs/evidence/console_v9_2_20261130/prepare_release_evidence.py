#!/usr/bin/env python3
"""Close explicit software acceptance and assemble immutable evidence indexes."""
from pathlib import Path
import hashlib
import json
import shutil

F = Path('/tmp/tecmo-v92-final')
D = F / 'video_regression_fix'
R = Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
E = R / 'docs/evidence/console_v9_2_20261130'
PINS = {
    'v': ('CD_MODE', 'e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d'),
    'w': ('SAROO', 'f7122de00b200061e7125c4063dde86909891e9795e8fe8e2ac4ade1aabc2f2b'),
}
CASES = ('pause-enter', 'resume', 'title-menu', 'title-chord', 'p2-join', 'dual-ready')
SHARED = [
    'host_gate_final.json', 'twc_video_regression_runtime.md', 'twc_video_regression_boot.md',
    'twc_runtime_red.log', 'twc_runtime_green.log', 'twc_handoff_red.log',
    'twc_handoff_green.log', 'twc_video_payload_red.log', 'twc_kernel_video_red.log',
    'twc_video_integration_green.log', 'twc_boot_presentation_red.log',
    'twc_boot_presentation_green.log', 'twc_boot_presentation_false_wait.log',
    'bootstrap_and_runtime_green.log', 'audit_video_fix.py', 'measure_scoreboard_alignment.py',
    'capture_video_fix.py', 'capture_cold.py', 'capture_bios.py', 'code_review_v.md',
    'code_review_identity_v.json', 't_to_v_binary_comparison.json',
    'prepare_release_evidence.py',
]


def sha(p):
    with p.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(p):
    return json.loads(p.read_text())


def write(p, value):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def reference(p):
    return dict(path=p.relative_to(F).as_posix(), sha256=sha(p))


def copy_text(p):
    data = p.read_bytes()
    assert b'\0' not in data
    data.decode('utf-8')
    dest = E / p.relative_to(D)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(p, dest)
    assert sha(dest) == sha(p)


def main():
    host = read(D / 'host_gate_final.json')
    assert host['passed'] is True and len(host['host_contracts']) == 43
    assert all(row['passed'] is True for row in host['host_contracts'])
    for name in SHARED:
        assert (D / name).is_file(), name
        copy_text(D / name)
    for tag, (target, pin) in PINS.items():
        build = F / ('build_' + tag)
        assert sha(build / 'game.bin') == pin
        identity_path = D / ('identity_' + tag + '.json')
        identity = read(identity_path)
        assert identity['status'] == 'pass'
        assert identity['freeze']['bin_sha256'] == pin
        assert identity['freeze']['files_checked'] == 174
        runs = sorted(row['run'] for row in identity['runs'])
        assert len(runs) == len(set(runs)) == 17
        assert all(row['status'] == 'pass' for row in identity['runs'])
        native_path = D / ('acceptance_native_' + tag + '.json')
        native = read(native_path)
        assert native['status'] == 'pass' and len(native['states']) == 16
        assert native['hardware_sync_verified'] is False
        controls = []
        for case in CASES:
            p = D / ('controls_' + tag + '_' + case + '.json')
            case_data = read(p)
            assert case_data['status'] == 'pass' and all(case_data['checks'].values())
            controls.append(reference(p))
        boot_path = D / ('visual_' + tag + '_cold/observations.json')
        boot = read(boot_path)
        assert boot['bin_sha256'] == pin
        assert boot['acceptance']['first_visible_loading_is_complete'] is True
        assert boot['acceptance']['single_loading_design_before_tecmo'] is True
        assert boot['acceptance']['second_runtime_loading_observed'] is False
        match_path = D / ('visual_' + tag + '_match/visual_review.json')
        match = read(match_path)
        assert match['bin_sha256'] == pin
        assert match['grass_visual_review']['reviewed'] is True
        assert match['grass_visual_review']['visible_in_sampled_match_frames'] is True
        assert match['loading_observation']['native_loader_seen_in_reviewed_frames'] is False
        flow_path = D / ('visual_' + tag + '_flow/visual_review.json')
        flow = read(flow_path)
        assert flow['status'] == 'no_material_visual_blocker_observed_in_samples'
        accepted = dict(
            schema=1, version='v9.2', target=target, passed=True,
            physical_saturn_tested=False, physical_saroo_tested=False,
            hardware_sync_verified=False, bin_sha256=pin, required_runs=runs,
            identity_audit=reference(identity_path), native_audit=reference(native_path),
            host_groups=43, control_cases=6, controls=controls,
            visual_reviews=[reference(boot_path), reference(match_path), reference(flow_path)],
            native_loading_enabled=False,
            scope='Software verification of this exact frozen image in Mednafen. '
                  'One complete bootstrap loader, no native loading renderer, '
                  'sampled selectors/VIEW/attract, 1P grass, match entry, pause/resume/P2/title '
                  'and terminal BIOS. Not a physical Saturn/MODE/SAROO certification.',
            known_limits=[
                'One white band frame before the loader is documented separately; cause unproven.',
                'Original black loading intervals remain after bootstrap and before matches.',
                'No complete 2P match, all-stadium or all-camera acceptance is claimed.',
                'New captures have sound disabled and do not establish audible output.',
                'Measured software frame alignment does not measure physical video sync.',
            ],
        )
        acceptance_path = D / ('release_acceptance_' + tag + '.json')
        write(acceptance_path, accepted)
        own_names = [
            'identity_' + tag + '.json', 'acceptance_native_' + tag + '.json',
            'bios_visual_' + tag + '.json', 'linked_layout_' + tag + '_frozen.log',
            'build_' + tag + '_command.log',
            *('controls_' + tag + '_' + case + '.json' for case in CASES),
        ]
        evidence = {D / name for name in SHARED + own_names}
        for run in runs:
            evidence.update(p for p in (F / run).rglob('*') if p.is_file())
            log = D / (run + '_capture.log')
            if log.is_file():
                evidence.add(log)
        for suffix in ('cold', 'match', 'flow'):
            folder = D / ('visual_' + tag + '_' + suffix)
            evidence.update(p for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
        for p in sorted(evidence):
            assert p.resolve().is_relative_to(F.resolve()) and p.is_file()
            if p.is_relative_to(D) and p.suffix in ('.json', '.md', '.log', '.py'):
                copy_text(p)
        copy_text(acceptance_path)
        index = dict(schema=1, root=str(F), profile=target, bin_sha256=pin,
                     files=[dict(path=p.relative_to(F).as_posix(), bytes=p.stat().st_size,
                                 sha256=sha(p)) for p in sorted(evidence)])
        write(D / ('evidence_index_' + tag + '.json'), index)
        (D / ('LEEME_' + target + '.md')).write_text(
            '# Perfil ' + target + ' — Tecmo World Cup ’98 v9.2\n\n'
            'Esta entrega contiene la pareja `' + target + '/TecmoWorldCup98.bin` y '
            '`' + target + '/TecmoWorldCup98.cue`.\n\n'
            + (D / 'LEEME.md').read_text())
        print(json.dumps(dict(target=target, software_acceptance=True,
                              runs=len(runs), evidence_files=len(index['files']))), flush=True)


if __name__ == '__main__':
    main()
