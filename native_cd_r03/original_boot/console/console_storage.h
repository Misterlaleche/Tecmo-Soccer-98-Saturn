#ifndef TWC_CONSOLE_STORAGE_H
#define TWC_CONSOLE_STORAGE_H

#include "twc_console.h"

#define TWC_CONSOLE_STORAGE_NAME "TWC98OPTION"
#define TWC_CONSOLE_BUP_DRIVER_ADDRESS 0x00210000u
#define TWC_CONSOLE_BUP_DRIVER_BYTES 16384u
#define TWC_CONSOLE_BUP_WORK_ADDRESS 0x00214000u
#define TWC_CONSOLE_BUP_WORK_BYTES 8312u /* Sega STN-52, not the older 8192. */
#define TWC_CONSOLE_BUP_RESERVED_END 0x00216100u

enum {
    TWC_CONSOLE_STORAGE_OK = 0,
    TWC_CONSOLE_STORAGE_MISSING = 1,
    TWC_CONSOLE_STORAGE_BAD_ARGUMENT = -0x7101,
    TWC_CONSOLE_STORAGE_BAD_PACKET = -0x7102,
    TWC_CONSOLE_STORAGE_BAD_DRIVER = -0x7103,
    TWC_CONSOLE_STORAGE_SMPC_TIMEOUT = -0x7104,
    TWC_CONSOLE_STORAGE_SMPC_RESPONSE = -0x7105,
    TWC_CONSOLE_STORAGE_BAD_DIRECTORY = -0x7106,
    TWC_CONSOLE_STORAGE_FOREIGN_FILE = -0x7107,
    TWC_CONSOLE_STORAGE_VERIFY_MISMATCH = -0x7108,
    TWC_CONSOLE_STORAGE_BUSY = -0x7109,
    TWC_CONSOLE_STORAGE_DRIVER_ERROR_BASE = 0x7200
};

/* Both functions access only device0 and the exact 11-character name above.
 * Loading failures leave *p intact. No operation formats or deletes files.
 * Existing incompatible/corrupt data is not overwritten. The caller owns
 * defaults, applying preferences and updating its UI/diagnostic counters. */
int twc_console_storage_load(TwcConsolePreferences *p);
int twc_console_storage_save(const TwcConsolePreferences *p);

/* Native BIOS layouts, also used by the injected host bus. No packed accesses:
 * the directory's date/datasize/blocksize offsets are 24/28/32, sizeof36. */
typedef struct TwcConsoleBupConfig {
    TwcConsoleU16 unit_id, partition;
} TwcConsoleBupConfig;

typedef struct TwcConsoleBupStat {
    TwcConsoleU32 totalsize, totalblock, blocksize, freesize, freeblock, datanum;
} TwcConsoleBupStat;

typedef struct TwcConsoleBupDir {
    TwcConsoleU8 filename[12], comment[11], language;
    TwcConsoleU32 date, datasize;
    TwcConsoleU16 blocksize;
} TwcConsoleBupDir;

/* The production bus calls the BIOS entries and MMIO directly. Tests inject
 * the bus below, keeping storage policy and SMPC ordering as production code.
 * The interface has no Format or Delete operation. */
typedef struct TwcConsoleStorageBus {
    TwcConsoleU8 (*read8)(TwcConsoleU32 address);
    void (*write8)(TwcConsoleU32 address, TwcConsoleU8 value);
    TwcConsoleU32 (*read32)(TwcConsoleU32 address);
    void (*write32)(TwcConsoleU32 address, TwcConsoleU32 value);
    TwcConsoleU32 (*irq_lock)(void);
    void (*irq_restore)(TwcConsoleU32 sr);
    void (*init)(TwcConsoleU32 entry, TwcConsoleU32 library,
                 TwcConsoleU32 workspace, TwcConsoleBupConfig config[3]);
    int (*stat)(TwcConsoleU32 entry, TwcConsoleU32 device,
                TwcConsoleU32 size, TwcConsoleBupStat *stat);
    int (*dir)(TwcConsoleU32 entry, TwcConsoleU32 device,
               const TwcConsoleU8 *name, TwcConsoleU16 count, TwcConsoleBupDir *dir);
    int (*read)(TwcConsoleU32 entry, TwcConsoleU32 device,
                const TwcConsoleU8 *name, TwcConsoleU8 *data);
    int (*write)(TwcConsoleU32 entry, TwcConsoleU32 device,
                 TwcConsoleBupDir *dir, const TwcConsoleU8 *data, TwcConsoleU8 check);
    int (*verify)(TwcConsoleU32 entry, TwcConsoleU32 device,
                  const TwcConsoleU8 *name, const TwcConsoleU8 *data);
} TwcConsoleStorageBus;

#ifdef TWC_CONSOLE_STORAGE_HOST_TEST
extern const TwcConsoleStorageBus twc_console_storage_bus;
#endif

#endif
