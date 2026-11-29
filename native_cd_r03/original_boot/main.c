#include <jo/jo.h>
#include <stdint.h>
#include "payload_generated.h"
#include "boot_status.h"

#if JO_VDP2_PRINTF_MAP_OFFSET != 0x76000 || JO_VDP2_PRINTF_CELL_OFFSET != 0x60000 || JO_VDP2_PRINTF_CELL_SIZE != 0x2000
#error Boot diagnostics require the audited Jo Engine 2026.7 console layout
#endif

#define STAGE ((unsigned char *)0x00200000u)
#define TRANSITION ((unsigned char *)0x002ff000u)
#define KERNEL_STAGE ((unsigned char *)0x00280000u)
#define KERNEL_DEST ((unsigned char *)0x06000d00u)
#define REPORT ((volatile uint32_t *)0x002fe000u)
#define REG8(A) (*(volatile uint8_t *)(A))
#define REG16(A) (*(volatile uint16_t *)(A))
#define REG32(A) (*(volatile uint32_t *)(A))
#define REPORT_WORD(B) REPORT[(B) / 4u]
#define TIMEOUT 0x01000000u

static unsigned startup_frames;
static int launched;
static unsigned load_error;

static void boot_stage(unsigned stage, const char *label)
{
    twc_boot_status_hex(TWC_BOOT_STATUS_STAGE, stage);
    twc_boot_status_label(TWC_BOOT_STATUS_LABEL, label);
}

static void boot_flags(void)
{
    twc_boot_status_hex(TWC_BOOT_STATUS_FLAGS, REPORT_WORD(0x1c));
}

static uint32_t fnv1a32(const volatile unsigned char *p, unsigned n)
{
    uint32_t h = 0x811c9dc5u;
    while (n-- != 0u) { h ^= *p++; h *= 0x01000193u; }
    return h;
}

static int load_exact(const char *name, unsigned char *destination,
                      unsigned expected_bytes, uint32_t expected_hash,
                      unsigned stage)
{
    jo_file file;
    int n;
    boot_stage(stage, name);
    if (!jo_fs_open(&file, name)) return 1;
    if (file.size != (int)expected_bytes) {
        boot_stage(stage + 2u, name);
        jo_fs_close(&file);
        return 2;
    }
    boot_stage(stage + 1u, name);
    n = jo_fs_read_next_bytes(&file, (char *)destination, expected_bytes);
    boot_stage(stage + 2u, name);
    jo_fs_close(&file);
    if (n != (int)expected_bytes) return 3;
    boot_stage(stage + 3u, name);
    if (fnv1a32(destination, expected_bytes) != expected_hash) return 4;
    return 0;
}

static int wait8_clear(unsigned address, unsigned mask)
{
    unsigned count = TIMEOUT;
    while ((REG8(address) & mask) != 0u && --count != 0u) { }
    return count != 0u;
}

static int wait_dma_idle(unsigned address)
{
    unsigned count = TIMEOUT;
    while ((REG32(address) & 3u) == 1u && --count != 0u) { }
    return count != 0u;
}

static int wait16_bits(unsigned address, unsigned mask, unsigned wanted)
{
    unsigned count = TIMEOUT;
    while ((REG16(address) & mask) != wanted && --count != 0u) { }
    return count != 0u;
}

static int next_vblank_out(void)
{
    return wait16_bits(0x25f80004u, 8u, 8u) &&
           wait16_bits(0x25f80004u, 8u, 0u);
}

static void fatal(unsigned error) __attribute__((noreturn));
static void fatal(unsigned error)
{
    REPORT_WORD(0x0c) = error;
    REPORT_WORD(0x08) = 0x80000000u | error;
    boot_flags();
    twc_boot_status_hex(TWC_BOOT_STATUS_ERROR, error);
    for (;;) { __asm__ volatile ("nop"); }
}

