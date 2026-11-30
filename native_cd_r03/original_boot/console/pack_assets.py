#!/usr/bin/env python3
"""Lossless backwards LZ for original CD assets; no extra target work buffer.

The prefix at the maximum encoded-size deficit stays raw. This proves that
expansion never overwrites unread input. The SH2 decoder independently checks
every token, source/destination range and overlap. The original FNV is verified
before the game can use the data. PROGRAM and console executable images are
never wrapped. Generated resources remain local, outside source control.
"""
from pathlib import Path
import argparse
import collections
import hashlib
import json
import struct

MAGIC=0x54575a31
MOTION_MAGIC=0x54575a32
FRAME_WORDS=57

# Only resources whose original importers stage in CPU work RAM. Audio,
# direct VRAM fonts/flags and all unaudited resources retain their exact bytes.
RAM_ASSETS={
    'TECMO.DAT','TITLE_W.BIN','TITLE_S.BIN','MSG_OUT.DAT','CEL_OUT.DAT',
    'TEXGM.DAT','MOTION.DAT','CUP_CEL.DAT','POL_CUP.DAT','MSG_VS.DAT',
    'CEL_VS.DAT','MSG_VIEW.DAT','CEL_VIEW.DAT','FIELD6.DAT','MSG_IN.DAT',
    'CEL_IN.DAT','TEXSTDM1.DAT','STDM1.DAT',
    *(f'{family}{i}.DAT' for family in ('TEXTM','TEXHM') for i in range(19)),
    *(f'TEXGK{i}.DAT' for i in range(3)), *(f'SORA{i}.DAT' for i in range(5)),
    *(f'BG_TM{i:02d}.BIN' for i in range(19))
}

def fnv(data):
    value=2166136261
    for byte in data: value=((value^byte)*16777619)&0xffffffff
    return value

def motion_filter(data, *, inverse):
    """The first two 114-byte frames seed each independently coded span."""
    if len(data) % 2:
        raise ValueError('MOTION prediction requires whole big-endian words')
    fmt = f'>{len(data)//2}H'
    words = list(struct.unpack(fmt, data))
    start = 2*FRAME_WORDS
    indices = range(start, len(words)) if inverse else range(len(words)-1, start-1, -1)
    for i in indices:
        prediction = 2*words[i-FRAME_WORDS] - words[i-start]
        words[i] = (words[i]+prediction if inverse else words[i]-prediction) & 0xffff
    return struct.pack(fmt, *words)


def pack(data, *, motion=False):
    """Greedy 64-KiB-window LZ on reversed bytes, max match130/literal128."""
    logical = data
    if motion:
        data = motion_filter(data, inverse=False)
    rev=data[::-1]; chains=collections.defaultdict(collections.deque)
    tokens=[]; lengths=[]; literal=bytearray(); pos=0
    def flush():
        if literal:
            tokens.append(bytes([len(literal)-1])+literal)
            lengths.append(len(literal)); literal.clear()
    while pos<len(rev):
        best=0; distance=0
        key=rev[pos:pos+3]
        if len(key)==3:
            q=chains[key]
            while q and pos-q[0]>65535: q.popleft()
            for prev in reversed(q):
                size=3
                while size<130 and pos+size<len(rev) and rev[prev+size]==rev[pos+size]: size+=1
                if size>best:
                    best=size; distance=pos-prev
                    if size==130: break
        take=best if best>=4 else 1
        if take>1:
            flush(); tokens.append(bytes([128+take-3,distance>>8,distance&255])); lengths.append(take)
        else:
            literal.append(rev[pos])
            if len(literal)==128: flush()
        for at in range(pos,pos+take):
            if at+3<=len(rev):
                q=chains[rev[at:at+3]]; q.append(at)
                if len(q)>32: q.popleft()
        pos+=take
    flush()
    # For each original-order prefix, decoded_bytes - encoded_bytes. Cut at
    # the minimum so every remaining prefix has a nonnegative expansion gap.
    gap=minimum=prefix=prefix_at_cut=cut=0
    for count,(token,size) in enumerate(zip(reversed(tokens),reversed(lengths)),1):
        gap+=size-len(token); prefix+=size
        if gap<minimum: minimum=gap; cut=count; prefix_at_cut=prefix
    body=data[:prefix_at_cut]+b''.join(tokens[:len(tokens)-cut])[::-1]
    if len(body)>=len(data): body=data; prefix_at_cut=len(data)
    expected=fnv(logical)
    if expected in (0,0xffffffff): raise ValueError('Reserved FNV: asset requires a format revision')
    packed=body+b'\0'*((-len(body))%4)+struct.pack('>5I',MOTION_MAGIC if motion else MAGIC,len(data),len(body),prefix_at_cut,expected)
    if unpack(packed)!=logical: raise ValueError('Encoder round-trip failed')
    return packed

