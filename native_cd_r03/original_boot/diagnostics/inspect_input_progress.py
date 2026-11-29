#!/usr/bin/env python3
"""Read actual MCA input layers and original-loop progress against a supplied ELF.

This is a diagnostic, not a gameplay-acceptance or capture-success verifier.
It launches no emulator and never modifies captures, memory, builds or receipts.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys

BASE, LIMIT = 0x06000000, 0x06100000
EPR_SHA = '01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c'
DEFAULT_REPO = Path(__file__).resolve().parents[3]
FRAME_NAMES = ('raw_p1 raw_p2 samples busy connected unsupported last_sf last_sr '
               'frames clock last_error commits').split()
INPUT_NAMES = ('magic poll_sequence credited_sequence last_error raw_port0 raw_port1 '
               'raw_port2 raw_port3 raw_port4 raw_port5 coins0 coins1 coins_processed '
               'credits_awarded starts0 starts1 continues0 continues1 '
               'dropped_notifications credit_limit credits remainder').split()
CD_NAMES = ('code last_lba hirq response commands sectors_read batches fifo_bytes '
            'bytes_copied display_off_paces read_calls last_command requested_bytes capacity').split()
ORIGINAL_SPANS = (
    ('main_order_and_counter', 0x417c, 0x41a4,
     '10d355e16765b4a88a93dce9882db5036ef055812bcaf74e22c14052f6404796'),
    ('input_snapshot_before_patched_tail', 0x43e4, 0x44e6,
     '0218ab6cd4e042eb5fd122a4def3f65ae2bbf33ae7698be6c00bfe7826bb4b99'),
    ('direction_lookup', 0x2367c, 0x23692,
     'a5aef7984a0b4ba1301e9b6bc606b2569e966aec70ee7b798b7d767c2969e55b'),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def memory(ram, address, size):
    offset = address - BASE
    if offset < 0 or size < 0 or offset + size > len(ram):
        raise ValueError('Read outside high work RAM')
    return ram[offset:offset + size]


def uint(ram, address, size=4):
    return int.from_bytes(memory(ram, address, size), 'big')


def parse_state_with_preview(data):
    """Exact MDFNSVST section layout with bounded RGB24 preview skipping.

    Mednafen 1.32.1 src/state.cpp:531-568 writes width/height at24/28 then
    width*height*3 RGB bytes. Its loader skips that span at620-627. Section
    decoding follows the project's audited autosave reader. No bytes change.
    """
    if len(data) < 32 or data[:8] != b'MDFNSVST':
        raise ValueError('Unsupported Mednafen state header')
    if struct.unpack_from('<I', data, 20)[0] != len(data):
        raise ValueError('State length/serialization header mismatch')
    width, height = struct.unpack_from('<II', data, 24)
    length = width * height * 3
    if width > 1024 or height > 1024 or bool(width) != bool(height) or 32 + length > len(data):
        raise ValueError('Unsupported or truncated state preview')
    pos, fields = 32 + length, {}
    while pos < len(data):
        if pos + 36 > len(data):
            raise ValueError('Truncated section header')
        section = data[pos:pos + 32].split(b'\0', 1)[0].decode('ascii')
        size = struct.unpack_from('<I', data, pos + 32)[0]
        cursor, end = pos + 36, pos + 36 + size
        if end > len(data):
            raise ValueError('Truncated section')
        while cursor < end:
            n = data[cursor]
            cursor += 1
            if cursor + n + 4 > end:
                raise ValueError('Truncated field header')
            name = data[cursor:cursor + n].decode('ascii')
            cursor += n
            field_size = struct.unpack_from('<I', data, cursor)[0]
            cursor += 4
            if cursor + field_size > end or (section, name) in fields:
                raise ValueError('Truncated or duplicate state field')
            fields[(section, name)] = (cursor, data[cursor:cursor + field_size])
            cursor += field_size
        pos = end
    return fields, {'width': width, 'height': height, 'rgb24_bytes': length,
                    'rgb24_sha256': sha(data[32:32 + length]) if length else None}


class Build:
    def __init__(self, directory, repo=DEFAULT_REPO, elf=None):
        self.directory = Path(directory).resolve()
        self.repo = Path(repo).resolve()
        for relative in ('cd_environment', 'native_cd_r03', 'native_cd_r03/original_boot'):
            sys.path.insert(0, str(self.repo / relative))
        from read_state_memory import load_state, memory_bytes
        from prepare_payload import elf_symbols
        from report_profile import decode_report
        self.load_state, self.memory_bytes, self.decode_report = load_state, memory_bytes, decode_report
        manifest_path = self.directory / 'payload_manifest.json'
        self.manifest = json.loads(manifest_path.read_text())
        self.manifest_sha256 = sha(manifest_path.read_bytes())
        self.elf = Path(elf).resolve() if elf else self.directory / 'build/kernel.elf'
        self.symbols = elf_symbols(self.elf)
        self.kernel = (self.directory / 'build/kernel.bin').read_bytes()
        if self.manifest['source_epr_sha256'] != EPR_SHA:
            raise ValueError('This inspector requires the verified World Cup EPR')
        if sha(self.kernel) != self.manifest['kernel_sha256']:
            raise ValueError('Kernel BIN does not match supplied manifest')
        required = {'_kernel_start': 0, '_kernel_binary_end': 0, '_kernel_end': 0,
                    '_twc_stv_window': 0, '_twc_native_frame_state': 48,
                    '_twc_native_input_state': 88, '_twc_jamma_mmio_shadow': 12,
                    '_twc_cd_status': 56, '_twc_kernel_report': self.manifest['report_bytes']}
        for name, size in required.items():
            symbol = self.symbols[name]
            if symbol['bytes'] != size or symbol != self.manifest['kernel_symbols'][name]:
                raise ValueError('ELF symbol differs from manifest/layout: ' + name)
        self.start = self.address('_kernel_start')
        self.binary_end = self.address('_kernel_binary_end')
        if not BASE <= self.start < self.binary_end <= self.address('_kernel_end') <= 0x06003d00:
            raise ValueError('Kernel reservation is outside the audited layout')
        if len(self.kernel) != self.binary_end - self.start:
            raise ValueError('Kernel BIN size disagrees with ELF bounds')
        # Verify that the ELF which supplies addresses exports this exact BIN.
        data = self.elf.read_bytes()
        header = struct.unpack_from('>HHIIIIIHHHHHH', data, 16)
        expected = bytearray(len(self.kernel))
        for index in range(header[11]):
            row = struct.unpack_from('>10I', data, header[5] + index * header[10])
            if row[1] == 8 or not row[2] & 2 or not row[5]:
                continue
            if self.start <= row[3] < self.binary_end:
                offset = row[3] - self.start
                if offset + row[5] > len(expected):
                    raise ValueError('ELF initialized section exceeds kernel BIN')
                expected[offset:offset + row[5]] = data[row[4]:row[4] + row[5]]
        if bytes(expected) != self.kernel:
            raise ValueError('ELF initialized bytes differ from kernel BIN')

    def address(self, name):
        return self.symbols[name]['address']

    def description(self):
        names = ('_twc_native_frame_state', '_twc_native_input_state', '_twc_kernel_report',
                 '_twc_cd_status', '_twc_jamma_mmio_shadow', '_twc_stv_window')
        return {'directory': str(self.directory), 'manifest_sha256': self.manifest_sha256,
                'elf_path': str(self.elf), 'elf_sha256': sha(self.elf.read_bytes()),
                'kernel_sha256': sha(self.kernel), 'kernel_bytes': len(self.kernel),
                'source_epr_sha256': EPR_SHA,
                'resolved_symbols': {name: self.symbols[name] for name in names}}


def task_state(ram, index):
    address = 0x06078038 + index * 16
    packed, sp, entry, low = struct.unpack('>4I', memory(ram, address, 16))
    result = {'index': index, 'address': address, 'packed_status_count': packed,
              'saved_sp': sp, 'entry': entry, 'stack_low': low,
              'frame_available': BASE <= sp <= LIMIT - 32 and sp % 4 == 0}
    if result['frame_available']:
        result['frame'] = dict(zip(('pr', 'r14', 'r13', 'r12', 'r11', 'r10', 'r9', 'r8'),
                                   struct.unpack('>8I', memory(ram, sp, 32))))
    else:
        result['frame_unavailable_reason'] = 'Saved SP is not an aligned, bounded high-RAM frame'
    return result


def actor_state(ram, index):
    if not 0 <= index < 23:
        return {'index': index, 'available': False, 'reason': 'Outside audited 23-entry actor array'}
    address = 0x06076f48 + 0xb0 * index
    flags = uint(ram, address, 2)
    return {'index': index, 'available': True, 'address': address, 'flags': flags,
            'human_flag': bool(flags & 4), 'port': flags & 3,
            'state_byte2': uint(ram, address + 2, 1), 'state_byte4': uint(ram, address + 4, 1),
            'heading08': uint(ram, address + 8, 2), 'heading0a': uint(ram, address + 10, 2),
            'requested_heading94': uint(ram, address + 0x94, 2),
            'coordinate_fields_14_18_1c': list(struct.unpack('>3i', memory(ram, address + 0x14, 12))),
            'task': task_state(ram, index + 14)}


def inspect_capture(path, build):
    path = Path(path).resolve()
    if path.is_dir():
        run_dir = path
        states = list((run_dir / 'emulator_state').rglob('*.mca'))
        if len(states) != 1:
            raise ValueError('Exactly one MCA is required in ' + str(run_dir))
        state = states[0]
    else:
        state = path
        run_dir = next((p for p in state.parents if (p / 'run.json').is_file()), state.parent)
    stored = state.read_bytes()
    data = gzip.decompress(stored) if stored.startswith(b'\x1f\x8b') else stored
    if len(data) >= 32 and any(data[24:32]):
        fields, preview = parse_state_with_preview(data)
    else:
        _, _, fields, _ = build.load_state(state)
        preview = {'width': 0, 'height': 0, 'rgb24_bytes': 0, 'rgb24_sha256': None}
    _, ram = build.memory_bytes(fields, 'WorkRAMH')
    if memory(ram, build.start, len(build.kernel)) != build.kernel:
        raise ValueError('Captured resident does not match supplied build')
    original = []
    for name, start, end, expected in ORIGINAL_SPANS:
        actual = sha(ram[start:end])
        if actual != expected:
            raise ValueError('Original World Cup instruction span differs: ' + name)
        original.append({'name': name, 'address': BASE + start, 'bytes': end - start, 'sha256': actual})

    def native(name, names):
        return dict(zip(names, struct.unpack('>' + 'I' * len(names),
                                            memory(ram, build.address(name), 4 * len(names)))))

    frame = native('_twc_native_frame_state', FRAME_NAMES)
    input_state = native('_twc_native_input_state', INPUT_NAMES)
    report, profile = build.decode_report(memory(ram, build.address('_twc_kernel_report'),
                                                 build.symbols['_twc_kernel_report']['bytes']), build.manifest)
    pc = int.from_bytes(fields[('SH2-M', 'PC')][1], 'little')
    matches = [name for name, symbol in build.symbols.items()
               if build.start <= symbol['address'] <= pc < symbol['address'] + symbol['bytes'] <= build.binary_end]
    native_symbol = min(matches, key=lambda name: build.symbols[name]['bytes']) if matches else None
    sgl_base = uint(ram, 0x0605e130)
    sgl, private = [], []
    for player in range(2):
        at = sgl_base + 24 * player
        if BASE <= at <= LIMIT - 24:
            sgl.append({'address': at, 'available': True, 'id': uint(ram, at, 1),
                        'record_hex': memory(ram, at, 24).hex(),
                        'current_active_low': uint(ram, at + 2, 2),
                        'pressed_active_low': uint(ram, at + 4, 2),
                        'released_active_low': uint(ram, at + 6, 2)})
        else:
            sgl.append({'address': at, 'available': False, 'reason': 'Pointer is outside high work RAM'})
        at = build.address('_twc_stv_window') + 0x108 + 8 * player
        private.append({'address': at, **dict(zip(('current', 'previous', 'pressed', 'released'),
                                                struct.unpack('>4H', memory(ram, at, 8))))})
    physical = {}
    for player in range(2):
        field = fields.get((f'SMPC_P{player}_Gamepad', 'buttons'))
        if field:
            physical[str(player)] = {'serialized_raw_hex': field[1].hex(),
                                    'serialized_little_endian_unsigned': int.from_bytes(field[1], 'little')}
    game = {name: list(struct.unpack('>2H', memory(ram, at, 4))) for name, at in (
        ('held', 0x06077f68), ('pressed', 0x06077f6c),
        ('previous_pressed', 0x06077f70), ('repeat', 0x06077f74))}
    game.update({'main_iterations': uint(ram, 0x060764d8),
                 'input_ring_index': uint(ram, 0x06077f96, 2),
                 'input_player_count': uint(ram, 0x06077f66, 2),
                 'input_player_map_bytes': list(memory(ram, 0x06077f7c, 4)),
                 'active_task_word': uint(ram, 0x0607828c),
                 'active_task_index': uint(ram, 0x0607828c, 2),
                 'selected_players': uint(ram, 0x06097148, 2),
                 'teams': [uint(ram, 0x06076552, 2), uint(ram, 0x06076554, 2)],
                 'match_timer': uint(ram, 0x0607654e, 2),
                 'selector_countdown': uint(ram, 0x060970c4, 2),
                 'selector_subcounter': uint(ram, 0x06099fd6, 2),
                 'p1_port_assignment': uint(ram, 0x0607657f, 1),
                 'selection_gate': uint(ram, 0x06079448, 1),
                 'camera_heading': uint(ram, 0x06077f64, 2),
                 'possession_word': uint(ram, 0x06076f44, 2)})
    receipt_path = run_dir / 'run.json'
    receipt = {'present': receipt_path.is_file()}
    if receipt_path.is_file():
        record = json.loads(receipt_path.read_text())
        receipt.update({k: record.get(k) for k in ('exit_code', 'resume_requested', 'resume_verified',
                       'source_autosave_sha256', 'inputs_unchanged_during_run', 'requested_seconds', 'wall_seconds')})
        receipt.update({'sha256': sha(receipt_path.read_bytes()),
                        'state_hash_in_receipt': any(item.get('sha256') == sha(stored)
                                                     for item in record.get('autosaves', [])),
                        'input_injection_validated': (record.get('input_injection') or {}).get('validated'),
                        'executed_disc_sha256': next((item['sha256'] for item in record.get('input_images_before_run', [])
                                                     if item.get('role') == 'CUE-referenced emulator input'), None)})
    event_path = run_dir / 'input_events.jsonl'
    events = {'present': event_path.is_file()}
    if event_path.is_file():
        rows = [json.loads(line) for line in event_path.read_text().splitlines() if line.strip()]
        keys = [row for row in rows if row.get('type') == 'key_event']
        held = set()
        for row in keys:
            if row['push_result'] == 1:
                (held.add if row['down'] else held.discard)(row['scancode'])
        events.update({'sha256': sha(event_path.read_bytes()), 'key_events': keys,
                       'held_scancodes_at_log_end': sorted(held),
                       'script_complete': bool(rows and rows[-1]['type'] == 'script_complete'),
                       'injector_error': any(row['type'] == 'injector_error' for row in rows)})
    return {'capture': run_dir.name, 'state': str(state), 'actual_mca_sha256': sha(stored),
            'state_kind': 'manual_with_preview' if preview['rgb24_bytes'] else 'autosave_no_preview',
            'preview': preview,
            'kernel_sha256': sha(build.kernel), 'frozen_resident_matches': True,
            'original_instruction_spans': original, 'receipt': receipt, 'events': events,
            'master': {'pc': pc, 'pc_hex': f'0x{pc:08x}', 'native_symbol': native_symbol},
            'frame': frame, 'native_input': input_state, 'report': report, 'report_profile': profile,
            'cd_status': native('_twc_cd_status', CD_NAMES),
            'jamma_shadow_hex': memory(ram, build.address('_twc_jamma_mmio_shadow'), 12).hex(),
            'private_players': private, 'sgl_base_pointer': sgl_base, 'sgl_players': sgl,
            'physical_gamepad_serialization': physical, 'game': game,
            'actors': {'p1': actor_state(ram, uint(ram, 0x06076584, 1)),
                       'p2': actor_state(ram, uint(ram, 0x06076585, 1))},
            'task2': task_state(ram, 2)}


def compare_snapshots(before, after):
    delta = {f'native_{name}': after['frame'][name] - before['frame'][name]
             for name in ('frames', 'samples', 'busy', 'clock')}
    delta.update({'from': before['capture'], 'to': after['capture'],
                  'game_main_iterations': after['game']['main_iterations'] - before['game']['main_iterations'],
                  'completed_reads': after['report']['completed_reads'] - before['report']['completed_reads'],
                  'cd_commands': after['cd_status']['commands'] - before['cd_status']['commands']})
    receipts = [before['receipt'], after['receipt']]
    consistent = (all(r.get('state_hash_in_receipt') and r.get('exit_code') == 0
                      and r.get('inputs_unchanged_during_run') is True for r in receipts)
                  and after['receipt'].get('resume_verified') is True
                  and after['receipt'].get('resume_requested') is True
                  and after['receipt'].get('source_autosave_sha256') == before['actual_mca_sha256']
                  and bool(before['receipt'].get('executed_disc_sha256'))
                  and before['receipt'].get('executed_disc_sha256') == after['receipt'].get('executed_disc_sha256')
                  and before['kernel_sha256'] == after['kernel_sha256']
                  and delta['native_frames'] > 0 and delta['native_samples'] >= 0
                  and delta['game_main_iterations'] >= 0 and delta['completed_reads'] >= 0)
    delta['direct_resume_receipt_consistent'] = bool(consistent)
    delta['original_loop_did_not_advance'] = delta['game_main_iterations'] == 0 if consistent else None
    delta['main_iterations_per_native_frame'] = (delta['game_main_iterations'] / delta['native_frames']
                                               if consistent else None)
    delta['scope'] = ('Observed counters over a receipt-consistent direct resume; native frames are emulated '
                      'VBlank entries, not wall-clock seconds. Receipt continuity is not an independent frame recorder.')
    return delta


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('captures', type=Path, nargs='+', help='Actual run directories or MCA files')
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--elf', type=Path, help='Exact matching ELF if stored outside build/kernel.elf')
    parser.add_argument('--repo', type=Path, default=DEFAULT_REPO)
    parser.add_argument('--output', type=Path, help='New JSON path; existing files are never overwritten')
    args = parser.parse_args(argv)
    build = Build(args.build_dir, args.repo, args.elf)
    snapshots = [inspect_capture(path, build) for path in args.captures]
    result = {'schema': 1, 'kind': 'read-only input and original-loop diagnostic',
              'inspector_path': str(Path(__file__).resolve()), 'inspector_sha256': sha(Path(__file__).read_bytes()),
              'build': build.description(), 'snapshots': snapshots,
              'comparisons': [compare_snapshots(snapshots[0], item) for item in snapshots[1:]],
              'limits': ['Each later state is compared to the first; unrelated or reversed pairs cannot prove interval progress.',
                         'A partial script intentionally captured mid-hold remains incomplete; host queue events are not game actions.',
                         'An unchanged main-loop counter during advancing native frames proves absent loop completion over that interval, not its cause.',
                         'Raw SMPC serialization is reported without assuming its internal bit representation.',
                         'Actor fields are bounded observations; movement/action attribution requires scene and call-chain checks.',
                         'The game previous_pressed words are prior pressed values, not release values.',
                         'No emulated RAM, saved state, receipt or native binary is modified.']}
    payload = json.dumps(result, indent=2) + '\n'
    if args.output:
        with args.output.open('x') as stream:
            stream.write(payload)
        print(json.dumps({'output': str(args.output.resolve()),
                          'captures': [{'name': item['capture'], 'native_frames': item['frame']['frames'],
                                        'game_main_iterations': item['game']['main_iterations'],
                                        'phase': item['report']['phase'], 'pc': item['master']['pc_hex']}
                                       for item in snapshots], 'comparisons': result['comparisons']}))
    else:
        print(payload, end='')


if __name__ == '__main__':
    main()
