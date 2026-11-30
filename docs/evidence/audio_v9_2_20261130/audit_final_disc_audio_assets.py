#!/usr/bin/env python3
"""Read-only final BIN/ISO audio resource audit. No build, emulator or playback."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import re
import sys

sys.dont_write_bytecode = True


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect(build, profile, expected, repo):
    import pycdlib
    checks = []

    def check(name, passed, **details):
        checks.append(dict(name=name, passed=bool(passed), **details))

    paths = {n: build / n for n in ('game.bin', 'game.iso', 'game.cue', 'payload_manifest.json',
                                    'freeze_manifest.json', 'game.iso.meta.json')}
    data = {name: path.read_bytes() for name, path in paths.items()}
    images = {name: dict(bytes=len(blob), sha256=sha(blob)) for name, blob in data.items()}
    freeze = json.loads(data['freeze_manifest.json'])
    records = {x['path']: x for x in freeze['files']}
    manifest = json.loads(data['payload_manifest.json'])
    metadata = json.loads(data['game.iso.meta.json'])
    historical_path = repo / f'docs/evidence/console_v9_2_20261130/release_acceptance_{profile}.json'
    historical = json.loads(historical_path.read_text())
    check('exact historical final BIN identity', images['game.bin']['sha256'] == historical['bin_sha256'],
          expected_sha256=historical['bin_sha256'], source=str(historical_path))
    for name in ('game.bin', 'game.iso', 'game.cue', 'payload_manifest.json'):
        check('freeze identity: ' + name, images[name]['bytes'] == records[name]['bytes']
              and images[name]['sha256'] == records[name]['sha256'])
    target = 'SAROO' if profile == 'w' else 'CD_MODE'
    check('target profile', manifest['target'] == target and freeze['target'] == target
          and historical['target'] == target)
    check('original ISO metadata identity', images['game.iso']['bytes'] == metadata['iso_bytes']
          and images['game.iso']['sha256'] == metadata['iso_sha256'])
    cue = data['game.cue'].decode('ascii')
    check('single data track with zero input offset',
          re.findall(r'^\s*FILE\s+"([^"]+)"\s+(\S+)\s*$', cue, re.M) == [('game.bin', 'BINARY')]
          and re.findall(r'^\s*TRACK\s+(\d+)\s+(\S+)\s*$', cue, re.M) == [('01', 'MODE1/2352')]
          and re.findall(r'^\s*INDEX\s+(\d+)\s+(\S+)\s*$', cue, re.M) == [('01', '00:00:00')]
          and not re.search(r'^\s*PREGAP\b', cue, re.M), cue=cue)

    raw, iso = data['game.bin'], data['game.iso']
    sectors = len(raw) // 2352
    check('complete Mode1 sector count', len(raw) % 2352 == 0 and len(iso) == sectors * 2048,
          sectors=sectors)
    payload = bytearray(sectors * 2048)
    bad_sync, bad_mode, bad_msf = [], [], []
    sync = b'\x00' + b'\xff' * 10 + b'\x00'
    bcd = lambda value: (value // 10) * 16 + value % 10
    for sector in range(sectors):
        offset = sector * 2352
        if raw[offset:offset+12] != sync:
            bad_sync.append(sector)
        if raw[offset+15] != 1:
            bad_mode.append(sector)
        time = sector + 150
        msf = bytes((bcd(time // 4500), bcd((time // 75) % 60), bcd(time % 75)))
        if raw[offset+12:offset+15] != msf:
            bad_msf.append(sector)
        payload[sector*2048:(sector+1)*2048] = raw[offset+16:offset+2064]
    check('Mode1 sync mode and MSF headers on every sector', not bad_sync and not bad_mode and not bad_msf,
          sync_mismatches=bad_sync[:8], mode_mismatches=bad_mode[:8], msf_mismatches=bad_msf[:8])
    check('all BIN user-data bytes equal full ISO', payload == iso,
          extracted_iso_sha256=sha(payload), extracted_iso_bytes=len(payload))

    readers = {}
    for kind, blob in [('iso', iso), ('bin_user_data', payload)]:
        reader = pycdlib.PyCdlib()
        reader.open_fp(io.BytesIO(blob))
        readers[kind] = reader
        names = sorted(record.file_identifier().decode('ascii') for record in reader.list_children(iso_path='/')
                       if record.file_identifier().startswith((b'SE_', b'SG_')))
        check(kind + ': exact audio directory inventory', names == sorted(name + ';1' for name in expected),
              names=names)
    packed = {row['name']: row for row in manifest['resources']}
    iso_metadata = {row['iso_path']: row for row in metadata['files']}
    rows = []
    try:
        for name, original in expected.items():
            iso_path = '/' + name + ';1'
            extracted = {}
            for kind, reader in readers.items():
                output = io.BytesIO()
                reader.get_file_from_iso_fp(output, iso_path=iso_path)
                blob = output.getvalue()
                record = reader.get_record(iso_path=iso_path)
                extracted[kind] = dict(bytes=len(blob), sha256=sha(blob),
                                       extent_lba=record.extent_location(), directory_bytes=record.data_length)
            row = packed[name]
            meta = iso_metadata[iso_path]
            conditions = {
                'ISO_matches_original_audio_audit': extracted['iso']['bytes'] == original['bytes']
                    and extracted['iso']['sha256'] == original['sha256'],
                'BIN_matches_original_audio_audit': extracted['bin_user_data']['bytes'] == original['bytes']
                    and extracted['bin_user_data']['sha256'] == original['sha256'],
                'ISO_BIN_records_equal': extracted['iso'] == extracted['bin_user_data'],
                'directory_and_metadata_match': extracted['iso']['bytes'] == extracted['iso']['directory_bytes'] == meta['bytes']
                    and extracted['iso']['sha256'] == meta['sha256']
                    and extracted['iso']['extent_lba'] == meta['extent_lba'],
                'payload_manifest_matches_original': row['sha256'] == row['logical_sha256'] == row['original_catalog_sha256'] == original['sha256']
                    and row['bytes'] == row['logical_bytes'] == original['bytes'],
                'raw_audio': row['encoding'] == 'raw' and row['iso_version'] == 1,
            }
            rows.append(dict(name=name, iso_path=iso_path, bytes=original['bytes'], sha256=original['sha256'],
                             extracted=extracted, checks=conditions, passed=all(conditions.values())))
            check('original audio inside both images: ' + name, all(conditions.values()))
    finally:
        for reader in readers.values():
            reader.close()
    check('image and metadata inputs remained unchanged during audit',
          all(sha(path.read_bytes()) == images[name]['sha256'] for name, path in paths.items()))
    return dict(profile=profile.upper(), target=target, build=str(build), passed=all(x['passed'] for x in checks),
                check_count=len(checks), checks=checks, images=images, sector_count=sectors,
                resource_count=len(rows), resource_bytes=sum(row['bytes'] for row in rows), resources=rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo', type=Path, required=True)
    ap.add_argument('--static-audit', type=Path, required=True)
    ap.add_argument('--build-w', type=Path)
    ap.add_argument('--build-v', type=Path)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    repo = args.repo.resolve()
    sys.path.insert(0, str(repo / 'cd_environment/python_deps'))
    import pycdlib
    static_bytes = args.static_audit.read_bytes()
    static = json.loads(static_bytes)
    if not static['static_checks_passed'] or static['resource_count'] != 13:
        raise ValueError('Original audio static audit must pass with exactly thirteen resources')
    expected = {x['name']: x for x in static['resources']}
    results = [inspect(build.resolve(), profile, expected, repo)
               for profile, build in [('v', args.build_v), ('w', args.build_w)] if build is not None]
    if not results:
        raise ValueError('At least one frozen final build is required')
    result = dict(schema='twc98-final-disc-audio-assets-v1',
                  scope='Read-only complete BIN-to-ISO user-data equality and PyCdlib extraction of original audio resources; no playback or audio engine execution.',
                  static_audit=dict(path=str(args.static_audit.resolve()), sha256=sha(static_bytes)),
                  parser_module=pycdlib.__file__, script_sha256=sha(Path(__file__).read_bytes()),
                  passed=all(x['passed'] for x in results), profiles=results,
                  both_profiles_audited={x['profile'] for x in results} == {'V', 'W'},
                  audible_output_evaluated=False, all_music_effects_voices_verified=False,
                  limits=['EDC/ECC is not recalculated by this resource-specific audit; the complete BIN SHA256 is checked against its accepted historical image.',
                          'Identical resources do not certify playback timing, event coverage, musical correctness or physical device audio.'])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(dict(passed=result['passed'], profiles=[dict(profile=x['profile'], checks=x['check_count'],
                           resources=x['resource_count'], sectors=x['sector_count']) for x in results], output=str(args.output))))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
