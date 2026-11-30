#!/usr/bin/env python3
"""Summarize read-only native-frame observations; never use host duration as game time.

The exact frozen build/state/SDL chain is verified separately by final_review.
Measurements locate first observed input edges and original suspended-task waits.
Asynchronous snapshots bracket transitions and may miss a one-frame boundary.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

RATE = 60000 / 1001
A_EDGE = 0x04000000
SELECT_WAIT = (0x060085e6, 0x060c77a8, 0x06051bb8)
VIEW_WAIT = (0x060086f4, 0x060c77bc, 0x06008892)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wait_matches(row, expected):
    task = row['tasks'][2]
    return ((task['status'] >> 16) == 0x80 and
            (task['entry'], task['sp'], task.get('frame', [None])[0]) == expected)


def summarize(work, prefix, stage):
    name = prefix + '_' + stage
    path = work / (name + '_live.jsonl')
    meta_path = work / (name + '_live_meta.json')
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    meta = json.loads(meta_path.read_text())
    if not meta['observer_success'] or meta['log_sha256'] != sha(path):
        raise ValueError('Unverified or changed observation: ' + name)
    if any(a['frames'] > b['frames'] for a, b in zip(rows, rows[1:])):
        raise ValueError('Native frame counter went backwards: ' + name)
    result = dict(run=name, log_sha256=sha(path), meta_sha256=sha(meta_path),
                  rows=len(rows), native_frame_range=[rows[0]['frames'], rows[-1]['frames']])
    if stage in ('select', 'confirm'):
        expected = SELECT_WAIT if stage == 'select' else VIEW_WAIT
        edge = next((i for i, r in enumerate(rows) if r['game_pressed'] & A_EDGE), None)
        if edge is None:
            raise ValueError('A edge missing: ' + name)
        ready = next((i for i in range(edge + 1, len(rows)) if wait_matches(rows[i], expected)), None)
        if ready is None:
            raise ValueError('Original ready task frame missing: ' + name)
        start, end = rows[edge]['frames'], rows[ready]['frames']
        before_edge = rows[max(0, edge - 1)]['frames']
        before_ready = rows[ready - 1]['frames']
        result['input_to_ready'] = dict(
            edge_frame=start, ready_frame=end, observed_frames=end - start,
            seconds=(end - start) / RATE,
            observation_brackets=dict(edge=[before_edge, start], ready=[before_ready, end]),
            task_wait=dict(entry=hex(expected[0]), stack=hex(expected[1]), return_pc=hex(expected[2])),
            physical_read_bytes=rows[ready]['cd']['bytes_copied'] - rows[edge]['cd']['bytes_copied'])
    groups = []
    for index, row in enumerate(rows):
        if not groups or groups[-1]['sequence'] != row['sequence']:
            groups.append(dict(sequence=row['sequence'], first=index, last=index))
        else:
            groups[-1]['last'] = index
    reads = []
    observed_requests = []
    for group in groups[1:]:
        subset = rows[group['first']:group['last'] + 1]
        names = Counter(r['file']['name'] for r in subset)
        observed_requests.append(dict(sequence=group['sequence'],
            most_observed_name=names.most_common(1)[0][0],
            first_observed_frame=subset[0]['frames'], last_observed_frame=subset[-1]['frames']))
        pending = next((r for r in subset if r['phase'] == 4), None)
        done = next((r for r in subset if r['phase'] == 5 and r['file']['result'] == 0), None)
        if done is None:
            continue
        before = rows[group['first'] - 1]
        reads.append(dict(sequence=group['sequence'], name=done['file']['name'],
            caller=hex(done['file']['caller']), destination=hex(done['file']['destination']),
            logical_bytes=done['file']['bytes'], lba=done['file']['lba'], fnv=hex(done['file']['fnv']),
            pending_observed=pending is not None,
            request_frame=pending['frames'] if pending else None, complete_frame=done['frames'],
            observed_frames=done['frames'] - pending['frames'] if pending else None,
            physical_read_calls=done['cd']['read_calls'] - before['cd']['read_calls'],
            physical_read_bytes=done['cd']['bytes_copied'] - before['cd']['bytes_copied']))
    result['reads'] = reads
    result['observed_requests'] = observed_requests
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--prefix', action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = dict(schema=1, frames_per_second=RATE,
        timing_scope='Native frames at 60000/1001 Hz in Mednafen; asynchronous observations, not hardware timings',
        limits=['Input events and immutable BIN/state chains are reviewed separately.',
                'First observed boundaries can differ by one frame; sub-frame precision is not claimed.',
                'A kit cache hit requires LBA=0 and zero additional CD calls/bytes.',
                'Read details include only requests with an observed completed phase; request names also retain shorter unsampled completions.',
                'The raw and compressed runs may choose different CPU opponents; compare their observed request names before attributing whole-transition differences.',
                'The raw comparison already uses the shortened VS wait; it does not measure the earlier VS change.'],
        runs=[summarize(args.work, prefix, stage) for prefix in args.prefix for stage in ('select', 'hover', 'confirm')])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'report': str(args.output), 'runs': len(report['runs'])}))


if __name__ == '__main__':
    main()