static void take_over(void) __attribute__((noreturn));
static void take_over(void)
{
    uint32_t old_sr, old_sp;
    unsigned count;
    boot_stage(0x50u, "TAKEOVER");
    __asm__ volatile ("stc sr,%0\n\tmov r15,%1" : "=r"(old_sr), "=r"(old_sp));
    REPORT_WORD(0x64) = old_sr;
    REPORT_WORD(0x68) = old_sp;
    __asm__ volatile ("ldc %0,sr" : : "r"(0xf0u) : "memory");
    REPORT_WORD(0x1c) = 1u;
    boot_flags();

    /* No new Jo interrupt or DMA job may start after this point. */
    REG32(0x25fe00a0u) = 0xffffffffu;
    REG32(0x25fe0098u) = 0u;
    /* Wait for current SMPC work, then end any INTBACK continuation. */
    boot_stage(0x51u, "SMPC IDLE");
    if (!wait8_clear(0x20100063u, 1u)) fatal(0x10u);
    if ((REG8(0x20100061u) & 0x20u) != 0u) {
        boot_stage(0x52u, "INTBACK BREAK");
        REG8(0x20100001u) = 0x40u;
        if (!wait8_clear(0x20100063u, 1u)) fatal(0x17u);
    }
    boot_stage(0x53u, "SLAVE OFF");
    REG8(0x20100063u) = 1u;
    REG8(0x2010001fu) = 3u;
    if (!wait8_clear(0x20100063u, 1u)) fatal(0x11u);
    REPORT_WORD(0x5c) = REG8(0x20100063u);
    REPORT_WORD(0x60) = REG8(0x2010005fu);
    if (REPORT_WORD(0x60) != 3u) fatal(0x12u);
    REPORT_WORD(0x1c) |= 2u;
    boot_flags();

    boot_stage(0x54u, "VDP1 SETTLE");
    REG16(0x25d00004u) = 0u; /* PTMR: no drawing trigger */
    REG16(0x25d0000cu) = 0u; /* ENDR: terminate current draw */
    /* PTMR does not stop automatic framebuffer swaps. Enter manual change
       just after VBlank-out, then let that one requested swap settle before
       any CPU framebuffer writes. The original clear must see one bank. */
    if (!next_vblank_out()) fatal(0x18u);
    REG16(0x25d00002u) = 3u; /* FBCR: manual change, one pending swap */
    if (!next_vblank_out() ||
        !wait16_bits(0x25f80004u, 4u, 4u) ||
        !wait16_bits(0x25f80004u, 4u, 0u)) fatal(0x19u);
    REPORT_WORD(0x6c) = 3u;
    REPORT_WORD(0x1c) |= 4u;
    boot_flags();
    boot_stage(0x55u, "SCU DMA DRAIN");
    REG32(0x25fe0010u) = 0u;
    REG32(0x25fe0030u) = 0u;
    REG32(0x25fe0050u) = 0u;
    count = TIMEOUT;
    while ((REG32(0x25fe007cu) & 0x1110u) != 0u && --count != 0u) { }
    REPORT_WORD(0x58) = REG32(0x25fe007cu);
    if (count == 0u) fatal(0x13u);
    REPORT_WORD(0x1c) |= 8u;
    boot_flags();
    boot_stage(0x56u, "SH2 DMA DRAIN");
    if (!wait_dma_idle(0xffffff8cu)) fatal(0x14u);
    if (!wait_dma_idle(0xffffff9cu)) fatal(0x15u);
    REPORT_WORD(0x50) = REG32(0xffffff8cu);
    REPORT_WORD(0x54) = REG32(0xffffff9cu);
    REG32(0xffffff8cu) = 0u;
    REG32(0xffffff9cu) = 0u;
    REG32(0xffffffb0u) = 0u;
    REPORT_WORD(0x1c) |= 0x30u;
    boot_flags();

    REPORT_WORD(0x20) = fnv1a32((const volatile unsigned char *)0x26000000u, 0xb00u);
    REPORT_WORD(0x4c) = REG32(0x26000628u);
    REPORT_WORD(0x08) = 3u;
    boot_stage(0x57u, "ENTER TRANSFER");
    /* This call never returns. Its first instructions switch to a private SP. */
    ((void (*)(void))TRANSITION)();
    fatal(0x16u);
}

