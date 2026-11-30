"""Check the emitted tiny demo-exit veneer without running a game/emulator.

The SH-2 assembler/linker uses a temporary directory, never the shared build.
The bounded instruction model accepts only the veneer operations and calls a
deliberately clobbering sound-stop stub before inspecting the cleanup tail jump.
"""
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]
REPO = BOOT.parents[1]
BASE = 0x06006c64
CALLER_RETURN = 0x06006b42
STOP = 0x06004a08
CLEANUP = 0x06006df2
EPR_SHA = '01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c'


def run_veneer(code):
    registers = [0x11000000+n*0x101 for n in range(16)]
    registers[15] = 0x060f8000
    initial = list(registers)
    pc, pr, stack, stop_calls = BASE, CALLER_RETURN, {}, []

    def instruction(address):
        offset = address-BASE
        if offset < 0 or offset+2 > len(code):
            raise AssertionError('veneer executed beyond its emitted bytes')
        return struct.unpack_from('>H', code, offset)[0]

    for _ in range(16):
        op = instruction(pc)
        if op == 0x4f22:  # sts.l pr,@-r15
            registers[15] -= 4; stack[registers[15]] = pr
        elif op == 0x4f26:  # lds.l @r15+,pr
            if registers[15] not in stack:
                raise AssertionError('veneer popped an unowned stack word')
            pr = stack.pop(registers[15]); registers[15] += 4
        elif op >> 12 == 0xd:  # mov.l @(disp,pc),Rn
            address = ((pc+4)&~3)+4*(op&255)
            offset = address-BASE
            if offset < 0 or offset+4 > len(code):
                raise AssertionError('literal outside emitted veneer')
            registers[(op>>8)&15] = struct.unpack_from('>I', code, offset)[0]
        elif op & 0xf0ff == 0x400b:  # jsr @Rn; required nop delay
            target = registers[(op>>8)&15]
            if target != STOP or instruction(pc+2) != 0x0009:
                raise AssertionError('unexpected called function or delay slot')
            pr = pc+4
            stop_calls.append(dict(sp=registers[15], pr=pr))
            for n in range(8):
                registers[n] = 0xc1000000+n*0x10203
            # The stub returns normally through the call's PR. Caller-saved
            # registers are unusable; the wrapper must restore its own PR.
            pc = pr
            continue
        elif op & 0xf0ff == 0x402b:  # jmp @Rn; required nop delay
            target = registers[(op>>8)&15]
            if target != CLEANUP or instruction(pc+2) != 0x0009:
                raise AssertionError('cleanup is not the original tail target')
            return dict(registers=registers, initial=initial, sp=registers[15],
                        pr=pr, stop_calls=stop_calls, owned_stack_words=stack)
        elif op != 0x0009:
            raise AssertionError(f'unexpected veneer opcode {op:04x}')
        pc += 2
    raise AssertionError('veneer did not tail-jump to cleanup')


class DemoExitVeneer(unittest.TestCase):
    def assemble(self):
        source = BOOT / 'console/demo_stop.s'
        self.assertTrue(source.is_file(), 'demo exit veneer is not implemented')
        directory = REPO / 'cd_environment/sdk/joengine-2026.7/Compiler/LINUX/bin'
        cc = directory / 'sh-none-elf-gcc-8.2.0'
        objcopy = directory / 'sh-none-elf-objcopy'
        if not cc.is_file() or not objcopy.is_file():
            self.skipTest('local SH-2 assembler/linker is required')
        with tempfile.TemporaryDirectory(prefix='twc_demo_exit_') as directory:
            directory = Path(directory)
            elf, binary = directory/'veneer.elf', directory/'veneer.bin'
            result = subprocess.run([str(cc), '-m2', '-mb', '-nostdlib',
                '-Wl,-Ttext=0x06006c64', '-Wl,-e,_twc_demo_stop_then_cleanup',
                str(source), '-o', str(elf)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            result = subprocess.run([str(objcopy), '-O', 'binary', '-j', '.text',
                str(elf), str(binary)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            return binary.read_bytes()

    def test_emitted_veneer_stops_once_and_restores_original_cleanup_abi(self):
        # Catches lost PR/SP, caller-register assumptions, double stop, a JSR
        # instead of tail JMP, or clobbering a callee-saved register.
        code = self.assemble()
        self.assertLessEqual(len(code), 24)
        result = run_veneer(code)
        self.assertEqual(len(result['stop_calls']), 1)
        self.assertEqual(result['stop_calls'][0]['sp'], result['initial'][15]-4)
        self.assertEqual(result['sp'], result['initial'][15])
        self.assertEqual(result['pr'], CALLER_RETURN)
        self.assertEqual(result['registers'][8:15], result['initial'][8:15])
        self.assertEqual(result['owned_stack_words'], {})

    def test_original_callsite_returns_zero_after_cleanup_and_bsr_reaches_veneer(self):
        # Catches a wrong guarded source span or an off-by-two BSR target.
        epr = (REPO/'intake_r02/recovered/epr20819.24').read_bytes()
        self.assertEqual(hashlib.sha256(epr).hexdigest(), EPR_SHA)
        self.assertEqual(epr[0x6b3e:0x6b44], bytes.fromhex('b1580009e000'))
        original_disp = struct.unpack_from('>H', epr, 0x6b3e)[0]&0xfff
        self.assertEqual(0x06006b42+2*original_disp, CLEANUP)
        displacement = (BASE-0x06006b42)//2
        self.assertTrue(-2048 <= displacement <= 2047)
        self.assertEqual(0xb000 | (displacement&0xfff), 0xb091)

    def test_original_stop_and_cleanup_preserve_the_tail_call_contract(self):
        # The original sound helper checks active sequence0, then tail-calls
        # stop; original cleanup restores PR/R14 before its cooperative wait.
        epr = (REPO/'intake_r02/recovered/epr20819.24').read_bytes()
        self.assertEqual(hashlib.sha256(epr).hexdigest(), EPR_SHA)
        self.assertEqual(epr[0x4a08:0x4a20], bytes.fromhex(
            '4f22d345430be40088018b02d343432b4f264f26000b0009'))
        for pc, expected in ((0x4a0a,0x0605d71c),(0x4a14,0x0605d70c),
                             (0x6e2e,0x06005634)):
            op = struct.unpack_from('>H',epr,pc)[0]
            self.assertEqual(op>>12, 0xd)
            literal = ((pc+4)&~3)+4*(op&255)
            self.assertEqual(struct.unpack_from('>I',epr,literal)[0], expected)
        self.assertEqual(epr[0x6df2:0x6df6], bytes.fromhex('2fe64f22'))
        self.assertEqual(epr[0x6e2a:0x6e34], bytes.fromhex('e4024f26d28b422b6ef6'))


if __name__ == '__main__':
    unittest.main()
