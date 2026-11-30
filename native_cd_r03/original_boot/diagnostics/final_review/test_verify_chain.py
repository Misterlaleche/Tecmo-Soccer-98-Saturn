"""Synthetic negative controls for the independent evidence auditor.

These fixtures test the verifier; they are never Saturn execution evidence.
"""
from pathlib import Path
import copy
import gzip
import json
import struct
import tempfile
import unittest

import verify_chain as v


def write_json(path,data): path.write_text(json.dumps(data))


def state_file(path,high,low):
    def field(name,data):
        encoded=name.encode();return bytes([len(encoded)])+encoded+struct.pack('<I',len(data))+data
    def section(name,data): return name.encode().ljust(32,b'\0')+struct.pack('<I',len(data))+data
    def serial(data):
        raw=bytearray(len(data));raw[0::2]=data[1::2];raw[1::2]=data[0::2];return raw
    body=section('MAIN',field('WorkRAMH',serial(high))+field('WorkRAML',serial(low)))
    body+=section('SH2-M',field('PC',struct.pack('<I',0x06004000)))
    data=bytearray(32)+body;data[:8]=b'MDFNSVST';struct.pack_into('<I',data,20,len(data))
    path.write_bytes(gzip.compress(data,mtime=0))


class ChainBehavior(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.work=Path(self.temp.name);self.build=self.work/'build_h';self.build.mkdir()
        self.original_bios=v.BIOS_SHA;self.addCleanup(setattr,v,'BIOS_SHA',self.original_bios)
        self.bios=self.work/'bios.bin';self.bios.write_bytes(b'synthetic BIOS boundary')
        v.BIOS_SHA=v.digest(self.bios)
        self.symbols={
            '_kernel_end':{'address':0x06003d00,'bytes':0},
            '_console_runtime_start':{'address':0x002f6648,'bytes':0},
            '_console_runtime_binary_end':{'address':0x002f6658,'bytes':0},
            '_console_runtime_end':{'address':0x002f6678,'bytes':0},
            '_twc_kernel_report':{'address':0x06002000,'bytes':208},
            '_twc_native_frame_state':{'address':0x06002100,'bytes':48},
            '_twc_cd_status':{'address':0x06002200,'bytes':56},
            '_twc_game_adapter_report':{'address':0x06002300,'bytes':52},
            '_twc_native_backup_state':{'address':0x06002400,'bytes':552},
            '_twc_console_controls_state':{'address':0x06002700,'bytes':32},
            '_twc_console_runtime_state':{'address':0x002f6658,'bytes':32}}
        kernel=b'KERNEL-FIXTURE!!';runtime=b'RUNTIME-FIXTURE!';assert len(runtime)==16
        files={'game.bin':b'BIN','game.cue':b'FILE "game.bin" BINARY\n','game.iso':b'ISO',
               'build/kernel.bin':kernel,'cd/KERNEL.BIN':kernel,'build/console_runtime.bin':runtime,
               'cd/PROGRAM.BIN':bytes([255])*0xfc000,'source_snapshot/project/main.c':b'int main(void){return0;}'}
        self.manifest=dict(source_epr_sha256=v.EPR_SHA,console_mode_enabled=True,
            kernel_sha256=v.sha(kernel),program_sha256=v.sha(files['cd/PROGRAM.BIN']),
            console={'runtime_sha256':v.sha(runtime),'runtime_bytes':len(runtime)},kernel_symbols=self.symbols)
        files['payload_manifest.json']=json.dumps(self.manifest).encode()
        inventory=[]
        for name,data in files.items():
            path=self.build/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
            inventory.append(dict(path=name,bytes=len(data),sha256=v.sha(data)))
        self.inventory=self.build/'freeze_manifest.json';write_json(self.inventory,{'files':inventory})
        self.freeze,_=v.verify_freeze(self.build,self.inventory,v.sha(b'BIN'))
        self.high=bytearray(0x100000);self.low=bytearray([255])*0x100000
        self.high[0xd00:0xd00+len(kernel)]=kernel
        self.low[0xf6648:0xf6658]=runtime;self.low[0xf6658:0xf6678]=bytes(32)
        report=[0]*52;report[:4]=[0x54574b34,5,208,5];report[26]=1;report[29]=42;report[30]=42
        struct.pack_into('>52I',self.high,0x2000,*report)
        self.high[0x9480:0x9484]=b'TCC8';self.high[0x792a5]=1
        self.cold=self.make_run('cold',1000)
        self.child=self.make_run('resumed',1100,self.cold)

    def make_run(self,name,frames,parent=None):
        run=self.work/name;save=run/'emulator_state/mcs/game.test.mca';save.parent.mkdir(parents=True)
        high=bytearray(self.high);struct.pack_into('>I',high,0x2120,frames)
        state_file(save,high,self.low)
        movie=run/'capture.mp4';movie.write_bytes(b'SYNTHETIC-VIDEO-'+name.encode())
        frame=run/'frame.png';frame.write_bytes(b'SYNTHETIC-FRAME-'+name.encode())
        image=dict(path=str(self.build/'game.bin'),cue_type='BINARY',bytes=3,sha256=v.sha(b'BIN'))
        report=dict(exit_code=0,inputs_unchanged_during_run=True,cue_sha256=self.freeze['cue_sha256'],
            bios_sha256=v.BIOS_SHA,argv=['synthetic-emulator','-ss.bios_na_eu',str(self.bios),str(self.build/'game.cue')],
            input_images_before_run=[image],input_images_after_run=[copy.deepcopy(image)],
            autosaves=[dict(path=str(save),bytes=save.stat().st_size,sha256=v.digest(save))],
            input_injection=None,mp4=dict(path=str(movie),sha256=v.digest(movie),bytes=movie.stat().st_size),
            frame=dict(path=str(frame),sha256=v.digest(frame)),video_metadata={'streams':[{'nb_frames':'50'}]})
        if parent:
            p=v.read_json(parent/'run.json')
            report.update(resume_requested=True,resume_verified=True,source_run=str(parent),
                source_autosave_sha256=p['autosaves'][0]['sha256'],original_autosave_unchanged=True)
        write_json(run/'run.json',report);return run

    def edit(self,run,change):
        path=run/'run.json';report=v.read_json(path);change(report);write_json(path,report)

    def audit(self,run=None,terminal=(),visual=None,state_only=()):
        audit=v.Audit(self.build,self.work,self.manifest,self.freeze,terminal,visual or {},state_only)
        return audit.visit(run or self.child)

    def change_mca(self,address,value):
        report=v.read_json(self.child/'run.json');path=Path(report['autosaves'][0]['path'])
        memories,_=v.mca_memories(path);high=bytearray(memories[0x06000000]);low=bytearray(memories[0x00200000])
        data,base=(high,0x06000000) if address>=0x06000000 else (low,0x00200000)
        data[address-base:address-base+len(value)]=value;state_file(path,high,low)
        report['autosaves'][0].update(bytes=path.stat().st_size,sha256=v.digest(path));write_json(self.child/'run.json',report)

    def inject(self,run,bad_push=False):
        script=run/'keys.txt';script.write_text('0 40 1\n100 40 0\n')
        preload=run/'inject.so';preload.write_bytes(b'SYNTHETIC-PRELOAD')
        log=run/'keys.jsonl'
        rows=[{'type':'injector_started','events':2},
            {'type':'key_event','index':0,'scheduled_ms':0,'elapsed_ms':1,'scancode':40,'down':1,'push_result':0 if bad_push else 1},
            {'type':'key_event','index':1,'scheduled_ms':100,'elapsed_ms':101,'scancode':40,'down':0,'push_result':1},
            {'type':'script_complete','all_scheduled_keys_released':True}]
        log.write_text(''.join(json.dumps(row)+'\n' for row in rows))
        self.edit(run,lambda r:r.update(input_injection=dict(script=str(script),script_sha256=v.digest(script),
            preload=str(preload),preload_sha256=v.digest(preload),log=str(log),log_sha256=v.digest(log),
            inputs_unchanged=True,validated=True)))

    def test_valid_chain(self):
        result=self.audit();self.assertEqual(result['status'],'pass');self.assertTrue(result['game_continuity_claimed'])

    def test_missing_receipt_is_pending(self):
        self.assertEqual(self.audit(self.work/'missing')['status'],'pending')

    def test_missing_recorded_video_is_pending(self):
        self.edit(self.child,lambda r:r.pop('mp4'))
        self.assertEqual(self.audit()['status'],'pending')

    def test_state_only_requires_explicit_allowance(self):
        self.edit(self.child,lambda r:r.pop('mp4'))
        self.assertEqual(self.audit(state_only=['resumed'])['status'],'pass')

    def test_changed_source_snapshot_fails(self):
        (self.build/'source_snapshot/project/main.c').write_text('changed')
        with self.assertRaises(v.EvidenceError):v.verify_freeze(self.build,self.inventory,None)

    def test_changed_bin_after_capture_fails(self):
        self.edit(self.child,lambda r:r['input_images_after_run'][0].update(sha256='0'*64))
        self.assertEqual(self.audit()['status'],'fail')

    def test_iso_cannot_be_substituted_for_cue_bin(self):
        def change(r):
            for name in ('input_images_before_run','input_images_after_run'):
                r[name][0].update(path=str(self.build/'game.iso'),sha256=v.sha(b'ISO'))
        self.edit(self.child,change);self.assertEqual(self.audit()['status'],'fail')

    def test_source_mca_hash_mismatch_fails(self):
        self.edit(self.child,lambda r:r.update(source_autosave_sha256='0'*64))
        self.assertEqual(self.audit()['status'],'fail')

    def test_external_candidate_pin_mismatch_fails(self):
        with self.assertRaises(v.EvidenceError):v.verify_freeze(self.build,self.inventory,'0'*64)

    def test_changed_resident_kernel_fails(self):
        self.change_mca(0x06000d00,b'X');self.assertEqual(self.audit()['status'],'fail')

    def test_changed_runtime_fails(self):
        self.change_mca(0x002f6648,b'X');self.assertEqual(self.audit()['status'],'fail')

    def test_trapped_phase_with_zero_error_still_fails(self):
        self.change_mca(0x0600200c,struct.pack('>I',255));self.assertEqual(self.audit()['status'],'fail')

    def test_false_validated_flag_cannot_hide_failed_sdl_push(self):
        self.inject(self.child,True);self.assertEqual(self.audit()['status'],'fail')

    def test_parent_cycle_fails(self):
        self.edit(self.cold,lambda r:r.update(resume_requested=True,source_run=str(self.child)))
        self.assertEqual(self.audit()['status'],'fail')

    def test_bios_without_visual_review_is_pending(self):
        self.inject(self.child)
        self.edit(self.child,lambda r:r.update(resume_verified=False,resume_continuity={'verified':False}))
        self.assertEqual(self.audit(terminal=['resumed'])['status'],'pending')

    def test_bios_endpoint_does_not_claim_game_continuity(self):
        self.inject(self.child)
        self.edit(self.child,lambda r:r.update(resume_verified=False,resume_continuity={'verified':False}))
        self.change_mca(0x06000d00,b'BIOS-reused-kernel')
        report=v.read_json(self.child/'run.json');frame=report['frame']
        visual={'resumed':dict(video_sha256=report['mp4']['sha256'],reviewed=True,reviewer='synthetic-test',
            visual_endpoint='Saturn CD player',game_title_visible_at_start=True,bios_cdplayer_visible_at_end=True,
            frames={'initial_title':frame,'final_bios':frame})}
        result=self.audit(terminal=['resumed'],visual=visual)
        self.assertEqual(result['status'],'pass');self.assertFalse(result['game_continuity_claimed'])
        self.assertNotIn('native',result)


if __name__=='__main__': unittest.main()
