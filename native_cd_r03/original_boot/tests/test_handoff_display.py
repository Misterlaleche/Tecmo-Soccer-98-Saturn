"""The real display-off helper must wait safely and retain the clock mode bit."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

BOOT=Path(__file__).resolve().parents[1]
HARNESS=r'''
#include <assert.h>
#include <string.h>
static volatile unsigned short mode,status;
static unsigned reads,arrives;
static volatile unsigned short *reg(unsigned address)
{
    if(address==0x25f80000u)return &mode;
    assert(address==0x25f80004u);++reads;
    if(arrives && reads>=arrives)status=8;
    return &status;
}
#define TWC_HANDOFF_R16(A) (*reg(A))
#define TWC_HANDOFF_WAIT_LIMIT 5u
#include "handoff/twc_retail_handoff.h"
int main(int argc,char **argv)
{
    assert(argc==2);
    if(!strcmp(argv[1],"already_off")) {
        mode=0x01c1;assert(twc_retail_handoff_display_off()==0);assert(mode==0x01c1 && reads==0);
    } else if(!strcmp(argv[1],"even")) {
        mode=0x81c0;arrives=3;assert(twc_retail_handoff_display_off()==0);assert(mode==0 && reads==3);
    } else if(!strcmp(argv[1],"odd")) {
        mode=0x81c7;arrives=2;assert(twc_retail_handoff_display_off()==0);assert(mode==1 && reads==2);
    } else if(!strcmp(argv[1],"timeout")) {
        mode=0x81c7;assert(twc_retail_handoff_display_off()==0x62803);assert(mode==0x81c7);
    } else return 2;
    return 0;
}
'''
class HandoffDisplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='twc-handoff-display-');cls.addClassCleanup(cls.temp.cleanup)
        p=Path(cls.temp.name);(p/'test.c').write_text(HARNESS);cls.binary=p/'test'
        result=subprocess.run([shutil.which('cc') or 'cc','-std=c99','-Wall','-Wextra','-Werror',
             '-I',str(BOOT),str(p/'test.c'),'-o',str(cls.binary)],capture_output=True,text=True)
        if result.returncode:raise RuntimeError(result.stderr)
    def run_case(self,case):
        r=subprocess.run([str(self.binary),case],capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr)
    def test_disabled_display_is_untouched(self):self.run_case('already_off')
    def test_waits_for_vblank_with_clock_zero(self):self.run_case('even')
    def test_retains_clock_one_only_after_vblank(self):self.run_case('odd')
    def test_timeout_preserves_enabled_mode_and_reports_62803(self):self.run_case('timeout')


RESET_HARNESS=r'''
#define _GNU_SOURCE
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#define M8(A) (*(volatile unsigned char *)(uintptr_t)(A))
#define M16(A) (*(volatile unsigned short *)(uintptr_t)(A))
#define M32(A) (*(volatile unsigned int *)(uintptr_t)(A))
static unsigned host_sr,release_count,status_reads,smpc_waits,handlers,priorities,masks;
static void map_region(uintptr_t address,unsigned size) {
    void *p=mmap((void *)address,size,PROT_READ|PROT_WRITE,
                MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED_NOREPLACE,-1,0);
    assert(p==(void *)address);
}
static volatile unsigned short *display_reg(unsigned address) {
    assert(host_sr==0xf0u);
    if(address==0x25f80004u)++status_reads;
    else assert(address==0x25f80000u);
    return (volatile unsigned short *)(uintptr_t)address;
}
#define TWC_HANDOFF_R16(A) (*display_reg(A))
#define TWC_HANDOFF_WAIT_LIMIT 5u
/* Only hardware instructions and retail BIOS/SMPC endpoints are adapted.
 * The real reset body, vector copies, display wait/write and error returns
 * execute unchanged. Releasing IRQ observes their actual memory effects. */
static void host_mask_irq(unsigned sr) { host_sr=sr; }
static void host_set_vbr(unsigned vbr) { assert(host_sr==0xf0u && vbr==0x06000000u); }
static void host_release_irq(unsigned gbr,unsigned sr) {
    assert(gbr==0xfffffe00u && sr==0u && host_sr==0xf0u);
    assert(!(M16(0x25f80000u)&0x8000u));
    assert(M32(0x260002acu)==0x060ff700u);
    assert(handlers==32u && priorities==1u && masks==1u);
    host_sr=sr;++release_count;
}
static int twc_wait_smpc(void) {
    assert(host_sr==0xf0u);
    if(++smpc_waits==2u) {
        assert(M8(0x2010001fu)==7u && M8(0x20100063u)==1u);
        M8(0x2010005fu)=7u;M8(0x20100063u)=0u;
    }
    return 1;
}
static void bios_handler(unsigned vector,unsigned handler) {
    assert(host_sr==0xf0u && vector==0x40u+handlers && handler==0u);++handlers;
}
static void bios_priority(const void *table) {
    assert(host_sr==0xf0u && (uintptr_t)table==0x20001080u);++priorities;
}
static void bios_mask(unsigned mask) {
    assert(host_sr==0xf0u && mask==0x7ffeu);++masks;
}
#define HOST_HANDLER(A) (assert((A)==0x06000794u),bios_handler)
#define HOST_PRIORITY(A) (assert((A)==0x06000810u),bios_priority)
#define HOST_MASK(A) (assert((A)==0x060007b0u),bios_mask)
__RESET_SOURCE__
int main(int argc,char **argv) {
    unsigned result;
    assert(argc==2);
    map_region(0x20000000u,0x2000u);map_region(0x20100000u,0x1000u);
    map_region(0x25f80000u,0x1000u);map_region(0x25fe0000u,0x1000u);
    map_region(0x26000000u,0x100000u);map_region(0xfffff000u,0x1000u);
    M32(0x20000000u)=0x20000200u;M32(0x20000004u)=0x06002000u;
    M32(0x20000600u)=M32(0x20000a00u)=0x0600094au;
    M32(0x26000280u)=0x06000810u;M32(0x26000300u)=0x06000794u;
    M32(0x26000340u)=0x060007b0u;M32(0x26064e80u)=0x060ff700u;
    M16(0x25f80000u)=0x81c7u;M16(0x25f80004u)=8u;
    if(!strcmp(argv[1],"timeout"))M16(0x25f80004u)=0u;
    result=twc_retail_handoff_reset();
    if(!strcmp(argv[1],"normal")) {
        assert(result==0u && M16(0x25f80000u)==1u && status_reads==1u);
        assert(host_sr==0u && release_count==1u);
        assert(M32(0x26000000u)==0x0600094au && M32(0x26000400u)==0x0600094au);
    } else if(!strcmp(argv[1],"timeout")) {
        assert(result==0x62803u && M16(0x25f80000u)==0x81c7u && status_reads==5u);
        assert(host_sr==0xf0u && release_count==0u);
    } else return 2;
    return 0;
}
'''


def host_reset_source():
    """Adapt foreign CPU/firmware boundaries, retaining the production C flow."""
    source=(BOOT/'handoff/twc_retail_handoff.c').read_text()
    adapters={
        '#include "twc_smpc.h"':'',
        '__asm__ volatile ("ldc %0,sr" : : "r"(0xf0u) : "memory");':
            'host_mask_irq(0xf0u);',
        '__asm__ volatile ("nop\\n\\tnop\\n\\tnop\\n\\tnop" : : : "memory");':
            '(void)0;',
        '__asm__ volatile ("ldc %0,vbr" : : "r"(0x06000000u) : "memory");':
            'host_set_vbr(0x06000000u);',
        '__asm__ volatile ("ldc %0,gbr\\n\\tldc %1,sr"\n'
        '                      : : "r"(0xfffffe00u), "r"(0u) : "memory");':
            'host_release_irq(0xfffffe00u,0u);',
        '(void (*)(u32,u32))R32(0x26000300u)':'HOST_HANDLER(R32(0x26000300u))',
        '(void (*)(const void *))R32(0x26000280u)':'HOST_PRIORITY(R32(0x26000280u))',
        '(void (*)(u32))R32(0x26000340u)':'HOST_MASK(R32(0x26000340u))',
    }
    for before,after in adapters.items():
        if before not in source:raise ValueError('Host boundary changed: '+before)
        source=source.replace(before,after)
    return source


class RetailResetDisplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='twc-reset-display-')
        cls.addClassCleanup(cls.temp.cleanup)
        path=Path(cls.temp.name)
        (path/'test.c').write_text(RESET_HARNESS.replace('__RESET_SOURCE__',host_reset_source()))
        cls.binaries={}
        for console in (0,1):
            binary=path/('test-'+str(console))
            result=subprocess.run([shutil.which('cc') or 'cc','-std=c99','-Wall','-Wextra','-Werror',
                '-Wno-int-to-pointer-cast','-DTWC_CONSOLE_MODE='+str(console),
                '-I',str(BOOT),'-I',str(BOOT/'handoff'),str(path/'test.c'),'-o',str(binary)],
                capture_output=True,text=True)
            if result.returncode:raise RuntimeError(result.stderr)
            cls.binaries[console]=binary

    def run_case(self,console,case):
        result=subprocess.run([str(self.binaries[console]),case],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_console_reset_blanks_before_releasing_interrupts(self):self.run_case(1,'normal')
    def test_console_timeout_never_releases_interrupts(self):self.run_case(1,'timeout')
    def test_non_console_reset_keeps_the_same_blank_order(self):self.run_case(0,'normal')

if __name__=='__main__':unittest.main()
