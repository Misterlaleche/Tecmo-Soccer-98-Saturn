#include <jo/jo.h>
#include <stdint.h>
#include "payload_generated.h"
#include "boot_status.h"
#include "arcade_draw.h"
#include "boot_load.h"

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

static int launched;
static unsigned load_error;
static unsigned loaded_bytes, current_stage;
static unsigned observed_file_bytes, observed_expected_bytes;
static unsigned observed_header_magic, observed_header_bytes;
static int report_ready, diagnostic_visible;

#ifdef TWC_BOOT_PROGRAM_JOLZ
#define BOOT_PROGRAM_FILE "BOOTPG.BIN"
#else
#define BOOT_PROGRAM_FILE "PROGRAM.BIN"
#endif

#define BOOT_TOTAL_BYTES (TWC_KERNEL_BYTES + TWC_PROGRAM_BYTES + TWC_TRANSITION_BYTES)

/* The bitmap is reserved once, before I/O. Direct CPU writes remain usable
 * on a failure after Jo interrupts/DMA have been quiesced. */
static void boot_rectangle(void *context, unsigned x, unsigned y,
                           unsigned width, unsigned height, unsigned short color)
{
    volatile unsigned short *bitmap = __jo_vdp2_nbg1_bitmap;
    unsigned row, column;
    (void)context;
    if (!bitmap) return;
    for (row=0; row<height; ++row)
        for (column=0; column<width; ++column)
            bitmap[(y+row)*JO_VDP2_WIDTH+x+column+(JO_TV_WIDTH-320u)/2u] = color;
}

static void progress(void *context, unsigned done, unsigned total)
{
    (void)context;
    if (report_ready) REPORT_WORD(0x9c) = done;
    twc_arcade_draw_progress(boot_rectangle, 0, done, total);
}

static void diagnostic_hex(unsigned x, unsigned y, unsigned value)
{
    char digits[9];
    unsigned i;
    for (i=0; i<8; ++i) {
        unsigned n=value & 15u;
        digits[7u-i]=(char)(n<10u ? '0'+n : 'A'+n-10u);
        value >>= 4;
    }
    digits[8]=0;
    twc_arcade_text(boot_rectangle,0,digits,x,y,2,TWC_ARCADE_GOLD,TWC_ARCADE_GOLD,0);
}

static void show_load_error(unsigned error)
{
    diagnostic_visible=1;
    if (report_ready) {
        REPORT_WORD(0x0c)=error;
        REPORT_WORD(0x08)=0x80000000u | error;
    }
    boot_rectangle(0,0,0,320,224,TWC_ARCADE_NAVY);
    twc_arcade_text(boot_rectangle,0,"BOOT ERROR",16,18,3,TWC_ARCADE_GOLD,TWC_ARCADE_ORANGE,0);
    twc_arcade_text(boot_rectangle,0,"CODE",16,64,1,TWC_ARCADE_GOLD,TWC_ARCADE_GOLD,0);
    diagnostic_hex(100,60,error);
    twc_arcade_text(boot_rectangle,0,"STAGE",16,84,1,TWC_ARCADE_GOLD,TWC_ARCADE_GOLD,0);
    diagnostic_hex(100,80,current_stage);
    twc_arcade_text(boot_rectangle,0,"FLAGS",16,104,1,TWC_ARCADE_GOLD,TWC_ARCADE_GOLD,0);
    diagnostic_hex(100,100,report_ready ? REPORT_WORD(0x1c) : 0);
    twc_arcade_text(boot_rectangle,0,"SIZE",16,124,1,TWC_ARCADE_GOLD,TWC_ARCADE_GOLD,0);
    diagnostic_hex(100,120,observed_file_bytes);
    twc_arcade_text(boot_rectangle,0,"WANT",16,144,1,TWC_ARCADE_GOLD,TWC_ARCADE_GOLD,0);
    diagnostic_hex(100,140,observed_expected_bytes);
    twc_arcade_text(boot_rectangle,0,"HEADER",16,164,1,TWC_ARCADE_GOLD,TWC_ARCADE_GOLD,0);
    diagnostic_hex(100,160,observed_header_magic);
    twc_arcade_text(boot_rectangle,0,"WORD1",16,184,1,TWC_ARCADE_GOLD,TWC_ARCADE_GOLD,0);
    diagnostic_hex(100,180,observed_header_bytes);
    twc_arcade_text(boot_rectangle,0,"RESET TO RETRY",16,210,1,TWC_ARCADE_GOLD,TWC_ARCADE_GOLD,0);
}

static void boot_stage(unsigned stage, const char *label)
{
    current_stage=stage;
    if (report_ready) REPORT_WORD(0x98)=stage;
    if (diagnostic_visible) {
        twc_boot_status_hex(TWC_BOOT_STATUS_STAGE, stage);
        twc_boot_status_label(TWC_BOOT_STATUS_LABEL, label);
    }
}