def unpack(packed):
    if len(packed)<20 or len(packed)%4: raise ValueError('Bad container size')
    magic,raw,inside,prefix,expected=struct.unpack('>5I',packed[-20:])
    if magic == MOTION_MAGIC and raw % 2:
        raise ValueError('Odd MOTION logical length')
    if magic not in (MAGIC,MOTION_MAGIC) or inside>len(packed)-20 or not 0<=len(packed)-20-inside<=3 or prefix>inside or prefix>raw:
        raise ValueError('Bad footer')
    if any(packed[inside:-20]) or expected in (0,0xffffffff): raise ValueError('Bad padding/checksum')
    data=bytearray(max(raw,len(packed))); data[:len(packed)]=packed; out=raw
    while out>prefix:
        if inside<=prefix: raise ValueError('Missing control')
        inside-=1; control=data[inside]
        if control&128:
            count=(control&127)+3
            if inside-prefix<2: raise ValueError('Missing distance')
            inside-=1; distance=data[inside]<<8; inside-=1; distance|=data[inside]
            if not distance or distance>raw-out or count>out-prefix or out-count<inside:
                raise ValueError('Invalid match or input overlap')
            for _ in range(count): out-=1; data[out]=data[out+distance]
        else:
            count=control+1
            if count>inside-prefix or count>out-prefix or out<inside: raise ValueError('Invalid literal/input overlap')
            for _ in range(count): out-=1; inside-=1; data[out]=data[inside]
    if inside!=prefix: raise ValueError('Decoded token boundary mismatch')
    logical = bytes(data[:raw])
    if magic == MOTION_MAGIC:
        logical = motion_filter(logical, inverse=True)
    if fnv(logical)!=expected: raise ValueError('Decoded content mismatch')
    return logical

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cd-dir',type=Path,required=True)
    ap.add_argument('--assets',type=Path,default=Path(__file__).resolve().parents[2]/'assets/filesystem')
    ap.add_argument('--report',type=Path,required=True)
    ap.add_argument('--console-demo-loop',action='store_true')
    args=ap.parse_args(); rows=[]
    for source in sorted(args.assets.iterdir()):
        if not source.is_file() or source.suffix.upper() not in ('.DAT','.BIN','.SEQ'): continue
        target=args.cd_dir/source.name
        original=source.read_bytes()
        source_sha=hashlib.sha256(original).hexdigest()
        transformation=None
        if args.console_demo_loop and source.name == 'SE_05.SEQ':
            from seq_loop import transform_demo_seq
            original, transformation=transform_demo_seq(original)
        if not target.is_file() or target.read_bytes()!=original: raise ValueError('CD input differs from raw source: '+source.name)
        candidate=pack(original, motion=source.name == 'MOTION.DAT') if source.name in RAM_ASSETS else original
        encoded=source.name in RAM_ASSETS and len(candidate)<len(original)
        packed=candidate if encoded else original
        target.write_bytes(packed)
        rows.append({'name':source.name,'original_bytes':len(original),'stored_bytes':len(packed),
            'encoded':encoded,'encoding':packed[-20:-16].decode('ascii') if encoded else 'raw','iso_version':2 if encoded else 1,
            'original_sha256':hashlib.sha256(original).hexdigest(),'stored_sha256':hashlib.sha256(packed).hexdigest(),
            'original_fnv1a32':f'{fnv(original):08x}',
            'catalog_source_sha256':source_sha,
            'transformation':transformation['schema'] if transformation else None})
    if len(rows)!=234: raise ValueError(f'Expected234 assets, saw{len(rows)}')
    args.report.parent.mkdir(parents=True,exist_ok=True)
    result={'format':'TWZ1/TWZ2','assets':rows,'original_bytes':sum(x['original_bytes'] for x in rows),
            'stored_bytes':sum(x['stored_bytes'] for x in rows),'round_trip_verified':True,
            'encoded_count':sum(x['encoded'] for x in rows),
            'raw_assets_unchanged':not args.console_demo_loop,
            'unadapted_raw_assets_unchanged':True,
            'derived_raw_assets':['SE_05.SEQ'] if args.console_demo_loop else [],
            'no_container_larger_than_original':True,
            'executable_images_untouched':['PROGRAM.BIN','KERNEL.BIN','TRANSFER.BIN','CONSOLE.BIN']}
    args.report.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='assets'}))

if __name__=='__main__': main()