static void run_probe(void)
{
    unsigned i;
    boot_stage(0x10u, "LOW RAM CHECK");
    if ((uintptr_t)&__jo_low_work_ram_end != 0x00200000u) { load_error = 1u; return; }
    for (i = 0; i < 64u; ++i) REPORT[i] = 0u;
    REPORT_WORD(0x00) = 0x54574234u; /* TWB4 */
    REPORT_WORD(0x04) = 2u;
    REPORT_WORD(0x08) = 1u;
    REPORT_WORD(0x10) = TWC_PROGRAM_BYTES;
    REPORT_WORD(0x14) = TWC_PROGRAM_FNV;
    REPORT_WORD(0x18) = TWC_TRANSITION_BYTES;
    REPORT_WORD(0x38) = (uint32_t)(uintptr_t)STAGE;
    REPORT_WORD(0x3c) = (uint32_t)(uintptr_t)TRANSITION;
    REPORT_WORD(0x40) = 0x06004000u;
    REPORT_WORD(0x44) = 0x06003d28u;
    REPORT_WORD(0x48) = 0x0600402eu;
    REPORT_WORD(0x74) = TWC_PROGRAM_BYTES;
    REPORT_WORD(0x78) = 0x06000d00u;
    REPORT_WORD(0xfc) = 0x06003d28u; /* Relocated private service slot. */
    /* Install the resident image before staging the full original program:
       the transient kernel staging region is then intentionally reusable. */
    REPORT_WORD(0x84) = fnv1a32((const volatile unsigned char *)0x26000000u, 0xb00u);
    load_error = (unsigned)load_exact("KERNEL.BIN", KERNEL_STAGE, TWC_KERNEL_BYTES, TWC_KERNEL_FNV, 0x20u);
    if (load_error != 0u) { load_error += 0x40u; return; }
    boot_stage(0x24u, "KERNEL INSTALL");
    jo_memcpy(KERNEL_DEST, KERNEL_STAGE, TWC_KERNEL_BYTES);
    REPORT_WORD(0x88) = fnv1a32((const volatile unsigned char *)0x26000000u, 0xb00u);
    REPORT_WORD(0x8c) = fnv1a32(KERNEL_DEST, TWC_KERNEL_BYTES);
    REPORT_WORD(0x90) = TWC_KERNEL_BYTES;
    REPORT_WORD(0x94) = TWC_KERNEL_END;
    if (REPORT_WORD(0x84) != REPORT_WORD(0x88) || REPORT_WORD(0x8c) != TWC_KERNEL_FNV) {
        load_error = 0x45u;
        return;
    }
    load_error = (unsigned)load_exact("PROGRAM.BIN", STAGE, TWC_PROGRAM_BYTES, TWC_PROGRAM_FNV, 0x30u);
    if (load_error != 0u) { load_error += 0x20u; return; }
    REPORT_WORD(0x7c) = 1u;
    load_error = (unsigned)load_exact("TRANSFER.BIN", TRANSITION, TWC_TRANSITION_BYTES, TWC_TRANSITION_FNV, 0x40u);
    if (load_error != 0u) { load_error += 0x30u; return; }
    REPORT_WORD(0x7c) = 2u;
    REPORT_WORD(0x70) = REG32(0x00200000u);
    REPORT_WORD(0x08) = 2u;
    jo_cpu_cache_purge();
    take_over();
}

static void tick(void)
{
    ++startup_frames;
    if (!launched) twc_boot_status_hex(TWC_BOOT_STATUS_FRAMES, startup_frames);
    if (startup_frames == 120u && !launched) {
        launched = 1;
        run_probe();
    }
    if (load_error != 0u) {
        twc_boot_status_hex(TWC_BOOT_STATUS_ERROR, load_error);
        jo_printf(1, 12, "LOAD FAILED %X - no takeover", load_error);
    }
}

void jo_main(void)
{
    jo_core_init(JO_COLOR_Black);
    jo_clear_screen();
    jo_printf(1, 1, "TWC98 RESIDENT BRIDGE / R03");
    jo_printf(1, 3, "MODE/CD original program experiment");
    jo_printf(1, 5, "Runs original SH2 startup at06004000");
    jo_printf(1, 6, "Unknown ST-V services record and stop");
    jo_printf(1, 8, "Takeover after 120 frames");
    jo_printf(1, 9, "Terminal screen stays here; report");
    jo_printf(1, 10, "is recorded in resident kernel RAM.");
    jo_printf(1, 14, "A development build, not full gameplay.");
    jo_printf(1, 16, "BOOT DIAGNOSTIC");
    jo_printf(1, 17, "STAGE 00000000");
    jo_printf(1, 18, "FLAGS 00000000 ERR 00000000");
    jo_printf(1, 19, "RESET 00000000");
    jo_printf(1, 20, "ROM00 00000000 ROM04 00000000");
    jo_printf(1, 21, "ROM600 00000000 A00 00000000");
    jo_printf(1, 22, "API280 00000000 300 00000000");
    jo_printf(1, 23, "API340 00000000");
    jo_printf(1, 24, "FRAMES 00000000");
    jo_printf(1, 25, "PHOTO THIS SCREEN IF IT STOPS");
    boot_stage(0x01u, "SDK READY");
    /* Observations only: the existing resident reset guard decides validity. */
    twc_boot_status_hex(TWC_BOOT_STATUS_CELLS(7u, 20u), REG32(0x20000000u));
    twc_boot_status_hex(TWC_BOOT_STATUS_CELLS(22u, 20u), REG32(0x20000004u));
    twc_boot_status_hex(TWC_BOOT_STATUS_CELLS(8u, 21u), REG32(0x20000600u));
    twc_boot_status_hex(TWC_BOOT_STATUS_CELLS(21u, 21u), REG32(0x20000a00u));
    twc_boot_status_hex(TWC_BOOT_STATUS_CELLS(8u, 22u), REG32(0x26000280u));
    twc_boot_status_hex(TWC_BOOT_STATUS_CELLS(21u, 22u), REG32(0x26000300u));
    twc_boot_status_hex(TWC_BOOT_STATUS_CELLS(8u, 23u), REG32(0x26000340u));
    boot_stage(0x02u, "WAIT 120 FRAMES");
    jo_core_add_callback(tick);
    jo_core_run();
}
