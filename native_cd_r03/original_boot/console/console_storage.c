#include "console_storage.h"

#include <stddef.h>

#ifndef TWC_CONSOLE_STORAGE_WAIT_LIMIT
#define TWC_CONSOLE_STORAGE_WAIT_LIMIT 0x01000000u
#endif

#define BIOS_BUP_TABLE 0x06000354u
#define BIOS_BUP_INIT 0x06000358u
#define SMPC_IREG0 0x20100001u
#define SMPC_IREG1 0x20100003u
#define SMPC_IREG2 0x20100005u
#define SMPC_COMMAND 0x2010001fu
#define SMPC_OREG0 0x20100021u
#define SMPC_OREG31 0x2010005fu
#define SMPC_STATUS 0x20100061u
#define SMPC_FLAG 0x20100063u

typedef char BupConfigSize[(sizeof(TwcConsoleBupConfig) == 4u) ? 1 : -1];
typedef char BupStatSize[(sizeof(TwcConsoleBupStat) == 24u) ? 1 : -1];
typedef char BupDirSize[(sizeof(TwcConsoleBupDir) == 36u) ? 1 : -1];
typedef char BupDirLayout[(offsetof(TwcConsoleBupDir, date) == 24u &&
                          offsetof(TwcConsoleBupDir, datasize) == 28u &&
                          offsetof(TwcConsoleBupDir, blocksize) == 32u) ? 1 : -1];
typedef char BupWorkBounds[(TWC_CONSOLE_BUP_WORK_BYTES == 8312u &&
    TWC_CONSOLE_BUP_WORK_ADDRESS + TWC_CONSOLE_BUP_WORK_BYTES <=
    TWC_CONSOLE_BUP_RESERVED_END) ? 1 : -1];

#ifndef TWC_CONSOLE_STORAGE_HOST_TEST
static TwcConsoleU8 hardware_read8(TwcConsoleU32 address)
{ return *(volatile TwcConsoleU8 *)address; }
static void hardware_write8(TwcConsoleU32 address, TwcConsoleU8 value)
{ *(volatile TwcConsoleU8 *)address = value; }
static TwcConsoleU32 hardware_read32(TwcConsoleU32 address)
{ return *(volatile TwcConsoleU32 *)address; }
static void hardware_write32(TwcConsoleU32 address, TwcConsoleU32 value)
{ *(volatile TwcConsoleU32 *)address = value; }
static TwcConsoleU32 hardware_lock(void)
{
    TwcConsoleU32 saved, masked;
    __asm__ volatile("stc sr,%0" : "=r"(saved) : : "memory");
    masked = saved | 0xf0u;
    __asm__ volatile("ldc %0,sr" : : "r"(masked) : "memory", "t");
    return saved;
}
static void hardware_restore(TwcConsoleU32 saved)
{ __asm__ volatile("ldc %0,sr" : : "r"(saved) : "memory", "t"); }
static void hardware_init(TwcConsoleU32 entry, TwcConsoleU32 library,
                           TwcConsoleU32 workspace, TwcConsoleBupConfig config[3])
{
    ((void (*)(TwcConsoleU32 *, TwcConsoleU32 *, TwcConsoleBupConfig *))entry)
        ((TwcConsoleU32 *)library, (TwcConsoleU32 *)workspace, config);
}
static int hardware_stat(TwcConsoleU32 entry, TwcConsoleU32 device,
                         TwcConsoleU32 size, TwcConsoleBupStat *s)
{
    return ((int (*)(TwcConsoleU32, TwcConsoleU32, TwcConsoleBupStat *))entry)
        (device, size, s);
}
static int hardware_dir(TwcConsoleU32 entry, TwcConsoleU32 device,
                        const TwcConsoleU8 *name, TwcConsoleU16 count, TwcConsoleBupDir *d)
{
    return ((int (*)(TwcConsoleU32, const TwcConsoleU8 *, TwcConsoleU16,
                     TwcConsoleBupDir *))entry)(device, name, count, d);
}
static int hardware_read(TwcConsoleU32 entry, TwcConsoleU32 device,
                         const TwcConsoleU8 *name, TwcConsoleU8 *data)
{
    return ((int (*)(TwcConsoleU32, const TwcConsoleU8 *, TwcConsoleU8 *))entry)
        (device, name, data);
}
static int hardware_write(TwcConsoleU32 entry, TwcConsoleU32 device,
                          TwcConsoleBupDir *d, const TwcConsoleU8 *data, TwcConsoleU8 check)
{
    return ((int (*)(TwcConsoleU32, TwcConsoleBupDir *, const TwcConsoleU8 *,
                     TwcConsoleU8))entry)(device, d, data, check);
}
static int hardware_verify(TwcConsoleU32 entry, TwcConsoleU32 device,
                           const TwcConsoleU8 *name, const TwcConsoleU8 *data)
{
    return ((int (*)(TwcConsoleU32, const TwcConsoleU8 *, const TwcConsoleU8 *))entry)
        (device, name, data);
}
static const TwcConsoleStorageBus twc_console_storage_bus = {
    hardware_read8, hardware_write8, hardware_read32, hardware_write32,
    hardware_lock, hardware_restore, hardware_init, hardware_stat, hardware_dir,
    hardware_read, hardware_write, hardware_verify
};
#endif

