#include "kernel.h"
#include "backend/twc_cd.h"
#include "services/twc_stv_leaves.h"
#include "services/twc_stv_config.h"
#include "handoff/twc_retail_handoff.h"
#include "boot_status.h"

#ifndef TWC_CONSOLE_MODE
#define TWC_CONSOLE_MODE 0
#endif
#ifndef TWC_CONSOLE_CD_COMPRESSION
#define TWC_CONSOLE_CD_COMPRESSION 0
#endif
#ifndef TWC_CONSOLE_KIT_CACHE
#define TWC_CONSOLE_KIT_CACHE 0
#endif
#ifndef TWC_CONSOLE_AUDIO_REUSE
#define TWC_CONSOLE_AUDIO_REUSE 0
#endif
#if TWC_CONSOLE_AUDIO_REUSE
#if !TWC_CONSOLE_KIT_CACHE
#error Audio bank reuse requires the checked local-cache reader path
#endif
#include "console/audio_reuse.h"
#endif
#if TWC_CONSOLE_KIT_CACHE
#if !TWC_CONSOLE_MODE
#error Selector kit reuse requires the console profile
#endif
#include "console/kit_cache.h"
#endif
#if TWC_CONSOLE_CD_COMPRESSION
#if !TWC_CONSOLE_MODE
#error Packed game resources require the console profile
#endif
#include "console/lz_codec.h"
#include "console/motion_reuse.h"
#endif
#if TWC_CONSOLE_MODE
#include "console/twc_console.h"
#include "console/console_controls.h"
#include "console/console_runtime.h"
#include "console_generated.h"
#endif

#ifndef TWC_ENABLE_RETAIL_HANDOFF
#define TWC_ENABLE_RETAIL_HANDOFF 0
#endif
#ifndef TWC_ENABLE_CONFIG634
#define TWC_ENABLE_CONFIG634 0
#endif
#ifndef TWC_ENABLE_NATIVE_INPUT
#define TWC_ENABLE_NATIVE_INPUT 0
#endif
#ifndef TWC_NATIVE_REGION_WORD
#define TWC_NATIVE_REGION_WORD 0x4000u
#endif
#ifndef TWC_ENABLE_NATIVE_BACKUP
#define TWC_ENABLE_NATIVE_BACKUP 0
#endif
#ifndef TWC_RTC_IO_REBASE
#define TWC_RTC_IO_REBASE 0
#endif
#ifndef TWC_TIMING_BEGIN
#define TWC_TIMING_BEGIN 0
#endif
#ifndef TWC_TIMING_FULL
#define TWC_TIMING_FULL 0
#endif
#ifndef TWC_TRANSIENT_BOOT
#define TWC_TRANSIENT_BOOT 0
#endif
#if TWC_TIMING_BEGIN && TWC_TIMING_FULL
#error Timing-begin and timing-full are mutually exclusive
#endif
#if TWC_TIMING_FULL && !TWC_ENABLE_NATIVE_BACKUP
#error Full timing requires the native backup profile
#endif
#if TWC_TIMING_BEGIN
#include "timing_begin/twc_timing_begin.h"
#endif
#if TWC_RTC_IO_REBASE
#include "rtc/twc_rtc_guard.h"
#endif
#if TWC_START_EDGE_LATCH
#if !TWC_ENABLE_NATIVE_INPUT || !TWC_COMPACT_DIAGNOSTICS
#error START edge retention requires native input and the compact report
#endif
#if TWC_ACTION_EDGE_LATCH
#include "action_edges/twc_action_edges.h"
#else
#include "start_edges/twc_start_edges.h"
#endif
#endif
#if TWC_ENABLE_NATIVE_INPUT
#include "input/twc_stv_bridge.h"
TwcNativeInputState twc_native_input_state __attribute__((used, externally_visible));
TwcStvFrameState twc_native_frame_state __attribute__((used, externally_visible));
#endif
#if TWC_ENABLE_NATIVE_BACKUP
#include "backup/twc_native_backup.h"
TwcNativeBackup twc_native_backup_state __attribute__((used, externally_visible));
#endif
#define R8(A) (*(volatile u8 *)(A))
#define R32(A) (*(volatile u32 *)(A))

