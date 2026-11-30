#!/usr/bin/env python3
"""Fresh P2 join from this profile's P1 match, using the audited v9.3 runner."""
import argparse
import importlib.util
import json
from pathlib import Path

REPO = Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
WORK = Path('/tmp/tecmo-v94-runs')
SOURCE = REPO / 'docs/evidence/console_v9_3_20261130/capture_extra_routes.py'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tag', choices=('cd', 'saroo'))
    parser.add_argument('--preflight-only', action='store_true')
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('extra_routes', SOURCE)
    extra = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(extra)
    extra.WORK = WORK
    diag = REPO / 'native_cd_r03/original_boot/diagnostics'
    extra.CHAIN = extra.load_module('chain', diag/'final_review/verify_chain.py')
    extra.CONTROLS = extra.load_module('controls', diag/'verify_console_controls.py')
    build = WORK/f'build_{args.tag}_raw'
    route = extra.CaptureRoutes(args.tag, 'p2', build)
    current = WORK/f'{args.tag}_match_ready'
    before, _ = route.audit(current)
    extra.expect(extra.is_match(before, 1), 'P2 join requires the native P1 match')
    if args.preflight_only:
        print(json.dumps({'preflight': 'pass', 'bin_sha256': route.freeze['bin_sha256']}))
        return
    report_path = WORK/f'{args.tag}_extra_p2_review.json'
    extra.require(not report_path.exists(), 'Refusing to overwrite an existing P2 receipt')
    route.execute()
    extra.write_new(report_path, route.report)
    print(json.dumps({'status': route.report['status'], 'output': str(report_path)}))
    if route.report['status'] != 'pass':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
