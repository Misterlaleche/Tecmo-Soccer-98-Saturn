"""Run the real bootstrap entry/callback against deferred Jo VBlank publication."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

BOOT=Path(__file__).resolve().parents[1]


def function(source,name):
    match=re.search(r"\b"+name+r"\([^;{}]*\)\s*\{",source)
    if match is None:raise ValueError("Missing production function: "+name)
    start=source.rfind("\n",0,match.start())+1
    at,depth=source.index("{",match.start())+1,1
    while depth:
        depth+=(source[at]=="{")-(source[at]=="}")
        at+=1
    return source[start:at]


HARNESS=r'''
#include <assert.h>
#include <limits.h>
#include <setjmp.h>
#include <stdint.h>
#include <string.h>
#define JO_COLOR_Black 0x8000u
#define JO_TV_WIDTH 352u
#define JO_VDP2_WIDTH 512u
#define BOOT_TOTAL_BYTES 100000u
#define TIMEOUT 16u
#define twc_arcade_draw_loading actual_arcade_draw_loading
#include "arcade_draw.h"
#undef twc_arcade_draw_loading
static unsigned short pixels[512u*256u];
static unsigned short *__jo_vdp2_nbg1_bitmap;
static int launched,diagnostic_visible;
static unsigned load_error;
static unsigned hardware_on,shadow_on,vblanks,polls,stalled,pending_init_on;
static unsigned off_requested,off_published,on_requested,complete,presented,io_calls;
static unsigned clear_calls,rectangles,fatal_code,run_calls;
static void (*frame_callback)(void);
static jmp_buf finished;

static void publish_vblank(void)
{
    if(stalled)return;
    ++vblanks;
    hardware_on=shadow_on;
    if(off_requested && !hardware_on)off_published=1u;
    if(hardware_on && on_requested) {
        assert(complete);
        ++presented;
    }
}
static void jo_core_init(unsigned color)
{
    assert(color==JO_COLOR_Black);
    /* SDK tv_on can still be pending or already have reached a VBlank. */
    hardware_on=pending_init_on ? 0u:1u;
    shadow_on=1u;
}
static void jo_core_tv_off(void)
{
    assert(!clear_calls && !rectangles);
    shadow_on=0u;off_requested=1u;polls=0u;
}
static unsigned jo_core_get_vblank_count(void)
{
    /* A request is not a publication: several reads see the old counter. */
    if(++polls==4u)publish_vblank();
    return vblanks;
}
static void jo_clear_screen(void)
{
    assert(off_published && !hardware_on);
    publish_vblank();
    assert(!hardware_on);
    ++clear_calls;
}
static void jo_vdp2_clear_bitmap_nbg1(unsigned short color)
{
    unsigned i;
    assert(clear_calls==1u && off_published && !hardware_on);
    __jo_vdp2_nbg1_bitmap=pixels;
    for(i=0;i<512u*256u;++i)pixels[i]=color;
    publish_vblank();
    assert(!hardware_on);
}
__RECTANGLE__
static void observed_rectangle(void *context,unsigned x,unsigned y,
                               unsigned width,unsigned height,unsigned short color)
{
    /* The real artwork crosses VBlanks; it must stay invisible throughout. */
    if(!(rectangles%97u))publish_vblank();
    assert(!hardware_on && off_published);
    boot_rectangle(context,x,y,width,height,color);
    ++rectangles;
}
static void twc_arcade_draw_loading(TwcArcadeRect rectangle,void *context,
                                   unsigned done,unsigned total)
{
    assert(rectangle==boot_rectangle && !hardware_on && done==0u);
    actual_arcade_draw_loading(observed_rectangle,context,done,total);
    assert(rectangles>100u);
    complete=1u;
}
static void jo_core_tv_on(void)
{
    assert(complete && !hardware_on && off_published);
    shadow_on=1u;on_requested=1u;
    /* Keep hardware off until the next published VBlank. */
}
static void boot_stage(unsigned stage,const char *label)
{
    assert(stage==1u && !strcmp(label,"SDK READY") && complete);
}
static int jo_core_add_callback(void (*callback)(void))
{
    frame_callback=callback;
    return 1;
}
static void run_probe(void)
{
    assert(complete && presented && hardware_on);
    ++io_calls;
}
static void show_load_error(unsigned error) { (void)error;assert(!"Unexpected load failure"); }
static void fatal(unsigned error) __attribute__((noreturn));
static void fatal(unsigned error)
{
    fatal_code=error;
    longjmp(finished,1);
}
static void jo_core_run(void)
{
    ++run_calls;
    assert(complete && on_requested && !hardware_on && frame_callback);
    /* A callback can occur before the queued display-on reaches VBlank. */
    frame_callback();
    assert(io_calls==0u);
    publish_vblank();
    assert(presented==1u && hardware_on);
    frame_callback();
    assert(io_calls==1u);
}
__TICK__
__MAIN__
int main(int argc,char **argv)
{
    assert(argc==2);
    vblanks=!strcmp(argv[1],"wrap") ? UINT_MAX:37u;
    stalled=!strcmp(argv[1],"stalled");
    pending_init_on=!strcmp(argv[1],"pending");
    if(!setjmp(finished))jo_main();
    if(stalled) {
        assert(fatal_code && !clear_calls && !rectangles && !run_calls && !io_calls);
        assert(!on_requested);
    } else {
        assert(!fatal_code && off_published && complete && presented==1u && io_calls==1u);
        assert(clear_calls==1u && run_calls==1u && polls>=4u);
    }
    return 0;
}
'''


class BootPresentation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix="twc-boot-presentation-")
        cls.addClassCleanup(cls.temp.cleanup)
        path=Path(cls.temp.name)
        source=(BOOT/"main.c").read_text()
        harness=HARNESS
        for marker,name in (("__RECTANGLE__","boot_rectangle"),("__TICK__","tick"),("__MAIN__","jo_main")):
            harness=harness.replace(marker,function(source,name))
        (path/"test.c").write_text(harness)
        cls.binary=path/"test"
        result=subprocess.run([shutil.which("cc") or "cc","-std=c99","-Wall","-Wextra",
            "-Werror","-Wno-unused-function","-I",str(BOOT),str(path/"test.c"),"-o",str(cls.binary)],
            capture_output=True,text=True)
        if result.returncode:raise RuntimeError(result.stderr)

    def run_case(self,case):
        result=subprocess.run([str(self.binary),case],capture_output=True,text=True,timeout=5)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_waits_for_actual_off_publication_before_drawing_and_io(self):self.run_case("normal")
    def test_pending_sdk_on_cannot_publish_partial_artwork(self):self.run_case("pending")
    def test_vblank_counter_wrap_does_not_skip_the_wait(self):self.run_case("wrap")
    def test_stalled_publication_stops_before_drawing_or_loading(self):self.run_case("stalled")


if __name__=="__main__":unittest.main()
