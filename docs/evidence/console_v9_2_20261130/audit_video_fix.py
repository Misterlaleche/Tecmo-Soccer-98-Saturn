#!/usr/bin/env python3
"""Read-only acceptance for bootstrap-only loading and native video ownership.

This checks frozen executable bytes and emulator checkpoints. It does not
measure a Saturn's sync output, nor turn a populated tile map into a visual
acceptance of every grass texture. Use the associated videos for that review.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import struct
import sys


POINTERS = {0x6d78: 0x0603c7e0, 0x8068: 0x0603c7e0,
            0x82c8: 0x0603c7e0, 0x84f0: 0x0603c7e0,
            0x890c: 0x0600a19c}
RETIRED = {'_twc_console_loading_begin', '_twc_console_loading_mode',
           '_twc_console_loading_view', '_twc_console_runtime_tick',
           '_loading_offsets', '_loading_values'}
RETAINED = {'_twc_console_pause_begin', '_twc_console_pause_draw',
            '_twc_console_pause_end', '_twc_console_join_poll'}
RESERVED_WORDS = (0, 2, 3, 4, 5, 6, 7)
VDP2 = {'TVMD': 0x00, 'RAMCTL': 0x0e, 'BGON': 0x20,
        'CHCTLB': 0x2a, 'PNCR': 0x38, 'PLSZ': 0x3a, 'MPOFR': 0x3e,
        'RPMD': 0xb0, 'RPRCTL': 0xb2, 'KTCTL': 0xb4, 'KTAOF': 0xb6,
        'RPTAU': 0xbc, 'RPTAL': 0xbe}
VDP2.update({f'CYCLE_{i:02x}': i for i in range(0x10, 0x20, 2)})
VDP2.update({f'MAP_{i:02x}': i for i in range(0x50, 0x70, 2)})
FIELD6 = {'name': 'FIELD6.DAT', 'logical_bytes': 189892,
          'logical_sha256': 'e13fc3f70d0b73e4a32753cf965034a035dee5dae3be478431c2953f29395527'}
FIELD_IMPORTER = (0x6f12, 934,
                  '996f1d2c28cf3aa175127be667a33a6146b4e9af5a67124c3165b380f1c30317')


def elf_symbols(path):
    """Read the frozen SH2 ELF symbol table, not only its JSON transcription."""
    data = path.read_bytes()
    if data[:7] != b'\x7fELF\x01\x02\x01':
        raise ValueError('Expected big-endian ELF32')
    header = struct.unpack_from('>HHIIIIIHHHHHH', data, 16)
    if header[1] != 42:
        raise ValueError('ELF machine is not SH')
    offset, stride, count = header[5], header[10], header[11]
    sections = [struct.unpack_from('>10I', data, offset + i * stride)
                for i in range(count)]
    result = {}
    for section in sections:
        if section[1] != 2:
            continue
        strings = sections[section[6]]
        names = data[strings[4]:strings[4] + strings[5]]
        if section[9] != 16:
            raise ValueError('Unexpected ELF32 symbol stride')
        for at in range(section[4], section[4] + section[5], section[9]):
            n, value, size, _, _, _ = struct.unpack_from('>IIIBBH', data, at)
            if n:
                label = names[n:names.index(0, n)].decode('ascii')
                result[label] = {'address': value, 'bytes': size}
    return result


class Checks:
    def __init__(self):
        self.rows = []

    def check(self, name, passed, observed=None, expected=None):
        self.rows.append(dict(name=name, status='pass' if passed else 'fail',
                              observed=observed, expected=expected))

    @property
    def status(self):
        return 'fail' if any(x['status'] == 'fail' for x in self.rows) else 'pass'


def restored_words(raw):
    if len(raw) & 1:
        raise ValueError('Serialized word array has an odd extent')
    data = bytearray(len(raw))
    data[::2] = raw[1::2]
    data[1::2] = raw[::2]
    return bytes(data)


def static_audit(build, manifest, verifier):
    checks = Checks()
    program = (build/'cd/PROGRAM.BIN').read_bytes()
    symbols = elf_symbols(build/'build/kernel.elf')
    presentation = manifest['console'].get('loading_presentation')
    expected_presentation = dict(owner='bootstrap', native_renderer=False,
                                 handoff='display off before original initialization')
    checks.check('Manifest declares sole bootstrap ownership and early video handoff',
                 presentation == expected_presentation, presentation, expected_presentation)
    abi = manifest['console'].get('runtime_state_abi')
    expected_abi = dict(bytes=32, live_word_indices=[1],
                       reserved_zero_word_indices=list(RESERVED_WORDS))
    checks.check('Manifest explicitly identifies live pause word and seven reserved words',
                 abi == expected_abi, abi, expected_abi)
    checks.check('ELF symbol table matches the frozen payload manifest',
                 symbols == manifest['kernel_symbols'])
    for at, wanted in POINTERS.items():
        actual = struct.unpack_from('>I', program, at-0x4000)[0]
        checks.check(f'Native mode/view pointer {at:06x} remains original',
                     actual == wanted, f'{actual:08x}', f'{wanted:08x}')
    present = sorted(RETIRED & symbols.keys())
    checks.check('No native loading renderer or scope entry points are linked',
                 not present, present, [])
    missing = sorted(RETAINED-symbols.keys())
    checks.check('Pause and P2 join rendering remain linked', not missing, missing, [])
    state = symbols.get('_twc_console_runtime_state', {})
    checks.check('Historical runtime diagnostic reservation remains 32 bytes',
                 state.get('bytes') == 32, state, {'bytes': 32})
    hooks = [r for r in manifest.get('console', {}).get('patches', [])
             if r.get('kind') == 'console_loading_scope_pointer']
    # The manifest currently puts console patches at its top level; inspect
    # both locations so a later schema movement cannot silently skip them.
    hooks += [r for r in manifest.get('patches', [])
              if r.get('kind') == 'console_loading_scope_pointer']
    checks.check('No loading scope hook is declared in installed patches',
                 not hooks, len(hooks), 0)
    resources = [r for r in manifest['resources'] if r['name'] == FIELD6['name']]
    field_ok = len(resources) == 1 and all(resources[0].get(k) == v for k, v in FIELD6.items())
    checks.check('FIELD6 keeps its verified original logical asset identity',
                 field_ok, resources, FIELD6)
    at, length, expected_hash = FIELD_IMPORTER
    actual_hash = verifier.sha(program[at-0x4000:at-0x4000+length])
    checks.check('Original FIELD/SORA/stadium importer remains byte-identical',
                 actual_hash == expected_hash, actual_hash, expected_hash)
    return dict(status=checks.status, checks=checks.rows,
                elf_sha256=verifier.digest(build/'build/kernel.elf'),
                program_sha256=verifier.digest(build/'cd/PROGRAM.BIN'))


def state_audit(run, native, manifest, verifier, require_match):
    checks = Checks()
    receipt = verifier.read_json(run/'run.json')
    saved = verifier.contained(run, receipt['autosaves'][0]['path'])
    memories, fields = verifier.mca_memories(saved)
    runtime = native['runtime_state_u32']
    checks.check('Runtime diagnostic ABI has eight words', len(runtime) == 8,
                 len(runtime), 8)
    reserved = {str(i): runtime[i] for i in RESERVED_WORDS if i < len(runtime)}
    checks.check('All seven retired loading state words remain zero',
                 len(reserved) == 7 and not any(reserved.values()), reserved,
                 {str(i): 0 for i in RESERVED_WORDS})
    checks.check('Pause state is Boolean', len(runtime) == 8 and runtime[1] in (0, 1),
                 runtime[1] if len(runtime) > 1 else None, [0, 1])
    raw = fields['VDP2', 'RawRegs']
    regs = struct.unpack('<256H', raw)
    shadow = struct.unpack('>144H', verifier.memory(memories, 0x060ffcc0, 288))
    video = {name: dict(device=f'{regs[at//2]:04x}', shadow=f'{shadow[at//2]:04x}')
             for name, at in VDP2.items()}
    named = {name: int.from_bytes(fields['VDP2', name], 'little')
             for name in ('DisplayOn', 'HRes', 'VRes', 'InterlaceMode',
                          'Clock28M', 'BGON', 'RPTA', 'RAMCTL_Raw', 'CRAM_Mode')}
    task = dict(status=int.from_bytes(verifier.memory(memories, 0x06078058, 2), 'big'),
                entry=f'{int.from_bytes(verifier.memory(memories, 0x06078060, 4), "big"):08x}')
    vram = restored_words(fields['VDP2', 'VRAM'])
    cram = restored_words(fields['VDP2', 'CRAM'])
    blocks = []
    # Character, coefficient, map and sky areas of the native FIELD/SORA
    # importers (audited original code 06006f12..060072b8). These are recorded
    # fingerprints, not asserted to be a golden rendering of the field.
    for label, start, length in [('A0', 0, 0x20000), ('A1', 0x20000, 0x20000),
                                 ('B0', 0x40000, 0x20000), ('B1', 0x60000, 0x20000),
                                 ('rotation_parameters', 0x3fe00, 0x100)]:
        data = vram[start:start+length]
        blocks.append(dict(region=label, offset=f'{start:05x}', bytes=length,
                           sha256=verifier.sha(data), distinct_byte_values=len(set(data)),
                           nonzero_bytes=sum(x != 0 for x in data)))
    last = verifier.memory(memories, manifest['kernel_symbols']['_twc_kernel_report']['address']+168, 40)
    caller, destination, size, lba, result, fnv, kind = struct.unpack('>7I', last[:28])
    latest_read = dict(name=last[28:].split(b'\0', 1)[0].decode('ascii'),
                       caller=f'{caller:08x}', destination=f'{destination:08x}',
                       bytes=size, lba=lba, result=result, fnv1a32=f'{fnv:08x}', kind=kind,
                       scope='Only the latest read record is retained by the compact native report; its result determines completion. This is not a full FIELD6 read trace.')
    if require_match:
        checks.check('Endpoint is an active match task, not only scene 5',
                     native['scene'] == 5 and native['selected_players'] in (1, 2, 3)
                     and task['status'] != 0 and task['entry'] == '0600d114',
                     dict(scene=native['scene'], selected_players=native['selected_players'], **task))
        checks.check('Match TVMD retains original resolution and double interlace',
                     regs[0] == shadow[0] == 0x81c3,
                     video['TVMD'], {'device': '81c3', 'shadow': '81c3'})
        checks.check('Mednafen decoded video mode agrees with TVMD',
                     named['DisplayOn'] == 1 and named['HRes'] == 3
                     and named['VRes'] == 0 and named['InterlaceMode'] == 3
                     and named['Clock28M'] == 1, named)
        checks.check('Match RBG0 stays enabled in both device and native shadow',
                     bool(regs[0x20//2] & 0x10) and bool(shadow[0x20//2] & 0x10),
                     video['BGON'])
        unequal = {name: values for name, values in video.items()
                   if values['device'] != values['shadow']}
        checks.check('RBG mode, maps, RAM arbitration and video mode agree with native shadow',
                     not unequal, unequal, {})
        checks.check('Serialized BGON and RAMCTL agree with raw hardware registers',
                     named['BGON'] == regs[0x20//2] and named['RAMCTL_Raw'] == regs[0x0e//2])
        # These broad conditions catch cleared VRAM/palette planes, not all
        # forms of corrupted texture data. Preserve hashes for visual review.
        checks.check('Match character and pattern banks are not cleared',
                     all(blocks[i]['distinct_byte_values'] > 1 and blocks[i]['nonzero_bytes'] > 0
                         for i in (0, 2)), [blocks[i] for i in (0, 2)])
        checks.check('Match colour RAM is not cleared', len(set(cram)) > 1,
                     dict(distinct_byte_values=len(set(cram)), sha256=verifier.sha(cram)))
        matches = [r for r in manifest['resources'] if r['name'] == latest_read['name']]
        expected_read = (dict(name=matches[0]['name'], bytes=matches[0]['logical_bytes'],
                              fnv1a32=matches[0]['logical_fnv1a32']) if len(matches) == 1 else None)
        actual_read = {key: latest_read[key] for key in ('name', 'bytes', 'fnv1a32')}
        checks.check('Latest match read completed with the exact logical resource size and FNV',
                     result == 0 and actual_read == expected_read, actual_read, expected_read)
    metadata = receipt.get('video_metadata', {})
    return dict(status=checks.status, checks=checks.rows,
                state_sha256=verifier.digest(saved), native=native,
                match_required=require_match, match_task=task, registers=video,
                decoded_video_mode=named, vram_fingerprints=blocks,
                cram_sha256=verifier.sha(cram), latest_read=latest_read,
                source_movie_metadata=metadata,
                video_metadata_scope='Recorder raster metadata; it is not a trace of each TVMD write or a measurement of physical sync.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--run', action='append', default=[])
    parser.add_argument('--match', action='append', default=[], help='Run name requiring an active native match endpoint')
    parser.add_argument('--bin-sha256')
    parser.add_argument('--evidence-role', choices=('intermediate', 'candidate'), default='candidate',
                        help='Intermediate builds must never be presented as final release acceptance')
    parser.add_argument('--chain-script', type=Path, default=Path(__file__).resolve().parents[1]/'final_review/verify_chain.py')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('video_fix_chain', args.chain_script)
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    build, work = args.build.resolve(), args.work.resolve()
    result = dict(schema=1, status='pending', script_sha256=verifier.digest(Path(__file__)),
                  verifier_sha256=verifier.digest(args.chain_script), build=str(build),
                  scope='Frozen executable + exact emulator checkpoint audit; no emulator launched',
                  evidence_role=args.evidence_role, release_acceptance_claimed=False,
                  bootstrap_visual_review=None, hardware_sync_verified=False, grass_visual_review=None)
    try:
        frozen, manifest = verifier.verify_freeze(build, build/'freeze_manifest.json', args.bin_sha256)
        result['freeze'] = frozen
        result['static'] = static_audit(build, manifest, verifier)
        audit = verifier.Audit(build, work, manifest, frozen, [], {}, [])
        requested = list(dict.fromkeys(args.run+args.match))
        endpoints = [audit.visit(work/name) for name in requested]
        result['provenance'] = dict(runs=list(audit.runs.values()), endpoints=requested)
        result['states'] = {}
        for row in endpoints:
            if row['status'] == 'pass':
                result['states'][row['run']] = state_audit(Path(row['path']), row['native'], manifest,
                                                         verifier, row['run'] in args.match)
        statuses = [result['static']['status']] + [r['status'] for r in endpoints]
        statuses += [r['status'] for r in result['states'].values()]
        result['status'] = 'fail' if 'fail' in statuses else 'pending' if 'pending' in statuses else 'pass'
        if not requested:
            result['runtime_scope'] = 'No checkpoints supplied; static acceptance only'
    except verifier.EvidenceError as exc:
        result.update(status=exc.status, reason=str(exc))
    except (OSError, ValueError, KeyError, TypeError, struct.error) as exc:
        result.update(status='fail', reason='Malformed evidence: '+str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(status=result['status'], output=str(args.output), reason=result.get('reason'))))
    return {'pass': 0, 'fail': 1, 'pending': 2}[result['status']]


if __name__ == '__main__':
    sys.exit(main())
