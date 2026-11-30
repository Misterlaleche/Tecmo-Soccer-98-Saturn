"""Guard the actual BIOS stack-selection branch and its first IRQ frame."""
from pathlib import Path
import hashlib
import json
import struct
import unittest

ROOT=Path(__file__).resolve().parents[3]
BOOT=ROOT/'native_cd_r03/original_boot'
BIOS_SHA='96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f'


def selected_bios_stack(bios,slot_value):
    if hashlib.sha256(bios).hexdigest()!=BIOS_SHA:
        raise ValueError('Unverified retail BIOS')
    word=lambda at:struct.unpack_from('>H',bios,at)[0]
    def literal(at):
        op=word(at)
        if op>>12!=13: raise ValueError('Expected PC-relative long load')
        return struct.unpack_from('>I',bios,((at+4)&~3)+4*(op&255))[0]
    # Interpret the guarded stack decision, not an invented reset policy.
    if (word(0xc00)>>8!=0xdf or literal(0xc24)!=0x060002ac
            or word(0xc28)!=0x6772 or word(0xc2c)!=0x2778
            or word(0xc30)!=0x8900 or word(0xc32)!=0x6f73
            or word(0xc40)!=0x400e or word(0xc42)!=0x472b):
        raise ValueError('BIOS entry stack branch changed')
    return slot_value if slot_value else literal(0xc00)


class BootstrapClock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bios=(ROOT/'project_sources/02-mpr-17933-2-.bin').read_bytes()
        cls.epr=(ROOT/'intake_r02/recovered/epr20819.24').read_bytes()
        cls.contract=json.loads((BOOT/'console/contracts/bootstrap_clock.json').read_text())

    def test_zero_slot_reproduces_the_resident_code_irq_overlap(self):
        stack=selected_bios_stack(self.bios,0)
        self.assertEqual(stack,0x06001000)
        self.assertEqual([stack-8,stack],[0x06000ff8,0x06001000])
        self.assertTrue(stack-8<0x06003d00 and stack>0x06000d00)

    def test_original_slave_stack_is_safe_before_the_native_entry_masks_irq(self):
        native=struct.unpack_from('>I',self.epr,0x64e80)[0]
        stack=selected_bios_stack(self.bios,native)
        self.assertEqual(stack,0x060ff700)
        self.assertFalse(stack-8<0x06003d00 and stack>0x06000d00)
        op=struct.unpack_from('>H',self.epr,0x62b38)[0]
        pool=((0x62b38+4)&~3)+4*(op&255)
        self.assertEqual(pool,0x62b78)
        self.assertEqual(struct.unpack_from('>I',self.epr,pool)[0],0x06064e80)
        self.assertEqual(struct.unpack_from('>H',self.epr,0x62b4a)[0],0x6f22)

    def test_changed_bios_cannot_reuse_this_stack_proof(self):
        for at in (0xc00,0xc2c,0xc30,0xc40,0xc54):
            data=bytearray(self.bios);data[at]^=1
            with self.subTest(at=hex(at)),self.assertRaises(ValueError):
                selected_bios_stack(bytes(data),0x060ff700)

    def test_contract_guards_exact_bios_and_native_stack_source(self):
        stack=self.contract['bios_entry_stack'];row=stack['guard']
        data=self.bios[row['raw_offset']:row['raw_offset']+row['bytes']]
        self.assertEqual(data.hex(),row['expected_hex'])
        self.assertEqual(hashlib.sha256(data).hexdigest(),row['sha256'])
        self.assertEqual(stack['bios_sha256'],BIOS_SHA)
        guarded={row['raw_offset'] for row in self.contract['guards']}
        self.assertTrue({0x64e80,0x62b34,0x62b78}<=guarded)
        for row in self.contract['guards']:
            data=self.epr[row['raw_offset']:row['raw_offset']+row['bytes']]
            self.assertEqual(data.hex(),row['expected_hex'])
            self.assertEqual(hashlib.sha256(data).hexdigest(),row['sha256'])


if __name__=='__main__': unittest.main()
