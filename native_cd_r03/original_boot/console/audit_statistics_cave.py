"""Prove the retired credit-statistics entry is unreachable before reuse.

This reservation ends before the next live function and its shared literals.
No size, alias or reference exception is inferred from an empty memory image.
"""
from pathlib import Path
import hashlib
import json
import struct

HERE=Path(__file__).resolve().parent
SOURCE_SHA='01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c'
START,END,PROGRAM_START,PROGRAM_END=0x6c64,0x6d1a,0x4000,0xfc000
NOP=bytes.fromhex('000900090009')
GUARDS=((0x582a,6),(0x5a48,4),(0x6a2c,2),(0x6af0,4),(0x6b9c,2),
        (0x6c2c,56),(0x6c64,182),(0x6d1a,130),(0x4000,88))


def sha(data): return hashlib.sha256(data).hexdigest()


def references(epr):
    instructions=[];pointers=[]
    for at in range(0x4000,0x764d0,2):
        op=struct.unpack_from('>H',epr,at)[0];kind=None;target=None
        if op>>12==13: kind,target='MOV.L_PC',((at+4)&~3)+4*(op&255)
        elif op>>12==9: kind,target='MOV.W_PC',at+4+2*(op&255)
        elif op>>8==0xc7: kind,target='MOVA',((at+4)&~3)+4*(op&255)
        elif op>>12 in (10,11):
            displacement=op&4095
            if displacement&2048: displacement-=4096
            kind,target=('BRA' if op>>12==10 else 'BSR'),at+4+2*displacement
        elif op>>8 in (0x89,0x8b,0x8d,0x8f):
            displacement=op&255
            if displacement&128: displacement-=256
            kind,target='COND',at+4+2*displacement
        if target is not None and START<=target<END:
            instructions.append(dict(raw_offset=at,opcode=op,kind=kind,target_raw=target))
    for at in range(0,len(epr)-3,2):
        value=struct.unpack_from('>I',epr,at)[0]
        target=(value&0x1fffffff)-0x06000000
        if value>>29<=1 and START<=target<END:
            pointers.append(dict(raw_offset=at,value=value,target_raw=target))
    return instructions,pointers


def audit_statistics_cave(epr,contract=None):
    if len(epr)!=0x100000 or sha(epr)!=SOURCE_SHA:
        raise ValueError('Statistics cave requires the verified World Cup source')
    if contract is None:
        contract=json.loads((HERE/'contracts/statistics_cave.json').read_text())
    if (contract.get('source_epr_sha256')!=SOURCE_SHA
            or contract.get('raw_span')!=[START,END]
            or contract.get('required_prepared_nop')!={'raw_offset':0x582a,'bytes':6,'hex':NOP.hex()}):
        raise ValueError('Statistics cave reservation or NOP contract changed')
    if [(r['raw_offset'],r['bytes']) for r in contract['guards']]!=list(GUARDS):
        raise ValueError('Statistics cave guard contract incomplete')
    for row in contract['guards']:
        at,size=row['raw_offset'],row['bytes'];data=epr[at:at+size]
        if data.hex()!=row['expected_hex'] or sha(data)!=row['sha256']:
            raise ValueError('Statistics cave source preimage differs: '+row['name'])
    instructions,pointers=references(epr)
    if instructions!=contract['instruction_references'] or pointers!=contract['pointer_references']:
        raise ValueError('Statistics cave reference inventory changed')
    outside=[r for r in instructions if not START<=r['raw_offset']<END]
    if [r['raw_offset'] for r in outside]!=[0x6af2,0x6c56]:
        raise ValueError('Unclassified external instruction reference')
    for load,literal,value in ((0x6a2c,0x6af0,0x060792be),(0x6b9c,0x6c54,0x0600952e)):
        op=struct.unpack_from('>H',epr,load)[0]
        if (op>>12!=13 or ((load+4)&~3)+4*(op&255)!=literal
                or struct.unpack_from('>I',epr,literal)[0]!=value):
            raise ValueError('Preceding live literal classification differs')
    if [r['raw_offset'] for r in pointers]!=[0x5a48,918052,918384,918388,924064,926308]:
        raise ValueError('Statistics pointer inventory differs')
    if any(not 0xd8000<=r['raw_offset']<0xfc000 for r in pointers[1:]):
        raise ValueError('Statistics pointer survives in native table input')
    loads=[]
    for at in range(0x4000,0x764d0,2):
        op=struct.unpack_from('>H',epr,at)[0]
        if op>>12==13 and ((at+4)&~3)+4*(op&255)==0x5a48: loads.append(at)
    if loads!=[0x582a] or epr[0x582a:0x5830]!=bytes.fromhex('d387430b0009'):
        raise ValueError('Statistics entry has an additional live pointer caller')
    if epr[0x6c2c:0x6c30]!=bytes.fromhex('000b6ef6'):
        raise ValueError('Preceding function no longer returns before the cave')
    return dict(schema=1,passed=True,source_epr_sha256=SOURCE_SHA,
        raw_span=[START,END],address_span=[START+0x06000000,END+0x06000000],total_bytes=END-START,
        original_pointer_caller=0x582a,required_prepared_nop=contract['required_prepared_nop'],
        next_live_function=END,shared_literals_preserved=[0x6d6e,0x6d98],
        external_literal_halves_classified=[0x6af2,0x6c56],upper_clone_pointers_retired_by_BSS=5,
        guards_checked=len(GUARDS),
        scope='Exact original source/reference proof; installation also requires the prepared three-NOP callsite')


def validate_statistics_install(program,epr,replacement,contract=None,*,poll_address=None):
    """Read-only precondition check; the preparer owns patching and its log."""
    report=audit_statistics_cave(epr,contract)
    if len(program)!=PROGRAM_END-PROGRAM_START:
        raise ValueError('Statistics install needs the complete prepared PROGRAM span')
    def selected(lo,hi): return bytes(program[lo-PROGRAM_START:hi-PROGRAM_START])
    if selected(0x582a,0x5830)!=NOP:
        raise ValueError('Statistics caller must be NOP before installation')
    if not 0<len(replacement)<=END-START or len(replacement)&1:
        raise ValueError('Statistics replacement exceeds the182-byte even span')
    if selected(START,END)!=epr[START:END]:
        raise ValueError('Statistics body was already changed before installation')
    expected=bytearray(epr)
    if poll_address is not None:
        if poll_address&1 or not 0x06008e8c<=poll_address<0x06009480:
            raise ValueError('Statistics neighbor poll symbol outside the console reservation')
        struct.pack_into('>I',expected,0x6c50,poll_address)
    for lo,hi in ((0x5a48,0x5a4c),(0x6c2c,START),(END,0x6d9c)):
        if selected(lo,hi)!=expected[lo:hi]:
            raise ValueError('Statistics install changes a retained neighbor/literal')
    report.update(prepared_caller_disabled=True,retained_neighbors_unchanged=True,
                  retained_poll_pointer=poll_address or 0x06008a9e,
                  replacement_bytes=len(replacement),replacement_sha256=sha(replacement))
    return report
