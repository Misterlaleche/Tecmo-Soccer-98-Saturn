#!/usr/bin/env python3
"""Read verified EPR and emit in-place, guardable attract text wait candidates.

Analysis only: does not modify the EPR, PROGRAM.BIN, build scripts or any state.
Widths come from interpreter 06017400 / dispatch table 060174b4.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct

EXPECTED_SHA256 = '01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c'
BASE = 0x06000000
WIDTHS = [4,1,1,1,1,1,1,1,1,1,0,4,2,12,8,0,1,4,2,1,1,1,1,0,1,0,0,0,0,0,1,1,2,1,1,0,1,0,1,2,2,0,2,0,1,0,8,10,0,0,2,0,0,2,0,0,0,0,3,2,0]
SCRIPTS = [(0x1f,0x73c41,0x73fa3),(0x20,0x73fa3,0x7433c),
           (0x21,0x7433c,0x746ad),(0x22,0x746ad,0x74a3a)]

def parse(b, start, end):
    p = start
    ops = []
    while p < end:
        op = b[p]
        assert op < len(WIDTHS), (hex(p), hex(op))
        n = WIDTHS[op]
        assert p + n + 1 <= end
        ops.append({'offset':p, 'address':f'0x{BASE+p:08x}', 'opcode':op,
                    'args_hex':b[p+1:p+1+n].hex(), 'bytes_hex':b[p:p+1+n].hex()})
        p += n + 1
        if op == 0x3c:
            break
    assert p == end and ops[-1]['opcode'] == 0x3c, (hex(start), hex(p), hex(end))
    return ops

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--epr', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True,
                        help='Only compact candidate JSON and table are emitted')
    args = parser.parse_args()
    EPR = args.epr
    ROOT = args.output_dir
    ROOT.mkdir(parents=True, exist_ok=True)
    b = EPR.read_bytes()
    assert hashlib.sha256(b).hexdigest() == EXPECTED_SHA256
    entries = []
    scripts = []
    for idx,start,end in SCRIPTS:
        assert struct.unpack_from('>I', b, 0x7500c+idx*4)[0] == BASE+start
        ops = parse(b, start, end)
        fade = resource = None
        candidates = []
        for i, op in enumerate(ops):
            if op['opcode'] == 0x1e:
                fade = int(op['args_hex'],16)
            if op['opcode'] == 0x2c:
                resource = int(op['args_hex'],16)
            if (op['opcode'] != 0x3b or i == 0 or i+1 >= len(ops)
                or ops[i-1]['opcode'] != 0x1b or ops[i+1]['opcode'] != 0x1c):
                continue
            # Exact static-cartel pattern: load/display, fade in, short wait,
            # fade out, wait until black, unload. No replay/camera delays.
            assert ops[i+2]['opcode'] == 0x1d and ops[i+3]['opcode'] == 0x2d
            assert resource in set(range(0x10,0x14)) | set(range(0x16,0x2e))
            assert fade in (1,4)
            old = int(op['args_hex'],16)
            assert old in (10,20,22,23,24,25,32)
            new = 180 + fade
            off = op['offset'] + 1
            row = {
                'scene_index':idx,
                'scene_start':f'0x{BASE+start:08x}',
                'scene_arg_2c':f'0x{resource:02x}',
                'wait_opcode_address':op['address'],
                'operand_address':f'0x{BASE+off:08x}',
                'epr_offset':off,
                'program_offset_assuming_06004000':off-0x4000,
                'expected':b[off:off+2].hex(),
                'replacement':new.to_bytes(2,'big').hex(),
                'old_scheduler_periods':old,
                'new_scheduler_periods':new,
                'fade_in_period_budget':fade,
                'target_full_brightness_periods':180,
                'guard_offset':op['offset']-1,
                'guard_hex':b[op['offset']-1:op['offset']+6].hex(),
                'reason':'Static MOJI/text card, explicit fade-in -> WAIT -> fade-out -> fade completion -> unload.'
            }
            entries.append(row);candidates.append(row)
        assert len(candidates) == 28, (idx,len(candidates))
        scripts.append({'scene_index':idx, 'start':hex(BASE+start), 'end':hex(BASE+end),
                        'opcodes':len(ops), 'cartel_waits':len(candidates), 'ops':ops})
    assert len(entries) == 112
    report = {
        'kind':'READ_ONLY_RESEARCH_PATCH_CANDIDATES_NOT_APPLIED',
        'epr_path':str(EPR.resolve()), 'epr_sha256':EXPECTED_SHA256,
        'source_mapping':'EPR offset N maps to resident address 06000000+N; PROGRAM.BIN starts 06004000.',
        'selector':'06006a2c..36: scene=0x1f+u8[060792be]; 06006b24..2e increments counter &3.',
        'clock':'Original scheduler iteration synchronized by slSynch; NOT a byte count or CD timeout. Snapshot sync interval at 060ffc12 is 1. 180 periods is nominally about 3 s at 60 Hz, longer during stalls.',
        'fade':'Wait begins immediately after opcode 1b, without opcode 1d. Original fade routine 0603df20 adds floor(0x1000/fade_arg) each main iteration until above 0x1ff0. Add 1 or 4 periods to the 180-period visible target.',
        'unchanged':'All settle waits (1/2), replay waits, opcodes 27/28/29, trophy/animation holds (60/65/90), scene 23, gameplay timing and fades remain unchanged.',
        'entries':entries,
        'script_summary':[{k:v for k,v in s.items() if k!='ops'} for s in scripts]
    }
    (ROOT/'attract_text_wait_candidates.json').write_text(json.dumps(report,indent=2)+'\n')
    lines=['# Attract text wait candidates (not applied)', '',
           '| Scene | MOJI scene arg | Operand RAM | EPR offset | Original BE16 | Replacement BE16 | Total wait |',
           '|---|---|---|---|---|---|---|']
    lines += [f"| {x['scene_index']:02x} | {x['scene_arg_2c']} | {x['operand_address']} | 0x{x['epr_offset']:x} | {x['expected']} | {x['replacement']} | {x['new_scheduler_periods']} |" for x in entries]
    (ROOT/'attract_text_wait_candidates.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'sha256':EXPECTED_SHA256,'count':len(entries), 'scenes':report['script_summary']}))

if __name__=='__main__':
    main()
