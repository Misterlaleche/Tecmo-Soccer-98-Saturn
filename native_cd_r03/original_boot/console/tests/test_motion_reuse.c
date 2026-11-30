/* Real reader, decoder, guards and reports. Host files stand in for CD extents. */
#define _GNU_SOURCE
#include <assert.h>
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include "kernel.h"
#include "twc_cd.h"
#include "twc_console.h"
#include "lz_codec.h"
unsigned twc_motion_reuse(volatile TwcFsRecord *, unsigned);
enum { SIZE = 0x85ab8, STORED = 294620, CALLER = 0x060078b2 };
static unsigned char original[SIZE];
#if TWC_CONSOLE_CD_COMPRESSION
static unsigned char before[SIZE + 16];
#endif
static unsigned char *const stage = (void *)0x00200000u;
static FILE *packed, *streams;
static unsigned stream_size, side_finds, side_reads, full_reads, fail_at, corrupt, raw_entry, fault;
static unsigned char flag;
static jmp_buf jumped;
volatile TwcKernelReport twc_kernel_report;
TwcCdReport twc_cd_status;
#define R8(a) flag
static void __attribute__((noreturn)) stop(unsigned code, unsigned caller)
{
    (void)caller;
    fault = code;
    longjmp(jumped, 1);
}
void twc_console_fault(unsigned code, unsigned detail) { stop(code, detail); }

int twc_cd_find_root(const char *name, TwcCdFile *file)
{
    if (!strcmp(name, "MOTION.DAT")) {
        file->size = raw_entry ? SIZE : STORED;
        file->lba = 100 | (raw_entry ? 0 : TWC_CD_FILE_PACKED);
    } else {
        assert(!strcmp(name, "STREAMS.BIN"));
        ++side_finds;
        file->size = stream_size;
        file->lba = 300;
    }
    return 0;
}
int twc_cd_read_bytes(unsigned lba, unsigned size, void *dst, unsigned capacity)
{
    assert(lba == 100 && size <= capacity && dst == stage);
    ++full_reads;
    if (raw_entry) memcpy(dst, original, size);
    else {
        rewind(packed);
        assert(fread(dst, 1, size, packed) == size);
        if (corrupt == 2) stage[size-1] ^= 1; /* wrong logical FNV on fallback */
    }
    twc_cd_status.bytes_copied += size;
    return 0;
}
int twc_cd_read_at(unsigned lba, unsigned size, unsigned offset, void *dst, unsigned bytes, unsigned cap)
{
    ++side_reads;
    assert(lba == 300 && size == stream_size && offset % 2048 == 0 && bytes <= size-offset);
    assert(dst == (side_reads == 1 ? stage : stage + 0x67800));
    assert(cap == (side_reads == 1 ? 0x38000u : 0xd000u) && bytes < cap);
    if (side_reads == fail_at) return -1;
    assert(!fseek(streams, offset, SEEK_SET) && fread(dst, 1, bytes, streams) == bytes);
    if (corrupt && side_reads == 2) stage[0] ^= 1; /* corrupt previously decoded bytes */
    twc_cd_status.bytes_copied += bytes;
    return 0;
}
unsigned twc_kit_cache_get(const char *n, void *p, unsigned cap, unsigned *fnv)
{ (void)n; (void)p; (void)cap; (void)fnv; return 0; }
void twc_kit_cache_put(const char *n, const void *p, unsigned size, unsigned fnv)
{ (void)n; (void)p; (void)size; (void)fnv; }
#include "reader.inc"

static void reset(void)
{
    memcpy(stage, original, SIZE);
    memset(stage, 0xa7, 0x38000);
    memset(stage + 0x67800, 0x91, 0xd000);
    memset(stage + SIZE, 0xa5, 16);
    memset((void *)&twc_kernel_report, 0, sizeof(twc_kernel_report));
    twc_kernel_report.fs_ready = 1;
    full_reads = side_finds = side_reads = fail_at = corrupt = raw_entry = fault = twc_cd_status.bytes_copied = 0;
}