#define BUS twc_console_storage_bus

/* The overlay is single-caller, transient code. These buffers live in its BSS,
 * not on the original 1024-byte game task stack. Never cache initialized BIOS
 * state across calls: this module and its library region can be reloaded. */
static TwcConsoleBupConfig configuration[3];
static TwcConsoleBupStat device_stat;
static TwcConsoleBupDir directory;
static TwcConsoleU8 packet[TWC_CONSOLE_PACKET_BYTES];
static TwcConsoleU8 readback[TWC_CONSOLE_PACKET_BYTES];
static TwcConsolePreferences candidate;
static TwcConsoleU32 entries[5];
static unsigned busy;
static const TwcConsoleU8 file_name[12] = TWC_CONSOLE_STORAGE_NAME;

static int driver_error(int result)
{
    if (result < 1 || result > 255) return TWC_CONSOLE_STORAGE_BAD_DRIVER;
    return -TWC_CONSOLE_STORAGE_DRIVER_ERROR_BASE - result;
}

/* Let the original SGL interrupt handler finish peripheral batches, then
 * serialize against the VBlank producer. Recheck after masking to close the
 * race between observing idle and claiming SMPC. Never abort INTBACK or
 * borrow Jo's inactive software flags. Both waits have finite failure paths.
 * INTBACK with 1/0/F0 returns fresh system status only: OREG0 bit6 is RESD. */
static int smpc_command(TwcConsoleU8 command, TwcConsoleU8 *system_status)
{
    unsigned remaining = TWC_CONSOLE_STORAGE_WAIT_LIMIT;
    while (remaining--) {
        TwcConsoleU32 saved;
        unsigned waiting;
        int result;
        if ((BUS.read8(SMPC_FLAG) & 1u) || (BUS.read8(SMPC_STATUS) & 0x20u)) continue;
        saved = BUS.irq_lock();
        if ((BUS.read8(SMPC_FLAG) & 1u) || (BUS.read8(SMPC_STATUS) & 0x20u)) {
            BUS.irq_restore(saved);
            continue;
        }
        BUS.write8(SMPC_FLAG, 1u);
        if (command == 0x10u) {
            BUS.write8(SMPC_IREG0, 1u);
            BUS.write8(SMPC_IREG1, 0u);
            BUS.write8(SMPC_IREG2, 0xf0u);
        }
        BUS.write8(SMPC_COMMAND, command);
        waiting = TWC_CONSOLE_STORAGE_WAIT_LIMIT;
        while ((BUS.read8(SMPC_FLAG) & 1u) && --waiting) { }
        if (!waiting) result = TWC_CONSOLE_STORAGE_SMPC_TIMEOUT;
        else if (BUS.read8(SMPC_OREG31) != command)
            result = TWC_CONSOLE_STORAGE_SMPC_RESPONSE;
        else {
            if (system_status) *system_status = BUS.read8(SMPC_OREG0);
            result = 0;
        }
        BUS.irq_restore(saved);
        return result;
    }
    return TWC_CONSOLE_STORAGE_SMPC_TIMEOUT;
}

