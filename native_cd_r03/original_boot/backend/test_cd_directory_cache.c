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

static twc_cd_u8 disc[512 * 2048];
static twc_cd_u32 output[14000];
static unsigned reads, fail_read, trace[2048], checks, failures;

int twc_cd_hw_read_sectors(twc_cd_u32 lba, twc_cd_u32 n, twc_cd_u32 *dst)
{
    if (reads < sizeof(trace) / sizeof(trace[0])) trace[reads] = lba;
    ++reads;
    if (reads == fail_read) return twc_cd_fail(0xe11);
    if (lba >= 512 || !n || n > TWC_CD_BATCH_SECTORS || n > 512 - lba)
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
    record(disc + 28 * 2048, "FINAL.BIN;1", 154, 10);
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
    check(twc_cd_find_root("FINAL.BIN", &f) == 0, "warm final-sector hint");
    before = reads;
    check(twc_cd_find_root("FIRST.BIN", &f) == 0 && f.lba == 150 && f.size == 7
          && reads - before == 2 && trace[before] == 28 && trace[before + 1] == 23,
          "cyclic scan wraps from last root sector to first");
    check(twc_cd_find_root("FINAL.BIN", &f) == 0, "restore final-sector hint");
    before = reads; f.lba = 0x111; f.size = 0x222;
    check(twc_cd_find_root("FICT.BIN", &f) < 0 && twc_cd_status.code == TWC_CD_NOT_FOUND
          && f.lba == 0x111 && f.size == 0x222 && reads - before == 6,
          "missing name scans bounded full root and does not invent an extent");
    check(trace[before] == 28 && trace[before + 1] == 23 && trace[before + 5] == 27,
          "missing-name scan visits both sides of wrap");
    before = reads;
    check(twc_cd_find_root("FINAL.BIN", &f) == 0 && reads - before == 1
          && trace[before] == 28, "unsuccessful search does not replace successful hint");
    check(twc_cd_find_root("final.bin", &f) < 0 && twc_cd_status.code == TWC_CD_NOT_FOUND,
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
    check(twc_cd_find_root("FINAL.BIN", &f) < 0 && twc_cd_status.code == TWC_CD_BAD_DIRECTORY,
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


/* FINAL/FIRST/FICT above intentionally share the FI family so the historic
 * same-hint wrap/failure checks still test their original behavior. The
 * following cases exercise distinct and colliding hint families explicitly. */
static void names_and_family_collisions(void)
{
    TwcCdFile f;
    const char empty[1] = {0};
    const char one[2] = {'A', 0};
    const char exact[12] = "ABCDEFGHIJKL";
    unsigned before;
    fixture();
    memset(disc + 25 * 2048, 0, 2048);
    record(disc + 25 * 2048, "A;1", 155, 1);
    memset(disc + 24 * 2048, 0, 2048);
    record(disc + 24 * 2048, "ABCDEFGHIJKL;1", 156, 12);
    before = reads;
    check(twc_cd_find_root(empty, &f) < 0 && twc_cd_status.code == TWC_CD_BAD_NAME
          && reads == before, "one-byte empty string rejected before hash access");
    check(twc_cd_find_root("TEXHM1.DAT", &f) == 0, "warm TE family for collision");
    before = reads;
    check(twc_cd_find_root(one, &f) == 0 && f.lba == 155 && f.size == 1
          && reads - before == 6,
          "one-character A collides with TE yet returns its own extent after wrap");
    before = reads;
    check(twc_cd_find_root("TEXHM1.DAT", &f) == 0 && f.lba == 64 && f.size == 55668
          && reads - before == 2,
          "collision updates only starting hint and never fabricates a cached file");
    check(twc_cd_find_root(exact, &f) == 0 && f.lba == 156 && f.size == 12,
          "exact 12-byte nonterminated input stays bounded");
    before = reads;
    check(twc_cd_find_root("AD", &f) < 0 && twc_cd_status.code == TWC_CD_NOT_FOUND
          && reads - before == 6,
          "missing colliding AD family performs one complete bounded scan");
}

static void alternating_families_keep_independent_hints(void)
{
    TwcCdFile f;
    unsigned before;
    fixture();
    check(twc_cd_find_root("TEXHM1.DAT", &f) == 0,
          "warm TE family in relative sector 3");
    check(twc_cd_find_root("FIRST.BIN", &f) == 0,
          "warm distinct FI family in relative sector 0");
    before = reads;
    check(twc_cd_find_root("TEXHM2.DAT", &f) == 0 && f.lba == 153
          && reads - before == 1 && trace[before] == 26,
          "TE hint survives an intervening FI lookup");
    before = reads;
    check(twc_cd_find_root("FIRST.BIN", &f) == 0 && f.lba == 150
          && reads - before == 1 && trace[before] == 23,
          "FI hint survives an intervening TE lookup");
}

static void all_hint_buckets_and_large_root(void)
{
    TwcCdFile f;
    unsigned i, offset = 0, before;
    const char *names[8] = {"H", "A", "B", "C", "D", "E", "F", "G"};
    fixture();
    dual32(disc + 16 * 2048 + 158, 64);
    dual32(disc + 16 * 2048 + 166, 65536);
    memset(disc + 64 * 2048, 0, 65536);
    for (i = 0; i < 8; ++i)
        offset += record(disc + 95 * 2048 + offset, names[i], 180 + i, i + 1);
    for (i = 0; i < 8; ++i)
        check(twc_cd_find_root(names[i], &f) == 0 && f.lba == 180 + i,
              "all eight buckets accept last relative sector31 in max-size root");
    before = reads;
    check(twc_cd_find_root("H", &f) == 0 && reads - before == 1 && trace[before] == 95,
          "relative root sector31 is not truncated to a nibble");
    dual32(disc + 16 * 2048 + 158, 300);
    dual32(disc + 16 * 2048 + 166, 2048);
    memset(disc + 300 * 2048, 0, 2048); offset = 0;
    for (i = 0; i < 8; ++i)
        offset += record(disc + 300 * 2048 + offset, names[i], 200 + i, 20 + i);
    twc_cd_reader_reset();
    for (i = 0; i < 8; ++i) {
        before = reads;
        check(twc_cd_find_root(names[i], &f) == 0 && f.lba == 200 + i && f.size == 20 + i
              && reads - before == (i ? 1 : 2) && trace[reads - 1] == 300,
              "reset clears every bucket and absolute root LBA300 stays32-bit");
    }
    /* The mounting contract explicitly requires reset before a new disc.
     * Without it the reader continues to use validated mounted-disc metadata. */
    dual32(disc + 16 * 2048 + 158, 400);
    memset(disc + 400 * 2048, 0, 2048);
    record(disc + 400 * 2048, "H", 220, 40);
    before = reads;
    check(twc_cd_find_root("H", &f) == 0 && f.lba == 200 && trace[before] == 300,
          "changed PVD is not silently treated as remount without reset");
    twc_cd_reader_reset(); before = reads;
    check(twc_cd_find_root("H", &f) == 0 && f.lba == 220 && f.size == 40
          && reads - before == 2 && trace[before] == 16 && trace[before + 1] == 400,
          "explicit reset observes changed root LBA400");
}

static void failed_root_is_not_persisted(void)
{
    TwcCdFile f;
    unsigned before;
    fixture();
    dual32(disc + 16 * 2048 + 166, 65537);
    check(twc_cd_find_root("H", &f) < 0 && twc_cd_status.code == TWC_CD_BAD_ROOT
          && reads == 1, "root over65536 bytes fails before directory transport");
    dual32(disc + 16 * 2048 + 158, 300);
    dual32(disc + 16 * 2048 + 166, 2048);
    memset(disc + 300 * 2048, 0, 2048);
    record(disc + 300 * 2048, "H", 220, 40);
    before = reads;
    check(twc_cd_find_root("H", &f) == 0 && f.lba == 220 && f.size == 40
          && reads - before == 2 && trace[before] == 16,
          "retry after rejected metadata rereads corrected PVD without stale root");
    fixture();
    fail_read = 3;
    check(twc_cd_find_root("TEXHM1.DAT", &f) < 0 && twc_cd_status.code == 0xe11,
          "failed initial directory transport never manufactures a success");
    fail_read = 0; before = reads;
    check(twc_cd_find_root("TEXHM1.DAT", &f) == 0 && f.lba == 64
          && trace[before] == 23 && reads - before == 4,
          "initial failed search leaves its hint cold with validated root retained");
}

int main(void)
{
    tail_does_not_invalidate_directory_hint();
    same_sector_wrap_and_missing();
    reset_changes_mounted_root();
    corrupt_metadata_is_not_cached_or_skipped();
    transport_failure_and_argument_boundaries();
    names_and_family_collisions();
    alternating_families_keep_independent_hints();
    all_hint_buckets_and_large_root();
    failed_root_is_not_persisted();
    printf("%u checks, %u failures\n", checks, failures);
    return failures != 0;
}
