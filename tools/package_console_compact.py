#!/usr/bin/env python3
"""Package an accepted console disc with a readme and its identity record."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import zipfile

from package_console_release import digest, inside, verify_generated_header, verify_identity


DISC_NAME = 'TecmoWorldCup98'
CUE_FILE = rb'(?m)^FILE "game\.bin" BINARY(?=\r?$)'
CUE_TRACK = rb'(?m)^[ \t]*TRACK 01 MODE1/2352(?=\r?$)'
CUE_INDEX = rb'(?m)^[ \t]*INDEX 01 00:00:00(?=\r?$)'
AUDIT_FIELDS = ('identity_audit', 'runtime_audit', 'visual_audit')


def checked_inventory(root, rows):
    """Verify listed files and reject ambiguous paths before using their identities."""
    inventory = {}
    for row in rows:
        name = row['path']
        path = Path(name)
        if (path.is_absolute() or '..' in path.parts or path.as_posix() != name
                or name in inventory or (root / path).is_symlink()):
            raise ValueError('Unsafe or duplicate inventory path: ' + name)
        file = inside(root, name)
        if ('bytes' in row and file.stat().st_size != row['bytes']) or digest(file) != row['sha256']:
            raise ValueError('Indexed input changed: ' + name)
        inventory[name] = row
    return inventory


def verify_committed_sources(repo, source_ref, sources):
    """Read the consumed files from the selected commit, independent of the worktree."""
    if not sources:
        raise ValueError('Published non-generated compiled sources are required')
    snapshot = subprocess.check_output(
        ['git', '--literal-pathspecs', 'archive', '--format=tar', source_ref, '--', *sorted(sources)], cwd=repo)
    checked = set()
    with tarfile.open(fileobj=io.BytesIO(snapshot)) as archive:
        for member in archive:
            if member.isdir():
                continue
            if not member.isfile() or member.name not in sources or member.name in checked:
                raise ValueError('Unexpected committed source entry: ' + member.name)
            with archive.extractfile(member) as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != sources[member.name]:
                    raise ValueError('Published source differs from compiled source: ' + member.name)
            checked.add(member.name)
    if checked != set(sources):
        raise ValueError('Compiled source missing from publication: ' + ', '.join(sorted(set(sources) - checked)))
    return len(checked)


def load_accepted_audits(accepted, evidence_root, evidence_inventory):
    """Bind the actual audit JSON bytes to both acceptance and the evidence index."""
    expected = {}
    evidence = accepted.get('evidence')
    if not isinstance(evidence, list) or not evidence:
        raise ValueError('Acceptance evidence must be a nonempty list of indexed files')
    for row in evidence:
        path = row.get('path') if isinstance(row, dict) else None
        if not isinstance(path, str) or path in expected or path not in evidence_inventory:
            raise ValueError('Acceptance contains an unindexed or duplicate evidence path')
        checksum = evidence_inventory[path]['sha256']
        if row.get('sha256') != checksum:
            raise ValueError('Acceptance evidence hash differs from the index: ' + path)
        expected[path] = checksum
    audits = {}
    for field in AUDIT_FIELDS:
        row = accepted.get(field)
        path = row.get('path') if isinstance(row, dict) else None
        if not isinstance(path, str) or path not in expected or row.get('sha256') != expected[path]:
            raise ValueError('Acceptance ' + field + ' must name its exact indexed evidence')
        data = inside(evidence_root, path).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected[path]:
            raise ValueError('Accepted audit changed: ' + field)
        audits[field] = json.loads(data)
    return audits


def verify_runtime_audit(runtime, identity, expected_freeze, tag, accepted):
    if (runtime.get('status') != 'pass' or runtime.get('tag') != tag
            or runtime.get('physical_saturn_tested') is not False
            or runtime.get('pending') != {} or runtime.get('failures') != {}):
        raise ValueError('Runtime audit must pass for the selected emulator target')
    for report in (runtime, identity):
        if any(report.get('freeze', {}).get(key) != value for key, value in expected_freeze.items()):
            raise ValueError('Runtime audit or identity audit belongs to another freeze')
    if (runtime.get('required_runs') != accepted['required_runs']
            or runtime.get('identity_audit', {}).get('sha256') != accepted['identity_audit']['sha256']):
        raise ValueError('Runtime audit does not match the accepted identity audit and run set')


def bounded_interval(interval, frames):
    if not isinstance(interval, dict):
        return False
    first, last = interval.get('first_frame'), interval.get('last_frame')
    return (type(first) is int and type(last) is int and 0 <= first <= last < frames
            and interval.get('frames') == last - first + 1)


def verify_visual_audit(visual, identity, tag, bin_sha):
    try:
        videos = visual['profiles'][tag]['videos']
    except (KeyError, TypeError) as error:
        raise ValueError('Visual audit has no results for the selected target') from error
    runs = {run['run']: run for run in identity['runs']}
    for stage in ('cold', 'select', 'view', 'match'):
        video = videos.get(stage, {})
        run = runs.get(f'{tag}_{stage}_video', {})
        frames = video.get('decoded_frames')
        if (video.get('profile') != tag or video.get('stage') != stage
                or video.get('input_bin_verified') is not True or video.get('input_bin_sha256') != bin_sha
                or not run.get('video_sha256') or video.get('mp4_sha256') != run['video_sha256']
                or not run.get('receipt_sha256') or video.get('receipt_sha256') != run['receipt_sha256']
                or type(frames) is not int or frames <= 0):
            raise ValueError('Visual audit does not match the accepted video: ' + stage)
        loader = video.get('loader')
        interval = video.get('target_interval')
        if stage != 'view' and not bounded_interval(interval, frames):
            raise ValueError('Visual audit lacks a reviewed timing window: ' + stage)
        if stage == 'cold':
            if (not isinstance(loader, list) or len(loader) != 1
                    or not bounded_interval(loader[0], frames) or video.get('stripe_frames') != []
                    or interval['first_frame'] != loader[0]['last_frame'] + 1):
                raise ValueError('Visual audit does not confirm the initial LOADING and stripe checks')
        elif loader != []:
            raise ValueError('Visual audit does not confirm absence of later LOADING: ' + stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-ref', required=True)
    parser.add_argument('--freeze', type=Path, required=True)
    parser.add_argument('--acceptance', type=Path, required=True)
    parser.add_argument('--evidence-index', type=Path, required=True)
    parser.add_argument('--readme', type=Path, required=True)
    parser.add_argument('--target', choices=('CD_MODE', 'SAROO'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        raise ValueError('Use a new output file')

    repo = Path(__file__).resolve().parents[1]
    source_ref = subprocess.check_output(
        ['git', 'rev-parse', '--verify', '--end-of-options', args.source_ref + '^{commit}'],
        cwd=repo, text=True).strip()
    freeze = args.freeze.resolve()
    frozen_bytes = (freeze / 'freeze_manifest.json').read_bytes()
    frozen = json.loads(frozen_bytes)
    if frozen.get('static_passed') is not True or frozen.get('runtime_eligible') is not True:
        raise ValueError('Rejected or unverified frozen build')
    inventory = checked_inventory(freeze, frozen['files'])
    required = {'game.bin', 'game.cue', 'payload_generated.h', 'payload_manifest.json'}
    if not required.issubset(inventory) or any('bytes' not in row for row in inventory.values()):
        raise ValueError('Incomplete frozen inventory')
    sources = {name.removeprefix('source_snapshot/'): row['sha256'] for name, row in inventory.items()
               if name.startswith('source_snapshot/')}
    payload = json.loads((freeze / 'payload_manifest.json').read_bytes())
    if (frozen.get('target') != args.target or payload.get('target') != args.target
            or payload.get('saroo_enabled') is not (args.target == 'SAROO')):
        raise ValueError('Distribution target differs from the compiled payload profile')
    generated = verify_generated_header(freeze, payload, sources, inventory.keys())
    if not generated:
        raise ValueError('The compiled generated header snapshot is required')
    source_count = verify_committed_sources(repo, source_ref, sources)

    accepted_bytes = args.acceptance.read_bytes()
    accepted = json.loads(accepted_bytes)
    if accepted.get('passed') is not True or accepted.get('physical_saturn_tested') is not False:
        raise ValueError('Explicit passing emulator acceptance and hardware scope are required')
    if accepted.get('target') != args.target:
        raise ValueError('Acceptance target differs from the compiled payload profile')
    binary = (freeze / 'game.bin').read_bytes()
    bin_sha = hashlib.sha256(binary).hexdigest()
    if not bin_sha == inventory['game.bin']['sha256'] == accepted.get('bin_sha256'):
        raise ValueError('Acceptance does not belong to this frozen BIN')
    if type(accepted.get('bin_bytes')) is not int or accepted['bin_bytes'] != len(binary):
        raise ValueError('Acceptance BIN byte count differs from the actual BIN')
    evidence_bytes = args.evidence_index.read_bytes()
    evidence = json.loads(evidence_bytes)
    evidence_root = Path(evidence['root']).resolve()
    evidence_inventory = checked_inventory(evidence_root, evidence['files'])
    audits = load_accepted_audits(accepted, evidence_root, evidence_inventory)
    verify_identity(accepted, freeze, evidence, evidence_root)
    target_tag = 'cd' if args.target == 'CD_MODE' else 'saroo'
    freeze_sha = hashlib.sha256(frozen_bytes).hexdigest()
    expected_freeze = dict(status='pass', inventory_sha256=freeze_sha, bin_sha256=bin_sha,
                           manifest_sha256=inventory['payload_manifest.json']['sha256'],
                           cue_sha256=inventory['game.cue']['sha256'])
    verify_runtime_audit(audits['runtime_audit'], audits['identity_audit'], expected_freeze, target_tag, accepted)
    verify_visual_audit(audits['visual_audit'], audits['identity_audit'], target_tag, bin_sha)

    cue = (freeze / 'game.cue').read_bytes()
    if hashlib.sha256(cue).hexdigest() != inventory['game.cue']['sha256']:
        raise ValueError('Frozen CUE bytes changed before packaging')
    if len(re.findall(rb'(?mi)^\s*FILE\b', cue)) != 1 or len(re.findall(CUE_FILE, cue)) != 1:
        raise ValueError('Frozen CUE must reference only the verified game.bin')
    if (len(re.findall(rb'(?mi)^[ \t]*TRACK\b', cue)) != 1 or len(re.findall(CUE_TRACK, cue)) != 1
            or len(re.findall(rb'(?mi)^[ \t]*INDEX\b', cue)) != 1 or len(re.findall(CUE_INDEX, cue)) != 1):
        raise ValueError('Frozen CUE must have exactly TRACK 01 MODE1/2352 and INDEX 01 00:00:00')
    cue = re.sub(CUE_FILE, f'FILE "{DISC_NAME}.bin" BINARY'.encode('ascii'), cue, count=1)
    entries = {f'{DISC_NAME}.bin': binary, f'{DISC_NAME}.cue': cue, 'LEEME.md': args.readme.read_bytes()}
    files = [dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
             for name, data in entries.items()]
    manifest = dict(schema=1, source_commit=source_ref, bin_sha256=bin_sha, bin_bytes=len(binary), physical_saturn_tested=False,
                    distribution=dict(target=args.target, disc_name=DISC_NAME, cue_sha256=files[1]['sha256']),
                    freeze_inventory_sha256=freeze_sha,
                    acceptance_sha256=hashlib.sha256(accepted_bytes).hexdigest(),
                    evidence_index_sha256=hashlib.sha256(evidence_bytes).hexdigest(),
                    **{field: accepted[field] for field in AUDIT_FIELDS}, required_runs=accepted['required_runs'],
                    compiled_source_files_matched=source_count, compiled_generated_inputs=generated,
                    files=files)
    entries['MANIFEST.json'] = (json.dumps(manifest, indent=2) + '\n').encode('utf-8')

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent, prefix='.console-package-') as staged:
        package = Path(staged) / 'package.zip'
        with zipfile.ZipFile(package, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for name, data in entries.items():
                archive.writestr(name, data)
        with zipfile.ZipFile(package) as archive:
            if archive.namelist() != list(entries) or any(archive.read(name) != data for name, data in entries.items()):
                raise ValueError('Archive CRC, inventory or byte verification failed')
        size, checksum = package.stat().st_size, digest(package)
        os.link(package, args.output)
    print(json.dumps(dict(path=str(args.output.resolve()), bytes=size, sha256=checksum,
                          source_commit=source_ref, files=len(entries), bin_sha256=bin_sha,
                          compiled_source_files_matched=source_count,
                          compiled_generated_inputs_verified=len(generated),
                          distribution=manifest['distribution'], verified=True)))


if __name__ == '__main__':
    main()
