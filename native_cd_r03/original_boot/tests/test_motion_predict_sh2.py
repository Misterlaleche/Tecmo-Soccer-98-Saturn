"""Execute the SDK-emitted MOTION inverse on big-endian bytes and check its ABI."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]
TOOLS = BOOT.parents[1] / 'cd_environment/sdk/joengine-2026.7/Compiler/LINUX/bin'


def execute_inverse(code, data):
    """The integer/load/store/branch subset emitted by the supplied SH-2 GCC."""
    base = 0x00200000
    regs = [0x10000 + i for i in range(16)]
    regs[4:6] = [base, len(data)]
    preserved = regs[8:]
    t, pc, pending = False, 0, None

    def word(address):
        offset = address - base
        if not 0 <= offset <= len(data)-2 or offset % 2:
            raise AssertionError(f'halfword outside aligned MOTION span: {address:x}')
        return offset

    def signed(value, bits):
        return value - (1 << bits) if value & (1 << (bits-1)) else value

    for _ in range(20*(len(data)//2+2)):
        if not 0 <= pc <= len(code)-2 or pc & 1:
            raise AssertionError(f'PC outside compiled inverse: {pc:x}')
        op = struct.unpack_from('>H', code, pc)[0]
        n, m = (op >> 8) & 15, (op >> 4) & 15
        next_pc = pc+2
        delayed, pending = pending, None
        if op >> 12 == 9:  # MOV.W @(disp,PC),Rn
            regs[n] = struct.unpack_from('>h', code, pc+4+2*(op & 255))[0]
        elif op & 0xf00f == 0x6003:  # MOV Rm,Rn
            regs[n] = regs[m]
        elif op >> 12 == 7:  # ADD #imm,Rn
            regs[n] = (regs[n]+signed(op & 255, 8)) & 0xffffffff
        elif op & 0xf00f in (0x3008, 0x300c):  # SUB / ADD
            delta = -regs[m] if op & 15 == 8 else regs[m]
            regs[n] = (regs[n]+delta) & 0xffffffff
        elif op & 0xf00f == 0x3006:  # CMP/HI
            t = regs[n] > regs[m]
        elif op >> 8 == 0x89:  # BT, without delay
            if t:
                next_pc = pc+4+2*signed(op & 255, 8)
        elif op & 0xf00f == 0x6005:  # MOV.W @Rm+,Rn
            value = struct.unpack_from('>h', data, word(regs[m]))[0]
            if n != m:
                regs[m] += 2
            regs[n] = value & 0xffffffff
        elif op >> 12 == 0xa:  # BRA, with delay
            pending = pc+4+2*signed(op & 4095, 12)
        elif op >> 8 == 0x81:  # MOV.W R0,@(disp,Rm)
            struct.pack_into('>H', data, word(regs[m]+2*(op & 15)), regs[0] & 65535)
        elif op == 0x000b:  # RTS, with delay
            pending = -1
        elif op != 0x0009:
            raise AssertionError(f'unsupported compiled instruction {op:04x} at {pc:x}')
        if delayed == -1:
            if regs[8:] != preserved:
                raise AssertionError('callee-saved registers or SP changed')
            return bytes(data)
        pc = delayed if delayed is not None else next_pc
    raise AssertionError('compiled inverse did not return')


class NativeMotionPredict(unittest.TestCase):
    def test_compiled_inverse_lag_bounds_wrap_and_abi(self):
        compiler, objcopy = TOOLS/'sh-none-elf-gcc-8.2.0', TOOLS/'sh-none-elf-objcopy'
        if not compiler.is_file() or not objcopy.is_file():
            self.skipTest('Local SH-2 SDK required')
        with tempfile.TemporaryDirectory() as tmp:
            obj, section = Path(tmp)/'lz.o', Path(tmp)/'inverse.bin'
            subprocess.run([compiler, '-m2', '-mb', '-Os', '-ffreestanding', '-fno-builtin',
                            '-ffunction-sections', '-c', BOOT/'console/lz_codec.c', '-o', obj], check=True)
            subprocess.run([objcopy, '-j', '.text.twc_motion_unpredict', '-O', 'binary',
                            obj, section], check=True)
            code = section.read_bytes()
        self.assertTrue(code)
        self.assertLessEqual(len(code), 40)
        # Each component has constant acceleration, including wrap through negative
        # and positive signed halfwords. d2(i^2*k) is the constant 2*k.
        value = lambda i, k: (0x8001+0x7fff*k+i*0x1234+i*i*k) & 65535
        logical = [value(i, k) for i in range(7) for k in range(57)]
        encoded = logical[:114]+[2*k for _ in range(2, 7) for k in range(57)]
        for size in (0, 2, 114, 226, 228, 230, 288, 640, 798):
            data = bytearray(struct.pack('>399H', *encoded)[:size])
            expected = struct.pack('>399H', *logical)[:size]
            self.assertEqual(execute_inverse(code, data), expected)
