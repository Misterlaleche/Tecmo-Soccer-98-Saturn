/* Host test of the real reader with a bounded sector transport. No CD hardware
 * or command timing is simulated. From this directory:
 * cc -std=c99 -O2 -Wall -Wextra -Werror test_cd_directory_cache.c twc_cd_reader.c -o /tmp/test_cd_directory_cache
 * /tmp/test_cd_directory_cache
 */
#include "twc_cd_internal.h"
#include <stdio.h>
#include <string.h>

/* Weak only so the pre-change reader can demonstrate the intended RED result. */
extern void twc_cd_reader_reset(void) __attribute__((weak));

static twc_cd_u8 disc[256 * 2048];
static twc_cd_u32 output[14000];
static unsigned reads, fail_read, trace[256], checks, failures;

int twc_cd_hw_read_sectors(twc_cd_u32 lba, twc_cd_u32 n, twc_cd_u32 *dst)
{
    if (reads < sizeof(trace) / sizeof(trace[0])) trace[reads] = lba;
    ++reads;
    if (reads == fail_read) return twc_cd_fail(0xe11);
    if (lba >= 256 || !n || n > 32 || n > 256 - lba)
        return twc_cd_fail(0xe12);
    memcpy(dst, disc + lba * 2048, n * 2048);
    return 0;
}

static void check(int ok, const char *name)
{
    ++checks;
    if (!ok) { ++failures; printf("FAIL %s\n", name); }
}

static void dual32(twc_cd_u8 *p, twc_cd_u32 value)
{
    unsigned i;
    for (i = 0; i < 4; ++i) {
        p[i] = (twc_cd_u8)(value >> (i * 8));
        p[4 + i] = (twc_cd_u8)(value >> ((3 - i) * 8));
    }
}

static unsigned record(twc_cd_u8 *p, const char *name, unsigned lba, unsigned size)
{
    unsigned n = (unsigned)strlen(name), bytes = 33 + n + !(n & 1);
    memset(p, 0, bytes);
    p[0] = (twc_cd_u8)bytes;
    dual32(p + 2, lba); dual32(p + 10, size);
    p[28] = p[31] = 1;
    p[32] = (twc_cd_u8)n;
    memcpy(p + 33, name, n);
    return bytes;
}

static void fixture(void)
{
    unsigned i, next;
    twc_cd_u8 *pvd = disc + 16 * 2048;
    if (twc_cd_reader_reset) twc_cd_reader_reset();
    reads = fail_read = 0;
    memset(&twc_cd_status, 0, sizeof(twc_cd_status));
    for (i = 0; i < sizeof(disc); ++i) disc[i] = (twc_cd_u8)(i * 29u + i / 257u);
    memset(output, 0xee, sizeof(output));
    memset(pvd, 0, 2048);
    pvd[0] = 1; memcpy(pvd + 1, "CD001", 5); pvd[6] = 1;
    pvd[156] = 34; pvd[181] = 2;
    dual32(pvd + 158, 23); dual32(pvd + 166, 6 * 2048);
    memset(disc + 23 * 2048, 0, 6 * 2048);
    record(disc + 23 * 2048, "FIRST.BIN;1", 150, 7);
    record(disc + 24 * 2048, "MIDDLE.BIN;1", 151, 8);
    record(disc + 25 * 2048, "SAMPLE.DAT;1", 152, 9);
    next = record(disc + 26 * 2048, "TEXHM1.DAT;1", 64, 55668);
    record(disc + 26 * 2048 + next, "TEXHM2.DAT;1", 153, 11);
    record(disc + 27 * 2048, "TEXTM7.DAT;1", 100, 55668);
    record(disc + 28 * 2048, "LAST.BIN;1", 154, 10);
}

