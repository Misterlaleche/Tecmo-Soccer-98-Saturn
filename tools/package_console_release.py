#!/usr/bin/env python3
"""Package one approved frozen CD, its published source and selected evidence.

The package is built from an explicit Git commit and an immutable freeze;
neither a working game.bin nor untracked project inputs are selected implicitly.
"""
from pathlib import Path
import argparse
import hashlib
import io
import json
import re
import subprocess
import tarfile
import zipfile


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inside(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file() or path.is_symlink():
        raise ValueError('Unsafe or missing package input: ' + str(path))
    return path


def verify_boot_program_transport(freeze, payload, frozen_paths):
    """Check the prepared program and Jo container using the frozen inputs."""
    if 'boot_program_transport' not in payload:
        if 'cd/BOOTPG.BIN' in frozen_paths:
            raise ValueError('Frozen boot transport lacks its prepared identity')
        return False
    transport = payload['boot_program_transport']
    if (not isinstance(transport, dict) or transport.get('encoding') != 'JOLZ'
            or transport.get('round_trip_verified') is not True
            or payload.get('console_mode_enabled') is not True
            or payload.get('console_cd_compression_enabled') is not True
            or transport.get('logical_name') != 'PROGRAM.BIN' or transport.get('stored_name') != 'BOOTPG.BIN'):
        raise ValueError('Invalid Jo boot transport profile or filenames')
    if not {'cd/PROGRAM.BIN', 'cd/BOOTPG.BIN', 'payload_generated.h'}.issubset(frozen_paths):
        raise ValueError('Jo boot transport files are missing from the freeze inventory')

    raw = inside(freeze, 'cd/PROGRAM.BIN').read_bytes()
    fnv = 2166136261
    for byte in raw:
        fnv = ((fnv ^ byte) * 16777619) & 0xffffffff
    logical = (len(raw), hashlib.sha256(raw).hexdigest(), f'{fnv:08x}')
    if (logical != (payload.get('copied_bytes'), payload.get('program_sha256'), payload.get('program_fnv1a32'))
            or logical != (transport.get('logical_bytes'), transport.get('logical_sha256'),
                           transport.get('logical_fnv1a32'))):
        raise ValueError('Frozen PROGRAM.BIN differs from the prepared boot transport identity')
    packed = inside(freeze, 'cd/BOOTPG.BIN').read_bytes()
    if (not 8 < len(packed) < len(raw) or packed[:4] != b'JOLZ'
            or int.from_bytes(packed[4:8], 'big') != len(raw)
            or (len(packed), hashlib.sha256(packed).hexdigest())
               != (transport.get('stored_bytes'), transport.get('stored_sha256'))):
        raise ValueError('Frozen BOOTPG.BIN differs from its stored identity or JOLZ header')
    return True


def verify_generated_header(freeze, payload, frozen_sources, frozen_paths):
    """Validate the one derived compile input against its frozen payload."""
    name = 'native_cd_r03/original_boot/payload_generated.h'
    jolz = verify_boot_program_transport(freeze, payload, frozen_paths)
    if name not in frozen_sources:
        if jolz:
            raise ValueError('Jo boot transport requires the compiled generated header snapshot')
        return []
    artifact = inside(freeze, 'payload_generated.h')
    if digest(artifact) != frozen_sources[name]:
        raise ValueError('Generated header snapshot differs from its frozen artifact')
    header = ['/* Generated: exact payload identities and disjoint runtime layout. */']
    for label, size, checksum in [('PROGRAM', 'copied_bytes', 'program_fnv1a32'),
                                 ('KERNEL', 'kernel_image_bytes', 'kernel_fnv1a32'),
                                 ('TRANSITION', 'transition_bytes', 'transition_fnv1a32')]:
        header += [f"#define TWC_{label}_BYTES {payload[size]}u",
                   f"#define TWC_{label}_FNV 0x{int(payload[checksum], 16):08x}u"]
    header.append(f"#define TWC_KERNEL_END 0x{payload['kernel_symbols']['_kernel_end']['address']:08x}u")
    if jolz:
        header.append('#define TWC_BOOT_PROGRAM_JOLZ 1')
    header.append('')
    if artifact.read_bytes() != '\n'.join(header).encode('ascii'):
        raise ValueError('Generated header constants differ from the frozen payload manifest')
    return [dict(path=name, artifact='payload_generated.h', sha256=frozen_sources.pop(name),
                 verified_against_payload_manifest=True)]


def verify_identity(accepted, freeze, evidence, evidence_root):
    reference = accepted.get('identity_audit')
    if not isinstance(reference, dict) or not isinstance(reference.get('path'), str):
        raise ValueError('Acceptance requires an identity_audit path and SHA256')
    name = reference['path']
    if not name or Path(name).is_absolute() or '..' in Path(name).parts:
        raise ValueError('Identity audit path must be relative to the evidence root')
    indexed = [row for row in evidence['files'] if row['path'] == name]
    if len(indexed) != 1 or indexed[0]['sha256'] != reference.get('sha256'):
        raise ValueError('Identity audit must occur once in the evidence index with the accepted hash')
    audit_path = inside(evidence_root, name)
    if digest(audit_path) != reference['sha256']:
        raise ValueError('Accepted identity audit changed')
    audit = json.loads(audit_path.read_text())
    audit_freeze = audit.get('freeze', {})
    if audit.get('status') != 'pass' or audit_freeze.get('status') != 'pass':
        raise ValueError('Candidate identity audit and its freeze must pass')
    expected = dict(bin_sha256=accepted['bin_sha256'],
                    manifest_sha256=digest(freeze / 'payload_manifest.json'),
                    inventory_sha256=digest(freeze / 'freeze_manifest.json'))
    for key, value in expected.items():
        if audit_freeze.get(key) != value:
            raise ValueError('Identity audit belongs to another candidate: ' + key)
    required = accepted.get('required_runs')
    if (not isinstance(required, list) or not required
            or any(not isinstance(run, str) or not run for run in required)
            or len(set(required)) != len(required)):
        raise ValueError('Acceptance requires a nonempty unique required_runs list')
    runs = audit.get('runs')
    if not isinstance(runs, list):
        raise ValueError('Identity audit lacks its run entries')
    passed = set()
    for run in runs:
        name = run.get('run') if isinstance(run, dict) else None
        if not isinstance(name, str) or not name or name in passed or run.get('status') != 'pass':
            raise ValueError('Identity run entries must be unique and passed')
        if run.get('endpoint') not in ('native game', 'BIOS terminal'):
            raise ValueError('Identity run lacks an explicit native or terminal BIOS endpoint')
        if run['endpoint'] == 'BIOS terminal' and run.get('game_continuity_claimed') is not False:
            raise ValueError('Terminal BIOS must not claim native game continuity')
        passed.add(name)
    if passed != set(required):
        raise ValueError('Acceptance required_runs differs from the passed identity runs')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--freeze', type=Path, required=True)
    p.add_argument('--acceptance', type=Path, required=True)
    p.add_argument('--source-ref', required=True)
    p.add_argument('--readme', type=Path, required=True)
    p.add_argument('--evidence-index', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--target', choices=('MODE', 'CD_MODE', 'SAROO'), default='MODE')
    p.add_argument('--disc-name', default='game')
    a = p.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', a.disc_name):
        raise ValueError('Disc name must be a plain filename without an extension or directory')
    root = Path(__file__).resolve().parents[1]
    freeze = a.freeze.resolve()
    accepted = json.loads(a.acceptance.read_text())
    if accepted.get('passed') is not True or accepted.get('physical_saturn_tested') is not False:
        raise ValueError('Explicit passing emulator acceptance and hardware scope are required')
    if accepted.get('bin_sha256') != digest(freeze / 'game.bin'):
        raise ValueError('Acceptance does not belong to this frozen BIN')
    source_ref = subprocess.check_output(['git', 'rev-parse', a.source_ref + '^{commit}'], cwd=root, text=True).strip()
    frozen = json.loads((freeze / 'freeze_manifest.json').read_text())
    if frozen.get('static_passed') is not True or frozen.get('runtime_eligible') is False:
        raise ValueError('Rejected or unverified frozen build')
    entries = []
    frozen_sources = {}
    for row in frozen['files']:
        path = inside(freeze, row['path'])
        if path.stat().st_size != row['bytes'] or digest(path) != row['sha256']:
            raise ValueError('Frozen input changed: ' + row['path'])
        entries.append(('build/' + row['path'], path))
        if row['path'].startswith('source_snapshot/'):
            frozen_sources[row['path'][len('source_snapshot/'):]] = row['sha256']
    if not frozen_sources:
        raise ValueError('Frozen consumed-source inventory is required')
    payload = json.loads((freeze / 'payload_manifest.json').read_text())
    frozen_paths = {row['path'] for row in frozen['files']}
    generated_inputs = verify_generated_header(freeze, payload, frozen_sources, frozen_paths)
    if not frozen_sources:
        raise ValueError('Published non-generated compiled sources are required')
    target = 'CD_MODE' if a.target == 'MODE' else a.target
    if payload.get('target') is not None:
        if (payload['target'] != target or
                payload.get('saroo_enabled') is not (target == 'SAROO')):
            raise ValueError('Distribution target differs from the compiled payload profile')
    elif a.target != 'MODE':
        raise ValueError('Named target requires an explicit compiled payload profile')
    cue = (freeze / 'game.cue').read_bytes()
    reference = rb'(?m)^FILE "game\.bin" BINARY(?=\r?$)'
    # This exporter owns exactly one verified BIN. A CUE referencing another
    # image must not silently acquire the acceptance identity of game.bin.
    if (len(re.findall(rb'(?mi)^\s*FILE\b', cue)) != 1 or
            len(re.findall(reference, cue)) != 1):
        raise ValueError('Frozen CUE must reference only the verified game.bin')
    cue = re.sub(reference, ('FILE "' + a.disc_name + '.bin" BINARY').encode('ascii'),
                 cue, count=1)
    distribution = dict(target=a.target, disc_name=a.disc_name,
                        cue_sha256=hashlib.sha256(cue).hexdigest())
    entries += [('build/freeze_manifest.json', freeze/'freeze_manifest.json'),
                (a.target + '/' + a.disc_name + '.bin', freeze/'game.bin'),
                ('LEEME.md', a.readme), ('verification/release_acceptance.json', a.acceptance)]
    evidence = json.loads(a.evidence_index.read_text())
    evidence_root = Path(evidence['root']).resolve()
    for row in evidence['files']:
        path = inside(evidence_root, row['path'])
        if digest(path) != row['sha256']:
            raise ValueError('Evidence input changed: ' + row['path'])
        entries.append(('verification/evidence/' + row['path'], path))
    verify_identity(accepted, freeze, evidence, evidence_root)
    entries.append(('verification/evidence_index.json', a.evidence_index))
    if a.output.exists():
        raise ValueError('Use a new output file')
    a.output.parent.mkdir(parents=True, exist_ok=True)
    records = []
    names = set()
    with zipfile.ZipFile(a.output, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        def put(name, data):
            if name in names:
                raise ValueError('Duplicate archive entry: ' + name)
            names.add(name)
            archive.writestr(name, data)
            records.append(dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
        for name, path in entries:
            put(name, path.read_bytes())
        put(a.target + '/' + a.disc_name + '.cue', cue)
        snapshot = subprocess.check_output(['git', 'archive', '--format=tar', source_ref], cwd=root)
        checked_sources = set()
        with tarfile.open(fileobj=io.BytesIO(snapshot)) as source:
            for member in source:
                if member.isdir():
                    continue
                if not member.isfile() or Path(member.name).is_absolute() or '..' in Path(member.name).parts:
                    raise ValueError('Unexpected source archive member')
                data = source.extractfile(member).read()
                if member.name in frozen_sources:
                    if hashlib.sha256(data).hexdigest() != frozen_sources[member.name]:
                        raise ValueError('Published source differs from compiled source: ' + member.name)
                    checked_sources.add(member.name)
                put('source/' + member.name, data)
        if checked_sources != set(frozen_sources):
            raise ValueError('Compiled source missing from publication: ' + ', '.join(sorted(set(frozen_sources) - checked_sources)))
        archive.writestr('MANIFEST.json', json.dumps(dict(schema=1, source_commit=source_ref,
            bin_sha256=accepted['bin_sha256'], physical_saturn_tested=False,
            distribution=distribution,
            compiled_source_files_matched=len(checked_sources),
            compiled_generated_inputs=generated_inputs,
            files=records), indent=2)+'\n')
    with zipfile.ZipFile(a.output) as archive:
        if archive.testzip() is not None:
            raise ValueError('Archive CRC verification failed')
        for row in records:
            if hashlib.sha256(archive.read(row['path'])).hexdigest() != row['sha256']:
                raise ValueError('Archive SHA verification failed: ' + row['path'])
    result = dict(path=str(a.output.resolve()), bytes=a.output.stat().st_size,
                  sha256=digest(a.output), source_commit=source_ref, files=len(records)+1,
                  compiled_source_files_matched=len(checked_sources),
                  compiled_generated_inputs_verified=len(generated_inputs),
                  bin_sha256=accepted['bin_sha256'], verified=True)
    result['distribution'] = distribution
    a.output.with_suffix('.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