static int driver_entries(void)
{
    static const TwcConsoleU8 offsets[5] = {12u, 16u, 20u, 28u, 32u};
    TwcConsoleU32 table = BUS.read32(BIOS_BUP_TABLE);
    TwcConsoleU32 physical = table & 0x1fffffffu;
    unsigned i;
    /* The BIOS expands code into LIB, then invokes its initializer with
     * R4=WORK. LIB+0x14..0x18 stores R4 at06000354: the first 44 bytes of
     * WORK are the function table; the entries themselves point into LIB. */
    if ((table & 0xc0000003u) || physical != TWC_CONSOLE_BUP_WORK_ADDRESS)
        return TWC_CONSOLE_STORAGE_BAD_DRIVER;
    for (i = 0; i < 5u; ++i) {
        TwcConsoleU32 value = BUS.read32(table + offsets[i]);
        physical = value & 0x1fffffffu;
        if ((value & 0xc0000001u) || physical < TWC_CONSOLE_BUP_DRIVER_ADDRESS ||
            physical >= TWC_CONSOLE_BUP_DRIVER_ADDRESS + TWC_CONSOLE_BUP_DRIVER_BYTES)
            return TWC_CONSOLE_STORAGE_BAD_DRIVER;
        entries[i] = value;
    }
    return 0;
}

static int find_file(void)
{
    unsigned i;
    int count;
    for (i = 0; i < sizeof(directory); ++i) ((TwcConsoleU8 *)&directory)[i] = 0;
    count = BUS.dir(entries[3], 0u, file_name, 1u, &directory);
    if (count == 0) return TWC_CONSOLE_STORAGE_MISSING;
    /* BUP_Dir is prefix-based; negative counts mean its output table was too
     * small. This maximum-length name must yield exactly one exact record. */
    if (count != 1) return TWC_CONSOLE_STORAGE_BAD_DIRECTORY;
    for (i = 0; i < sizeof(file_name); ++i)
        if (directory.filename[i] != file_name[i]) return TWC_CONSOLE_STORAGE_FOREIGN_FILE;
    /* BIOS Read has no destination length. Prove the exact size first. */
    if (directory.datasize != TWC_CONSOLE_PACKET_BYTES)
        return TWC_CONSOLE_STORAGE_BAD_DIRECTORY;
    return 0;
}

static int read_file(void)
{
    int result = BUS.read(entries[2], 0u, file_name, readback);
    if (result == 5) return TWC_CONSOLE_STORAGE_MISSING;
    return result ? driver_error(result) : 0;
}

static int load_contents(void)
{
    int result = find_file();
    if (result) return result;
    result = read_file();
    if (result) return result;
    return twc_console_decode(&candidate, readback, sizeof(readback)) ? 0 :
           TWC_CONSOLE_STORAGE_BAD_PACKET;
}

static int save_contents(void)
{
    unsigned i;
    int exists, result = find_file();
    if (result != 0 && result != TWC_CONSOLE_STORAGE_MISSING) return result;
    exists = result == 0;
    if (exists) {
        result = read_file();
        if (result) return result == TWC_CONSOLE_STORAGE_MISSING ? driver_error(5) : result;
        if (!twc_console_decode(&candidate, readback, sizeof(readback)))
            return TWC_CONSOLE_STORAGE_BAD_PACKET;
    } else {
        if (!device_stat.datanum) return driver_error(4);
        for (i = 0; i < sizeof(directory); ++i) ((TwcConsoleU8 *)&directory)[i] = 0;
        for (i = 0; i < sizeof(file_name); ++i) directory.filename[i] = file_name[i];
        directory.comment[0] = 'T'; directory.comment[1] = 'W'; directory.comment[2] = 'C';
        directory.comment[3] = '9'; directory.comment[4] = '8';
        directory.comment[5] = ' '; directory.comment[6] = 'O'; directory.comment[7] = 'P';
        directory.comment[8] = 'T'; directory.language = 1u;
        directory.datasize = TWC_CONSOLE_PACKET_BYTES;
    }
    result = BUS.write(entries[1], 0u, &directory, packet, exists ? 0u : 1u);
    if (result) return driver_error(result);
    result = BUS.verify(entries[4], 0u, file_name, packet);
    if (result) return driver_error(result);
    result = find_file();
    if (result) return result == TWC_CONSOLE_STORAGE_MISSING ? driver_error(5) : result;
    result = read_file();
    if (result) return result == TWC_CONSOLE_STORAGE_MISSING ? driver_error(5) : result;
    for (i = 0; i < sizeof(packet); ++i)
        if (readback[i] != packet[i]) return TWC_CONSOLE_STORAGE_VERIFY_MISMATCH;
    return 0;
}