volatile TwcKernelReport twc_kernel_report __attribute__((section(".bss.report"), used, externally_visible));
#if !TWC_COMPACT_DIAGNOSTICS
volatile u32 twc_stv_call_counts[4] __attribute__((used, externally_visible));
#endif
extern u32 kernel_bss_start, kernel_bss_end;
extern void twc_trap_610(void), twc_trap_628(void), twc_trap_630(void), twc_trap_634(void);
extern void twc_trap_63c(void), twc_trap_640(void), twc_trap_644(void), twc_trap_664(void);
extern void twc_trap_674(void), twc_trap_688(unsigned command);
extern void twc_service660(void), twc_service668(void), twc_service66c(void), twc_service634(void);

#if TWC_CONSOLE_CD_COMPRESSION || TWC_CONSOLE_AUDIO_REUSE
/* The console linker places this in the installed low-RAM runtime. Its
 * first boot call is after the complete runtime copy below. */
__attribute__((noinline,noclone))
#endif
u32 twc_kernel_fnv(const volatile u8 *p, u32 bytes)
{
#if TWC_CONSOLE_CD_COMPRESSION || TWC_CONSOLE_AUDIO_REUSE
    return twc_fnv1a32(p, bytes);
#else
    u32 h = 2166136261u;
    while (bytes--) { h ^= *p++; h *= 16777619u; }
    return h;
#endif
}

static void stop(u32 error, u32 caller) __attribute__((noreturn));
static void stop(u32 error, u32 caller)
{
    u32 sr, sp, gbr, vbr;
    __asm__ volatile ("stc sr,%0\n\tmov r15,%1\n\tstc gbr,%2\n\tstc vbr,%3"
                      : "=r"(sr), "=r"(sp), "=r"(gbr), "=r"(vbr));
    __asm__ volatile ("ldc %0,sr" : : "r"(0xf0u) : "memory");
    twc_kernel_report.error = error;
    twc_kernel_report.trap_return_pc = caller;
    twc_kernel_report.trap_call_pc = caller >= 4u ? caller - 4u : 0u;
    twc_kernel_report.trap_sr = sr;
    twc_kernel_report.trap_sp = sp;
    twc_kernel_report.trap_gbr = gbr;
    twc_kernel_report.trap_vbr = vbr;
    twc_kernel_report.phase = TWC_KERNEL_TRAPPED;
    for (;;) __asm__ volatile ("nop");
}

#if TWC_CONSOLE_MODE
void twc_console_fault(unsigned code, unsigned detail)
{
    TWC_CONSOLE_STATE->last_action = code;
    TWC_CONSOLE_STATE->reserved = detail;
    stop(code, (u32)__builtin_return_address(0));
}
#endif

#if TWC_ENABLE_NATIVE_INPUT
static void native_tick_service(void)
{
    void *return_pc = __builtin_return_address(0);
    int result = twc_bridge_tick(twc_stv_window, &twc_native_input_state, &twc_native_frame_state);
    if (result < 0) {
        twc_kernel_report.trap_slot = 0x06000610u;
        stop(0x61000000u | (u32)-result, (u32)return_pc);
    }
#if TWC_START_EDGE_LATCH
    twc_start_edges_latch();
#endif
#if TWC_CONSOLE_MODE
    twc_console_crt_apply();
#endif
}

static int native_start_service(int player)
{
    void *return_pc = __builtin_return_address(0);
    int result = twc_bridge_start(twc_stv_window, &twc_native_input_state, player);
    if (result < 0) {
        twc_kernel_report.trap_slot = 0x06000664u;
        stop(0x66400000u | (u32)-result, (u32)return_pc);
    }
    return result;
}
#endif

