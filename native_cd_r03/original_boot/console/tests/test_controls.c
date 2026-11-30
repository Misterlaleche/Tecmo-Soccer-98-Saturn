/* Execute the actual controls C at its scheduler boundary. Original SH2
 * functions and MMIO are explicit host models; RTC guard and native688
 * accounting are their production C implementations. No emulator is run. */
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../console_controls.h"
#include "../../input/twc_stv_bridge.h"
#include "../../rtc/twc_rtc_guard.h"
#include "../../backup/twc_native_backup.h"

static union { unsigned alignment; unsigned char bytes[0x100000]; } memory;
static TwcConsoleU16 title_map[64][128], break_control;
TwcStvFrameState twc_native_frame_state;
volatile unsigned twc_pending_start_edges;
volatile unsigned twc_rtc_test_tcb[4], twc_rtc_test_frame[8];
volatile unsigned twc_rtc_test_pointer;
volatile unsigned char twc_rtc_test_seconds;
static TwcNativeBackup backup;
static unsigned sr_register, ticks, scheduled, game_counter, saved_counter;
static unsigned begins, ends, draws, drawn[16], killed[37];
static unsigned create_count, create_index, cleanup_count, audio_count, clear_count;
static void (*created_entry)(void);
static unsigned close_count, close_commands[8], bios_count, title_count;
static unsigned script[1024][2], script_count, script_pos, boundary_error;
static unsigned bios_returns, fault_code, fault_detail, escape_reason, escape_armed;
static jmp_buf escape;

static void *regptr(unsigned address)
{
    if (address == 0xffffff48u) return &break_control;
    if (address < 0x06000000u || address >= 0x06100000u) abort();
    return memory.bytes + address - 0x06000000u;
}

#undef TWC_CONSOLE_STATE
#define TWC_CONSOLE_STATE ((volatile TwcConsoleState *)regptr(0x06009480u))
#define TWC_CONSOLE_R8(a) (*(volatile TwcConsoleU8 *)regptr(a))
#define TWC_CONSOLE_R16(a) (*(volatile TwcConsoleU16 *)regptr(a))
#define TWC_CONSOLE_R32(a) (*(volatile TwcConsoleU32 *)regptr(a))

unsigned twc_pad_irq_lock(void)
{
    unsigned previous = sr_register;
    sr_register |= 0xf0u;
    return previous;
}

void twc_pad_irq_restore(unsigned saved) { sr_register = saved; }

static void held(unsigned p1, unsigned p2)
{
    twc_native_frame_state.pad.raw[0] = 0xffffu ^ p1;
    twc_native_frame_state.pad.raw[1] = 0xffffu ^ p2;
}

static void frame(unsigned p1, unsigned p2)
{
    if (script_count >= 1024u) abort();
    script[script_count][0] = p1;
    script[script_count++][1] = p2;
}

static void model_wait(void)
{
    if (script_pos >= script_count) {
        fprintf(stderr, "Pause consumed an unexpected frame %u/%u\n", script_pos, script_count);
        abort();
    }
    if (scheduled || game_counter != saved_counter ||
        TWC_CONSOLE_R32(0x06003f00u) != 1u ||
        TWC_CONSOLE_STATE->screen != TWC_CONSOLE_PAUSE ||
        sr_register != 0x20000101u) boundary_error = 1;
    held(script[script_pos][0], script[script_pos][1]);
    ++script_pos;
    ++twc_native_frame_state.frames;
    ++twc_native_frame_state.pad.samples;
    ++ticks;
    /* The real VBlank clock service is gated by private window+200. */
    if (!TWC_CONSOLE_R32(0x06003f00u)) ++twc_native_frame_state.clock_counter;
    twc_rtc_test_seconds = 0x42;
    twc_pending_start_edges |= 0x0f000f00u;
}
#define TWC_CONSOLE_WAIT_FRAME() model_wait()

static void model_scheduler(void) { ++scheduled; ++game_counter; }

static void model_kill(unsigned task)
{
    if (task >= 37u) abort();
    ++killed[task];
    TWC_CONSOLE_R16(0x06078038u + task * 16u) = 0;
}