static int transaction(TwcConsolePreferences *output, const TwcConsolePreferences *input)
{
    TwcConsoleU32 original_driver, initializer, physical;
    TwcConsoleU8 status = 0;
    unsigned i, initialized = 0, restore_reset = 0;
    int result;
    if (busy) return TWC_CONSOLE_STORAGE_BUSY;
    busy = 1;
    if (input) twc_console_encode(packet, input);
    original_driver = BUS.read32(BIOS_BUP_TABLE);
#if TWC_TARGET_SAROO
    /* SAROO redirects the live slot to its cart-save implementation. This
     * profile deliberately keeps device0 on Saturn's internal backup RAM.
     * Use the audited retail ROM descriptor; never call or overwrite the
     * cart hook, and retain every LIB/WORK/entry validation below. */
    initializer = BUS.read32(0x20000958u);
#else
    initializer = BUS.read32(BIOS_BUP_INIT);
#endif
    physical = initializer & 0x1fffffffu;
    /* Only the ordinary and cache-through address regions name ROM/RAM.
     * Purge/address-array/control aliases must never become function calls. */
    if ((initializer & 0xc0000001u) || physical < 0x400u || physical >= 0x80000u) {
        result = TWC_CONSOLE_STORAGE_BAD_DRIVER;
        goto finish;
    }
    result = smpc_command(0x10u, &status);
    if (result) goto finish;
    /* A fresh query preserves an already disabled reset button. In contrast,
     * OREG0 during peripheral data, or the old SGL status cache, is not proof. */
    restore_reset = (status & 0x40u) == 0;
    result = smpc_command(0x1au, 0);
    if (result) goto finish;
    for (i = 0; i < sizeof(configuration); ++i) ((TwcConsoleU8 *)configuration)[i] = 0;
    initialized = 1;
    BUS.init(initializer, TWC_CONSOLE_BUP_DRIVER_ADDRESS,
             TWC_CONSOLE_BUP_WORK_ADDRESS, configuration);
    if (configuration[0].unit_id != 1u || configuration[0].partition != 1u) {
        result = TWC_CONSOLE_STORAGE_BAD_DRIVER;
        goto finish;
    }
    result = driver_entries();
    if (result) goto finish;
    for (i = 0; i < sizeof(device_stat); ++i) ((TwcConsoleU8 *)&device_stat)[i] = 0;
    result = BUS.stat(entries[0], 0u, TWC_CONSOLE_PACKET_BYTES, &device_stat);
    if (result) { result = driver_error(result); goto finish; }
    result = input ? save_contents() : load_contents();
finish:
    if (initialized) BUS.write32(BIOS_BUP_TABLE, original_driver);
    if (restore_reset) {
        int cleanup = smpc_command(0x19u, 0);
        if (cleanup) result = cleanup;
    }
    /* A cleanup failure is also a load failure: do not partially publish. */
    if (!result && output) {
        for (i = 0; i < 8u; ++i) output->config[i] = candidate.config[i];
        output->x = candidate.x; output->y = candidate.y;
    }
    busy = 0;
    return result;
}

int twc_console_storage_load(TwcConsolePreferences *p)
{
    if (!p) return TWC_CONSOLE_STORAGE_BAD_ARGUMENT;
    return transaction(p, 0);
}

int twc_console_storage_save(const TwcConsolePreferences *p)
{
    if (!twc_console_preferences_valid(p)) return TWC_CONSOLE_STORAGE_BAD_ARGUMENT;
    return transaction(0, p);
}
