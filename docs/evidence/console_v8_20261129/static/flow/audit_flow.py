#!/usr/bin/env python3
"""Read-only, source-identity-guarded console-flow patch-point audit.

Does not launch an emulator or write the ROM/program. The optional output is an
analysis JSON artifact only. Raw instruction scans are classified against the
surrounding disassembly; literal words must not be treated as executed code.
"""
import argparse
import hashlib
import json
from pathlib import Path

BASE = 0x06000000
SOURCE_SHA = '01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c'
CAVE_SHA = '528f7f9d55baf544441e857ce952e6c85c0709b1c8185892b16d847102f1fc06'
CAVE = (0x8e88, 0x94cc)
INITIALIZED = (0x4000, 0x764d0)
FALSE_BRANCHES = {
    0x819a: (0x8198, 0x0605a68e),
    0x82de: (0x82dc, 0x0605a670),
    0x82e2: (0x82e0, 0x0605a68e),
    0x851a: (0x8518, 0x0605a670),
    0x851e: (0x851c, 0x0605a68e),
}
EXPECTED_CALLERS = {
    0x8ae0: (0xb3c6, 0x9270), 0x8b22: (0xb1b1, 0x8e88),
    0x8b30: (0xb27b, 0x902a), 0x8bf8: (0xb217, 0x902a),
    0x8c1c: (0xb205, 0x902a), 0x8c20: (0xb132, 0x8e88),
    0x8c62: (0xb111, 0x8e88), 0x8c72: (0xb1da, 0x902a),
    0x8c98: (0xb2ea, 0x9270), 0x8ca0: (0xb0f2, 0x8e88),
    0x8ca4: (0xb1c1, 0x902a), 0x8cec: (0xb0cc, 0x8e88),
    0x8d14: (0xb189, 0x902a), 0x8d2e: (0xb17c, 0x902a),
    0x8d5c: (0xb165, 0x902a), 0x8d60: (0xb092, 0x8e88),
    0x8d9c: (0xa268, 0x9270), 0x8da0: (0xb072, 0x8e88),
    0x8da6: (0xa140, 0x902a),
}


def address(offset):
    return f'0x{BASE + offset:08x}'