static void tail_does_not_invalidate_directory_hint(void)
{
    TwcCdFile f = {0, 0};
    unsigned before;
    fixture();
    check(twc_cd_find_root("TEXHM1.DAT", &f) == 0 && f.lba == 64 && f.size == 55668,
          "first team asset resolves through valid ISO metadata");
    check(twc_cd_read_bytes(f.lba, f.size, output, sizeof(output)) == 0
          && !memcmp(output, disc + 64 * 2048, 55668)
          && ((twc_cd_u8 *)output)[55668] == 0xee,
          "unaligned payload tail overwrites scratch without overwriting output guard");
    before = reads;
    check(twc_cd_find_root("TEXTM7.DAT", &f) == 0 && f.lba == 100 && f.size == 55668,
          "next team asset remains correct after payload scratch reuse");
    check(reads - before <= 2 && trace[before] == 26 && trace[before + 1] == 27,
          "next team asset needs at most two directory reads, without another PVD");
}

static void same_sector_wrap_and_missing(void)
{
    TwcCdFile f = {0, 0};
    unsigned before;
    fixture();
    check(twc_cd_find_root("TEXHM1.DAT", &f) == 0, "warm same-sector lookup");
    before = reads;
    check(twc_cd_find_root("TEXHM2.DAT", &f) == 0 && f.lba == 153 && f.size == 11
          && reads - before == 1 && trace[before] == 26,
          "same directory sector needs one fresh read");
    check(twc_cd_find_root("LAST.BIN", &f) == 0, "warm final-sector hint");
    before = reads;
    check(twc_cd_find_root("FIRST.BIN", &f) == 0 && f.lba == 150 && f.size == 7
          && reads - before == 2 && trace[before] == 28 && trace[before + 1] == 23,
          "cyclic scan wraps from last root sector to first");
    check(twc_cd_find_root("LAST.BIN", &f) == 0, "restore final-sector hint");
    before = reads; f.lba = 0x111; f.size = 0x222;
    check(twc_cd_find_root("MISSING.BIN", &f) < 0 && twc_cd_status.code == TWC_CD_NOT_FOUND
          && f.lba == 0x111 && f.size == 0x222 && reads - before == 6,
          "missing name scans bounded full root and does not invent an extent");
    check(trace[before] == 28 && trace[before + 1] == 23 && trace[before + 5] == 27,
          "missing-name scan visits both sides of wrap");
    before = reads;
    check(twc_cd_find_root("LAST.BIN", &f) == 0 && reads - before == 1
          && trace[before] == 28, "unsuccessful search does not replace successful hint");
    check(twc_cd_find_root("last.bin", &f) < 0 && twc_cd_status.code == TWC_CD_NOT_FOUND,
          "cached lookup remains case-sensitive");
}

static void reset_changes_mounted_root(void)
{
    TwcCdFile f = {0, 0};
    unsigned before;
    fixture();
    check(twc_cd_find_root("TEXHM1.DAT", &f) == 0, "warm root before reset");
    check(twc_cd_reader_reset != 0, "production reader exposes reset API");
    if (!twc_cd_reader_reset) return;
    twc_cd_reader_reset();
    dual32(disc + 16 * 2048 + 158, 43);
    dual32(disc + 16 * 2048 + 166, 2048);
    memset(disc + 43 * 2048, 0, 2048);
    record(disc + 43 * 2048, "NEW.BIN;1", 160, 3);
    before = reads;
    check(twc_cd_find_root("NEW.BIN", &f) == 0 && f.lba == 160 && f.size == 3
          && reads - before == 2 && trace[before] == 16 && trace[before + 1] == 43,
          "reset rereads PVD and discards stale root extent and sector hint");
}

