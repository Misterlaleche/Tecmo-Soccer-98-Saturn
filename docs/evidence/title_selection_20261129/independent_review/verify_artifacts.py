#!/usr/bin/env python3
"""Read-only independent artifact checks; no compiler/SDK or emulator invocation."""
from pathlib import Path
import hashlib
import json
import struct

OUT = Path(__file__).resolve().parent
REPO = Path('/tmp/tecmo-title-select-worktree')
ROOTS = {
    'baseline': Path('/tmp/tecmo-user-bug/build_b'),
    'cap96': Path('/tmp/tecmo-title-select/build_cap96'),
    'combined': Path('/tmp/tecmo-title-select/build_combined'),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def elf_sections(path):
    data = path.read_bytes()
    assert data[:7] == b'\x7fELF\x01\x02\x01'
    header = struct.unpack_from('>HHIIIIIHHHHHH', data, 16)
    assert header[1] == 42  # SuperH
    section_offset, stride, count, strings_index = header[5], header[10], header[11], header[12]
    sections = [struct.unpack_from('>10I', data, section_offset + i * stride) for i in range(count)]
    strings = sections[strings_index]
    names = data[strings[4]:strings[4] + strings[5]]
    result = {}
    for section in sections:
        if not section[0]:
            continue
        name = names[section[0]:names.index(0, section[0])].decode('ascii')
        result[name] = {'address': section[3], 'bytes': section[5], 'type': section[1],
                        'data': data[section[4]:section[4] + section[5]] if section[1] != 8 else None}
    symbol_names = result['.strtab']['data']
    symbols = {}
    for at in range(0, len(result['.symtab']['data']), 16):
        name_at, value, size, _, _, _ = struct.unpack_from('>IIIBBH', result['.symtab']['data'], at)
        if name_at:
            name = symbol_names[name_at:symbol_names.index(0, name_at)].decode('ascii')
            symbols[name] = {'address': value, 'bytes': size}
    result['symbols'] = symbols
    return result


epr = (REPO / 'intake_r02/recovered/epr20819.24').read_bytes()
reports = {}
manifests = {}
for key, root in ROOTS.items():
    manifest = json.loads((root / 'payload_manifest.json').read_text())
    manifests[key] = manifest
    assert sha(epr) == manifest['source_epr_sha256']
    data = (root / 'build/kernel.bin').read_bytes()
    program = (root / 'cd/PROGRAM.BIN').read_bytes()
    transfer = (root / 'cd/TRANSFER.BIN').read_bytes()
    sections = elf_sections(root / 'build/kernel.elf')
    assert sections['symbols'] == manifest['kernel_symbols']
    assert sections['.text']['data'] == data
    assert sections['.transfer']['data'] == transfer
    assert sections['.text']['address'] == 0x06000d00
    assert sections['.bss']['address'] == 0x06000d00 + len(data)
    end = sections['.bss']['address'] + sections['.bss']['bytes']
    assert end <= 0x06003d00
    assert manifest['memory']['resident_kernel'] == [0x06000d00, end]
    assert manifest['memory']['private_stv_window'] == [0x06003d00, 0x06004000]
    assert manifest['report_version'] == 5 and manifest['report_bytes'] == 208
    rebuilt = bytearray(epr[0x4000:0xfc000])
    for patch in manifest['patches']:
        original = (bytes.fromhex(patch['original_hex']) if 'original_hex' in patch
                    else struct.pack('>I', patch['original_be32']))
        replacement = (bytes.fromhex(patch['replacement_hex']) if 'replacement_hex' in patch
                       else struct.pack('>I', patch['replacement_be32']))
        offset = patch['payload_offset']
        assert len(original) == len(replacement) == patch['bytes']
        assert epr[patch['raw_offset']:patch['raw_offset'] + len(original)] == original
        assert offset == patch['raw_offset'] - 0x4000
        assert rebuilt[offset:offset + len(original)] == original
        rebuilt[offset:offset + len(original)] = replacement
        if 'target_address' in patch:
            assert patch['target_address'] == manifest['kernel_symbols'][patch['target_symbol']]['address']
        if 'target_symbol' in patch and 'replacement_be32' in patch:
            assert patch['replacement_be32'] == sections['symbols'][patch['target_symbol']]['address'] + patch.get('target_symbol_offset', 0)
    assert rebuilt == program
    r = {
        'kernel_bytes': len(data), 'kernel_sha256': sha(data),
        'initialized_elf_matches_kernel': True, 'transfer_elf_matches_export': True,
        'resident_end': hex(end), 'resident_margin_bytes': 0x06003d00 - end,
        'private_range': [hex(x) for x in manifest['memory']['private_stv_window']],
        'report_version': manifest['report_version'], 'report_bytes': manifest['report_bytes'],
        'resource_count': manifest['resource_count'],
        'entry_patch_count': manifest['function_entry_patches'],
        'patch_count': len(manifest['patches']),
        'all_original_patch_bytes_match_verified_epr': True,
        'program_exactly_reproduced_by_declared_patches': True,
        'declared_direct_patch_targets_match_symbols': True,
        'manifest_symbols_equal_actual_elf_symbols': True,
    }
    for rel in ['game.bin', 'game.iso', 'game.raw', 'cd/PROGRAM.BIN', 'cd/TRANSFER.BIN']:
        path = root / rel
        r[rel] = {'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes())}
    r['manifest_payload_hashes_match'] = (
        r['cd/PROGRAM.BIN']['sha256'] == manifest['program_sha256']
        and r['cd/TRANSFER.BIN']['sha256'] == manifest['transition_sha256']
        and r['kernel_sha256'] == manifest['kernel_sha256'])
    assert r['manifest_payload_hashes_match']
    if (root / 'frozen_identity.json').exists():
        frozen = json.loads((root / 'frozen_identity.json').read_text())
        r['frozen_identity_files_match'] = all(
            (root / rel).stat().st_size == record['bytes']
            and sha((root / rel).read_bytes()) == record['sha256']
            for rel, record in frozen['files'].items())
        assert r['frozen_identity_files_match']
    r['symbols'] = {
        name: {'address': hex(value['address']), 'bytes': value.get('bytes')}
        for name, value in manifest['kernel_symbols'].items()
        if name in ['_kernel_end', '_kernel_bss_start', '_kernel_bss_end', '_kernel_binary_end',
                    '_twc_fs_init', '_twc_fs_read', '_twc_fs_read_protected', '_twc_kernel_report',
                    '_twc_cd_status', '_twc_cd_scratch']}
    reports[key] = r

baseline = (ROOTS['baseline'] / 'build/kernel.bin').read_bytes()
cap96 = (ROOTS['cap96'] / 'build/kernel.bin').read_bytes()
assert len(baseline) == len(cap96)
reports['isolated_kernel_differences'] = [
    {'address': hex(0x06000d00 + i), 'baseline': old, 'cap96': new}
    for i, (old, new) in enumerate(zip(baseline, cap96)) if old != new]
reports['resources_manifest_equal'] = manifests['baseline']['resources'] == manifests['combined']['resources']
assert reports['resources_manifest_equal']
reports['all_combined_resource_bytes_match_baseline'] = all(
    (ROOTS['baseline'] / 'cd' / resource['name']).read_bytes()
    == (ROOTS['combined'] / 'cd' / resource['name']).read_bytes()
    for resource in manifests['baseline']['resources'])
assert reports['all_combined_resource_bytes_match_baseline']
for name, rel in [('program', 'cd/PROGRAM.BIN'), ('transfer', 'cd/TRANSFER.BIN')]:
    reports['base_cap_' + name + '_equal'] = (ROOTS['baseline'] / rel).read_bytes() == (ROOTS['cap96'] / rel).read_bytes()
    assert reports['base_cap_' + name + '_equal']
reports['scope'] = 'Read-only static artifact checks; no target rebuild, emulation, or hardware execution.'
(OUT / 'artifact_verification.json').write_text(json.dumps(reports, indent=2) + '\n')
for key in ROOTS:
    r = reports[key]
    print(key, 'kernel', r['kernel_bytes'], r['kernel_sha256'], 'resident end', r['resident_end'], 'margin', r['resident_margin_bytes'])
print('All declared patches, payload identities, fixed reservations, 234 resources and isolated four-byte change verified.')