#if TWC_CONSOLE_CD_COMPRESSION
static void misses(void)
{
    TwcFsRecord exact = {.caller=CALLER, .destination=0x200000, .file_bytes=STORED,
                         .lba=100, .result=~0u, .kind=1, .name="MOTION.DAT"};
    for (unsigned i=0; i<10; ++i) {
        TwcFsRecord rec = exact, saved;
        unsigned cap = SIZE;
        reset();
        switch (i) {
        case 0: rec.kind = 2; break;
        case 1: ++rec.caller; break;
        case 2: rec.name[9] = 'X'; break;
        case 3: rec.name[10] = 'X'; break; /* suffix in place of the terminator */
        case 4: ++rec.file_bytes; break;
        case 5: ++rec.destination; break;
        case 6: --cap; break;
        case 7: stage[0x38000] ^= 1; break;
        case 8: stage[0x677ff] ^= 1; break;
        case 9: stage[SIZE-1] ^= 1; break;
        }
        saved = rec;
        memcpy(before, stage, sizeof(before));
        assert(!twc_motion_reuse(&rec, cap));
        assert(!side_finds && !side_reads && !full_reads && !memcmp(stage, before, sizeof(before)));
        assert(!memcmp(&rec, &saved, sizeof(rec)));
    }
}

#endif

int main(int argc, char **argv)
{
    FILE *raw;
    assert(argc == 4);
    assert((raw = fopen(argv[1], "rb")) && fread(original, 1, SIZE, raw) == SIZE && fgetc(raw) == EOF);
    fclose(raw);
    assert((packed = fopen(argv[2], "rb")) && (streams = fopen(argv[3], "rb")));
    assert(!fseek(streams, 0, SEEK_END));
    stream_size = ftell(streams);
    char *name = (void *)0x06040000u;
    assert(mmap(stage, 0x100000, 3, MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED, -1, 0) == stage);
    assert(mmap(name, 4096, 3, MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED, -1, 0) == name);
    strcpy(name, "MOTION.DAT");
    for (unsigned mode=0; mode<9; ++mode) {
        if (!TWC_CONSOLE_CD_COMPRESSION && mode != 4) continue;
        reset();
        if (mode == 1) memcpy(stage + 0x38000, "\x04\x30\x04\x30", 4);
        if (mode == 2) stage[0x677ff] ^= 1;
        if (mode == 3) stage[SIZE-1] ^= 1;
        if (mode == 4) raw_entry = 1;
        if (mode == 5 || mode == 6) fail_at = mode - 4;
        if (mode == 7) corrupt = 1;
        if (mode == 8) { stage[0x38000] ^= 1; corrupt = 2; }
        if (!setjmp(jumped)) read_file(name, stage, CALLER, 1);
        if (mode >= 5) {
            assert(fault == (corrupt ? 0x15000003u : 0x54424004u));
            assert(!twc_kernel_report.completed_reads && full_reads == (mode == 8));
            assert(side_reads == (mode == 8 ? 0u : (corrupt ? 2u : fail_at)));
        } else {
            assert(!fault && twc_kernel_report.completed_reads == 1);
            assert(twc_kernel_report.last_size == SIZE && twc_kernel_report.last_fnv1a32 == 0xb3b80281u);
            assert(twc_kernel_report.last_lba == 100 && twc_kernel_report.files[0].lba == 100);
            assert(twc_kernel_report.files[0].file_bytes == SIZE && !memcmp(stage, original, SIZE));
            assert(full_reads == (mode != 0) && side_reads == (mode == 0 ? 2u : 0u));
            if (!mode) assert(twc_cd_status.bytes_copied > 0 && twc_cd_status.bytes_copied < STORED);
        }
        for (unsigned i=0; i<16; ++i) assert(stage[SIZE+i] == 0xa5);
    }
#if TWC_CONSOLE_CD_COMPRESSION
    misses();
#endif
    fclose(packed); fclose(streams);
    return 0;
}
