import hashlib
import json
from pathlib import Path
import struct
import unittest

HERE=Path(__file__).resolve().parents[1]
class TransitionPacing(unittest.TestCase):
    def test_original_bound_and_unique_consumer(self):
        source=HERE.parents[1]/'intake_r02/recovered/epr20819.24'
        if not source.exists(): self.skipTest('Verified original not installed')
        epr=source.read_bytes()
        c=json.loads((HERE/'console/contracts/transition_pacing.json').read_text())
        self.assertEqual(hashlib.sha256(epr).hexdigest(),c['source_epr_sha256'])
        at=c['raw_offset']; guard=c['guard_offset']; before=bytes.fromhex(c['expected_hex'])
        self.assertEqual(epr[at:at+2],before)
        pattern=bytes.fromhex(c['guard_hex'])
        self.assertEqual(epr[guard:guard+len(pattern)],pattern)
        consumers=[]
        for off in range(0x4000,0x764d0,2):
            op=int.from_bytes(epr[off:off+2],'big')
            if op>>12==9 and off+4+(op&255)*2==at: consumers.append(off)
        self.assertEqual(consumers,c['literal_consumers'])
        self.assertEqual(int.from_bytes(before,'big'),210)
        self.assertEqual(int(c['replacement_hex'],16),60)
        # BSR at86c6 uses the unmodified polling routine8958.
        op=struct.unpack_from('>H',epr,0x86c6)[0]
        self.assertEqual(0x060086c6+4+(op&0xfff)*2,int(c['call_target'],16))

if __name__=='__main__': unittest.main()
