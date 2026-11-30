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


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--freeze', type=Path, required=True)
    p.add_argument('--acceptance', type=Path, required=True)
    p.add_argument('--source-ref', required=True)
    p.add_argument('--readme', type=Path, required=True)
    p.add_argument('--evidence-index', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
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
    for row in frozen['files']:
        path = inside(freeze, row['path'])
        if path.stat().st_size != row['bytes'] or digest(path) != row['sha256']:
            raise ValueError('Frozen input changed: ' + row['path'])
        entries.append(('build/' + row['path'], path))
    entries += [('build/freeze_manifest.json', freeze/'freeze_manifest.json'),
                ('MODE/game.bin', freeze/'game.bin'), ('MODE/game.cue', freeze/'game.cue'),
                ('LEEME.md', a.readme), ('verification/release_acceptance.json', a.acceptance)]
    evidence = json.loads(a.evidence_index.read_text())
    evidence_root = Path(evidence['root']).resolve()
    for row in evidence['files']:
        path = inside(evidence_root, row['path'])
        if digest(path) != row['sha256']:
            raise ValueError('Evidence input changed: ' + row['path'])
        entries.append(('verification/evidence/' + row['path'], path))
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
        snapshot = subprocess.check_output(['git', 'archive', '--format=tar', source_ref], cwd=root)
        with tarfile.open(fileobj=io.BytesIO(snapshot)) as source:
            for member in source:
                if member.isdir():
                    continue
                if not member.isfile() or Path(member.name).is_absolute() or '..' in Path(member.name).parts:
                    raise ValueError('Unexpected source archive member')
                put('source/' + member.name, source.extractfile(member).read())
        archive.writestr('MANIFEST.json', json.dumps(dict(schema=1, source_commit=source_ref,
            bin_sha256=accepted['bin_sha256'], physical_saturn_tested=False,
            files=records), indent=2)+'\n')
    with zipfile.ZipFile(a.output) as archive:
        if archive.testzip() is not None:
            raise ValueError('Archive CRC verification failed')
        for row in records:
            if hashlib.sha256(archive.read(row['path'])).hexdigest() != row['sha256']:
                raise ValueError('Archive SHA verification failed: ' + row['path'])
    result = dict(path=str(a.output.resolve()), bytes=a.output.stat().st_size,
                  sha256=digest(a.output), source_commit=source_ref, files=len(records)+1,
                  bin_sha256=accepted['bin_sha256'], verified=True)
    a.output.with_suffix('.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
