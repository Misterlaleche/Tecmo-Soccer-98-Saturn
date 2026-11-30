"""Lightweight compact-package provenance fixture using real Git and ZIP."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

REPO = Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
sys.path.insert(0,str(REPO/'tools'))
import package_console_compact as subject

STAGES = ('cold','select','view','match')

def sha(data): return hashlib.sha256(data).hexdigest()

def write(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(data if isinstance(data,bytes) else json.dumps(data).encode())

def git(repo,*args):
    return subprocess.check_output(['git','-c','user.name=Release Test','-c','user.email=release@example.invalid',*args],cwd=repo)

class CompactBinding(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix='tecmo-v94-compact-bind-')
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name); self.repo=self.root/'repo'; self.repo.mkdir(); git(self.repo,'init','-q')
        self.freeze=self.root/'freeze';self.evidence=self.root/'evidence'
        self.target='CD_MODE'; self.binary=b'accepted frozen disc fixture\0'
        self.cue=b'REM Exact whitespace\r\nFILE "game.bin" BINARY\r\n  TRACK 01 MODE1/2352\r\n    INDEX 01 00:00:00\r\n'
        src=b'int core(void) { return 7; }\n';write(self.repo/'core.c',src);git(self.repo,'add','core.c');git(self.repo,'commit','-qm','fixture')
        header=(b'/* Generated: exact payload identities and disjoint runtime layout. */\n'
            b'#define TWC_PROGRAM_BYTES 4u\n#define TWC_PROGRAM_FNV 0x00000001u\n'
            b'#define TWC_KERNEL_BYTES 8u\n#define TWC_KERNEL_FNV 0x00000002u\n'
            b'#define TWC_TRANSITION_BYTES 12u\n#define TWC_TRANSITION_FNV 0x00000003u\n'
            b'#define TWC_KERNEL_END 0x06001234u\n')
        self.payload=dict(target=self.target,saroo_enabled=False,copied_bytes=4,program_fnv1a32='00000001',
            kernel_image_bytes=8,kernel_fnv1a32='00000002',transition_bytes=12,transition_fnv1a32='00000003',
            kernel_symbols={'_kernel_end':{'address':0x06001234}})
        for name,value in [('game.bin',self.binary),('game.cue',self.cue),('source_snapshot/core.c',src),
                           ('payload_manifest.json',self.payload),('payload_generated.h',header),
                           ('source_snapshot/native_cd_r03/original_boot/payload_generated.h',header)]: write(self.freeze/name,value)
        self.readme=self.root/'readme.md';write(self.readme,b'Fixture readme\r\n')
        runs=[dict(run=f'cd_{s}_video',status='pass',endpoint='native game',game_continuity_claimed=True,
                   video_sha256=sha(s.encode()),receipt_sha256=sha((s+' receipt').encode())) for s in STAGES]
        self.identity=dict(status='pass',runs=runs)
        self.runtime=dict(status='pass',tag='cd',physical_saturn_tested=False,pending={},failures={},required_runs=[r['run'] for r in runs])
        spans={'first_frame':4,'last_frame':7,'frames':4}
        self.visual={'profiles':{'cd':{'videos':{s:dict(profile='cd',stage=s,input_bin_sha256=sha(self.binary),input_bin_verified=True,
            mp4_sha256=r['video_sha256'],receipt_sha256=r['receipt_sha256'],decoded_frames=22,
            loader=[{'first_frame':1,'last_frame':3,'frames':3}] if s=='cold' else [],
            stripe_frames=[],target_interval=spans if s!='view' else None) for s,r in zip(STAGES,runs)}}}}
        self.accept=dict(target=self.target,bin_bytes=len(self.binary),passed=True,physical_saturn_tested=False,
                         bin_sha256=sha(self.binary),required_runs=[r['run'] for r in runs])
        self.refresh_freeze()

    def refresh_freeze(self):
        f=self.freeze
        write(f/'freeze_manifest.json',dict(target=self.target,static_passed=True,runtime_eligible=True,files=[
            dict(path=p.relative_to(f).as_posix(),sha256=sha(p.read_bytes()),bytes=p.stat().st_size)
            for p in f.rglob('*') if p.is_file() and p.name!='freeze_manifest.json']))
        self.identity['freeze']=dict(status='pass',bin_sha256=sha(self.binary),cue_sha256=sha((f/'game.cue').read_bytes()),
                     inventory_sha256=sha((f/'freeze_manifest.json').read_bytes()),manifest_sha256=sha((f/'payload_manifest.json').read_bytes()))
        self.runtime['freeze']=dict(self.identity['freeze'])

    def package(self,omit_evidence=None):
        e=self.evidence
        refs=[]
        for field,name,data in [('identity_audit','identity.json',self.identity),('runtime_audit','runtime_index.json',self.runtime),
                                ('visual_audit','visible_durations.json',self.visual)]:
            if field=='runtime_audit':
                self.runtime.setdefault('identity_audit',dict(self.accept['identity_audit']))
            write(e/name,data)
            ref=dict(path=name,sha256=sha((e/name).read_bytes()))
            self.accept[field]=ref; refs.append(ref)
        self.accept['evidence']=[r for r in refs if r['path']!=omit_evidence]
        accept=self.root/'acceptance.json';index=self.root/'evidence.json';output=self.root/'compact.zip'
        write(accept,self.accept);write(index,dict(root=str(e),files=refs))
        argv=['compact','--source-ref','HEAD','--freeze',str(self.freeze),'--acceptance',str(accept),
              '--evidence-index',str(index),'--readme',str(self.readme),'--target','CD_MODE','--output',str(output)]
        stdout=io.StringIO()
        with patch.object(sys,'argv',argv), patch.object(subject,'__file__',str(self.repo/'tools/package_console_compact.py')), contextlib.redirect_stdout(stdout): subject.main()
        return output,json.loads(stdout.getvalue())

    def test_exact_package_preserves_original_cue_bytes_except_filename(self):
        output,receipt=self.package()
        self.assertTrue(receipt['verified'])
        with zipfile.ZipFile(output) as package:
            self.assertEqual(set(package.namelist()),{'TecmoWorldCup98.bin','TecmoWorldCup98.cue','LEEME.md','MANIFEST.json'})
            self.assertEqual(package.read('TecmoWorldCup98.cue'),self.cue.replace(b'"game.bin"',b'"TecmoWorldCup98.bin"'))
            self.assertEqual(package.read('TecmoWorldCup98.bin'),self.binary)

    def test_identity_pass_does_not_override_runtime_failure(self):
        self.runtime['status']='fail'
        with self.assertRaisesRegex(ValueError,'Runtime'):
            self.package()

    def test_runtime_audit_for_another_freeze_is_rejected(self):
        self.runtime['freeze']['inventory_sha256']='a'*64
        with self.assertRaisesRegex(ValueError,'Runtime'):
            self.package()

    def test_acceptance_wrong_target_is_rejected(self):
        self.accept['target']='SAROO'
        with self.assertRaisesRegex(ValueError,'Acceptance'):
            self.package()

    def test_acceptance_wrong_bin_size_is_rejected(self):
        self.accept['bin_bytes']+=1
        with self.assertRaisesRegex(ValueError,'Acceptance'):
            self.package()

    def test_wrong_profile_visual_run_is_rejected(self):
        self.visual['profiles']['cd']['videos']['match']['profile']='saroo'
        with self.assertRaisesRegex(ValueError,'Visual'):
            self.package()

    def test_stale_visual_receipt_is_rejected_even_when_bin_matches(self):
        self.visual['profiles']['cd']['videos']['select']['receipt_sha256']='a'*64
        with self.assertRaisesRegex(ValueError,'Visual.*accepted video'):
            self.package()

    def test_visual_window_must_be_within_reviewed_clip(self):
        self.visual['profiles']['cd']['videos']['match']['target_interval']={
            'first_frame':20,'last_frame':23,'frames':4}
        with self.assertRaisesRegex(ValueError,'Visual.*reviewed timing window'):
            self.package()

    def test_visual_audit_must_be_named_in_acceptance_evidence(self):
        with self.assertRaisesRegex(ValueError,'visual_audit'):
            self.package(omit_evidence='visible_durations.json')

    def test_validly_indexed_cue_cannot_select_another_track_format(self):
        write(self.freeze/'game.cue',self.cue.replace(b'MODE1/2352',b'MODE1/2048')); self.refresh_freeze()
        with self.assertRaisesRegex(ValueError,'CUE'):
            self.package()

    def test_consumed_cue_bytes_must_match_earlier_inventory_check(self):
        original_read=Path.read_bytes
        def changed_cue(path):
            data=original_read(path)
            return data.replace(b'Exact',b'Other') if path==self.freeze/'game.cue' else data
        with patch.object(Path,'read_bytes',changed_cue), self.assertRaisesRegex(ValueError,'CUE bytes changed'):
            self.package()

if __name__=='__main__': unittest.main()
