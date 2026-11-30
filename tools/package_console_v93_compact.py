#!/usr/bin/env python3
"""Validate the original release package, then export two compact v9.3 ZIPs.

No emulator, build or network operation is invoked. The existing full packager
runs unchanged in a temporary directory, including acceptance, evidence,
consumed-source and generated-header checks. Only the two playable discs and
small text receipts are retained. Nothing is published or pushed.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile


HERE = Path(__file__).resolve()
DEFAULT_REPO = (HERE.parents[1] if (HERE.parents[1] / 'tools/package_console_release.py').is_file()
                else Path('/workspace/scratch/2f91e6fc1137/tecmo-v9'))
PROFILES = (
    ('ae', 'CD_MODE', 'cad7f87c6b5b7abaa1ac6e604b328d482ed09e2851d5768b66a44a6a0e65f247'),
    ('af', 'SAROO', 'a0f4113cb75a5980f7d590414344a3d4b89c9f17aafa15ac5d3d566bace590ce'),
)
TEXT_SUFFIXES = {'.json', '.md', '.log', '.txt', '.py', '.sha256', '.csv', '.yaml', '.yml'}


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_json(path):
    return json.loads(path.read_text())


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode('utf-8')


def safe_name(name):
    path = PurePosixPath(name)
    return bool(name and not path.is_absolute() and '..' not in path.parts
                and '\\' not in name and '\n' not in name and '\r' not in name)


def load_packager(repo):
    path = repo / 'tools/package_console_release.py'
    spec = importlib.util.spec_from_file_location('twc_original_release_packager', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_source_and_disc(repo, commit, freeze, target, pin, packager, source_tar):
    """Extra read-only preflight; the full packager repeats its own gates later."""
    frozen = read_json(freeze / 'freeze_manifest.json')
    require(frozen.get('static_passed') is True and frozen.get('runtime_eligible') is not False,
            'Frozen build is rejected or not statically verified')
    require(frozen.get('target') == target and frozen.get('saroo_enabled') is (target == 'SAROO'),
            'Freeze profile differs from ' + target)
    paths, sources = set(), {}
    for row in frozen['files']:
        name = row['path']
        require(safe_name(name) and name not in paths, 'Unsafe or duplicate freeze entry: ' + name)
        require(not (freeze / name).is_symlink(), 'Symlink in freeze inventory: ' + name)
        path = packager.inside(freeze, name)
        require(path.stat().st_size == row['bytes'] and sha_file(path) == row['sha256'],
                'Frozen input changed: ' + name)
        paths.add(name)
        if name.startswith('source_snapshot/'):
            sources[name[len('source_snapshot/'):]] = row['sha256']
    require(sources, 'Missing consumed-source snapshots')
    require({'game.bin', 'game.iso', 'game.cue', 'game.ip.bin', 'disc_verification.json',
             'payload_manifest.json'}.issubset(paths), 'Required disc inputs are not frozen')
    payload = read_json(freeze / 'payload_manifest.json')
    require(payload.get('target') == target and payload.get('saroo_enabled') is (target == 'SAROO'),
            'Payload profile differs from ' + target)
    generated = packager.verify_generated_header(freeze, payload, sources, paths)
    require(sources, 'Missing non-generated compiled source inventory')
    checked = set()
    with tarfile.open(fileobj=io.BytesIO(source_tar), mode='r:') as archive:
        for member in archive:
            if member.isdir():
                continue
            require(member.isfile() and safe_name(member.name), 'Unexpected Git archive member')
            if member.name in sources:
                data = archive.extractfile(member).read()
                require(sha_bytes(data) == sources[member.name],
                        'Git source differs from compiled source: ' + member.name)
                checked.add(member.name)
    require(checked == set(sources), 'Compiled source missing from Git commit: ' +
            ', '.join(sorted(set(sources) - checked)))
    disc = read_json(freeze / 'disc_verification.json')
    require(disc.get('passed') is True and disc.get('checks')
            and all(value is True for value in disc['checks'].values()),
            'Frozen disc verification has not passed every check')
    require(disc.get('sector_mismatches') and not any(disc['sector_mismatches'].values()),
            'Frozen disc report contains sector errors')
    images = {}
    for name in ('game.iso', 'game.bin', 'game.cue', 'game.ip.bin'):
        path = freeze / name
        record = dict(bytes=path.stat().st_size, sha256=sha_file(path))
        require(record == disc['images'][name], 'Disc verification identity differs: ' + name)
        images[name] = record
    require(images['game.bin']['sha256'] == pin, 'Wrong pinned v9.3 BIN for ' + target)
    iso = (freeze / 'game.iso').read_bytes()
    binary = (freeze / 'game.bin').read_bytes()
    ip = (freeze / 'game.ip.bin').read_bytes()
    require(len(iso) % 2048 == 0 and len(binary) % 2352 == 0
            and len(iso) // 2048 == len(binary) // 2352 == disc['sectors_checked'],
            'BIN/ISO sector counts differ')
    require(all(binary[i * 2352 + 16:i * 2352 + 2064] == iso[i * 2048:(i + 1) * 2048]
                for i in range(len(iso) // 2048)), 'BIN user data differs from ISO')
    require(ip.startswith(b'SEGA SEGASATURN') and iso[:len(ip)] == ip
            and iso[len(ip):32768] == bytes(32768 - len(ip)), 'Saturn IP/system-area identity differs')
    cue = (freeze / 'game.cue').read_bytes()
    require(len(re.findall(rb'(?mi)^\s*FILE\b', cue)) == 1
            and len(re.findall(rb'(?m)^FILE "game\.bin" BINARY(?=\r?$)', cue)) == 1
            and len(re.findall(rb'(?mi)^\s*TRACK\b', cue)) == 1
            and re.search(rb'(?m)^\s*TRACK 01 MODE1/2352\s*$', cue)
            and re.search(rb'(?m)^\s*INDEX 01 00:00:00\s*$', cue),
            'CUE must contain one BINARY image and one MODE1/2352 track')
    return dict(source_commit=commit, target=target, bin_sha256=pin,
                files_checked=len(paths), compiled_source_files_matched=len(checked),
                compiled_generated_inputs=generated, images=images,
                freeze_manifest_sha256=sha_file(freeze / 'freeze_manifest.json'),
                payload_manifest_sha256=sha_file(freeze / 'payload_manifest.json'),
                disc_verification_sha256=sha_file(freeze / 'disc_verification.json'),
                bin_iso_user_data_rechecked=True,
                edc_ecc_scope='Passing frozen disc audit bound to exact current image hashes')


def make_evidence_index(evidence_root, destination):
    """Inventory only the real compact UTF-8 evidence; create no acceptance."""
    records = []
    for path in sorted(evidence_root.rglob('*')):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        require(not path.is_symlink() and path.resolve().is_relative_to(evidence_root),
                'Unsafe evidence input: ' + str(path))
        if '__pycache__' in path.parts or path.name.startswith('evidence_index_'):
            continue
        data = path.read_bytes()
        data.decode('utf-8')
        require(b'\0' not in data, 'Binary content in the text evidence index: ' + str(path))
        records.append(dict(path=path.relative_to(evidence_root).as_posix(),
                            bytes=len(data), sha256=sha_bytes(data)))
    require(records, 'No real text evidence was found')
    index = dict(schema=1, root=str(evidence_root), files=records)
    destination.write_bytes(json_bytes(index))
    return index


def verify_archive(path, expected):
    with zipfile.ZipFile(path) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist()))
                and set(archive.namelist()) == set(expected), 'Unexpected or duplicate ZIP members')
        require(archive.testzip() is None, 'ZIP CRC validation failed')
        for name, row in expected.items():
            with archive.open(name) as stream:
                actual = hashlib.file_digest(stream, 'sha256').hexdigest()
            require(actual == row['sha256'] and archive.getinfo(name).file_size == row['bytes'],
                    'ZIP content hash/size differs: ' + name)


def export_compact(full_path, output, target, commit, accepted, identity_name, checks, full_result):
    """Allowlist only playable files and small factual validation receipts."""
    bin_name = target + '/TecmoWorldCup98.bin'
    cue_name = target + '/TecmoWorldCup98.cue'
    with zipfile.ZipFile(full_path) as archive:
        official = read_json(full_path.with_suffix('.json'))
        require(official == full_result and official.get('verified') is True,
                'Original full-package verification receipt differs')
        manifest = json.loads(archive.read('MANIFEST.json'))
        require(manifest['source_commit'] == commit and manifest['bin_sha256'] == accepted['bin_sha256'],
                'Full package does not match the requested commit and accepted BIN')
        require(manifest['compiled_source_files_matched'] == checks['compiled_source_files_matched']
                and manifest['compiled_generated_inputs'] == checks['compiled_generated_inputs'],
                'Full packager source/header verification differs from preflight')
        content = {name: archive.read(name) for name in
                   (bin_name, cue_name, 'LEEME.md', 'verification/release_acceptance.json')}
        content['verification/identity_audit.json'] = archive.read('verification/evidence/' + identity_name)
    require(sha_bytes(content[bin_name]) == accepted['bin_sha256'], 'Compact BIN differs from acceptance')
    expected_cue = ('FILE "TecmoWorldCup98.bin" BINARY').encode('ascii')
    require(len(re.findall(rb'(?mi)^\s*FILE\b', content[cue_name])) == 1
            and len(re.findall(rb'(?m)^' + re.escape(expected_cue) + rb'(?=\r?$)', content[cue_name])) == 1,
            'Renamed CUE is not coherent with the compact BIN filename')
    content['verification/packaging_validation.json'] = json_bytes(dict(
        schema=1, validation='Original full packager completed unchanged; compact allowlist extraction',
        source_commit=commit, target=target, preflight=checks,
        original_packager_receipt_sha256=sha_file(full_path.with_suffix('.json')),
        original_packager_verified=full_result['verified'],
        original_compiled_source_files_matched=full_result['compiled_source_files_matched'],
        original_compiled_generated_inputs_verified=full_result['compiled_generated_inputs_verified'],
        acceptance_sha256=sha_bytes(content['verification/release_acceptance.json']),
        identity_audit_sha256=sha_bytes(content['verification/identity_audit.json']),
        physical_saturn_tested=False))
    records = [dict(path=name, bytes=len(data), sha256=sha_bytes(data)) for name, data in sorted(content.items())]
    content['MANIFEST.json'] = json_bytes(dict(schema=1, version='v9.3', target=target,
        source_commit=commit, bin_sha256=accepted['bin_sha256'], physical_saturn_tested=False,
        files=records, compact_package=True, source_and_freeze_are_not_duplicated=True))
    content['SHA256SUMS'] = ''.join(sha_bytes(data) + '  ' + name + '\n'
        for name, data in sorted(content.items())).encode('utf-8')
    expected = {name: dict(bytes=len(data), sha256=sha_bytes(data)) for name, data in content.items()}
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(content.items()):
            archive.writestr(name, data)
    verify_archive(output, expected)
    return dict(path=str(output), bytes=output.stat().st_size, sha256=sha_file(output),
                source_commit=commit, target=target, bin_sha256=accepted['bin_sha256'],
                cue_sha256=sha_bytes(content[cue_name]), files=len(content), verified=True,
                compiled_source_files_matched=checks['compiled_source_files_matched'],
                compiled_generated_inputs_verified=len(checks['compiled_generated_inputs']),
                crc_and_all_member_hashes_verified=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-ref', required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--repo', type=Path, default=DEFAULT_REPO)
    parser.add_argument('--freeze-root', type=Path, default=Path('/tmp/tecmo-v93-runs'))
    parser.add_argument('--readme-cd-mode', type=Path)
    parser.add_argument('--readme-saroo', type=Path)
    parser.add_argument('--validate-only', action='store_true',
                        help='Run full acceptance/source/ZIP validation in a temporary directory; deliver no ZIP')
    parser.add_argument('--check-sources-only', action='store_true',
                        help='Read-only source/freeze/disc check. Does not validate acceptance or create a release')
    args = parser.parse_args(argv)
    require(not (args.validate_only and args.check_sources_only), 'Choose one validation-only mode')
    repo, evidence_root = args.repo.resolve(strict=True), args.evidence.resolve(strict=True)
    output = args.output.resolve()
    require(not output.exists(), 'Use a new output directory; nothing existing is overwritten')
    commit = subprocess.check_output(['git', 'rev-parse', args.source_ref + '^{commit}'],
                                     cwd=repo, text=True).strip()
    original_tool = repo / 'tools/package_console_release.py'
    committed_tool = subprocess.check_output(['git', 'show', commit + ':tools/package_console_release.py'], cwd=repo)
    require(original_tool.read_bytes() == committed_tool,
            'Release verifier working file differs from the selected source commit')
    packager = load_packager(repo)
    source_tar = subprocess.check_output(['git', 'archive', '--format=tar', commit], cwd=repo)
    checked = {}
    for tag, target, pin in PROFILES:
        freeze = (args.freeze_root / ('build_' + tag + '_reuse')).resolve(strict=True)
        checked[tag] = verify_source_and_disc(repo, commit, freeze, target, pin, packager, source_tar)
    if args.check_sources_only:
        print(json.dumps(dict(status='source_and_disc_checks_passed', release_created=False,
                              acceptance_checked=False, profiles=checked)), flush=True)
        return 0
    # Validate both profiles' prerequisites before generating either release.
    inputs = {}
    for tag, target, pin in PROFILES:
        acceptance_path = evidence_root / ('release_acceptance_' + tag + '.json')
        accepted = read_json(acceptance_path)
        require(accepted.get('passed') is True and accepted.get('physical_saturn_tested') is False
                and accepted.get('target') == target and accepted.get('bin_sha256') == pin,
                'Missing explicit matching acceptance/scope for ' + target)
        supplied = args.readme_cd_mode if target == 'CD_MODE' else args.readme_saroo
        readme = (supplied or evidence_root / ('LEEME_' + target + '.md')).resolve(strict=True)
        require(readme.is_file() and bool(readme.read_text(encoding='utf-8').strip()), 'Empty/missing README')
        inputs[tag] = dict(accepted=accepted, acceptance_path=acceptance_path, readme=readme)
    results = []
    # The full source/build/evidence duplication is temporary only. Both final
    # ZIPs must verify before the new output directory is exposed to the caller.
    with tempfile.TemporaryDirectory(prefix='tecmo_v93_compact_') as temporary:
        staging = Path(temporary)
        index_path = staging / 'evidence_index.json'
        index = make_evidence_index(evidence_root, index_path)
        for tag, target, pin in PROFILES:
            freeze = (args.freeze_root / ('build_' + tag + '_reuse')).resolve(strict=True)
            item = inputs[tag]
            packager.verify_identity(item['accepted'], freeze, index, evidence_root)
        for tag, target, pin in PROFILES:
            freeze = (args.freeze_root / ('build_' + tag + '_reuse')).resolve(strict=True)
            item = inputs[tag]
            full = staging / ('full_' + tag + '.zip')
            command = [sys.executable, str(original_tool), '--freeze', str(freeze),
                       '--acceptance', str(item['acceptance_path']), '--source-ref', commit,
                       '--readme', str(item['readme']), '--evidence-index', str(index_path),
                       '--output', str(full), '--target', target, '--disc-name', 'TecmoWorldCup98']
            run = subprocess.run(command, cwd=repo, text=True, capture_output=True)
            require(run.returncode == 0, 'Original full packager failed for ' + target + ':\n' +
                    run.stdout[-6000:] + run.stderr[-6000:])
            full_result = read_json(full.with_suffix('.json'))
            require(full_result.get('verified') is True and full_result['sha256'] == sha_file(full),
                    'Original full ZIP or verification receipt changed')
            compact = staging / ('TecmoWorldCup98_v9.3_' + target + '.zip')
            result = export_compact(full, compact, target, commit, item['accepted'],
                item['accepted']['identity_audit']['path'], checked[tag], full_result)
            result['staged_path'] = result.pop('path')
            results.append(result)
            full.unlink()
            full.with_suffix('.json').unlink()
        if args.validate_only:
            print(json.dumps(dict(status='fully_validated', release_created=False,
                                  source_commit=commit, profiles=results)), flush=True)
            return 0
        output.mkdir(parents=True, exist_ok=False)
        for result in results:
            staged = Path(result.pop('staged_path'))
            destination = output / staged.name
            with staged.open('rb') as source, destination.open('xb') as sink:
                while block := source.read(1024 * 1024):
                    sink.write(block)
            require(sha_file(destination) == result['sha256'], 'Delivered ZIP changed during copy')
            result['path'] = str(destination)
        report = dict(schema=1, source_commit=commit, original_packager_sha256=sha_file(original_tool),
                      wrapper_sha256=sha_file(HERE), profiles=results, verified=True,
                      physical_saturn_tested=False, network_used=False)
        with (output / 'package_artifacts.json').open('xb') as stream:
            stream.write(json_bytes(report))
        with (output / 'SHA256SUMS').open('x') as stream:
            for result in results:
                stream.write(result['sha256'] + '  ' + Path(result['path']).name + '\n')
        print(json.dumps(report), flush=True)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        print(json.dumps(dict(status='failed', reason=str(error), release_not_approved=True)), file=sys.stderr)
        raise SystemExit(1)
