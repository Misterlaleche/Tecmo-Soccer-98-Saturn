#!/usr/bin/env python3
"""Recover the known V ISO by changing only ISO9660 dates in memory.

No candidate image is written unless its complete SHA-256 equals the target.
The original ISO and all existing output/receipt files are never overwritten.
"""
from pathlib import Path
from datetime import datetime, timedelta, timezone
from collections import Counter
import argparse
import hashlib
import json
import os
import re
import struct
import sys

TARGET = '9935ff0386cd4dc37399401cde390e14c47ed5e128989b46e9b32c4cb89d3a21'
BLOCK = 2048
UTC = timezone.utc


def sha(data):
    return hashlib.sha256(data).hexdigest()


def both(data, offset, size):
    left = int.from_bytes(data[offset:offset+size], 'little')
    right = int.from_bytes(data[offset+size:offset+2*size], 'big')
    if left != right:
        raise ValueError(f'ISO endian fields disagree at {offset}')
    return left


def inspect_iso(data):
    if len(data) < 18*BLOCK or len(data) % BLOCK:
        raise ValueError('Expected complete 2048-byte ISO sectors')
    pvd = None
    descriptors = []
    for sector in range(16, min(len(data)//BLOCK, 256)):
        offset = sector*BLOCK
        typ = data[offset]
        if data[offset+1:offset+7] != b'CD001\x01':
            raise ValueError(f'Invalid ISO descriptor at sector {sector}')
        descriptors.append({'sector': sector, 'type': typ})
        if typ == 1:
            if pvd is not None:
                raise ValueError('Multiple primary descriptors are unsupported')
            pvd = offset
        elif typ == 255:
            break
        else:
            raise ValueError(f'Unexpected descriptor type {typ}; this tool expects the recorded primary-only recipe')
    else:
        raise ValueError('No volume descriptor terminator')
    if pvd is None or both(data, pvd+128, 2) != BLOCK:
        raise ValueError('Missing PVD or unsupported logical block size')
    volume_blocks = both(data, pvd+80, 4)
    if volume_blocks*BLOCK > len(data):
        raise ValueError('Volume exceeds ISO image')
    fields, directories, file_spans = [], [], []
    seen_fields = set()
    date_counts = Counter()

    def add_date(offset, length, kind, label):
        if offset in seen_fields:
            return
        raw = data[offset:offset+length]
        if length == 7:
            datetime(1900+raw[0], *raw[1:6])
            zone = struct.unpack('b', raw[6:7])[0]
            if not -48 <= zone <= 52:
                raise ValueError('Invalid directory timezone')
            date_counts[raw.hex()] += 1
        else:
            if not raw[:16].isdigit():
                raise ValueError('Invalid volume timestamp')
            datetime.strptime(raw[:14].decode('ascii'), '%Y%m%d%H%M%S')
        fields.append({'offset': offset, 'length': length, 'kind': kind, 'label': label, 'original_hex': raw.hex()})
        seen_fields.add(offset)

    def record(offset, limit, label):
        if offset >= limit:
            raise ValueError('Directory record outside its extent')
        length = data[offset]
        if length < 34 or offset+length > limit or offset % BLOCK + length > BLOCK:
            raise ValueError(f'Invalid directory record at {offset}')
        name_length = data[offset+32]
        if not name_length or 33+name_length > length:
            raise ValueError('Invalid file identifier')
        extent = both(data, offset+2, 4)
        size = both(data, offset+10, 4)
        if both(data, offset+28, 2) != 1:
            raise ValueError('Multivolume record unsupported')
        if data[offset+26] or data[offset+27]:
            raise ValueError('Interleaved directory/file unsupported')
        start = (extent + data[offset+1])*BLOCK
        if start+size > volume_blocks*BLOCK:
            raise ValueError(f'Extent outside volume: {label}')
        name = data[offset+33:offset+33+name_length]
        directory = bool(data[offset+25] & 2)
        add_date(offset+18, 7, 'directory_record', label)
        if size and not directory:
            file_spans.append((start, start+size))
        return length, start, size, directory, name

    for offset, label in [(813, 'creation'), (830, 'modification'), (864, 'effective')]:
        add_date(pvd+offset, 17, 'volume_descriptor', label)
    _, root_start, root_size, is_directory, _ = record(pvd+156, pvd+BLOCK, 'PVD root')
    if not is_directory:
        raise ValueError('PVD root is not a directory')
    queue = [(root_start, root_size, '/')]
    visited = set()
    record_count = 0
    while queue:
        start, size, path = queue.pop(0)
        if (start, size) in visited:
            continue
        if not size or size % BLOCK or len(visited) > 10000:
            raise ValueError('Invalid directory size/count')
        visited.add((start, size))
        pos, stop, count = start, start+size, 0
        while pos < stop:
            if data[pos] == 0:
                pos = (pos//BLOCK+1)*BLOCK
                continue
            length, child_start, child_size, directory, name = record(pos, stop, path)
            count += 1
            if directory and name not in [b'\x00', b'\x01']:
                queue.append((child_start, child_size, path+name.decode('ascii', 'backslashreplace')+'/'))
            pos += length
        directories.append({'path': path, 'lba': start//BLOCK, 'bytes': size, 'records': count})
        record_count += count
    for field in fields:
        a, b = field['offset'], field['offset']+field['length']
        if any(a < end and begin < b for begin, end in file_spans):
            raise ValueError('A date overlaps file payload bytes')
    return {'image_bytes': len(data), 'image_sha256': sha(data), 'volume_blocks': volume_blocks,
            'trailing_sectors': len(data)//BLOCK-volume_blocks, 'descriptors': descriptors,
            'directories': directories, 'directory_records': record_count,
            'directory_date_counts': dict(date_counts), 'date_fields': fields,
            'expiration_hex_preserved': data[pvd+847:pvd+864].hex(),
            'search_model': 'Uniform creation/modification/effective and all reachable directory dates; cents=00, timezone=+4 quarter-hours'}


def patch_dates(data, layout, when):
    local = when.astimezone(UTC) + timedelta(hours=1)
    seven = bytes([local.year-1900, local.month, local.day, local.hour, local.minute, local.second, 4])
    seventeen = local.strftime('%Y%m%d%H%M%S').encode('ascii') + b'00\x04'
    changed = bytearray(data)
    for field in layout['date_fields']:
        offset, length = field['offset'], field['length']
        changed[offset:offset+length] = seven if length == 7 else seventeen
    return bytes(changed)


def candidate_dates(window='minute'):
    end = datetime(2026,11,30,13,25,23,tzinfo=UTC)
    starts = {'priority': datetime(2026,11,30,13,25,12,tzinfo=UTC),
              'minute': end-timedelta(minutes=1),
              'full': datetime(2026,11,30,13,19,2,tzinfo=UTC)}
    dates = [end-timedelta(seconds=6), end-timedelta(seconds=5)]
    ranges = [(starts['priority'], end)]
    if window in ['minute', 'full']:
        ranges.append((starts['minute'], end))
    if window == 'full':
        ranges.append((starts['full'], end))
    seen = set(dates)
    for begin, finish in ranges:
        while begin <= finish:
            if begin not in seen:
                dates.append(begin); seen.add(begin)
            begin += timedelta(seconds=1)
    return dates


def recover(source, output, receipt, target, dates):
    source, output, receipt = [Path(x).resolve() for x in [source, output, receipt]]
    if not re.fullmatch('[0-9a-f]{64}', target):
        raise ValueError('Target must be a lowercase SHA-256')
    if len({source, output, receipt}) != 3:
        raise ValueError('Input, output and receipt must be distinct paths')
    for path in [output, receipt]:
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)
    data = source.read_bytes()
    layout = inspect_iso(data)
    attempts = []
    for when in dates:
        candidate = patch_dates(data, layout, when)
        digest = sha(candidate)
        stamp = when.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        attempts.append({'utc': stamp, 'iso_sha256': digest})
        if digest != target:
            continue
        if sha(source.read_bytes()) != layout['image_sha256']:
            raise ValueError('Source changed during search; refusing to publish')
        allowed = {i for f in layout['date_fields'] for i in range(f['offset'],f['offset']+f['length'])}
        changed = [i for i,(a,b) in enumerate(zip(data,candidate)) if a != b]
        if not all(i in allowed for i in changed):
            raise ValueError('Unexpected change outside ISO date fields')
        report = {'schema':1, 'status':'recovered', 'source':str(source), 'source_sha256':layout['image_sha256'],
                  'output':str(output), 'output_sha256':digest, 'target_sha256':target,
                  'candidate_utc':stamp, 'timezone_quarter_hours':4, 'centiseconds':0,
                  'input_unchanged':True, 'only_allowed_date_bytes_changed':True,
                  'changed_bytes':len(changed), 'inspection':layout, 'attempts':attempts,
                  'changes':[dict(f, new_hex=candidate[f['offset']:f['offset']+f['length']].hex()) for f in layout['date_fields']
                             if data[f['offset']:f['offset']+f['length']] != candidate[f['offset']:f['offset']+f['length']]]}
        output.parent.mkdir(parents=True, exist_ok=True)
        receipt.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive creation prevents overwriting either existing artifact.
        with output.open('xb') as f:
            f.write(candidate)
            f.flush(); os.fsync(f.fileno())
        with receipt.open('x') as f:
            json.dump(report,f,indent=2); f.write('\n')
        return report
    return {'schema':1, 'status':'not_found', 'source_sha256':layout['image_sha256'],
            'target_sha256':target, 'attempts':attempts, 'inspection':layout,
            'outputs_written':False, 'note':'Uniform dates only; a historical second-boundary split is not tested.'}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--iso',type=Path,required=True)
    ap.add_argument('--output',type=Path)
    ap.add_argument('--receipt',type=Path)
    ap.add_argument('--target-sha256',default=TARGET)
    ap.add_argument('--window',choices=['priority','minute','full'],default='minute')
    ap.add_argument('--inspect-only',action='store_true')
    args=ap.parse_args()
    if args.inspect_only:
        report=inspect_iso(args.iso.read_bytes())
    else:
        if not args.output or not args.receipt:
            ap.error('--output and --receipt are required for search')
        report=recover(args.iso,args.output,args.receipt,args.target_sha256,candidate_dates(args.window))
    print(json.dumps(report,indent=2))
    if report.get('status') == 'not_found':
        return 2
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError) as error:
        print(f'ERROR: {error}',file=sys.stderr)
        raise SystemExit(1)
