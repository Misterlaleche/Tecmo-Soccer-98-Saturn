#!/usr/bin/env python3
"""Freeze a completed build; never replace a previous evidence directory."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import shutil
import subprocess


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo',type=Path,required=True)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--label',required=True)
    parser.add_argument('--rejected',default='')
    args=parser.parse_args();repo=args.repo.resolve();project=repo/'native_cd_r03/original_boot'
    out=args.work.resolve()/args.label
    if out.exists():raise ValueError('Refusing to replace an existing freeze: '+str(out))
    build=json.loads((project/'build_report.json').read_text())
    if build.get('completed') is not True:raise ValueError('Build did not complete')
    verification=json.loads((project/'disc_verification.json').read_text())
    payload=json.loads((project/'payload_manifest.json').read_text())
    if not verification['passed'] or not all(verification['checks'].values()) or build['kernel_only'] or build['diagnostics']:
        raise ValueError('Build/static verification is incomplete')
    artifacts={'game.bin','game.cue','game.iso','game.iso.meta.json','game.elf','game.raw','game.ip.bin',
               'payload_manifest.json','payload_generated.h','build_report.json','build.log','disc_verification.json'}
    sources=set()
    for command in build['commands']:
        for arg in command:
            p=Path(arg)
            if (p.is_absolute() and p.is_file() and p.is_relative_to(repo) and '/sdk/' not in str(p)
                    and p.suffix.lower() in ('.c','.h','.s','.ld','.py') and not p.is_relative_to(project/'build')):
                sources.add(p)
        if '-o' in command:
            p=Path(command[command.index('-o')+1])
            if p.is_relative_to(project/'build') and p.is_file():artifacts.add(str(p.relative_to(project)))
    for row in build['artifacts']:
        p=project/row['name']
        if p.stat().st_size!=row['bytes'] or sha(p)!=row['sha256']:raise ValueError('Build output changed: '+str(p))
        artifacts.add(row['name'])
    for name in ('kernel.map','console_overlay.map','console_generated.h','start_edges_generated.s','start_edges_combined.s'):
        p=project/'build'/name
        if p.exists():artifacts.add(str(p.relative_to(project)))
    artifacts.update('cd/'+n for n in ('PROGRAM.BIN','KERNEL.BIN','TRANSFER.BIN','CONSOLE.BIN'))
    for name in ('main.c','kernel.c','build_original.py','prepare_payload.py','makefile','console/kernel_console.ld',
                 'console/overlay.ld','start_edges/twc_start_edges_tail.s','adapters/adapter_contract.json',
                 'console/build_overlay.py','console/prepare_console.py','console/audit_runtime_memory.py','console/audit_fs_caves.py'):
        sources.add(project/name)
    for name in ('audit_statistics_cave.py','audit_aux_caves.py','audit_selector_memory.py','audit_audio_reuse.py','seq_loop.py'):
        sources.add(project/'console'/name)
    for p in project.rglob('*.h'):
        if p.relative_to(project).parts[0] not in {'build','cd','prototypes','snapshots'}:sources.add(p)
    sources.update((project/'console/contracts').glob('*.json'))
    for name in ('cd_environment/bin/mkisofs','cd_environment/build_project.py','cd_environment/audit_disc.py',
                 'native_cd_r03/tools/verify_disc.py','requirements.txt'):
        sources.add(repo/name)
    out.mkdir()
    for name in sorted(artifacts):
        p=project/name;q=out/name;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
    for p in sorted(sources):
        q=out/'source_snapshot'/p.relative_to(repo);q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
    (out/'README.txt').write_text(args.label+'\n'+('REJECTED: '+args.rejected+'\n' if args.rejected else '')+
        'SH2 compile, guarded payload and ISO/BIN static verification passed.\n'
        'No emulator or physical Saturn execution claimed by this freeze.\n'
        'Compiled project sources/headers/contracts retained in source_snapshot. SDK/BIOS/chips excluded.\n')
    files=[{'path':p.relative_to(out).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)}
           for p in sorted(out.rglob('*')) if p.is_file()]
    manifest={'schema':1,'label':args.label,'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'freezer_sha256':sha(Path(__file__)),
              'static_passed':True,'runtime_eligible':not bool(args.rejected),'rejection':args.rejected or None,
              'emulator_run':False,'physical_saturn_run':False,
              'console_cd_compression':build['console_cd_compression_enabled'],
              'boot_jolz':build.get('console_boot_jolz_enabled',False),
              'kit_cache':build.get('console_kit_cache_enabled',False),
              'audio_reuse':build.get('console_audio_reuse_enabled',False),
              'target':build.get('target','CD_MODE'),
              'saroo_enabled':build.get('saroo_enabled',False),
              'local_git_base':subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip(),
              'kernel_end':payload['kernel_symbols']['_kernel_end']['address'],
              'runtime_end':payload['kernel_symbols']['_console_runtime_end']['address'],'files':files}
    (out/'freeze_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    for row in files:
        p=out/row['path']
        if p.stat().st_size!=row['bytes'] or sha(p)!=row['sha256']:raise ValueError('Freeze copy differs: '+str(p))
    print(json.dumps({'directory':str(out),'files':len(files),'runtime_eligible':manifest['runtime_eligible'],
                      'bin':next(r for r in files if r['path']=='game.bin')},indent=2))


if __name__=='__main__':main()
