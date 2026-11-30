"""The real reader body must preserve bounds, load order and logical identity."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

BOOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BOOT/"tests"))
from test_kernel_display_handoff import function

HARNESS=r'''
#define _GNU_SOURCE
#include <assert.h>
#include <setjmp.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
#define TWC_CONSOLE_MODE 1
#define TWC_CONSOLE_CD_COMPRESSION 1
#define TWC_CONSOLE_KIT_CACHE 1
#define TWC_COMPACT_DIAGNOSTICS 1
#define TWC_RTC_IO_REBASE 0
#include "kernel.h"
#include "backend/twc_cd.h"
#include "console/twc_console.h"
#include "console/lz_codec.h"
#include "console/motion_reuse.h"
#include "fixtures.h"
volatile TwcKernelReport twc_kernel_report;
TwcCdReport twc_cd_status;
static unsigned begin_calls,find_calls,read_calls,trap,encoded=1,bad_hash;
static unsigned cache_gets,cache_puts,cache_hit,cache_corrupt;
static unsigned find_failure,read_failure,trap_caller;
static jmp_buf jumped;
static volatile unsigned char io_flag;
#define R8(A) io_flag
static void __attribute__((noreturn)) stop(u32 code,u32 caller) {trap_caller=caller;trap=code;longjmp(jumped,1);}
void twc_console_loading_begin(void) {
    ++begin_calls;
    assert(!"File IO must not activate a native loading renderer");
}
int twc_cd_find_root(const char *name,TwcCdFile *file) {
    assert(begin_calls==0 && cache_gets==1 && !strcmp(name,"TEXTM1.DAT"));++find_calls;
    if(find_failure){twc_cd_status.code=5;return -1;}
    file->lba=123u|(encoded?TWC_CD_FILE_PACKED:0u);
    file->size=encoded?sizeof(packed_data):sizeof(raw_data);return 0;
}
int twc_cd_read_bytes(twc_cd_u32 lba,twc_cd_u32 length,void *dst,twc_cd_u32 capacity) {
    assert(lba==123u && length<=capacity && begin_calls==0 && find_calls==1);++read_calls;
    if(read_failure){twc_cd_status.code=6;return -1;}
    assert((uintptr_t)dst<0x00300000u || ((uintptr_t)dst>=0x06004000u && (uintptr_t)dst<0x06100000u));
    memcpy(dst,encoded?packed_data:raw_data,length);
    if(bad_hash)((unsigned char *)dst)[length-1]^=1;
    twc_cd_status.requested_bytes=length;twc_cd_status.bytes_copied+=length;return 0;
}
unsigned twc_kit_cache_get(const char *name,void *dst,unsigned capacity,unsigned *expected) {
    assert(begin_calls==0 && !find_calls && !read_calls && !strcmp(name,"TEXTM1.DAT"));++cache_gets;
    if(!cache_hit)return 0;
    assert(capacity>=sizeof(logical_data) && dst==(void *)0x0028c000u);
    memcpy(dst,logical_data,sizeof(logical_data));*expected=LOGICAL_FNV;
    if(cache_corrupt)((unsigned char *)dst)[17]^=1;
    return sizeof(logical_data);
}
void twc_kit_cache_put(const char *name,const void *src,unsigned size,unsigned verified) {
    assert(read_calls==1 && !cache_hit && !strcmp(name,"TEXTM1.DAT"));++cache_puts;
    assert(verified==twc_kernel_report.last_fnv1a32 && size==twc_kernel_report.last_size);
    assert(!memcmp(src,encoded?logical_data:raw_data,size));
}
void twc_transport_unpack(unsigned index,void *dst) {(void)index;(void)dst;assert(!"non-MOTION extent");}
__FUNCTIONS__
int main(int argc,char **argv) {
    void *low=mmap((void *)0x00200000u,0x100000,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED,-1,0);
    void *high=mmap((void *)0x06000000u,0x100000,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED,-1,0);
    char *name=(char *)0x060f0000u;unsigned char *dst=(unsigned char *)0x06080000u;
    assert(argc==2 && low==(void *)0x00200000u && high==(void *)0x06000000u);
    strcpy(name,"TEXTM1.DAT");memset(dst,0xa5,sizeof(logical_data)+16);twc_kernel_report.fs_ready=1;
    if(!strcmp(argv[1],"bounds")) {
        unsigned alias;
        for(alias=0;alias<=0x20000000u;alias+=0x20000000u) {
            assert(destination_capacity((void *)(uintptr_t)(alias+0x002f6648u))==0);
            assert(destination_capacity((void *)(uintptr_t)(alias+0x002f6ffcu))==0);
            assert(destination_capacity((void *)(uintptr_t)(alias+0x002f6644u))==4);
            assert(destination_capacity((void *)(uintptr_t)(alias+0x002f7000u))==0x8000);
            assert(destination_capacity((void *)(uintptr_t)(alias+0x002ff000u))==0);
            assert(destination_capacity((void *)(uintptr_t)(alias+0x002ff7fcu))==0);
            assert(destination_capacity((void *)(uintptr_t)(alias+0x002ff800u))==0x800);
            if(alias)break;
        }
    } else if(!strcmp(argv[1],"raw")) {
        encoded=0;assert(!setjmp(jumped));assert(read_file(name,dst,0x060086c8u,1)==0);
        assert(read_calls==1 && !memcmp(dst,raw_data,sizeof(raw_data)) && dst[sizeof(raw_data)]==0xa5);
        assert(twc_kernel_report.last_size==sizeof(raw_data) && twc_kernel_report.last_lba==123);
        assert(cache_gets==1 && cache_puts==1);
    } else if(!strcmp(argv[1],"packed")) {
        assert(!setjmp(jumped));assert(read_file(name,dst,0x060086c8u,2)==0);
        assert(!memcmp(dst,logical_data,sizeof(logical_data)) && dst[sizeof(logical_data)]==0xa5);
        assert(twc_kernel_report.last_size==sizeof(logical_data) && twc_kernel_report.files[0].file_bytes==sizeof(logical_data));
        assert(twc_kernel_report.last_fnv1a32==LOGICAL_FNV && twc_kernel_report.last_lba==123);
        assert(twc_cd_status.bytes_copied==sizeof(packed_data) && twc_kernel_report.completed_reads==1);
        assert(cache_gets==1 && cache_puts==1);
    } else if(!strcmp(argv[1],"bad_hash")) {
        bad_hash=1;if(!setjmp(jumped)){read_file(name,dst,0,1);assert(!"Expected checksum trap");}
        assert(trap==0x15000003u && twc_kernel_report.completed_reads==0 && cache_puts==0);
    } else if(!strcmp(argv[1],"logical_capacity")) {
        dst=(unsigned char *)0x002f5648u;memset((void *)0x002f6648u,0xa5,32);
        if(!setjmp(jumped)){read_file(name,dst,0,1);assert(!"Expected expansion capacity trap");}
        assert(trap==0x15000002u && read_calls==1);
        for(unsigned i=0;i<32;++i)assert(((unsigned char *)0x002f6648u)[i]==0xa5);
    } else if(!strcmp(argv[1],"hardware")) {
        if(!setjmp(jumped)){read_file(name,(void *)0x05a00000u,0,1);assert(!"Expected packed hardware trap");}
        assert(trap==0x15000001u && read_calls==0);
    } else if(!strcmp(argv[1],"overlay")) {
        if(!setjmp(jumped)){read_file(name,(void *)0x00200000u,0,3);assert(!"Expected packed overlay trap");}
        assert(trap==0x15000001u && read_calls==0);
    } else if(!strcmp(argv[1],"cache_hit")) {
        dst=(unsigned char *)0x0028c000u;cache_hit=1;dst[sizeof(logical_data)]=0xa5;
        assert(!setjmp(jumped));assert(read_file(name,dst,0x060085e6u,1)==0);
        assert(!find_calls && !read_calls && !cache_puts && cache_gets==1);
        assert(twc_kernel_report.last_lba==0 && twc_kernel_report.last_size==sizeof(logical_data));
        assert(twc_kernel_report.last_fnv1a32==LOGICAL_FNV && twc_kernel_report.completed_reads==1);
        assert(!twc_cd_status.bytes_copied && !memcmp(dst,logical_data,sizeof(logical_data)) && dst[sizeof(logical_data)]==0xa5);
    } else if(!strcmp(argv[1],"cache_corrupt")) {
        dst=(unsigned char *)0x0028c000u;cache_hit=cache_corrupt=1;
        if(!setjmp(jumped)){read_file(name,dst,0,1);assert(!"Expected cached checksum trap");}
        assert(trap==0x15000003u && !find_calls && !read_calls && !cache_puts && !twc_kernel_report.completed_reads);
    } else if(!strcmp(argv[1],"reserved")) {
        if(!setjmp(jumped)){read_file(name,(void *)0x002f6648u,0,1);assert(!"Expected reservation trap");}
        assert(trap==(0x13000000u|TWC_CD_NO_CAPACITY) && read_calls==0);
    } else if(!strcmp(argv[1],"find_failure") || !strcmp(argv[1],"read_failure")) {
        find_failure=!strcmp(argv[1],"find_failure");read_failure=!find_failure;
        if(!setjmp(jumped)){read_file(name,dst,0x060086c8u,1);assert(!"Expected original CD failure");}
        assert(trap==(find_failure?0x12000005u:0x14000006u));
        assert(trap_caller==0x060086c8u && twc_kernel_report.files[0].result==(find_failure?5u:6u));
        assert(!twc_kernel_report.completed_reads && !cache_puts);
    } else return 2;
    return 0;
}
'''


class KernelPackedReads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix="twc-kernel-packed-");cls.addClassCleanup(cls.temp.cleanup)
        path=Path(cls.temp.name);source=(BOOT/"kernel.c").read_text()
        functions="\n".join(function(source,n) for n in ("twc_kernel_fnv","destination_capacity","valid_name_pointer","read_fail","read_file"))
        spec=importlib.util.spec_from_file_location("packed_reader_fixture",BOOT/"console/pack_assets.py")
        codec=importlib.util.module_from_spec(spec);spec.loader.exec_module(codec)
        logical=(b"TWC98-KIT-"*5567)[:55668];packed=codec.pack(logical);raw=b"UNCHANGED RAW FILE"*2
        def array(name,data):return "static const unsigned char "+name+"[]={"+",".join(map(str,data))+"};\n"
        (path/"fixtures.h").write_text(array("logical_data",logical)+array("packed_data",packed)+array("raw_data",raw)+f"#define LOGICAL_FNV 0x{codec.fnv(logical):08x}u\n")
        (path/"test.c").write_text(HARNESS.replace("__FUNCTIONS__",functions));cls.binary=path/"test"
        run=subprocess.run(["cc","-std=c99","-O2","-Wall","-Wextra","-Wno-pointer-to-int-cast",
            "-I",str(BOOT),"-I",str(path),str(path/"test.c"),str(BOOT/"console/lz_codec.c"),str(BOOT/"console/motion_reuse.c"),"-o",str(cls.binary)],capture_output=True,text=True)
        if run.returncode:raise RuntimeError(run.stderr)

    def run_case(self,name):
        run=subprocess.run([str(self.binary),name],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_aliases_respect_all_persistent_reservations(self):self.run_case("bounds")
    def test_raw_file_preserves_bytes_without_activating_native_loading(self):self.run_case("raw")
    def test_packed_file_reports_verified_logical_identity(self):self.run_case("packed")
    def test_checksum_mismatch_never_completes_request(self):self.run_case("bad_hash")
    def test_expansion_cannot_cross_runtime_boundary(self):self.run_case("logical_capacity")
    def test_packed_audio_or_video_destination_is_rejected_before_io(self):self.run_case("hardware")
    def test_console_executable_cannot_be_marked_as_packed(self):self.run_case("overlay")
    def test_reserved_destination_never_reaches_cd_io(self):self.run_case("reserved")
    def test_cache_hit_keeps_logical_accounting_without_cd_lookup_or_read(self):self.run_case("cache_hit")
    def test_cache_hit_is_rehashed_before_completing_request(self):self.run_case("cache_corrupt")
    def test_lookup_failure_preserves_result_and_game_caller(self):self.run_case("find_failure")
    def test_read_failure_preserves_result_and_game_caller(self):self.run_case("read_failure")


if __name__=="__main__":unittest.main()