static void model_create(unsigned task, void (*entry)(void))
{
    if (task != 1u || killed[task] != 1u) boundary_error = 2;
    ++create_count;
    create_index = task;
    created_entry = entry;
    TWC_CONSOLE_R16(0x06078038u + task * 16u) = 0x80;
    TWC_CONSOLE_R32(0x0607803cu + task * 16u) = 0x060c7c00u;
}

static void model_audio(void) { ++audio_count; }
static void model_cleanup(void) { ++cleanup_count; }

static void model_clear(unsigned x, unsigned y, unsigned width, unsigned height)
{
    unsigned row, col;
    if (x + width > 128u || y + height > 64u) abort();
    if (cleanup_count != 1u || title_count ||
        x != 0u || y != 50u || width != 88u || height != 6u) boundary_error = 3;
    ++clear_count;
    for (row = y; row < y + height; ++row)
        for (col = x; col < x + width; ++col) title_map[row][col] = 0;
}

static void model_program(unsigned command)
{
    TWC_CONSOLE_R8(0x06099fdcu) = (TwcConsoleU8)command;
}

static void model_timing(unsigned command)
{
    int result = twc_backup_timing(&backup, regptr(0x06003d00u), command,
                                    twc_native_frame_state.clock_counter);
    if (result) { boundary_error = 4; return; }
    twc_console_controls_timing(command);
    if (command == 1u || command == 0x20u || command == 0x21u) {
        if (close_count >= 8u) abort();
        close_commands[close_count++] = command;
    }
}

static void model_bios(void)
{
    ++bios_count;
    if (bios_returns) return;
    if (!escape_armed) abort();
    escape_reason = 2;
    longjmp(escape, 1);
}

void twc_console_title_tail(void)
{
    ++title_count;
    TWC_CONSOLE_R8(0x060792a5u) = 1;
    if (!escape_armed) abort();
    escape_reason = 1;
    longjmp(escape, 1);
}

void twc_console_fault(unsigned code, unsigned detail)
{
    fault_code = code;
    fault_detail = detail;
    if (!escape_armed) abort();
    escape_reason = 3;
    longjmp(escape, 1);
}

static void (*epr_function(unsigned address))(void)
{
    switch (address) {
    case 0x060053e0u: return model_scheduler;
    case 0x06005578u: return (void (*)(void))model_kill;
    case 0x060054f0u: return (void (*)(void))model_create;
    case 0x0600454au: return model_audio;
    case 0x06006df2u: return model_cleanup;
    case 0x06009f58u: return (void (*)(void))model_clear;
    case 0x060532d0u: return (void (*)(void))model_program;
    case 0x688u: return (void (*)(void))model_timing;
    case 0x26cu: return model_bios;
    default: fprintf(stderr, "Unmodeled EPR call %08x\n", address); abort();
    }
}
#define TWC_CONSOLE_EPR(type, address) ((type)epr_function(address))

void twc_console_pause_begin(void) { ++begins; saved_counter = game_counter; }
void twc_console_pause_draw(unsigned selected)
{
    if (draws >= 16u) abort();
    drawn[draws++] = selected;
}
void twc_console_pause_end(void) { ++ends; }

#include "../console_controls.c"

#define CHECK(condition) do { if (!(condition)) { \
    fprintf(stderr, "%s:%d: %s\n", __func__, __LINE__, #condition); return 1; \
} } while (0)