#if TWC_ENABLE_NATIVE_BACKUP
static u32 __attribute__((noinline)) backup_result(u32 value, u32 slot, u32 caller)
{
    if (twc_native_backup_state.last_error != 0u) {
        twc_kernel_report.trap_slot = slot;
        stop(0xB0000000u | twc_native_backup_state.last_error, caller);
    }
    return value;
}

static u32 native_backup_base_service(void)
{
    void *caller = __builtin_return_address(0);
    u32 value;
    value = twc_backup_base(&twc_native_backup_state, twc_stv_window[0x50]);
    return backup_result(value, 0x0600063cu, (u32)caller);
}

static u32 native_clock_service(void)
{
    return twc_native_frame_state.clock_counter;
}

static u32 native_backup_access_service(u32 mode, u32 token, u32 value)
{
    void *caller = __builtin_return_address(0);
    u32 result;
    result = twc_backup_access(&twc_native_backup_state, mode, token, value);
    return backup_result(result, 0x06000644u, (u32)caller);
}

static u32 native_backup_reset_service(void)
{
    void *caller = __builtin_return_address(0);
    u32 result;
    result = (u32)twc_backup_reset_stats(&twc_native_backup_state, twc_stv_window);
    return backup_result(result, 0x06000674u, (u32)caller);
}
#if TWC_TIMING_FULL
/* The fallback is a tail call after restoring the original command and PR.
 * Invalid slots/commands therefore retain the actual game caller in the trap. */
static void full_timing_service(unsigned command)
{
    int result = twc_backup_timing(&twc_native_backup_state, twc_stv_window,
                                  command, twc_native_frame_state.clock_counter);
    if (result < 0) twc_trap_688(command);
#if TWC_CONSOLE_MODE
    else twc_console_controls_timing(command);
#endif
}
#endif
#endif

/* The renderer and game use these same native RAM/VRAM destinations. Capacity
 * is derived from the containing hardware region, never from the ignored R6.
 * Resident kernel, retained BIOS, ROM, registers, and address wraps are denied. */
static u32 destination_capacity(const void *destination)
{
    const u32 p = (u32)destination & 0x1fffffffu;
    if (p >= 0x00200000u && p < 0x00300000u) {
#if TWC_CONSOLE_MODE
        if (p < TWC_CONSOLE_RUNTIME_ADDRESS) return TWC_CONSOLE_RUNTIME_ADDRESS - p;
        if (p < TWC_CONSOLE_RUNTIME_LIMIT) return 0u;
        if (p < TWC_CONSOLE_CD_SCRATCH_ADDRESS) return TWC_CONSOLE_CD_SCRATCH_ADDRESS - p;
        if (p < TWC_CONSOLE_CD_SCRATCH_LIMIT) return 0u;
#endif
        return 0x00300000u - p;
    }
    if (p >= 0x06004000u && p < 0x06100000u) return 0x06100000u - p;
    /* Three 512 KiB windows, at SCSP/VDP1/VDP2 bases two MiB apart.
     * The intervening registers, holes and mirrors retain zero capacity. */
    {
        const u32 v = p - 0x05a00000u;
        if (v < 0x00480000u && !(v & 0x00180000u))
            return 0x00080000u - (v & 0x0007ffffu);
    }
    return 0u;
}

static int valid_name_pointer(const char *name)
{
    const u32 p = (u32)name & 0x1fffffffu;
    return (p >= 0x06004000u && p <= 0x060ffff4u) ||
           (p >= 0x00200000u && p <= 0x002ffff4u);
}

#if TWC_ENABLE_RETAIL_HANDOFF
static unsigned __attribute__((noinline)) reset_result(unsigned result, u32 caller)
{
    twc_kernel_report.reset_result = result;
    if (result != 0u) {
        twc_boot_status_reset(TWC_BOOT_STATUS_RESET,
                              twc_kernel_report.reset_calls, result);
        stop(result, caller);
    }
    return result;
}
#endif

