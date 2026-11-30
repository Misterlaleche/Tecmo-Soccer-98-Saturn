"""Round-trip real C, overwrite guards, malformed streams and capacities."""
import ctypes
import importlib.util
import pathlib
import random
import struct
import subprocess
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('pack_assets',ROOT/'console/pack_assets.py')
pack=importlib.util.module_from_spec(spec); spec.loader.exec_module(pack)

class CodecTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(); so=pathlib.Path(cls.tmp.name)/'codec.so'
        subprocess.run(['cc','-shared','-fPIC','-O2','-Wall','-Wextra','-Werror',str(ROOT/'console/lz_codec.c'),'-o',str(so)],check=True)
        cls.lib=ctypes.CDLL(str(so)); cls.call=cls.lib.twc_lz_unpack
        cls.call.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_uint),ctypes.c_uint]
        cls.call.restype=ctypes.c_uint
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def decode(self,packed,capacity):
        packed=bytes(packed)
        room=max(capacity,len(packed)); array=(ctypes.c_ubyte*(room+32))()
        ctypes.memset(array,0xa5,len(array)); ctypes.memmove(ctypes.byref(array,16),packed,len(packed))
        size=ctypes.c_uint(len(packed)); result=self.call(ctypes.byref(array,16),ctypes.byref(size),capacity)
        self.assertEqual(bytes(array[:16]),b'\xa5'*16)
        self.assertEqual(bytes(array[room+16:]),b'\xa5'*16)
        return result,size.value,bytes(array[16:16+capacity])
    def test_round_trip(self):
        rng=random.Random(982)
        for data in (b'',b'A',bytes(range(256)),b'abcd'*15000,bytes(rng.randrange(256) for _ in range(40000)),
                     bytes(range(251))*900+b'xyz'*10000):
            wrapped=pack.pack(data); capacity=max(len(data),len(wrapped))
            expected,size,output=self.decode(wrapped,capacity)
            self.assertEqual(expected,pack.fnv(data)); self.assertEqual(size,len(data)); self.assertEqual(output[:size],data)
    def test_game_resources(self):
        assets=ROOT.parents[0]/'assets/filesystem'
        if not assets.exists(): self.skipTest('Local copyrighted assets not supplied')
        names=['TEXTM0.DAT','TEXTM1.DAT','TEXHM17.DAT','MOTION.DAT','SE_06.BIN','CEL_VIEW.DAT']
        for name in names:
            data=(assets/name).read_bytes(); wrapped=pack.pack(data)
            expected,size,output=self.decode(wrapped,max(len(data),len(wrapped)))
            self.assertEqual(output[:size],data,name); self.assertEqual(expected,pack.fnv(data),name)
            self.assertLess(len(wrapped),len(data),name)
    def test_twz2_raw_literal_golden_and_original_checksum(self):
        # Three 57-word frames. Each third-frame residual is +3 with 16-bit wrap.
        logical = bytes.fromhex("fffe")*57 + bytes.fromhex("0001")*57 + bytes.fromhex("0007")*57
        residual = logical[:228] + bytes.fromhex("0003")*57
        checksum = pack.fnv(logical)
        footer = struct.pack(">5I", 0x54575a32, len(logical), len(residual), len(residual), checksum)
        wrapped = residual + b"\0\0" + footer
        result, size, output = self.decode(wrapped, len(wrapped))
        self.assertEqual(result, checksum)
        self.assertEqual(output[:size], logical)
        self.assertEqual(pack.unpack(wrapped), logical)
        for broken in (wrapped[:-4], wrapped[:-4]+struct.pack(">I", pack.fnv(residual))):
            with self.assertRaises(ValueError):
                pack.unpack(broken)
        self.assertEqual(self.decode(wrapped[:-4], len(wrapped))[0], 0xffffffff)
        odd = wrapped[:-16]+struct.pack(">I", len(logical)+1)+wrapped[-12:]
        with self.assertRaises(ValueError):
            pack.unpack(odd)
        self.assertEqual(self.decode(odd, len(wrapped))[0], 0xffffffff)
        self.assertEqual(self.decode(wrapped, len(wrapped)-1)[0], 0xffffffff)
        out_of_bounds = wrapped[:-16]+struct.pack(">I", len(wrapped)+2)+wrapped[-12:]
        self.assertEqual(self.decode(out_of_bounds, len(wrapped))[0], 0xffffffff)

    def test_twz2_random_independent_spans(self):
        rng = random.Random(1998)
        for size in (0, 2, 114, 226, 228, 230, 1024, 4096):
            logical = rng.randbytes(size)
            wrapped = pack.pack(logical, motion=True)
            self.assertEqual(wrapped[-20:-16], b"TWZ2")
            self.assertEqual(pack.unpack(wrapped), logical)
            result, length, output = self.decode(wrapped, max(len(wrapped), size))
            self.assertEqual((result, length, output[:length]), (pack.fnv(logical), size, logical))
        with self.assertRaises(ValueError):
            pack.pack(b"odd", motion=True)

    def test_capacity_and_corruption(self):
        data=b'0123456789abcdef'*500; wrapped=pack.pack(data)
        result,_,_=self.decode(wrapped,len(data)-1); self.assertEqual(result,0xffffffff)
        for index in (len(wrapped)-20,len(wrapped)-16,len(wrapped)-12,len(wrapped)-8):
            broken=bytearray(wrapped); broken[index]^=0x80
            result,_,_=self.decode(broken,len(data)); self.assertEqual(result,0xffffffff,index)
        for token in (b'\x00',b'\x00\x00\x80',b'\xff\xff\x80',b'\x00\x01\xff'):
            body=token+b'\0'*((-len(token))%4)
            broken=body+struct.pack('>5I',pack.MAGIC,32,len(token),0,123)
            result,_,_=self.decode(broken,64); self.assertEqual(result,0xffffffff)
    def test_unaligned_destination_is_rejected_before_any_write(self):
        data=b'align-safe-footer'*1000; wrapped=pack.pack(data)
        for offset in (1,2,3):
            array=(ctypes.c_ubyte*(len(data)+64))()
            start=16+((-ctypes.addressof(array))%4)+offset
            ctypes.memset(array,0xa5,len(array))
            ctypes.memmove(ctypes.byref(array,start),wrapped,len(wrapped))
            before=bytes(array); size=ctypes.c_uint(len(wrapped))
            result=self.call(ctypes.byref(array,start),ctypes.byref(size),len(data))
            self.assertEqual(result,0xffffffff)
            self.assertEqual(size.value,len(wrapped))
            self.assertEqual(bytes(array),before)

if __name__=='__main__': unittest.main()
