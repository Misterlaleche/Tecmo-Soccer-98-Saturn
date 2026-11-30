"""Filesystem setup must leave video to the already completed retail handoff."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]


def function(source, name):
    match = re.search(r"\b"+name+r"\([^;{}]*\)\s*\{", source)
    if match is None:
        return ""
    start = source.rfind("\n",0,match.start())+1
    at, depth = source.index("{",match.start())+1, 1
    while depth:
        depth += (source[at] == "{")-(source[at] == "}")
        at += 1
    return source[start:at]


HARNESS = r'''
#include <assert.h>
#include <setjmp.h>
#include <string.h>
#define TWC_CONSOLE_MODE 1
#define TWC_CONSOLE_KIT_CACHE 1
#define TWC_COMPACT_DIAGNOSTICS 1
#define TWC_ENABLE_RETAIL_HANDOFF 1
#include "kernel.h"
#include "backend/twc_cd.h"
volatile TwcKernelReport twc_kernel_report;
TwcCdReport twc_cd_status;
static volatile unsigned short mode,status,cells[32];
static volatile unsigned char io_flag;
static unsigned order,reads,trap,diagnostics,cd_fail,cache_resets;
static jmp_buf jumped;
static volatile unsigned short *reg(unsigned address) {
    ++reads;
    if(address==0x25f80000u)return &mode;
    assert(address==0x25f80004u);return &status;
}
#define TWC_HANDOFF_R16(A) (*reg(A))
#define TWC_HANDOFF_WAIT_LIMIT 5u
#include "handoff/twc_retail_handoff.h"
#define R8(A) io_flag
#define TWC_BOOT_STATUS_RESET cells
static void twc_boot_status_reset(volatile unsigned short *p,unsigned calls,unsigned error) {
    assert(p==cells && calls==twc_kernel_report.reset_calls && error==0x62803u);++diagnostics;
}
static void stop(u32 error,u32 caller) { (void)caller;trap=error;longjmp(jumped,1); }
void twc_kit_cache_reset(void) { assert(order==0);++cache_resets; }
int twc_cd_init(void) { assert(order==0 && cache_resets==1);order=1;return cd_fail ? -1:0; }
void twc_console_boot(void) { assert(order==1 && mode==1);order=2; }
__FUNCTIONS__
int main(int argc,char **argv) {
    /* The reset routine has already blanked TVMD, preserving clock one. */
    assert(argc==2);mode=1;status=8;twc_kernel_report.reset_result=0x1234u;
    if(!strcmp(argv[1],"normal")) {
        assert(!setjmp(jumped));assert(twc_fs_init()==0);
        assert(order==2 && mode==1 && reads==0 && twc_kernel_report.fs_ready==1);
        assert(twc_kernel_report.reset_result==0x1234u && io_flag==0 && diagnostics==0);
    } else if(!strcmp(argv[1],"cd_error")) {
        cd_fail=1;twc_cd_status.code=0xa01;
        if(!setjmp(jumped)){twc_fs_init();assert(!"Expected CD failure");}
        assert(trap==0x10000a01 && order==1 && reads==0 && mode==1);
        assert(twc_kernel_report.reset_result==0x1234u && diagnostics==0);
    } else return 2;
    return 0;
}
'''


class KernelDisplayHandoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix="twc-kernel-display-")
        cls.addClassCleanup(cls.temp.cleanup)
        path=Path(cls.temp.name);source=(BOOT / "kernel.c").read_text()
        functions="\n".join(function(source,name) for name in ("reset_result","twc_fs_init"))
        (path/"test.c").write_text(HARNESS.replace("__FUNCTIONS__",functions))
        cls.binary=path/"test"
        run=subprocess.run(["cc","-std=c99","-O2","-Wall","-Wextra",
            "-Wno-pointer-to-int-cast","-Wno-unused-function","-I",str(BOOT),
            str(path/"test.c"),"-o",str(cls.binary)],capture_output=True,text=True)
        if run.returncode:raise RuntimeError(run.stderr)

    def run_case(self,name):
        run=subprocess.run([str(self.binary),name],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_fs_and_console_boot_do_not_touch_video_or_repeat_reset(self):self.run_case("normal")
    def test_cd_failure_never_touches_video_or_enters_console(self):self.run_case("cd_error")


if __name__ == "__main__":unittest.main()
