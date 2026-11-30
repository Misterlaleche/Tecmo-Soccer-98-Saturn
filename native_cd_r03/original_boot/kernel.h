#ifndef TWC_RESIDENT_KERNEL_H
#define TWC_RESIDENT_KERNEL_H
#include "common/twc_fnv.h"

typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;

u32 twc_kernel_fnv(const volatile u8 *p, u32 bytes);

#define TWC_KERNEL_BASE 0x06000d00u
#define TWC_STV_BASE 0x06003d00u
#define TWC_STV_BIAS 0x3700u
#define TWC_LOADER_REPORT 0x002fe000u
/* Audited post-handoff reservations; see console/contracts/runtime_memory.json.
 * The CD scratch overlaps consumed TRANSFER and must never be boot-cleared. */
#define TWC_CONSOLE_RUNTIME_ADDRESS 0x002f6648u
#define TWC_CONSOLE_RUNTIME_LIMIT 0x002f7000u
#define TWC_CONSOLE_RUNTIME_CARRIER 0x260fa000u
#define TWC_CONSOLE_CD_SCRATCH_ADDRESS 0x002ff000u
#define TWC_CONSOLE_CD_SCRATCH_LIMIT 0x002ff800u
#ifndef TWC_COMPACT_DIAGNOSTICS
#define TWC_COMPACT_DIAGNOSTICS 0
#endif
#ifndef TWC_START_EDGE_LATCH
#define TWC_START_EDGE_LATCH 0
#endif
#ifndef TWC_ACTION_EDGE_LATCH
#define TWC_ACTION_EDGE_LATCH 0
#endif
#if TWC_ACTION_EDGE_LATCH && !TWC_START_EDGE_LATCH
#error Action edge retention requires the START edge profile
#endif
#if TWC_COMPACT_DIAGNOSTICS
#define TWC_FS_LOG_COUNT 1u
#if TWC_ACTION_EDGE_LATCH
#define TWC_REPORT_VERSION 5u
#elif TWC_START_EDGE_LATCH
#define TWC_REPORT_VERSION 4u
#else
#define TWC_REPORT_VERSION 3u
#endif
#else
#define TWC_FS_LOG_COUNT 4u
#define TWC_REPORT_VERSION 2u
#endif

enum {
    TWC_KERNEL_STARTING = 1,
    TWC_KERNEL_ORIGINAL_ENTRY = 2,
    TWC_KERNEL_FS_READY = 3,
    TWC_KERNEL_READING = 4,
    TWC_KERNEL_READ_DONE = 5,
    TWC_KERNEL_TRAPPED = 255
};

typedef struct TwcFsRecord {
    u32 caller;
    u32 destination;
    u32 file_bytes;
    u32 lba;
    u32 result;
    u32 fnv1a32;
    u32 kind;
    char name[12];
} TwcFsRecord;

/* The first80 bytes are also written by trap_stubs.s. */
typedef struct TwcKernelReport {
    u32 magic;
    u32 version;
    u32 bytes;
    u32 phase;
    u32 error;
    u32 trap_slot;
    u32 trap_return_pc;
    u32 trap_call_pc;
    u32 trap_sr;
    u32 trap_sp;
    u32 trap_gbr;
    u32 trap_vbr;
    u32 trap_arguments[4];
    u32 trap_r0;
    u32 trap_r1;
    u32 trap_r2;
    u32 trap_r3;
    u32 original_entry;
    u32 reset_enabled;
    u32 reset_calls;
    u32 reset_result;
    u32 config634_enabled;
    u32 fs_init_calls;
    u32 fs_ready;
    u32 ordinary_reads;
    u32 protected_reads;
    u32 completed_reads;
    u32 log_sequence;
    u32 last_destination;
    u32 last_size;
    u32 last_lba;
    u32 last_fnv1a32;
    u32 last_caller;
    u32 preserved_retail_before;
    u32 preserved_retail_before_original;
    u32 copied_program_fnv1a32;
    u32 window_address;
    u32 window_bytes;
    u32 window_seed; /* 0: explicit zero state, not initialized arcade settings. */
    TwcFsRecord files[TWC_FS_LOG_COUNT];
} TwcKernelReport;

typedef char TwcKernelReportSizeCheck[(sizeof(TwcKernelReport) == 168u + 40u * TWC_FS_LOG_COUNT) ? 1 : -1];
typedef char TwcTrapPrefixOffsetCheck[(__builtin_offsetof(TwcKernelReport, trap_r3) == 76u) ? 1 : -1];
typedef char TwcPendingStartOffsetCheck[(__builtin_offsetof(TwcKernelReport, trap_r1) == 68u) ? 1 : -1];
typedef char TwcFileLogOffsetCheck[(__builtin_offsetof(TwcKernelReport, files) == 168u) ? 1 : -1];

extern volatile TwcKernelReport twc_kernel_report;
extern volatile u32 twc_stv_call_counts[4];
void twc_kernel_boot(void) __attribute__((noreturn));
unsigned twc_fs_init(void);
unsigned twc_fs_read(const char *name, void *destination, unsigned ignored);
unsigned twc_fs_read_protected(const char *name, void *destination, unsigned ignored);

#endif
