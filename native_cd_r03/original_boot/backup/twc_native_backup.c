#include "twc_native_backup.h"

static TwcBackupU32 read_be(const volatile TwcBackupU8 *p, unsigned width)
{
    TwcBackupU32 value = 0;
    while (width--) value = (value << 8) | *p++;
    return value;
}

static void write_be(volatile TwcBackupU8 *p, unsigned width, TwcBackupU32 value)
{
    while (width) { p[--width] = (TwcBackupU8)value; value >>= 8; }
}

/* Exact arithmetic of BIOS ROM0ecc..0efa, including its signed-boundary
 * predicate. It is saturating addition for the small positive increments
 * used here; this formulation also preserves its behavior for all u32 inputs. */
static TwcBackupU32 bios_add(TwcBackupU32 old, TwcBackupU32 delta)
{
    TwcBackupU32 result = old + delta;
    return ((old & 0x80000000u) && !(result & 0x80000000u))
        ? 0xffffffffu : result;
}

static void add_stat(TwcNativeBackup *b, unsigned offset, TwcBackupU32 delta)
{
    write_be(b->stats + offset, 4, bios_add(read_be(b->stats + offset, 4), delta));
}

TwcBackupU32 twc_backup_base(TwcNativeBackup *b, unsigned slot)
{
    b->last_error = slot ? TWC_BACKUP_BAD_SLOT : 0;
    return slot ? 0 : TWC_BACKUP_GAME_BASE;
}

int twc_backup_reset_stats(TwcNativeBackup *b,
                           const volatile TwcBackupU8 *w)
{
    unsigned i;
    if (!twc_backup_base(b, w[0x50])) return -(int)b->last_error;
    for (i = 0; i < TWC_BACKUP_STATS_BYTES; ++i) b->stats[i] = 0;
    b->stats[0] = w[0xb8]; b->stats[1] = w[0xb9];
    return 0;
}

int twc_backup_init(TwcNativeBackup *b, const volatile TwcBackupU8 *w)
{
    unsigned i;
    for (i = 0; i < sizeof(*b); ++i) ((TwcBackupU8 *)b)[i] = 0;
    return twc_backup_reset_stats(b, w);
}

TwcBackupU32 twc_backup_access(TwcNativeBackup *b, unsigned mode,
                              TwcBackupU32 address, TwcBackupU32 value)
{
    TwcBackupU32 offset = address - TWC_BACKUP_GAME_BASE;
    unsigned width = (mode & 1u) ? 4u : 2u;
    TwcBackupU8 *data = b->game;
    b->last_error = 0;
    if (mode > 3u) { b->last_error = TWC_BACKUP_BAD_MODE; return 0; }
    if (offset > 2u * TWC_BACKUP_GAME_BYTES - 2u * width) {
        offset = address - TWC_BACKUP_STATS_BASE;
        data = b->stats;
        if (offset > 2u * TWC_BACKUP_STATS_BYTES - 2u * width) {
            b->last_error = TWC_BACKUP_BAD_ADDRESS; return 0;
        }
    }
    if (offset & 1u) { b->last_error = TWC_BACKUP_BAD_ADDRESS; return 0; }
    data += offset >> 1;
    if (mode < 2u) return read_be(data, width);
    write_be(data, width, value);
    return mode == 2u ? 0x0600141cu : 0;
}

int twc_backup_timing(TwcNativeBackup *b, volatile TwcBackupU8 *w,
                      unsigned command, TwcBackupU32 now)
{
    TwcBackupU32 delta, old;
    unsigned offset;
    if (!twc_backup_base(b, w[0x50])) return -(int)b->last_error;
    if (command == 0u) write_be(w + 0x240, 4, now);
    else if (command == 1u) {
        delta = now - read_be(w + 0x240, 4);
        b->elapsed_total = bios_add(b->elapsed_total, delta);
        add_stat(b, 22u, delta);
    } else if (command == 0x10u || command == 0x11u) {
        write_be(w + 0x230u + 4u * (command & 1u), 4, now);
    } else if (command == 0x20u || command == 0x21u) {
        offset = 0x230u + 4u * (command & 1u);
        delta = now - read_be(w + offset, 4);
        add_stat(b, 18u, delta);
        old = read_be(b->stats + 10u, 4);
        if (old < delta) write_be(b->stats + 10u, 4, delta);
        old = read_be(b->stats + 14u, 4);
        if (!old || old > delta) write_be(b->stats + 14u, 4, delta);
    } else {
        b->last_error = TWC_BACKUP_BAD_COMMAND;
        return -(int)b->last_error;
    }
    w[0x53] = 1;
    return 0;
}

void twc_backup_record_start(TwcNativeBackup *b, unsigned continued)
{
    add_stat(b, 2u, 1u);
    if (continued) add_stat(b, 6u, 1u);
}
