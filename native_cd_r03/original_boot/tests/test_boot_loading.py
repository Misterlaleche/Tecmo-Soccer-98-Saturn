"""Real bounded chunk reads and failure progress, without Jo or SH-2 hardware."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]
HARNESS = r'''
#include <assert.h>
#include <string.h>
#include "boot_load.h"
typedef struct Fixture {
    unsigned cursor, requests[8], count, observed[10], events, total;
    int short_read, over_read;
} Fixture;
static unsigned char destination[100002];
static int read_bytes(void *opaque, void *to, unsigned bytes)
{
    Fixture *f = opaque; unsigned i, n = f->short_read ? 7u : bytes;
    assert(bytes <= 32768u); f->requests[f->count++] = bytes;
    for (i=0; i<n; ++i) ((unsigned char *)to)[i] = (unsigned char)(f->cursor++);
    return f->over_read ? (int)(bytes+1u) : (int)n;
}
static void progress(void *opaque, unsigned done, unsigned total)
{
    Fixture *f = opaque;
    assert(total == 100123u); assert(done <= total);
    if (f->events) assert(done >= f->observed[f->events-1]);
    f->observed[f->events++] = done; f->total = total;
}
static void success(void)
{
    Fixture f = {0}; unsigned i;
    memset(destination,0xa5,sizeof(destination));
    assert(twc_boot_load(&f,read_bytes,destination+1,100000,0x2fee35e5u,progress,123,100123)==0);
    assert(f.count==4 && f.requests[0]==32768 && f.requests[3]==1696);
    assert(f.events==5 && f.observed[0]==123 && f.observed[1]==32891);
    assert(f.observed[3]==98427 && f.observed[4]==100123);
    for(i=0;i<100000;++i) assert(destination[i+1]==(unsigned char)i);
    assert(destination[0]==0xa5 && destination[100001]==0xa5);
}
static void wrong_hash(void)
{
    Fixture f = {0};
    assert(twc_boot_load(&f,read_bytes,destination+1,100000,0,progress,123,100123)==4);
    assert(f.events==4 && f.observed[3]==98427); /* last block is not advertised as verified */
}
static void failed_read(int over)
{
    Fixture f = {0}; f.short_read=!over; f.over_read=over;
    assert(twc_boot_load(&f,read_bytes,destination+1,100000,0,progress,123,100123)==3);
    assert(f.count==1 && f.events==1 && f.observed[0]==123);
}
int main(int argc,char **argv)
{
    assert(argc==2);
    if(!strcmp(argv[1],"success"))success();
    else if(!strcmp(argv[1],"hash"))wrong_hash();
    else if(!strcmp(argv[1],"short"))failed_read(0);
    else if(!strcmp(argv[1],"oversize"))failed_read(1);
    else return 2;
    return 0;
}
'''

class BootLoading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='twc-boot-load-')
        cls.addClassCleanup(cls.temp.cleanup)
        source = Path(cls.temp.name)/'test.c'
        source.write_text(HARNESS)
        cls.binary = Path(cls.temp.name)/'test'
        result = subprocess.run([shutil.which('cc') or 'cc','-std=c99','-Wall','-Wextra','-Werror',
                                 '-I',str(BOOT),str(source),'-o',str(cls.binary)],capture_output=True,text=True)
        if result.returncode: raise RuntimeError(result.stderr)

    def check_case(self, name):
        result = subprocess.run([str(self.binary),name],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_verified_chunks_advance_with_exact_size_and_bounds(self): self.check_case('success')
    def test_hash_failure_never_reports_final_block_complete(self): self.check_case('hash')
    def test_short_read_stops_without_claiming_full_request(self): self.check_case('short')
    def test_oversize_reader_result_is_rejected(self): self.check_case('oversize')

if __name__ == '__main__': unittest.main()
