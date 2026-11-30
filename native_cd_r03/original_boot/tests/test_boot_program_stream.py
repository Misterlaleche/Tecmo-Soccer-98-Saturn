"""Use the production load_exact and logical FNV loop with an instrumented CD."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_boot_presentation import function

BOOT = Path(__file__).resolve().parents[1]
HARNESS = r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "boot_load.h"
#define BOOT_TOTAL_BYTES 900000u
typedef struct { int size, read_buffer_size, cursor; char *read_buffer; void *lz; } jo_file;
static int sector_count=3, opened_with, fail_open, wrong_size, short_read, corrupt, closes;
static unsigned loaded_bytes, logical_progress;
static unsigned observed_file_bytes, observed_expected_bytes, observed_header_magic, observed_header_bytes;
static int report_ready=1;
static unsigned report[64];
#define REPORT_WORD(B) report[(B)/4u]
static unsigned char destination[65539];
static unsigned char header[8]={0x4a,0x4f,0x4c,0x5a,0,1,0,1};
static void boot_stage(unsigned stage, const char *name) { (void)stage;(void)name; }
void jo_fs_set_read_sector_count(int count) { sector_count=count; }
static int jo_fs_open(jo_file *file, const char *name) {
    (void)name;
    opened_with=sector_count;
    file->read_buffer_size=sector_count*2048;
    file->cursor=0;
    file->size=65537+wrong_size;
    file->read_buffer=(char *)header;file->lz=0;
    return !fail_open;
}
static void jo_fs_close(jo_file *file) { (void)file; ++closes; }
static int read_chunk(void *ctx, void *buffer, unsigned bytes) {
    jo_file *file=ctx;
    unsigned char *out=buffer;
    unsigned i;
    for(i=0;i<bytes;i++) out[i]=(unsigned char)(file->cursor++);
    if(corrupt)out[0]^=1;
    return (int)bytes-short_read;
}
static void progress(void *ctx,unsigned done,unsigned total) {
    (void)ctx; (void)total; logical_progress=done;
}
__OBSERVE_FILE__
__LOAD_EXACT__
int main(void) {
    const unsigned expected=0x1e6d5d1fu;
    int error;
    destination[0]=0xa5; destination[65538]=0x5a;
    if(load_exact("KERNEL.BIN",destination+1,65537,expected,0x20u) || opened_with!=3)
        return puts("initial logical read failed"),1;
    for(int mode=0; mode<5; ++mode) {
        unsigned base=loaded_bytes;
        int closed=closes;
        fail_open=mode==1;wrong_size=mode==2;short_read=mode==3;corrupt=mode==4;
        error=load_exact("BOOTPG.BIN",destination+1,65537,expected,0x30u);
        if(error!=mode || opened_with!=16 || sector_count!=3 || closes-closed!=!fail_open) {
            printf("mode %d error %d opened with %d restored %d closes %d\n", mode,error,opened_with,sector_count,closes-closed);
            return 1;
        }
        if(loaded_bytes!=base+(mode==0 ? 65537u:0u))return 2;
        if(observed_expected_bytes!=65537u || report[0xa4/4]!=65537u)return 7;
        if(fail_open) {
            if(observed_file_bytes || observed_header_magic || observed_header_bytes)return 8;
        } else if(observed_file_bytes!=65537u+(unsigned)wrong_size ||
                  observed_header_magic!=0x4a4f4c5au || observed_header_bytes!=65537u ||
                  report[0xa0/4]!=observed_file_bytes || report[0xa8/4]!=observed_header_magic)return 9;
        if(mode==0 && logical_progress!=base+65537u)return 3;
        if(mode==4 && logical_progress!=base+65536u)return 4;
        if(destination[0]!=0xa5 || destination[65538]!=0x5a)return 5;
    }
    fail_open=wrong_size=short_read=corrupt=0;
    if(load_exact("TRANSFER.BIN",destination+1,65537,expected,0x40u) || opened_with!=3)return 6;
    {
        jo_file file={7,8,0,(char *)1,0};
        observe_opened_file(&file,8);
        if(observed_header_magic || observed_header_bytes)return 10;
        file.size=65537;file.read_buffer_size=7;
        observe_opened_file(&file,65537);
        if(observed_header_magic || observed_header_bytes)return 11;
        file.size=0;file.read_buffer_size=8;file.read_buffer=(char *)header;file.lz=&file;
        observe_opened_file(&file,65537);
        if(observed_header_magic!=0x4a4f4c5au || observed_header_bytes!=65537u)return 12;
        report_ready=0;report[0xa0/4]=0x1234;
        observe_opened_file(0,1);
        if(report[0xa0/4]!=0x1234)return 13;
    }
    return 0;
}
'''


class BootProgramStream(unittest.TestCase):
    def test_scoped_batch_and_logical_checks_on_success_and_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            source = HARNESS.replace("__LOAD_EXACT__", function((BOOT / "main.c").read_text(), "load_exact"))
            source = source.replace("__OBSERVE_FILE__", function((BOOT / "main.c").read_text(), "observe_opened_file"))
            (path / "stream.c").write_text(source)
            subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-DTWC_BOOT_PROGRAM_JOLZ=1",
                            "-I", str(BOOT), str(path / "stream.c"), "-o", str(path / "stream")], check=True)
            run = subprocess.run([str(path / "stream")], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
