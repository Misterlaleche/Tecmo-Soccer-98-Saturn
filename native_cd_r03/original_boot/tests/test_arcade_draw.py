"""Render the real rectangle API and exercise its overflow-safe progress math."""
from pathlib import Path
import subprocess
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]
HARNESS = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "arcade_draw.h"
static unsigned short bitmap[224][320];
static unsigned calls;
static void rectangle(void *unused,unsigned x,unsigned y,unsigned w,unsigned h,unsigned short c)
{
    unsigned a,b; (void)unused;
    assert(w && h && x+w<=320 && y+h<=224);
    for(b=y;b<y+h;++b) for(a=x;a<x+w;++a) bitmap[b][a]=c;
    ++calls;
}
int main(int argc,char **argv)
{
    unsigned t,n,i,j;
    const unsigned totals[]={0,1,7,31,32,33,100000,0x7fffffffu,0xffffffffu};
    for(t=0;t<sizeof(totals)/sizeof(*totals);++t) for(n=0;n<=128;++n) {
        unsigned total=totals[t];
        unsigned done=(unsigned)((uint64_t)total*n/128u);
        unsigned expected=total?(unsigned)((uint64_t)done*32u/total):0;
        assert(twc_arcade_progress_cells(done,total)==expected);
    }
    assert(twc_arcade_progress_cells(0xffffffffu,1)==32);
    twc_arcade_draw_loading(rectangle,0,argc>1?(unsigned)strtoul(argv[1],0,0):50,100);
    assert(calls>500);
    if(argc>2) {
        FILE *out=fopen(argv[2],"wb"); assert(out);
        fprintf(out,"P6\n320 224\n255\n");
        for(j=0;j<224;++j) for(i=0;i<320;++i) {
            unsigned c=bitmap[j][i];
            unsigned char rgb[3]={(unsigned char)((c&31)*255/31),
                (unsigned char)(((c>>5)&31)*255/31),(unsigned char)(((c>>10)&31)*255/31)};
            assert(fwrite(rgb,1,3,out)==3);
        }
        assert(!fclose(out));
    }
    return 0;
}
'''


class ArcadeDraw(unittest.TestCase):
    def test_real_screen_bounds_and_32bit_progress_limits(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); source=root/'preview.c'; binary=root/'preview'
            source.write_text(HARNESS)
            subprocess.run(['cc','-std=c99','-O2','-Wall','-Wextra','-Werror',
                            '-I',str(BOOT),str(source),'-o',str(binary)],check=True)
            for done in (0,37,100,101):
                subprocess.run([str(binary),str(done)],check=True)


if __name__ == '__main__': unittest.main()