static void boot_flags(void)
{
    if (diagnostic_visible)
        twc_boot_status_hex(TWC_BOOT_STATUS_FLAGS, REPORT_WORD(0x1c));
}

static uint32_t fnv1a32(const volatile unsigned char *p, unsigned n)
{
    uint32_t h = 0x811c9dc5u;
    while (n-- != 0u) { h ^= *p++; h *= 0x01000193u; }
    return h;
}

static int read_chunk(void *context, void *destination, unsigned bytes)
{ return jo_fs_read_next_bytes((jo_file *)context, (char *)destination, bytes); }

/* Preserve the actual open result before close frees Jo's buffer. A file
 * shorter than eight bytes has not had a header read by jo_fs_open. */
static void observe_opened_file(const jo_file *file, unsigned expected)
{
    unsigned i;
    observed_file_bytes = file ? (unsigned)file->size : 0u;
    observed_expected_bytes = expected;
    observed_header_magic = observed_header_bytes = 0u;
    if (file && file->read_buffer && file->read_buffer_size >= 8
        && (file->size >= 8 || file->lz)) {
        const unsigned char *p = (const unsigned char *)file->read_buffer;
        for (i=0; i<4; ++i) {
            observed_header_magic = (observed_header_magic << 8) | p[i];
            observed_header_bytes = (observed_header_bytes << 8) | p[i+4];
        }
    }
    if (report_ready) {
        REPORT_WORD(0xa0) = observed_file_bytes;
        REPORT_WORD(0xa4) = observed_expected_bytes;
        REPORT_WORD(0xa8) = observed_header_magic;
        REPORT_WORD(0xac) = observed_header_bytes;
    }
}

static int load_exact(const char *name, unsigned char *destination,
                      unsigned expected_bytes, uint32_t expected_hash,
                      unsigned stage)
{
    jo_file file;
    int n;
#ifdef TWC_BOOT_PROGRAM_JOLZ
    static int previous_sectors;
#endif
    boot_stage(stage, name);
    observe_opened_file(0, expected_bytes);
#ifdef TWC_BOOT_PROGRAM_JOLZ
    /* The preceding kernel open exposes the current batch. Jo keeps its own
       allocation size per handle, so restore the global even on open failure. */
    if (stage == 0x30u) jo_fs_set_read_sector_count(16);
#endif
    n = jo_fs_open(&file, name);
#ifdef TWC_BOOT_PROGRAM_JOLZ
    if (stage == 0x30u) jo_fs_set_read_sector_count(previous_sectors);
    else if (n) previous_sectors = (unsigned)file.read_buffer_size / 2048u;
#endif
    if (!n) return 1;
    observe_opened_file(&file, expected_bytes);
    if (file.size != (int)expected_bytes) {
        boot_stage(stage + 2u, name);
        jo_fs_close(&file);
        return 2;
    }
    boot_stage(stage + 1u, name);
    n = (int)twc_boot_load(&file, read_chunk, destination, expected_bytes,
                          expected_hash, progress, loaded_bytes, BOOT_TOTAL_BYTES);
    boot_stage(stage + 2u, name);
    jo_fs_close(&file);
    if (n != 0) return n;
    boot_stage(stage + 3u, name);
    loaded_bytes += expected_bytes;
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
    show_load_error(error);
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
    report_ready=1;
    REPORT_WORD(0x98)=current_stage;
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
    load_error = (unsigned)load_exact(BOOT_PROGRAM_FILE, STAGE, TWC_PROGRAM_BYTES, TWC_PROGRAM_FNV, 0x30u);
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
    /* Allow the already drawn initial screen to publish before heavy I/O.
     * This is one presentation boundary, never a simulated loading timer. */
    if (!launched) { launched=1; return; }
    if (launched==1) {
        launched = 2;
        run_probe();
    }
    if (load_error != 0u && !diagnostic_visible) show_load_error(load_error);
}

void jo_main(void)
{
    unsigned vblank, count=TIMEOUT;
    jo_core_init(JO_COLOR_Black);
    /* Jo display requests reach hardware at VBlank. Finish the initial
     * bitmap while hidden, including when init's display-on is pending. */
    jo_core_tv_off();
    vblank=jo_core_get_vblank_count();
    while (jo_core_get_vblank_count()==vblank && --count != 0u) { }
    if (count==0u) fatal(0x1au);
    jo_clear_screen();
    jo_vdp2_clear_bitmap_nbg1(TWC_ARCADE_NAVY);
    twc_arcade_draw_loading(boot_rectangle,0,0,BOOT_TOTAL_BYTES);
    jo_core_tv_on();
    boot_stage(0x01u, "SDK READY");
    /* Normal NBG0 remains blank. The audited boot_status map is still
     * available to the resident kernel's early reset-error hex renderer. */
    jo_core_add_callback(tick);
    jo_core_run();
}