static void reset(unsigned scene, unsigned players)
{
    unsigned row, col, task;
    memset(&memory, 0, sizeof(memory));
    memset(&twc_native_frame_state, 0, sizeof(twc_native_frame_state));
    memset((void *)&twc_console_controls_state, 0, sizeof(twc_console_controls_state));
    memset((void *)twc_rtc_test_frame, 0, sizeof(twc_rtc_test_frame));
    memset(killed, 0, sizeof(killed));
    for (row = 0; row < 64u; ++row)
        for (col = 0; col < 128u; ++col)
            title_map[row][col] = (TwcConsoleU16)(0x7000u + row * 128u + col);
    held(0, 0);
    sr_register = 0x20000101u;
    break_control = 0xffffu;
    ticks = scheduled = game_counter = saved_counter = 0;
    begins = ends = draws = create_count = cleanup_count = audio_count = clear_count = 0;
    close_count = bios_count = title_count = script_count = script_pos = boundary_error = 0;
    bios_returns = fault_code = fault_detail = escape_reason = escape_armed = 0;
    twc_pending_start_edges = 0;
    created_entry = NULL;
    create_index = 99;
    TWC_CONSOLE_STATE->magic = TWC_CONSOLE_MAGIC;
    TWC_CONSOLE_STATE->version = TWC_CONSOLE_ABI;
    TWC_CONSOLE_R8(0x060792a5u) = (TwcConsoleU8)scene;
    TWC_CONSOLE_R8(0x060792afu) = scene == 5u;
    TWC_CONSOLE_R16(0x06097148u) = (TwcConsoleU16)players;
    TWC_CONSOLE_R32(0x06003d88u) = 0x688;
    TWC_CONSOLE_R32(0x0600026cu) = 0x26c;
    for (task = 0; task < 37u; ++task)
        TWC_CONSOLE_R16(0x06078038u + task * 16u) = 0x80;
    TWC_CONSOLE_R32(0x06078060u) = 0x0600d114u;
    twc_rtc_test_tcb[0] = 0x00800001u;
    twc_rtc_test_tcb[1] = 0x060c4be0u;
    twc_rtc_test_tcb[2] = 0x06036b78u;
    twc_rtc_test_tcb[3] = 0x060c4800u;
    twc_rtc_test_frame[0] = 0x06036b9au;
    twc_rtc_test_frame[1] = 0x0607651cu;
    twc_rtc_test_frame[2] = 0x12;
    twc_rtc_test_pointer = 0x0605e15cu;
    twc_rtc_test_seconds = 0x13;
    if (twc_backup_init(&backup, regptr(0x06003d00u))) abort();
}

static int run_abort(void)
{
    escape_armed = 1;
    if (!setjmp(escape)) twc_console_abort_task();
    escape_armed = 0;
    CHECK(escape_reason == 1 && title_count == 1);
    return 0;
}

static int run_bios(void)
{
    escape_armed = 1;
    if (!setjmp(escape)) twc_console_scheduler();
    escape_armed = 0;
    CHECK(escape_reason == 2 && bios_count == 1);
    return 0;
}

static unsigned stat32(unsigned offset)
{
    unsigned i, value = 0;
    for (i = 0; i < 4u; ++i) value = (value << 8) | backup.stats[offset + i];
    return value;
}

static int inactive_start_joins(void)
{
    reset(5, 1);
    held(0, 0x0800);
    TWC_CONSOLE_R16(0x06077f6eu) = 0x0800;
    twc_console_scheduler();
    CHECK(scheduled == 1 && !begins && !create_count);
    CHECK(TWC_CONSOLE_R16(0x06077f6eu) == 0x0800);
    reset(5, 2);
    held(0x0800, 0);
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    twc_console_scheduler();
    CHECK(scheduled == 1 && !begins && !create_count);
    CHECK(TWC_CONSOLE_R16(0x06077f6cu) == 0x0800 && !boundary_error);
    return 0;
}

static int pause_resume(void)
{
    reset(5, 1);
    held(0x0800, 0);
    TWC_CONSOLE_R16(0x06077f6cu) = 0x8800;
    twc_native_frame_state.clock_counter = 1234;
    frame(0x0800, 0); frame(0, 0); frame(0x0400, 0); frame(0, 0);
    twc_console_scheduler();
    CHECK(begins == 1 && ends == 1 && draws == 1 && drawn[0] == 0);
    CHECK(script_pos == 4 && ticks == 4 && scheduled == 1 && game_counter == 1);
    CHECK(twc_native_frame_state.frames == 4 && twc_native_frame_state.pad.samples == 4);
    CHECK(twc_native_frame_state.clock_counter == 1234 && !TWC_CONSOLE_R32(0x06003f00u));
    CHECK(twc_rtc_test_frame[2] == 0x42 && !twc_pending_start_edges);
    CHECK(TWC_CONSOLE_R16(0x06077f6cu) == 0x8000);
    CHECK(TWC_CONSOLE_STATE->screen == TWC_CONSOLE_GAME);
    CHECK(twc_console_controls_state.pauses == 1 && twc_console_controls_state.resumes == 1);
    CHECK(!twc_console_controls_state.pause_players && !boundary_error);
    CHECK(sr_register == 0x20000101u);
    return 0;
}

