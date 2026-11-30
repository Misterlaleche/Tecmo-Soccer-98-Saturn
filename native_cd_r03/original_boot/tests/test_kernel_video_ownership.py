"""The native tick must sample input and apply CRT without acquiring loading video."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BOOT/"tests"))
from test_kernel_display_handoff import function

HARNESS = r'''
#include <assert.h>
#include <setjmp.h>
#include <string.h>
#define TWC_START_EDGE_LATCH 1
#define TWC_CONSOLE_MODE 1
#include "kernel.h"
volatile TwcKernelReport twc_kernel_report;
static unsigned char twc_stv_window[1024];
static unsigned twc_native_input_state,twc_native_frame_state;
static unsigned order,bridge_calls,edges,crt,loading,trap;
static int bridge_result;
static jmp_buf failed;
static int twc_bridge_tick(void *window,unsigned *input,unsigned *frame) {
    assert(!order && window==twc_stv_window && input==&twc_native_input_state
           && frame==&twc_native_frame_state);
    order=1;++bridge_calls;return bridge_result;
}
static void twc_start_edges_latch(void) {assert(order==1);order=2;++edges;}
static void twc_console_crt_apply(void) {assert(order==2);order=3;++crt;}
static void twc_console_runtime_tick(void) {++loading;}
static void stop(unsigned code,unsigned caller) {(void)caller;trap=code;longjmp(failed,1);}
__FUNCTION__
int main(int argc,char **argv) {
    assert(argc==2);
    if(!strcmp(argv[1],"frames")) {
        for(unsigned i=0;i<120;++i) {order=0;native_tick_service();}
        assert(bridge_calls==120 && edges==120 && crt==120 && order==3);
        assert(loading==0 && "Native VBlank must not render a loading overlay");
        assert(!trap);
    } else if(!strcmp(argv[1],"input_error")) {
        bridge_result=-7;
        if(!setjmp(failed)){native_tick_service();assert(!"Expected input fault");}
        assert(trap==0x61000007 && twc_kernel_report.trap_slot==0x06000610);
        assert(bridge_calls==1 && !edges && !crt && !loading);
    } else return 2;
    return 0;
}
'''


class KernelVideoOwnership(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix="twc-kernel-video-")
        cls.addClassCleanup(cls.temp.cleanup)
        path=Path(cls.temp.name)
        actual=function((BOOT/"kernel.c").read_text(),"native_tick_service")
        (path/"test.c").write_text(HARNESS.replace("__FUNCTION__",actual))
        cls.binary=path/"test"
        run=subprocess.run(["cc","-std=c99","-O2","-Wall","-Wextra",
            "-Wno-pointer-to-int-cast","-Wno-unused-function","-I",str(BOOT),
            str(path/"test.c"),"-o",str(cls.binary)],capture_output=True,text=True)
        if run.returncode:raise RuntimeError(run.stderr)

    def run_case(self,name):
        run=subprocess.run([str(self.binary),name],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_native_frames_keep_input_and_crt_without_loading(self):self.run_case("frames")
    def test_input_fault_stops_before_any_video_callback(self):self.run_case("input_error")


if __name__=="__main__":unittest.main()
