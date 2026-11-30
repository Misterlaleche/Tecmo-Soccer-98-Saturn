#include "twc_smpc.h"
#include "twc_game_adapters.h"
#include "twc_cd.h"
#if TWC_CONSOLE_CD_COMPRESSION
#include "../console/transport.h"
#endif

#define R8(A) (*(volatile unsigned char *)(A))
#define WAIT_LIMIT 0x01000000u

volatile TwcGameAdapterReport twc_game_adapter_report;

static void fail(unsigned error) __attribute__((noreturn));
static void fail(unsigned error)
{
    __asm__ volatile ("ldc %0,sr" : : "r"(0xf0u) : "memory");
    twc_game_adapter_report.error = error;
    for (;;) __asm__ volatile ("nop");
}


void twc_sound_port_command(unsigned shadow)
{
    const unsigned command = (shadow & 0x10u) ? 7u : 6u;
    twc_game_adapter_report.magic = 0x54574134u; /* TWA4 */
    ++twc_game_adapter_report.sound_calls;
    twc_game_adapter_report.sound_last_shadow = shadow & 0xffu;
    twc_game_adapter_report.sound_last_command = command;
    if (!twc_wait_smpc()) fail(0x534e4401u);
    R8(0x20100063u) = 1u;
    R8(0x2010001fu) = (unsigned char)command;
    if (!twc_wait_smpc()) fail(0x534e4402u);
    twc_game_adapter_report.sound_last_response = R8(0x2010005fu);
    if (twc_game_adapter_report.sound_last_response != command)
        fail(0x534e4403u);
    if (command == 7u) ++twc_game_adapter_report.sound_off_calls;
    else ++twc_game_adapter_report.sound_on_calls;
}

static unsigned fnv(const volatile unsigned char *data, unsigned bytes)
{
    unsigned value = 2166136261u;
    while (bytes--) { value ^= *data++; value *= 16777619u; }
    return value;
}

static void load_table(unsigned raw_offset, unsigned bytes, unsigned expected)
{
    twc_game_adapter_report.magic = 0x54574134u;
    ++twc_game_adapter_report.table_calls;
    twc_game_adapter_report.table_last_raw_offset = raw_offset;
    twc_game_adapter_report.table_last_bytes = bytes;
#if TWC_CONSOLE_CD_COMPRESSION
    twc_transport_unpack(raw_offset == 0xa0000u ? TWC_STREAM_ACCT : TWC_STREAM_CAPA, (void *)0x00200000u);
#else
    TwcCdFile file;
    if (twc_cd_find_root("PROGRAM.BIN", &file) != 0)
        fail(0x54420000u | twc_cd_status.code);
    if (file.size != 0xf8000u) fail(0x54421001u);
    if (twc_cd_read_at(file.lba, file.size, raw_offset - 0x4000u,
                       (void *)0x00200000u, bytes, 0x100000u) != 0)
        fail(0x54422000u | twc_cd_status.code);
#endif
    twc_game_adapter_report.table_last_fnv1a32 =
        fnv((const volatile unsigned char *)0x00200000u, bytes);
    if (twc_game_adapter_report.table_last_fnv1a32 != expected)
        fail(0x54423001u);
    ++twc_game_adapter_report.table_completed;
}

/* Constants are emitted by audit_adapters.py from the hash-gated supplied EPR.
   The original table decoders and their DMA/copy operations remain unchanged. */
#include "table_hashes.h"
void twc_load_acct_table(void)
{
    load_table(0xa0000u, 0x38000u, TWC_ACCT_TABLE_FNV);
    ((void (*)(void *))0x0603fec0u)((void *)0x00200000u);
}

void twc_load_capa_table(void)
{
    load_table(0xc0000u, 0x8000u, TWC_CAPA_TABLE_FNV);
    ((void (*)(void *))0x06040044u)((void *)0x00200000u);
}