static int long_pause_and_resume_release(void)
{
    unsigned i;
    reset(5, 1);
    held(0x0800, 0);
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    twc_native_frame_state.clock_counter = 5436;
    for (i = 0; i < 12u; ++i) frame(0x0800, 0);
    for (i = 0; i < 700u; ++i) frame(0, 0);
    for (i = 0; i < 9u; ++i) frame(0x0400, 0);
    frame(0, 0);
    twc_console_scheduler();
    CHECK(script_pos == 722u && ticks == 722u && scheduled == 1 && game_counter == 1);
    CHECK(twc_native_frame_state.clock_counter == 5436 && twc_console_controls_state.resumes == 1);
    CHECK(draws == 1 && !boundary_error && !twc_pending_start_edges);
    return 0;
}

static int p2_pause_cancel(void)
{
    reset(5, 2);
    TWC_CONSOLE_R32(0x06003f00u) = 7;
    held(0, 0x0800);
    TWC_CONSOLE_R16(0x06077f6eu) = 0x0800;
    frame(0, 0); frame(0, 0x2000); frame(0, 0); frame(0, 0x0100); frame(0, 0);
    twc_console_scheduler();
    CHECK(draws == 2 && drawn[0] == 0 && drawn[1] == 1);
    CHECK(!create_count && scheduled == 1 && twc_console_controls_state.resumes == 1);
    CHECK(TWC_CONSOLE_R32(0x06003f00u) == 7 && !boundary_error);
    return 0;
}

static int inactive_buttons_do_not_control_pause(void)
{
    reset(5, 1);
    held(0x0800, 0);
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    frame(0, 0); frame(0, 0x2000); frame(0, 0); frame(0, 0x0400);
    frame(0, 0); frame(0x0100, 0); frame(0, 0);
    twc_console_scheduler();
    CHECK(script_pos == 7 && draws == 1 && drawn[0] == 0);
    CHECK(!create_count && twc_console_controls_state.resumes == 1 && !boundary_error);
    return 0;
}

static int both_active_players_can_pause(void)
{
    static const unsigned states[] = {0x40u, 0x80u, 0xa0u};
    unsigned i;
    for (i = 0; i < sizeof(states) / sizeof(states[0]); ++i) {
        reset(5, 3);
        /* Existing suspended, yielded and newly allocated match controllers
         * all remain owned; pause must not depend on their wait countdown. */
        TWC_CONSOLE_R16(0x06078058u) = (TwcConsoleU16)states[i];
        held(0, 0x0800);
        TWC_CONSOLE_R16(0x06077f6eu) = 0x0800;
        frame(0, 0); frame(0x0100, 0); frame(0, 0);
        twc_console_scheduler();
        CHECK(begins == 1 && ends == 1 && twc_console_controls_state.resumes == 1);
        CHECK(!boundary_error && !create_count);
    }
    return 0;
}

static int join_selector_keeps_start_for_original(void)
{
    unsigned player;
    for (player = 0; player < 2u; ++player) {
        reset(5, 3);
        /* Exact K join-selector identity: match_active still1, both players
         * selected, but task2 has been replaced by the selector/VS owner. */
        TWC_CONSOLE_R16(0x06078058u) = 0x80u;
        TWC_CONSOLE_R16(0x0607805au) = 1u;
        TWC_CONSOLE_R32(0x0607805cu) = 0x060c7794u;
        TWC_CONSOLE_R32(0x06078060u) = 0x060085e6u;
        TWC_CONSOLE_R32(0x06078064u) = 0x060c7400u;
        held(player ? 0u : 0x0800u, player ? 0x0800u : 0u);
        TWC_CONSOLE_R16(0x06077f6cu + player * 2u) = 0x0800u;
        /* Let an erroneous pause return, so the assertion names the defect. */
        frame(0, 0); frame(0x0100, 0); frame(0, 0);
        twc_console_scheduler();
        CHECK(!begins && !twc_console_controls_state.pauses && scheduled == 1);
        CHECK(TWC_CONSOLE_R16(0x06077f6cu + player * 2u) == 0x0800u);
        CHECK(TWC_CONSOLE_STATE->screen == TWC_CONSOLE_GAME && !script_pos);
    }
    return 0;
}

