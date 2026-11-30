"""Exercise the actual CRT publisher on mapped host registers for pause phases."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

BOOT=Path(__file__).resolve().parents[1]
HARNESS=r'''
#define _GNU_SOURCE
#include <assert.h>
#include <stdlib.h>
#include <sys/mman.h>
#include "console/twc_console.h"
#include "console/console_crt.c"
static void map_page(unsigned long address)
{
    void *p=mmap((void *)address,4096,PROT_READ|PROT_WRITE,
                 MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED_NOREPLACE,-1,0);
    assert(p==(void *)address);
}
int main(int argc,char **argv)
{
    unsigned phase,i;
    volatile unsigned short *shadow=(volatile unsigned short *)0x260ffcc0u;
    volatile unsigned short *regs=(volatile unsigned short *)0x25f80000u;
    volatile TwcConsoleState *state=(volatile TwcConsoleState *)0x26009480u;
    assert(argc==2);phase=(unsigned)atoi(argv[1]);
    map_page(0x260ff000u);map_page(0x25f80000u);map_page(0x26009000u);
    state->magic=TWC_CONSOLE_MAGIC;state->screen=(unsigned char)phase;
    shadow[0x20/2]=1;regs[2]=8;
    for(i=0xf0/2;i<0xf8/2;++i)regs[i]=0x0707;
    twc_console_crt_apply();
    for(i=0xf0/2;i<0xf8/2;++i)
        assert(regs[i]==(phase==2u || phase==3u ? 0u : 0x0707u));
    return 0;
}
'''

class ConsoleCrtPhase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='twc-crt-phase-');cls.addClassCleanup(cls.temp.cleanup)
        p=Path(cls.temp.name);(p/'test.c').write_text(HARNESS);cls.binary=p/'test'
        result=subprocess.run([shutil.which('cc') or 'cc','-std=c99','-Wall','-Wextra','-Werror',
            '-Wno-int-to-pointer-cast','-I',str(BOOT),str(p/'test.c'),'-o',str(cls.binary)],capture_output=True,text=True)
        if result.returncode:raise RuntimeError(result.stderr)
    def run_phase(self,phase):
        result=subprocess.run([str(self.binary),str(phase)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
    def test_options_still_hide_sprites(self):self.run_phase(2)
    def test_crt_still_hides_sprites(self):self.run_phase(3)
    def test_pause_keeps_original_sprite_priorities(self):self.run_phase(4)
    def test_return_keeps_original_sprite_priorities(self):self.run_phase(5)

if __name__=='__main__':unittest.main()