unsigned __attribute__((noinline, used, externally_visible)) twc_fs_init(void)
{
    void *return_pc = __builtin_return_address(0);
    ++twc_kernel_report.fs_init_calls;
    R8(0x0607931cu) = 0u;
#if TWC_CONSOLE_KIT_CACHE
    twc_kit_cache_reset();
#endif
    if (twc_cd_init() != 0)
        stop(0x10000000u | twc_cd_status.code, (u32)return_pc);
    twc_kernel_report.fs_ready = 1u;
    twc_kernel_report.phase = TWC_KERNEL_FS_READY;
#if TWC_CONSOLE_MODE
    twc_console_boot();
#endif
    return 0u;
}

static void __attribute__((noinline,noreturn)) read_fail(
        volatile TwcFsRecord *record, unsigned result, unsigned trap)
{
    record->result = result;
    stop(trap, record->caller);
}

static unsigned read_file(const char *name, void *destination, u32 caller, u32 kind)
{
    TwcCdFile file;
    volatile TwcFsRecord *record;
    u32 i, capacity, actual;
    int result;
#if TWC_CONSOLE_CD_COMPRESSION || TWC_CONSOLE_KIT_CACHE
    /* Bit0 skips the full resource transfer; the high bit is the ISO packed-asset flag. */
    u32 flags = 0u, expected = 0u;
#endif
#if TWC_RTC_IO_REBASE
    u32 rtc_cookie;
#endif
    /* Preserve the original readers' observed flag write even on an error. */
    R8(0x0607931cu) = 1u;
    record = &twc_kernel_report.files[twc_kernel_report.log_sequence & (TWC_FS_LOG_COUNT - 1u)];
    for (i = 0u; i < sizeof(*record) / 4u; ++i)
        ((volatile u32 *)record)[i] = 0u;
    ++twc_kernel_report.log_sequence;
    record->caller = caller;
    record->destination = (u32)destination;
    record->kind = kind;
    record->result = 0xffffffffu;
    twc_kernel_report.last_caller = caller;
    twc_kernel_report.last_destination = (u32)destination;
    twc_kernel_report.phase = TWC_KERNEL_READING;
    if (!twc_kernel_report.fs_ready) stop(0x11000001u, caller);
    if (!valid_name_pointer(name)) stop(0x11000002u, caller);
    for (i = 0u; i < 12u; ++i) {
        record->name[i] = name[i];
        if (name[i] == 0) break;
    }
#if TWC_RTC_IO_REBASE
    rtc_cookie = twc_rtc_guard_begin();
#endif
    capacity = destination_capacity(destination);
#if TWC_CONSOLE_MODE
    if (kind == 3u) capacity = TWC_CONSOLE_OVERLAY_LIMIT - TWC_CONSOLE_OVERLAY_ADDRESS;
#endif
#if TWC_CONSOLE_KIT_CACHE
    file.lba = 0u; /* Report-only marker: this request performs no CD I/O. */
    file.size = twc_kit_cache_get(name, destination, capacity, &expected);
    if (file.size) flags = 1u;
    else
#endif
    {
        result = twc_cd_find_root(name, &file);
        if (result != 0) {
            read_fail(record, twc_cd_status.code, 0x12000000u | twc_cd_status.code);
        }
#if TWC_CONSOLE_CD_COMPRESSION
        flags = file.lba & TWC_CD_FILE_PACKED;
        file.lba &= ~TWC_CD_FILE_PACKED;
#endif
    }
    record->file_bytes = file.size;
    record->lba = file.lba;
    twc_kernel_report.last_size = file.size;
    twc_kernel_report.last_lba = file.lba;
    if (capacity == 0u || file.size > capacity) {
        read_fail(record, TWC_CD_NO_CAPACITY, 0x13000000u | TWC_CD_NO_CAPACITY);
    }
#if TWC_CONSOLE_AUDIO_REUSE
    if (!flags) {
        expected = twc_audio_reuse(record);
        if (expected) flags = 1u;
    }
    twc_kernel_report.last_lba = record->lba;
#endif
#if TWC_CONSOLE_CD_COMPRESSION
    if (flags & TWC_CD_FILE_PACKED) {
        u32 address = (u32)destination & 0x1fffffffu;
        /* The decoder performs byte stores. It is only valid for ordinary
         * assets in work RAM, never executable overlays, SCSP or VDP memory. */
        if (kind > 2u || !((address >= 0x00200000u && address < 0x00300000u)
                           || (address >= 0x06004000u && address < 0x06100000u))) {
            read_fail(record, 0x15000001u, 0x15000001u);
        }
        expected = twc_motion_reuse(record, capacity);
        if (expected) {
            file.size = record->file_bytes;
            flags = 1u;
        }
    }
#endif
#if TWC_CONSOLE_CD_COMPRESSION || TWC_CONSOLE_KIT_CACHE
    if (flags != 1u) {
#endif
    result = twc_cd_read_bytes(file.lba, file.size, destination, capacity);
    if (result != 0) {
        read_fail(record, twc_cd_status.code, 0x14000000u | twc_cd_status.code);
    }
#if TWC_CONSOLE_CD_COMPRESSION
    if (flags & TWC_CD_FILE_PACKED) {
        expected = twc_lz_unpack(destination, &file.size, capacity);
        if (expected == 0u || expected == TWC_LZ_ERROR) {
            read_fail(record, 0x15000002u, 0x15000002u);
        }
    }
#endif
#if TWC_CONSOLE_CD_COMPRESSION || TWC_CONSOLE_KIT_CACHE
    }
#endif
#if TWC_CONSOLE_CD_COMPRESSION
    record->file_bytes = twc_kernel_report.last_size = file.size;
#endif
    actual = twc_kernel_fnv((const volatile u8 *)destination, file.size);
    record->fnv1a32 = actual;
    twc_kernel_report.last_fnv1a32 = actual;
#if TWC_CONSOLE_CD_COMPRESSION || TWC_CONSOLE_KIT_CACHE
    if (expected && actual != expected) {
        read_fail(record, 0x15000003u, 0x15000003u);
    }
#endif
#if TWC_CONSOLE_KIT_CACHE
    if (flags != 1u) twc_kit_cache_put(name, destination, file.size, actual);
#endif
    record->result = 0u;
    ++twc_kernel_report.completed_reads;
#if TWC_RTC_IO_REBASE
    /* In this explicit report variant, trap_r0 counts successful checked
       observation-boundary updates until a real terminal trap replaces it. */
    twc_kernel_report.trap_r0 += twc_rtc_guard_end(rtc_cookie, 0);
#endif
    twc_kernel_report.phase = TWC_KERNEL_READ_DONE;
    return 0u;
}