static int retired_match_controller_cannot_pause(void)
{
    reset(5, 1);
    /* Original5578 clears only the status: entry and countdown can survive
     * during the join fade, before a replacement task is allocated. */
    TWC_CONSOLE_R16(0x06078058u) = 0;
    TWC_CONSOLE_R16(0x0607805au) = 1;
    held(0x0800, 0);
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    frame(0, 0); frame(0x0100, 0); frame(0, 0);
    twc_console_scheduler();
    CHECK(!begins && scheduled == 1 && !script_pos);
    CHECK(TWC_CONSOLE_R16(0x06077f6cu) == 0x0800);
    return 0;
}

static int no_pause_during_selection(void)
{
    reset(5, 1);
    TWC_CONSOLE_R8(0x060792afu) = 0;
    held(0x0800, 0);
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    twc_console_scheduler();
    CHECK(!begins && scheduled == 1 && TWC_CONSOLE_R16(0x06077f6cu) == 0x0800);
    reset(1, 0);
    held(0x0800, 0);
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    twc_console_scheduler();
    CHECK(!begins && !bios_count && scheduled == 1);
    return 0;
}

static int return_from_menu(void)
{
    unsigned task;
    reset(5, 1);
    held(0x0800, 0);
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    frame(0, 0); frame(0x2000, 0); frame(0, 0); frame(0x0400, 0);
    twc_console_scheduler();
    CHECK(begins == 1 && ends == 1 && !twc_console_controls_state.resumes);
    CHECK(create_count == 1 && create_index == 1 && created_entry == twc_console_abort_task);
    CHECK(!cleanup_count && !audio_count && !title_count);
    CHECK(twc_console_controls_state.returns == 1 && TWC_CONSOLE_STATE->screen == TWC_CONSOLE_RETURNING);
    CHECK(scheduled == 1 && !boundary_error && !twc_pending_start_edges);
    for (task = 0; task < 37u; ++task)
        CHECK(killed[task] == (task != 12u && task != 13u));
    return 0;
}

static int pause_chord_from_other_pad(void)
{
    reset(5, 1);
    held(0x0800, 0);
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    frame(0, 0); frame(0, 0x0f00);
    twc_console_scheduler();
    CHECK(create_count == 1 && twc_console_controls_state.returns == 1 && !bios_count);
    CHECK(twc_console_controls_state.chord_latched == 1 && ends == 1 && !boundary_error);
    return 0;
}

static int same_pad_chord(void)
{
    reset(1, 0);
    held(0x0700, 0x0800);
    twc_console_scheduler();
    CHECK(!bios_count && !twc_console_controls_state.chord_latched && scheduled == 1);
    held(0x0f00, 0);
    CHECK(run_bios() == 0);
    CHECK(!break_control && twc_console_controls_state.bios_exits == 1);
    CHECK(TWC_CONSOLE_STATE->last_action == TWC_CONSOLE_ACTION_BIOS);
    return 0;
}

static int chord_does_not_cascade(void)
{
    reset(5, 1);
    held(0x0f00, 0);
    twc_console_scheduler();
    CHECK(create_count == 1 && !bios_count && twc_console_controls_state.chord_latched == 1);
    CHECK(run_abort() == 0);
    CHECK(cleanup_count == 1 && audio_count == 1 && clear_count == 1);
    CHECK(!TWC_CONSOLE_R16(0x06097148u) && !TWC_CONSOLE_STATE->auto_open);
    twc_console_scheduler(); twc_console_scheduler();
    held(0x0700, 0); twc_console_scheduler();
    held(0x0f00, 0); twc_console_scheduler();
    CHECK(!bios_count && twc_console_controls_state.chord_latched == 1);
    held(0, 0); twc_console_scheduler();
    CHECK(!twc_console_controls_state.chord_latched);
    held(0, 0x0f00);
    CHECK(run_bios() == 0 && !boundary_error);
    return 0;
}

static int closes_only_open_intervals(void)
{
    reset(5, 3);
    twc_native_frame_state.clock_counter = 1000;
    model_timing(0); model_timing(0x10);
    twc_native_frame_state.clock_counter = 1100;
    model_timing(0x11);
    twc_native_frame_state.clock_counter = 1500;
    model_timing(0x20);
    CHECK(twc_console_controls_state.timing_active == 6 && close_count == 1);
    twc_native_frame_state.clock_counter = 1900;
    CHECK(run_abort() == 0);
    CHECK(close_count == 3 && close_commands[0] == 0x20 && close_commands[1] == 0x21 && close_commands[2] == 1);
    CHECK(!twc_console_controls_state.timing_active && backup.elapsed_total == 900);
    CHECK(stat32(18) == 1300 && stat32(22) == 900 && stat32(10) == 800 && stat32(14) == 500);
    CHECK(!backup.last_error && !boundary_error);
    return 0;
}

