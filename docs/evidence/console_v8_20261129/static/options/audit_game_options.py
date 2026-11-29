#!/usr/bin/env python3
"""Read-only source contract for the original World Cup 98 option fields.

This inspects supplied EPR/program bytes. It does not execute SH-2 or Mednafen,
write backup RAM, patch a game image, or claim new gameplay validation.
"""
from pathlib import Path
import argparse
import hashlib
import json

EPR_SHA = '01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c'
MAIN_BASE = 0x06000000
TEST_EPR_BASE = 0xE0000
TEST_RUNTIME_BASE = 0x06004000


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo', type=Path, required=True)
    ap.add_argument('--epr', type=Path)
    ap.add_argument('--program', type=Path)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    epr_path = args.epr or args.repo/'intake_r02/recovered/epr20819.24'
    b = epr_path.read_bytes()
    checks=[]
    def check(name, passed):
        checks.append({'name': name, 'passed': bool(passed)})
        if not passed: raise AssertionError(name)
    def u16(off):return int.from_bytes(b[off:off+2],'big')
    def u32(off):return int.from_bytes(b[off:off+4],'big')
    def literal(pc_off):
        op=u16(pc_off)
        check(f'MOV.L literal opcode at EPR {pc_off:06x}', op>>12==0xd)
        return ((pc_off+4)&~3)+4*(op&255)
    def text(address):
        off=address-TEST_RUNTIME_BASE+TEST_EPR_BASE
        return b[off:b.index(0,off)].decode('ascii')
    check('exact verified World Cup EPR',len(b)==1048576 and hashlib.sha256(b).hexdigest()==EPR_SHA)
    check('header game ID',b[0xf40:0xf42]==bytes.fromhex('1a01'))
    check('header default eight-byte config',b[0xf48:0xf50]==bytes.fromhex('0101010101010000'))
    check('test overlay header destination',u32(0xf34)==0x06004000 and u32(0xf3c)==0x06004000)
    check('test overlay first code literal matches its own BSS boundary',u32(0xe003c)==0x06016998)
    check('main startup calls config apply with BSR delay NOP',b[0x408e:0x4092]==bytes.fromhex('b7ec0009'))
    check('main config entry and return',b[0x506a:0x507a]==bytes.fromhex('2fe64f227ff8d23d6ef36322430b64e3') and b[0x50f0:0x50f8]==bytes.fromhex('7f084f26000b6ef6'))
    check('config copy service',literal(0x5070)==0x5168 and u32(0x5168)==0x06000634)
    check('system config reference retained',literal(0x50d4)==0x5198 and u32(0x5198)==0x06000798)
    table_specs=[
        (1,0x64fa2,[60,90,120,150]),
        (2,0x64faa,[0,30,60,90]),
        (3,0x64fb2,[54,60,66,66]),
        (4,0x64fba,[0,30,60,60]),
    ]
    tables={}
    for index,off,expected in table_specs:
        actual=[u16(off+i*2) for i in range(4)]
        check(f'cfg{index} original numerical lookup',actual==expected)
        tables[index]={'raw_offset':off,'runtime_address':MAIN_BASE+off,'bytes_hex':b[off:off+8].hex(),'values':actual}
    row_specs=[
        (0,'DIFFICULTY',0xf15c4,0xf1a84,['EASY_____','NORMAL___','HARD_____','VERY HARD'],0x06076520,1,3),
        (1,'GAME TIME',0xf15d0,0xf1a94,['60sec_','90sec_','120sec','150sec'],0x06076522,2,3),
        (2,'EXTEND TIME FOR PERSON',0xf15dc,0xf1aa4,['0sec_','30sec','60sec','90sec'],0x06076524,2,3),
        (3,'TIME COUNT',0xf15f4,0xf1ab4,['54/60sec','1sec____','66/60sec'],0x06076526,2,2),
        (4,'V GOAL EXTRA',0xf1600,0xf1ac4,['OFF__','30sec','60sec'],0x06076528,2,2),
        (5,'P.K',0xf1610,0xf1ad4,['OFF_________','SUDDEN DEATH','5KICK&SD____'],0x0607652a,1,2),
    ]
    options=[]
    for index,label,labeloff,tableoff,labels,dest,width,maxindex in row_specs:
        check(f'cfg{index} original menu title',b[labeloff:b.index(0,labeloff)].decode()==label)
        actual=[text(u32(tableoff+i*4)) for i in range(len(labels))]
        check(f'cfg{index} original value labels',actual==labels)
        options.append({'index':index,'original_label':label,'valid_indices':list(range(maxindex+1)),
                        'default_index':b[0xf48+index],'original_value_labels':actual,
                        'private_window_offset':0x19e+index,
                        'private_address_current_layout':0x06003d00+0x19e+index,
                        'derived_game_address':dest,'derived_game_width':width,
                        'numeric_table':tables.get(index),
                        'test_overlay_label_epr_offset':labeloff,
                        'test_overlay_label_runtime_address':TEST_RUNTIME_BASE+labeloff-TEST_EPR_BASE,
                        'test_overlay_value_table_epr_offset':tableoff})
    check('service menu accepts first three indices 0..3',b[0xe0c52:0xe0c5c]==bytes.fromhex('e30362a0622c32378b1e'))
    check('service menu accepts next three indices 0..2',b[0xe0c68:0xe0c72]==bytes.fromhex('63a0e202633c33278b13'))
    check('service menu writes through slot630',u32(literal(0xe0c78))==0x06000630 and b[0xe0c7a:0xe0c80]==bytes.fromhex('6232420b64b3'))
    check('normal period timer reads cfg1-derived word',u32(literal(0xec9e))==0x06076522 and b[0xeca2:0xeca6]==bytes.fromhex('63112431'))
    check('two-player test uses selected-player mask 3',u32(literal(0xeca0))==0x06097148 and b[0xeca6:0xecae]==bytes.fromhex('6021600d88038b08'))
    check('two-player addition uses cfg2-derived word',u32(literal(0xecae))==0x06076524 and b[0xecb0:0xecba]==bytes.fromhex('63016041303ca0032401'))
    check('overtime uses cfg4-derived word',u32(literal(0xecba))==0x06076528 and b[0xecbc:0xecc0]==bytes.fromhex('61312411'))
    check('current period timer address',u32(literal(0xec94))==0x0607654e)
    check('period state selects ordinary vs overtime',u32(literal(0xec96))==0x06076548 and b[0xec98:0xec9e]==bytes.fromhex('610021188b0d'))
    check('timecount feeds subcounter reload',u32(literal(0x3db2c))==0x06076526 and u32(literal(0x3db2e))==0x060708f2)
    check('subcounter decrement and reload before timer decrement',b[0x3db4c:0x3db62]==bytes.fromhex('61e171ff2e1163e14315892563d12e31624172ff2421'))
    for pc in [0x3ea5c,0x3f7ac]:check(f'difficulty consumer {pc+MAIN_BASE:08x}',u32(literal(pc))==0x06076520)
    for pc in [0xd1aa,0xd210]:check(f'V-goal gate {pc+MAIN_BASE:08x}',u32(literal(pc))==0x06076528)
    for pc in [0xd1ac,0xd2b4,0xd404,0xd444]:check(f'penalty consumer {pc+MAIN_BASE:08x}',u32(literal(pc))==0x0607652a)
    check('five-kick opening gate uses enum2',b[0xd406:0xd40e]==bytes.fromhex('6030600c88028b05'))
    check('sudden death followup uses enum1',b[0xd446:0xd44e]==bytes.fromhex('6030600c88018b07'))
    program_verification=None
    if args.program:
        p=args.program.read_bytes()
        check('prepared main config code is unchanged',p[0x506a-0x4000:0x50f8-0x4000]==b[0x506a:0x50f8])
        check('prepared config slot relocated',p[0x5168-0x4000:0x516c-0x4000]==bytes.fromhex('06003d34'))
        check('prepared system config reference relocated',p[0x5198-0x4000:0x519c-0x4000]==bytes.fromhex('06003e98'))
        program_verification={'path':str(args.program),'sha256':hashlib.sha256(p).hexdigest(),'bytes':len(p)}
    source_files={}
    for name in ['native_cd_r03/original_boot/input/twc_native_input.c','native_cd_r03/original_boot/services/twc_stv_config.s','native_cd_r03/original_boot/backup/twc_native_backup.c','native_cd_r03/original_boot/kernel.c']:
        source_files[name]=hashlib.sha256((args.repo/name).read_bytes()).hexdigest()
    report={'schema':1,'passed':True,'scope':'Static EPR/source contract only; no hardware, emulator, game-menu or persistent-save execution',
            'epr':{'path':str(epr_path),'bytes':len(b),'sha256':EPR_SHA},'program':program_verification,
            'source_files':source_files,'checks':checks,'check_count':len(checks),
            'default_config_hex':b[0xf48:0xf50].hex(),'config_slot0_private_offset':0x19e,'config_bytes':8,
            'options':options,'unused_or_preserved':[
                {'index':6,'meaning':'Hidden World Cup/World Soccer title selector','default':0,'valid_indices':[0,1],'derived_game_address':0x0607652b},
                {'index':7,'meaning':'Not consumed by main apply routine; preserve existing byte','default':0}],
            'apply':{'runtime_function':0x0600506a,'raw_offset':0x506a,'code_bytes':0x50f8-0x506a,
                     'code_sha256':hashlib.sha256(b[0x506a:0x50f8]).hexdigest(),
                     'startup_call_raw_offset':0x408e,'startup_call_expected_hex':'b7ec0009',
                     'entry_expected_hex':b[0x506a:0x507a].hex(),'return_expected_hex':b[0x50f0:0x50f8].hex(),
                     'required_existing_literal_relocations':[{'raw_offset':0x5168,'old':'06000634','prepared':'06003d34'},{'raw_offset':0x5198,'old':'06000798','prepared':'06003e98'}],
                     'new_patch_required_for_option_values':False,
                     'integration':'Update validated desired bytes at private window+19e; call main 0600506a synchronously from Options exit before New Game; do not call test-overlay code or slot630.'},
            'recommended_requested_rows':{'Difficulty':0,'Play Time':1,'Extra Time / V-Goal':4,'Penalty Shootout':5},
            'time_semantics':{'regular_period':'W0607654e = derived cfg1, plus derived cfg2 when W06097148==3 and B06076548==0',
                              'extra_period':'W0607654e = derived cfg4 when B06076548!=0',
                              'clock_quantum':'Derived cfg3 reloads W060708f2; countdown updates decrement period timer once per quantum when original active-state predicates permit. 60 updates per timer unit at default; labels describe nominal seconds, not a measured wall-clock duration.'},
            'persistence':'Current native backup and private config are volatile and initialized on every boot; Saturn persistence must be added separately. Original menu uses ST-V slot630, currently an explicit trap.',
            'test_overlay':{'epr_origin':0xe0000,'linked_runtime_origin':0x06004000,'game_assignments_runtime_function':0x06004a04,'game_assignments_epr_offset':0xe0a04,'warning':'Same runtime origin as main game; not a callable submenu while main program is resident. Its SGL/render/task globals and service write slot differ.'}}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':True,'checks':len(checks),'output':str(args.output),'defaults':report['default_config_hex']}))

if __name__=='__main__':main()