#if TWC_CONSOLE_MODE
static const char console_filename[] __attribute__((section(".console.name"))) = "CONSOLE.BIN";

unsigned twc_console_call_ui(unsigned mode, unsigned players)
{
    unsigned result;
    read_file(console_filename, (void *)TWC_CONSOLE_OVERLAY_ADDRESS,
              (u32)__builtin_return_address(0), 3u);
    if (twc_kernel_report.last_size != TWC_CONSOLE_OVERLAY_BYTES ||
            twc_kernel_report.last_fnv1a32 != TWC_CONSOLE_OVERLAY_FNV)
        twc_console_fault(0xc8010010u, twc_kernel_report.last_size);
    /* The size/FNV cover the entry header, all code and initialized data. */
    ++TWC_CONSOLE_STATE->module_loads;
    result = (unsigned)((int (*)(unsigned, unsigned))TWC_CONSOLE_OVERLAY_ENTRY)(mode, players);
    return result;
}
#endif

unsigned __attribute__((noinline, used, externally_visible))
twc_fs_read(const char *name, void *destination, unsigned ignored)
{
    void *return_pc = __builtin_return_address(0);
    (void)ignored;
    ++twc_kernel_report.ordinary_reads;
    return read_file(name, destination, (u32)return_pc, 1u);
}