static int abort_restores_attract_and_clears_retired_prompt(void)
{
    unsigned option, row, col;
    for (option = 0; option < 2u; ++option) {
        reset(5, 1);
        TWC_CONSOLE_R8(0x0607652bu) = option ? 0x80 : 0;
        TWC_CONSOLE_R8(0x060792beu) = 3;
        TWC_CONSOLE_R8(0x06099fdcu) = 9;
        TWC_CONSOLE_STATE->auto_open = 1;
        TWC_CONSOLE_STATE->requested_players = 3;
        CHECK(run_abort() == 0);
        CHECK(TWC_CONSOLE_R8(0x06099fdcu) == option + 1u && !TWC_CONSOLE_R8(0x060792beu));
        CHECK(!TWC_CONSOLE_R8(0x060792afu) && !TWC_CONSOLE_R16(0x06097148u));
        CHECK(!TWC_CONSOLE_STATE->auto_open && !TWC_CONSOLE_STATE->requested_players);
        CHECK(TWC_CONSOLE_STATE->screen == TWC_CONSOLE_GAME && !close_count);
        CHECK(clear_count == 1 && cleanup_count == 1 && audio_count == 1 && !boundary_error);
        for (row = 0; row < 64u; ++row)
            for (col = 0; col < 128u; ++col)
                CHECK(title_map[row][col] == (row >= 50u && row < 56u && col < 88u
                    ? 0u : (TwcConsoleU16)(0x7000u + row * 128u + col)));
    }
    return 0;
}

static int invalid_rtc_frame_is_untouched(void)
{
    reset(5, 1);
    twc_rtc_test_frame[2] = 0x1012;
    held(0x0800, 0);
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    frame(0, 0); frame(0x0100, 0); frame(0, 0);
    twc_console_scheduler();
    CHECK(twc_rtc_test_frame[2] == 0x1012 && twc_console_controls_state.resumes == 1);
    CHECK(!boundary_error && sr_register == 0x20000101u);
    return 0;
}

static int unexpected_bios_return_traps(void)
{
    reset(1, 0);
    held(0x0f00, 0);
    bios_returns = escape_armed = 1;
    if (!setjmp(escape)) twc_console_scheduler();
    escape_armed = 0;
    CHECK(escape_reason == 3 && fault_code == 0xc9010001u && fault_detail == 0x0600026cu);
    CHECK(bios_count == 1 && !scheduled && !break_control);
    return 0;
}

int main(int argc, char **argv)
{
    static const struct { const char *name; int (*run)(void); } cases[] = {
        {"inactive_start_joins", inactive_start_joins},
        {"pause_resume", pause_resume},
        {"long_pause_and_resume_release", long_pause_and_resume_release},
        {"p2_pause_cancel", p2_pause_cancel},
        {"inactive_buttons_do_not_control_pause", inactive_buttons_do_not_control_pause},
        {"both_active_players_can_pause", both_active_players_can_pause},
        {"join_selector_keeps_start_for_original", join_selector_keeps_start_for_original},
        {"retired_match_controller_cannot_pause", retired_match_controller_cannot_pause},
        {"no_pause_during_selection", no_pause_during_selection},
        {"return_from_menu", return_from_menu},
        {"pause_chord_from_other_pad", pause_chord_from_other_pad},
        {"same_pad_chord", same_pad_chord},
        {"chord_does_not_cascade", chord_does_not_cascade},
        {"closes_only_open_intervals", closes_only_open_intervals},
        {"abort_restores_attract_and_clears_retired_prompt", abort_restores_attract_and_clears_retired_prompt},
        {"invalid_rtc_frame_is_untouched", invalid_rtc_frame_is_untouched},
        {"unexpected_bios_return_traps", unexpected_bios_return_traps}
    };
    unsigned i;
    if (argc != 2) return 2;
    for (i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i)
        if (!strcmp(argv[1], cases[i].name)) return cases[i].run();
    return 2;
}
