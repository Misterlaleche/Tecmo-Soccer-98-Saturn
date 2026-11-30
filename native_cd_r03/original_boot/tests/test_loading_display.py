"""Exact ROM order establishing the first safe native loading VBlank."""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import unittest

BOOT=Path(__file__).resolve().parents[1]


class LoadingDisplaySource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.epr=(BOOT.parents[1]/'intake_r02/recovered/epr20819.24').read_bytes()
        cls.contract=json.loads((BOOT/'console/contracts/loading_display.json').read_text())

    def word(self,at): return struct.unpack_from('>H',self.epr,at)[0]

    def literal(self,at):
        op=self.word(at);self.assertEqual(op>>12,13)
        return struct.unpack_from('>I',self.epr,((at+4)&~3)+4*(op&255))[0]

    def branch(self,at):
        op=self.word(at)
        if op>>12 in (10,11):
            displacement=op&4095
            if displacement&2048:displacement-=4096
        else:
            self.assertIn(op>>8,(0x89,0x8b,0x8d,0x8f))
            displacement=op&255
            if displacement&128:displacement-=256
        return at+4+2*displacement

    def test_complete_guarded_source_and_font_setup(self):
        self.assertEqual(hashlib.sha256(self.epr).hexdigest(),self.contract['source_epr_sha256'])
        required={'SGL_init_before_IRQ_enable','SGL_VBlank_before_native610',
                  'SGL_VBlank_source_pools','SGL_VDP2_clear_font_setup',
                  'SGL_VDP2_clear_font_literals','SGL_initial_VDP2_shadow'}
        self.assertTrue(required<={r['name'] for r in self.contract['guards']})
        for row in self.contract['guards']:
            data=self.epr[row['raw_offset']:row['raw_offset']+row['bytes']]
            self.assertEqual(data.hex(),row['expected_hex'],row['name'])
            self.assertEqual(hashlib.sha256(data).hexdigest(),row['sha256'],row['name'])

    def test_all_video_initialization_returns_before_irq_is_unmasked(self):
        self.assertEqual(self.epr[0x540d6:0x540de].hex(),'00022039cbf0400e')
        self.assertEqual(self.literal(0x54124),0x060612a8)
        self.assertEqual(self.word(0x54126),0x420b)
        self.assertEqual(self.literal(0x5413c),0x06061e78)
        self.assertEqual(self.word(0x5413e),0x430b)
        self.assertEqual(self.literal(0x5415c),0x060ffc13)
        self.assertEqual(self.epr[0x5415e:0x54162].hex(),'e3052230')
        self.assertEqual(self.epr[0x5416e:0x54174].hex(),'00022039400e')
        self.assertEqual(self.word(0x541aa),0xff0f)
        self.assertEqual(self.literal(0x54174),0x0605ed98)
        self.assertLess(0x54126,0x5413e)
        self.assertLess(0x5413e,0x54172)

    def test_vram_clear_and_builtin_font_complete_before_shadow_display_enable(self):
        self.assertEqual(self.literal(0x6130a),0x25e00000)
        self.assertEqual(self.literal(0x6130c),0x40000)
        self.assertEqual(self.branch(0x6133c),0x61336)
        self.assertEqual(self.literal(0x6133e),0x06061760)
        self.assertEqual(self.literal(0x61344),0x25e60000)
        self.assertEqual(self.branch(0x6134c),0x613c8)
        self.assertEqual(self.epr[0x613b8:0x613c8].hex(),'c56091034f26201b000bc16080000090')

    def test_busy_path_reaches_one_native610_call_after_any_shadow_dma(self):
        self.assertEqual(self.epr[0x5e6a6:0x5e6b2].hex(),'c41320088b2dc41bc8018b2a')
        self.assertEqual(self.branch(0x5e6aa),0x5e708)
        self.assertEqual(self.branch(0x5e6b0),0x5e708)
        self.assertEqual(self.branch(0x5e706),0x5e700)
        self.assertEqual(self.literal(0x5e77c),0x06000610)
        spec=importlib.util.spec_from_file_location('prepare_loading_order',BOOT/'prepare_payload.py')
        prepare=importlib.util.module_from_spec(spec);spec.loader.exec_module(prepare)
        before,after=prepare.VBLANK_ORDER_ORIGINAL,prepare.VBLANK_ORDER_REPLACEMENT
        self.assertEqual(prepare.VBLANK_ORDER_START,0x5e748)
        self.assertEqual(self.epr[0x5e748:0x5e784],before)
        self.assertEqual(len(after),60)
        self.assertEqual(after[:8],bytes.fromhex('d0776002400b0009'))
        self.assertEqual(after[8:48],before[:40])
        self.assertEqual(after.count(bytes.fromhex('6002400b0009')),1)
        self.assertEqual(((0x5e748+4)&~3)+4*0x77,0x5e928)

    def test_view_caller_and_preparation_are_exact_before_the_next_load(self):
        self.assertEqual(self.literal(0x8704),0x06009884)
        self.assertEqual(self.epr[0x8708:0x870c].hex(),'430be406')
        self.assertEqual(self.literal(0x8010),0x0600a19c)
        self.assertEqual(self.epr[0x8012:0x8016].hex(),'e3102f36')
        self.assertEqual(self.word(0x801c),0x420b)
        self.assertEqual(self.literal(0x7fc8),0x0600a110)
        self.assertEqual(self.epr[0x8022:0x8026].hex(),'4a0be40f')
        self.assertEqual(self.literal(0x802a),0x0603c7e0)
        self.assertEqual(self.epr[0x802c:0x8030].hex(),'430be400')
        record=self.contract['view_preparation_activation']
        self.assertEqual(record['source_completed_call']['return_pc'],0x0600870c)
        self.assertEqual(record['baseline_trace']['native_frame_span_inclusive'],[3190,3208])

    def test_fixed_label_positions_follow_the_original_font_metrics(self):
        rows=self.contract['font']['fixed_label_metrics']['labels']
        self.assertEqual({r['label'] for r in rows},
                         {'LOADING','PLEASE WAIT','PAUSED','RESUME','RETURN TO TITLE'})
        for row in rows:
            width=sum(1 if self.word(0x70ad4+(ord(c)-32)*8)&0x8000 else 2 for c in row['label'])
            self.assertEqual(row['mode0_width'],len(row['label']))
            self.assertEqual(row['mode1_width'],width)
            self.assertEqual(row['left0'],row['center']-len(row['label'])//2)
            self.assertEqual(row['left1'],row['center']-width//2)
            self.assertEqual(int(row['packed_left'],16),row['left0']|(row['left1']<<8))
        for c in set(''.join(r['label'] for r in rows)+'.|'):
            native_narrow=bool(self.word(0x70ad4+(ord(c)-32)*8)&0x8000)
            self.assertEqual(native_narrow,c in 'I .|',c)

    def test_prepared_payload_keeps_the_guarded_font_descriptors(self):
        path=BOOT/'cd/PROGRAM.BIN'
        if not path.is_file():self.skipTest('No prepared PROGRAM payload is present')
        program=path.read_bytes()
        self.assertEqual(program[0x70ad4-0x4000:0x70dd4-0x4000],self.epr[0x70ad4:0x70dd4])


if __name__=='__main__':unittest.main()
