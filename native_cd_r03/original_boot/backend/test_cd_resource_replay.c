#include "twc_cd_internal.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

static FILE *iso;
static unsigned char expected[1048576];
static twc_cd_u32 guarded[262148];
static unsigned failures, checks;

int twc_cd_hw_read_sectors(twc_cd_u32 lba, twc_cd_u32 count, twc_cd_u32 *dst)
{
    if (lba > TWC_CD_MAX_LBA || !count || count > TWC_CD_BATCH_SECTORS)
        return twc_cd_fail(0xe12);
    if (fseek(iso, (long)lba * 2048, SEEK_SET) ||
        fread(dst, 2048, count, iso) != count)
        return twc_cd_fail(0xe13);
    twc_cd_status.last_lba = lba;
    twc_cd_status.sectors_read += count;
    twc_cd_status.fifo_bytes += count * 2048;
    ++twc_cd_status.batches;
    return 0;
}

static void check(int ok, const char *message)
{
    ++checks;
    if (!ok) { ++failures; fprintf(stderr, "FAIL %s\n", message); }
}

static void load(const char *directory, const char *name, unsigned alignment,
                 unsigned offset, unsigned requested, unsigned phase)
{
    TwcCdFile file;
    char path[512];
    unsigned before = twc_cd_status.batches, metadata, sectors;
    unsigned char *dst = (unsigned char *)guarded + 4 + alignment;
    FILE *source;
    int found = twc_cd_find_root(name, &file);
    check(found == 0, "lookup succeeds");
    if (found) return;
    metadata = twc_cd_status.batches - before;
    if (!requested) requested = file.size;
    check(requested <= sizeof(expected), "source expectation fits");
    if (requested > sizeof(expected)) return;
    snprintf(path, sizeof(path), "%s/%s", directory, name);
    source = fopen(path, "rb");
    check(source != NULL, "frozen source exists");
    if (!source) return;
    check(fseek(source, offset, SEEK_SET) == 0 &&
          fread(expected, 1, requested, source) == requested,
          "frozen expected bytes read exactly");
    fclose(source);
    memset(guarded, 0xee, sizeof(guarded));
    sectors = twc_cd_status.sectors_read;
    check(twc_cd_read_at(file.lba, file.size, offset, dst, requested, requested) == 0,
          "payload read succeeds");
    check(!memcmp(dst, expected, requested) && dst[-1] == 0xee && dst[requested] == 0xee,
          "payload matches frozen source and exact range guards survive");
    printf("%u %s %u %u %u %u %u\n", phase, name, file.lba, requested,
           metadata, twc_cd_status.batches - before - metadata,
           twc_cd_status.sectors_read - sectors);
}

int main(int argc, char **argv)
{
    unsigned initial_batches, initial_sectors, initial_bytes;
    if (argc != 3) return 2;
    iso = fopen(argv[1], "rb");
    if (!iso) return 3;
    twc_cd_reader_reset();
    memset(&twc_cd_status, 0, sizeof(twc_cd_status));
    load(argv[2], "PROGRAM.BIN", 0, 0xbc000, 0x8000, 0);
    load(argv[2], "SG_DRV.DAT", 0, 0, 0, 0);
    load(argv[2], "SE_00.BIN", 0, 0, 0, 0);
    load(argv[2], "SE_00.SEQ", 2, 0, 0, 0);
    load(argv[2], "CEL_OUT.DAT", 0, 0, 0, 0);
    load(argv[2], "TECMO.DAT", 0, 0, 0, 0);
    load(argv[2], "TITLE_W.BIN", 0, 0, 0, 0);
    initial_batches = twc_cd_status.batches;
    initial_sectors = twc_cd_status.sectors_read;
    initial_bytes = twc_cd_status.bytes_copied;
    printf("BOOT %u %u %u\n", initial_batches, initial_sectors, initial_bytes);
    load(argv[2], "MSG_OUT.DAT", 0, 0, 0, 1);
    load(argv[2], "SG_DRV.DAT", 0, 0, 0, 1);
    load(argv[2], "SE_06.BIN", 0, 0, 0, 1);
    load(argv[2], "SE_06.SEQ", 2, 0, 0, 1);
    load(argv[2], "CEL_OUT.DAT", 0, 0, 0, 1);
    load(argv[2], "TEXGM.DAT", 0, 0, 0, 1);
    load(argv[2], "TEXTM0.DAT", 0, 0, 0, 1);
    load(argv[2], "TEXTM15.DAT", 0, 0, 0, 1);
    load(argv[2], "MOTION.DAT", 0, 0, 0, 1);
    load(argv[2], "CUP_CEL.DAT", 0, 0, 0, 1);
    load(argv[2], "POL_CUP.DAT", 0, 0, 0, 1);
    printf("TRANSITION %u %u %u\n", twc_cd_status.batches - initial_batches,
           twc_cd_status.sectors_read - initial_sectors,
           twc_cd_status.bytes_copied - initial_bytes);
    printf("CHECKS %u FAILURES %u\n", checks, failures);
    fclose(iso);
    return failures != 0;
}