unsigned __attribute__((noinline, used, externally_visible))
twc_fs_read_protected(const char *name, void *destination, unsigned ignored)
{
    void *return_pc = __builtin_return_address(0);
    (void)ignored;
    ++twc_kernel_report.protected_reads;
    return read_file(name, destination, (u32)return_pc, 2u);
}

#if TWC_ENABLE_RETAIL_HANDOFF
static unsigned reset_service(void)
{
    void *return_pc = __builtin_return_address(0);
    ++twc_kernel_report.reset_calls;
    return reset_result(twc_retail_handoff_reset(), (u32)return_pc);
}
#endif

#if TWC_TRANSIENT_BOOT
#define TWC_BOOT_SECTION ".text.boot"
#else
#define TWC_BOOT_SECTION ".text.entry"
#endif
void __attribute__((section(TWC_BOOT_SECTION), noinline, used, externally_visible, noreturn))
twc_kernel_boot(void)
{
    volatile u32 *p;
    u32 i;
#if TWC_CONSOLE_MODE
    extern u32 console_runtime_start, console_runtime_binary_end;
    extern u32 console_runtime_bss_start, console_runtime_bss_end;
    const volatile u32 *carrier = (const volatile u32 *)TWC_CONSOLE_RUNTIME_CARRIER;
    /* TRANSFER has copied PROGRAM and disabled/purged the cache. Do not copy
     * from low-RAM staging: the destination overlaps that consumed staging.
     * The original startup will retire the high-RAM FF carrier as its BSS. */
    for (p = (volatile u32 *)((u32)&console_runtime_start | 0x20000000u);
         p < (volatile u32 *)((u32)&console_runtime_binary_end | 0x20000000u); ++p)
        *p = *carrier++;
    for (p = &console_runtime_bss_start; p < &console_runtime_bss_end; ++p) *p = 0u;
#endif
    /* No CRT or GBR-relative runtime is used. Clear only this linked BSS. */
    for (p = &kernel_bss_start; p < &kernel_bss_end; ++p) *p = 0u;
    twc_kernel_report.magic = 0x54574b34u; /* TWK4 */
    twc_kernel_report.version = TWC_REPORT_VERSION;
    twc_kernel_report.bytes = sizeof(twc_kernel_report);
    twc_kernel_report.phase = TWC_KERNEL_STARTING;
    twc_kernel_report.original_entry = 0x06004000u;
    twc_kernel_report.reset_enabled = TWC_ENABLE_RETAIL_HANDOFF;
    twc_kernel_report.config634_enabled = TWC_ENABLE_CONFIG634;
    twc_kernel_report.window_address = TWC_STV_BASE;
    twc_kernel_report.window_bytes = TWC_STV_WINDOW_BYTES;
    twc_kernel_report.preserved_retail_before = R32(TWC_LOADER_REPORT + 0x20u);
    twc_kernel_report.preserved_retail_before_original = twc_kernel_fnv((const volatile u8 *)0x26000000u, 0xb00u);
    twc_kernel_report.copied_program_fnv1a32 = twc_kernel_fnv((const volatile u8 *)0x26004000u, 0xf8000u);

    for (i = 0u; i < TWC_STV_WINDOW_BYTES; ++i) twc_stv_window[i] = 0u;
    /* Bind only audited program service-pointer loads, plus668-8=>660.
     * 650..65f and6b8..6bf contain state, not a generic service table.
     * All unseeded state is explicitly zero, not fabricated BIOS settings. */
    R32(TWC_STV_BASE + 0x30u) = (u32)&twc_trap_630;
#if TWC_TIMING_FULL
    R32(TWC_STV_BASE + 0x88u) = (u32)&full_timing_service;
#elif TWC_TIMING_BEGIN
    R32(TWC_STV_BASE + 0x88u) = (u32)&twc_timing_begin;
#else
    R32(TWC_STV_BASE + 0x88u) = (u32)&twc_trap_688;
#endif
#if !TWC_ENABLE_RETAIL_HANDOFF
    R32(TWC_STV_BASE + 0x28u) = (u32)&twc_trap_628;
#endif
#if !TWC_ENABLE_CONFIG634
    R32(TWC_STV_BASE + 0x34u) = (u32)&twc_trap_634;
#endif
#if !TWC_ENABLE_NATIVE_INPUT
    R32(TWC_STV_BASE + 0x10u) = (u32)&twc_trap_610;
    R32(TWC_STV_BASE + 0x64u) = (u32)&twc_trap_664;
#endif
#if !TWC_ENABLE_NATIVE_BACKUP
    R32(TWC_STV_BASE + 0x3cu) = (u32)&twc_trap_63c;
    R32(TWC_STV_BASE + 0x40u) = (u32)&twc_trap_640;
    R32(TWC_STV_BASE + 0x44u) = (u32)&twc_trap_644;
    R32(TWC_STV_BASE + 0x74u) = (u32)&twc_trap_674;
#endif
#if TWC_COMPACT_DIAGNOSTICS
    R32(TWC_STV_BASE + 0x60u) = (u32)&twc_stv_copy20;
    R32(TWC_STV_BASE + 0x68u) = (u32)&twc_stv_queue_pop;
    R32(TWC_STV_BASE + 0x6cu) = (u32)&twc_stv_copy4;
#else
    R32(TWC_STV_BASE + 0x60u) = (u32)&twc_service660;
    R32(TWC_STV_BASE + 0x68u) = (u32)&twc_service668;
    R32(TWC_STV_BASE + 0x6cu) = (u32)&twc_service66c;
#endif
#if TWC_ENABLE_CONFIG634
#if TWC_COMPACT_DIAGNOSTICS
    R32(TWC_STV_BASE + 0x34u) = (u32)&twc_stv_copy8;
#else
    R32(TWC_STV_BASE + 0x34u) = (u32)&twc_service634;
#endif
#endif
#if TWC_ENABLE_RETAIL_HANDOFF
    R32(TWC_STV_BASE + 0x28u) = (u32)&reset_service;
#endif
#if TWC_ENABLE_NATIVE_INPUT
    {
        int result = twc_bridge_init(twc_stv_window, &twc_native_input_state,
                                     &twc_native_frame_state, TWC_NATIVE_REGION_WORD);
        if (result != 0) stop(0x61010000u | (u32)-result, 0x06000d00u);
        twc_kernel_report.window_seed = 1u; /* Source-derived fresh slot0 policy. */
        R32(TWC_STV_BASE + 0x10u) = (u32)&native_tick_service;
        R32(TWC_STV_BASE + 0x64u) = (u32)&native_start_service;
    }
#endif
#if TWC_ENABLE_NATIVE_BACKUP
    if (twc_backup_init(&twc_native_backup_state, twc_stv_window) != 0)
        stop(0xB0000000u | twc_native_backup_state.last_error, 0x06000d00u);
    R32(TWC_STV_BASE + 0x3cu) = (u32)&native_backup_base_service;
    R32(TWC_STV_BASE + 0x40u) = (u32)&native_clock_service;
    R32(TWC_STV_BASE + 0x44u) = (u32)&native_backup_access_service;
    R32(TWC_STV_BASE + 0x74u) = (u32)&native_backup_reset_service;
#endif
    twc_kernel_report.phase = TWC_KERNEL_ORIGINAL_ENTRY;
    __asm__ volatile ("jmp @%0\n\tnop" : : "r"(0x06004000u) : "memory");
    for (;;) __asm__ volatile ("nop");
}
