/* Only CD hardware, fixed staging address, traps and original parsers are host endpoints. */
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
#include "twc_cd.h"
#include "twc_game_adapters.h"
#include "table_hashes.h"
#if TWC_CONSOLE_CD_COMPRESSION
#include "transport.h"
#endif

static unsigned words[0x38000 / 4 + 2];
static unsigned char *const stage = (unsigned char *)&words[1];
static unsigned char raw[0xf8000];
static FILE *stream;
static unsigned stream_bytes, want_bytes, raw_offset, imports, fault, writes;
static jmp_buf trapped;
volatile TwcGameAdapterReport twc_game_adapter_report;
TwcCdReport twc_cd_status;

enum { NORMAL, MISSING, BAD_TOTAL, IO_ERROR, DAMAGED_DATA, BAD_FNV, BAD_RAW, SHORT_DECODE, BAD_VERSION };
static unsigned mode;

static void fail(unsigned code) { fault = code; longjmp(trapped, 1); }
void twc_console_fault(unsigned code, unsigned detail) { (void)detail; fail(code); }

int twc_cd_find_root(const char *name, TwcCdFile *file)
{
    const char *expected = TWC_CONSOLE_CD_COMPRESSION ? "STREAMS.BIN" : "PROGRAM.BIN";
    if (mode == MISSING || strcmp(name, expected)) { twc_cd_status.code = 1; return -1; }
    file->size = (TWC_CONSOLE_CD_COMPRESSION ? stream_bytes : sizeof(raw)) + (mode == BAD_TOTAL);
    file->lba = mode == BAD_VERSION ? TWC_CD_FILE_PACKED | 10u : 10u;
    return 0;
}

int twc_cd_read_at(unsigned lba, unsigned size, unsigned offset, void *dst, unsigned bytes, unsigned capacity)
{
    unsigned char *p = dst;
    if (mode == IO_ERROR || lba != 10 || offset > size || bytes > size-offset || bytes > capacity
        || bytes > want_bytes || dst != stage) { twc_cd_status.code = 2; return -1; }
    ++writes;
    if (TWC_CONSOLE_CD_COMPRESSION) {
        if ((offset & 2047) || fseek(stream, offset, SEEK_SET) || fread(p, 1, bytes, stream) != bytes)
            return -1;
        if (mode == BAD_RAW) p[bytes-16] = 1;   /* larger than the audited destination */
        if (mode == SHORT_DECODE) {
            /* Valid all-literal TWZ1 with the original expected FNV and a
             * shorter logical length. The decoder deliberately doesn't hash. */
            unsigned body = bytes - 20;
            for (unsigned i=4; i<=12; i+=4) {
                p[body+i] = body >> 24;
                p[body+i+1] = body >> 16;
                p[body+i+2] = body >> 8;
                p[body+i+3] = body;
            }
        }
        if (mode == BAD_FNV) p[bytes-1] ^= 1;  /* valid tokens, forged footer identity */
    } else {
        memcpy(dst, raw+offset, bytes);
    }
    if (mode == DAMAGED_DATA) p[0] ^= 1; /* both tables have a literal prefix */
    return 0;
}

static void import_acct(void *p) { if (want_bytes == 0x38000 && p == stage) ++imports; }
static void import_capa(void *p) { if (want_bytes == 0x8000 && p == stage) ++imports; }
#include "adapter.inc"

static int load(int capa)
{
    unsigned old_calls = twc_game_adapter_report.table_calls;
    unsigned old_completed = twc_game_adapter_report.table_completed;
    want_bytes = capa ? 0x8000 : 0x38000;
    raw_offset = capa ? 0xc0000 : 0xa0000;
    imports = writes = fault = 0;
    memset(words, 0xa5, sizeof(words));
    if (!setjmp(trapped)) {
        if (capa) twc_load_capa_table(); else twc_load_acct_table();
    }
    if (words[0] != 0xa5a5a5a5 || words[1 + want_bytes/4] != 0xa5a5a5a5
        || twc_game_adapter_report.table_calls != old_calls+1
        || twc_game_adapter_report.table_last_raw_offset != raw_offset
        || twc_game_adapter_report.table_last_bytes != want_bytes)
        return 1;
    if (mode != NORMAL)
        return !fault || imports || twc_game_adapter_report.table_completed != old_completed
            || (mode == DAMAGED_DATA && fault != 0x54423001u)
            || ((mode == BAD_FNV || mode == SHORT_DECODE) && fault != 0x54424005u)
            || ((mode == BAD_TOTAL || mode == BAD_VERSION) && writes);
    return fault || imports != 1 || writes != 1 || twc_game_adapter_report.table_completed != old_completed+1
        || twc_game_adapter_report.table_last_fnv1a32 != (capa ? 0x98a6882fu : 0x38d4533cu)
        || memcmp(stage, raw + raw_offset - 0x4000, want_bytes);
}

int main(int argc, char **argv)
{
    FILE *program;
    if (argc != 3 || !(program = fopen(argv[1], "rb")) || fread(raw, 1, sizeof(raw), program) != sizeof(raw))
        return 1;
    fclose(program);
    if (!(stream = fopen(argv[2], "rb")) || fseek(stream, 0, SEEK_END)) return 1;
    stream_bytes = (unsigned)ftell(stream);
    for (mode = NORMAL; mode <= (TWC_CONSOLE_CD_COMPRESSION ? BAD_VERSION : DAMAGED_DATA); ++mode)
        for (int capa=0; capa<2; ++capa)
            if (load(capa)) { fprintf(stderr, "table %d mode %u fault %x\n", capa, mode, fault); return 1; }
#if TWC_CONSOLE_CD_COMPRESSION
    fault = writes = 0;
    mode = NORMAL;
    if (!setjmp(trapped)) twc_transport_unpack(4, stage);
    if (!fault || writes) return 1;
#endif
    return fclose(stream) != 0;
}