def signed(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def branch(word, pc):
    if word >> 12 in (0xa, 0xb):
        return ('BRA' if word >> 12 == 0xa else 'BSR',
                pc + 4 + 2 * signed(word & 0xfff, 12))
    if word & 0xff00 in (0x8900, 0x8b00, 0x8d00, 0x8f00):
        return ('conditional', pc + 4 + 2 * signed(word & 0xff, 8))
    return None


def pc_relative(word, pc):
    if word >> 12 == 0xd:
        return 'MOV.L pc', ((pc + 4) & ~3) + 4 * (word & 255)
    if word >> 12 == 9:
        return 'MOV.W pc', pc + 4 + 2 * (word & 255)
    if word & 0xff00 == 0xc700:
        return 'MOVA pc', ((pc + 4) & ~3) + 4 * (word & 255)
    return None


def audit(source):
    data = source.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if len(data) != 1048576 or digest != SOURCE_SHA:
        raise ValueError('Verified EPR identity mismatch; no audit emitted')
    u16 = lambda p: int.from_bytes(data[p:p + 2], 'big')
    u32 = lambda p: int.from_bytes(data[p:p + 4], 'big')
    assert u32(0x403c) == 0x060764d0 and u32(0x4040) == 0x06100000
    assert hashlib.sha256(data[CAVE[0]:CAVE[1]]).hexdigest() == CAVE_SHA
    callers, false_branches, pc_refs = [], [], []
    coordinator_refs = []
    for p in range(*INITIALIZED, 2):
        word = u16(p)
        ref = branch(word, p)
        if ref and 0x5884 <= ref[1] < 0x5894:
            coordinator_refs.append({'source': address(p), 'kind': ref[0],
                                     'target': address(ref[1]), 'before': f'{word:04x}'})
        if CAVE[0] <= p < CAVE[1]:
            continue
        if ref and CAVE[0] <= ref[1] < CAVE[1]:
            item = {'source': address(p), 'kind': ref[0],
                    'target': address(ref[1]), 'before': f'{word:04x}'}
            if p in FALSE_BRANCHES:
                literal, value = FALSE_BRANCHES[p]
                assert u32(literal) == value
                item.update({'classification': 'low half of an address literal',
                             'literal_address': address(literal),
                             'literal_value': f'0x{value:08x}'})
                false_branches.append(item)
            else:
                assert EXPECTED_CALLERS.get(p) == (word, ref[1])
                # Preserve BSR vs BRA and all existing delay slots. Target is
                # the one retained RTS/NOP entry at8e88, not an inline RTS.
                displacement = (CAVE[0] - p - 4) // 2
                assert -2048 <= displacement <= 2047
                redirected = (word & 0xf000) | (displacement & 0xfff)
                item['single_stub_after'] = f'{redirected:04x}'
                callers.append(item)
        ref = pc_relative(word, p)
        if ref and CAVE[0] <= ref[1] < CAVE[1]:
            pc_refs.append({'source': address(p), 'kind': ref[0],
                            'candidate_target': address(ref[1]), 'before': f'{word:04x}'})
    assert len(callers) == len(EXPECTED_CALLERS) == 19
    assert len(false_branches) == 5
    assert len(pc_refs) == 1 and pc_refs[0]['source'] == address(0x8e86)
    assert u32(0x8e84) == 0x06009f58
    assert [int(r['source'], 16) - BASE for r in coordinator_refs] == [
        0x583a, 0x5846, 0x5852, 0x585e, 0x586a, 0x5876]
    assert all(r['target'] == address(0x5884) for r in coordinator_refs)
    pointers = []
    for p in range(0x4000, len(data) - 3, 2):
        value = u32(p)
        if BASE + CAVE[0] <= value < BASE + CAVE[1]:
            if not CAVE[0] <= p < CAVE[1]:
                pointers.append({'source': address(p), 'target': f'0x{value:08x}',
                                 'in_startup_cleared_bss': p >= INITIALIZED[1]})
    assert len(pointers) == 7 and all(p['in_startup_cleared_bss'] for p in pointers)
    poll_refs = [p for p in range(*INITIALIZED, 2) if u32(p) == BASE + 0x8a9e]
    assert poll_refs == [0x69d8, 0x6b0c, 0x6c50, 0x52e9c]
    regions = [(0x8e88, 0x902a), (0x902a, 0x9270), (0x9270, 0x94cc)]
    return {
        'schema': 1, 'source': str(source.resolve()), 'source_sha256': digest,
        'scope': 'Static original-EPR audit; no emulator, production or state mutation',
        'initialized_span': [address(x) for x in INITIALIZED],
        'startup_clear': ['0x060764d0', '0x06100000'],
        'credit_cave': {
            'span': [address(x) for x in CAVE], 'bytes': CAVE[1] - CAVE[0],
            'sha256': CAVE_SHA,
            'entries': [{'entry': address(lo), 'end': address(hi),
                         'before_16': data[lo:lo + 16].hex(),
                         'stub': '000b0009', 'usable_after_stub': hi - lo - 4}
                        for lo, hi in regions],
            'callers': callers, 'raw_branch_false_positives': false_branches,
            'pc_relative_false_positive': dict(pc_refs[0],
                classification='low half of literal 06009f58 at06008e84'),
            'raw_pointer_candidates_in_cleared_bss': pointers,
            'preserve_next_function': '0x060094cc',
            'single_stub': {'address': address(0x8e88), 'before': data[0x8e88:0x8e8c].hex(),
                            'after': '000b0009', 'continuous_code_span': ['0x06008e8c', '0x06009480'],
                            'state_span': ['0x06009480', '0x060094c0']},
            'tail_call_hazard': '8d9c/8da6 restore PR in delay slots; preserve target RTS stub'},
        'idle_poll': {
            'entry': address(0x8a9e), 'pointer_literals': [address(x) for x in poll_refs],
            'literal_before': '06008a9e', 'scene_byte': '0x060792a5',
            'pressed_words': ['0x06077f6c', '0x06077f6e'],
            'start_mask': '0x0800', 'selected_players_u16': '0x06097148',
            'original_start_service_slot': '0x06000664',
            'expected_current_relocated_slot': '0x06003d64'},
        'coordinator_hook': {
            'span': ['0x06005884', '0x06005894'],
            'before': data[0x5884:0x5894].hex(),
            'replacement_prefix': 'd302430b0009402b00090009',
            'replacement_tail': 'big-endian32 HWRAM dispatcher address',
            'dispatcher_returns': 'continuation PC in R0',
            'game_entry': '0x06005a88', 'title_entry': '0x06006bcc',
            'after_game_result_1': '0x06005878', 'other_or_cancel': '0x060057a6',
            'external_branches': coordinator_refs},
        'title_poll': {'call': '0x06006bf8',
                       'before_16': data[0x6bf8:0x6c08].hex(),
                       'outer_timeout_literal_u16': '0x06006c30', 'timeout': u16(0x6c30),
                       'yield_function': '0x06005634', 'yield_argument': 1},
        'text_abi': {
            'print': '0x0603e110', 'print_args': ['R4=string', 'R5=x_cell', 'R6=y_cell'],
            'clear': '0x06009f58', 'clear_args': ['R4=x', 'R5=y', 'R6=width', 'R7=height'],
            'font_mode_u8': '0x060764fc', 'style_or_u16': '0x06096240',
            'font_descriptors': '0x06070ad4', 'map': '0x25e7c000',
            'map_row_bytes': 128, 'second_horizontal_plane_offset': 0x2000},
        'title_staging_handoff': {
            'original_loader': '0x060051d4', 'original_staging': ['0x00200000', '0x00260000'],
            'ui_span': ['0x00200000', '0x00210000'],
            'bup_workspace_span_selected_by_parent': ['0x00210000', '0x00216100'],
            'dma_wait': '0x0605d3cc', 'palette_destination': '0x25f00000',
            'texture_descriptor_destination': '0x06078294',
            'pixel_destination': '0x25c08000', 'title_draw_task': '0x0600528a',
            'title_task1_stack': ['0x060c7800', '0x060c7c00'],
            'lifetime': 'After title import + DMA wait until return to resident gateway; no scene load while active'}
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(
        '/tmp/tecmo-title-select-worktree/intake_r02/recovered/epr20819.24'))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = audit(args.source)
    payload = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(payload)
        print(json.dumps({'passed': True, 'output': str(args.output),
                          'credit_callers': len(result['credit_cave']['callers']),
                          'cave_bytes': result['credit_cave']['bytes'],
                          'poll_literals': len(result['idle_poll']['pointer_literals'])}))
    else:
        print(payload, end='')


if __name__ == '__main__':
    main()
