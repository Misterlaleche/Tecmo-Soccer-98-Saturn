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
if __name__=='__main__':unittest.main()