static void corrupt_metadata_is_not_cached_or_skipped(void)
{
    TwcCdFile f = {0, 0};
    unsigned before;
    fixture(); disc[16 * 2048 + 1] = 'X';
    check(twc_cd_find_root("TEXHM1.DAT", &f) < 0 && twc_cd_status.code == TWC_CD_BAD_PVD,
          "bad PVD signature rejected");
    disc[16 * 2048 + 1] = 'C'; before = reads;
    check(twc_cd_find_root("TEXHM1.DAT", &f) == 0 && trace[before] == 16,
          "rejected PVD was not cached");
    fixture(); disc[16 * 2048 + 162] ^= 1;
    check(twc_cd_find_root("TEXTM7.DAT", &f) < 0 && twc_cd_status.code == TWC_CD_BAD_ROOT,
          "root endian mismatch rejected");
    disc[16 * 2048 + 162] ^= 1; before = reads;
    check(twc_cd_find_root("TEXTM7.DAT", &f) == 0 && trace[before] == 16,
          "invalid root was not cached");
    fixture();
    check(twc_cd_find_root("TEXHM1.DAT", &f) == 0, "warm metadata before corrupt record");
    disc[27 * 2048] = 33; before = reads;
    check(twc_cd_find_root("TEXTM7.DAT", &f) < 0 && twc_cd_status.code == TWC_CD_BAD_DIRECTORY
          && reads - before == 2, "fresh directory record is validated with a warm hint");
    fixture(); disc[26 * 2048 + 6] ^= 1;
    check(twc_cd_find_root("TEXHM1.DAT", &f) < 0 && twc_cd_status.code == TWC_CD_BAD_DIRECTORY,
          "matching file extent endian mismatch rejected");
    fixture(); disc[26 * 2048 + 25] = 0x80;
    check(twc_cd_find_root("TEXHM1.DAT", &f) < 0 && twc_cd_status.code == TWC_CD_UNSUPPORTED_FILE,
          "matching multi-extent file rejected");
    fixture(); disc[26 * 2048 + 26] = 1;
    check(twc_cd_find_root("TEXHM1.DAT", &f) < 0 && twc_cd_status.code == TWC_CD_UNSUPPORTED_FILE,
          "matching interleaved file rejected");
    fixture(); disc[26 * 2048 + 1] = 1;
    check(twc_cd_find_root("TEXHM1.DAT", &f) < 0 && twc_cd_status.code == TWC_CD_UNSUPPORTED_FILE,
          "matching extended-attribute file rejected");
    fixture(); dual32(disc + 16 * 2048 + 166, 5 * 2048 + 43);
    check(twc_cd_find_root("LAST.BIN", &f) < 0 && twc_cd_status.code == TWC_CD_BAD_DIRECTORY,
          "last partial root sector cannot exceed directory byte bound");
    fixture(); dual32(disc + 16 * 2048 + 158, TWC_CD_MAX_LBA);
    check(twc_cd_find_root("FIRST.BIN", &f) < 0 && twc_cd_status.code == TWC_CD_BAD_LBA
          && reads == 1, "entire root LBA span checked before directory transport");
}

static void transport_failure_and_argument_boundaries(void)
{
    TwcCdFile f = {0, 0};
    unsigned before;
    fixture(); fail_read = 1;
    check(twc_cd_find_root("TEXHM1.DAT", &f) < 0 && twc_cd_status.code == 0xe11,
          "PVD transport failure reaches caller");
    fail_read = 0; before = reads;
    check(twc_cd_find_root("TEXHM1.DAT", &f) == 0 && trace[before] == 16,
          "failed PVD transport does not establish a cache");
    before = reads; fail_read = before + 2;
    check(twc_cd_find_root("TEXTM7.DAT", &f) < 0 && twc_cd_status.code == 0xe11,
          "directory transport failure reaches caller with warm metadata");
    fail_read = 0; before = reads;
    check(twc_cd_find_root("TEXHM1.DAT", &f) == 0 && reads - before == 1
          && trace[before] == 26, "failed directory search preserves last successful hint");
    before = reads;
    check(twc_cd_find_root("TEXTM7.DAT", &f) == 0 && f.lba == 100
          && reads - before == 2, "successful retry rereads directory after failure");
    before = reads;
    check(twc_cd_find_root(0, &f) < 0 && twc_cd_status.code == TWC_CD_BAD_NAME
          && reads == before, "null name rejected without I/O");
    check(twc_cd_find_root("FIRST.BIN", 0) < 0 && twc_cd_status.code == TWC_CD_BAD_NAME
          && reads == before, "null output rejected without I/O");
}

int main(void)
{
    tail_does_not_invalidate_directory_hint();
    same_sector_wrap_and_missing();
    reset_changes_mounted_root();
    corrupt_metadata_is_not_cached_or_skipped();
    transport_failure_and_argument_boundaries();
    printf("%u checks, %u failures\n", checks, failures);
    return failures != 0;
}
