#include "console_controls.h"
#include "../input/twc_stv_bridge.h"
#include "../rtc/twc_rtc_guard.h"

#ifndef TWC_CONSOLE_R8
#define TWC_CONSOLE_R8(a) (*(volatile TwcConsoleU8 *)(a))
#define TWC_CONSOLE_R16(a) (*(volatile TwcConsoleU16 *)(a))
#define TWC_CONSOLE_R32(a) (*(volatile TwcConsoleU32 *)(a))
#endif
#ifndef TWC_CONSOLE_EPR
#define TWC_CONSOLE_EPR(type, address) ((type)(address))
#endif

extern TwcStvFrameState twc_native_frame_state;
extern volatile unsigned twc_pending_start_edges;
volatile TwcConsoleControlsState twc_console_controls_state;

typedef void (*ControlsVoid)(void);
typedef void (*ControlsCommand)(unsigned);
typedef void (*ControlsCreate)(unsigned, void (*)(void));
typedef void (*ControlsClear)(unsigned, unsigned, unsigned, unsigned);

enum {
    KEY_B = 0x0100u, KEY_A = 0x0400u, KEY_START = 0x0800u,
    KEY_UP = 0x1000u, KEY_DOWN = 0x2000u, KEY_ACTIONS = 0x0f00u
};

static unsigned read_keys(void)
{
    const volatile TwcStvFrameState *f = &twc_native_frame_state;
    return ((~f->pad.raw[0] & 0xffffu) << 16) | (~f->pad.raw[1] & 0xffffu);
}

#ifndef TWC_CONSOLE_WAIT_FRAME
static void wait_frame(void)
{
    const volatile TwcStvFrameState *f = &twc_native_frame_state;
    unsigned frame = f->frames;
    /* This is the main scheduler stack, never a cooperative task frame.
     * VBlank alone keeps sampling pads; no original task is resumed here. */
    while (f->frames == frame) { }
}
#define TWC_CONSOLE_WAIT_FRAME() wait_frame()
#endif

static unsigned player_keys(unsigned packed, unsigned players)
{
    return ((players & 1u) ? packed >> 16 : 0u) |
           ((players & 2u) ? packed & 0xffffu : 0u);
}

static unsigned chord(unsigned keys)
{
    volatile TwcConsoleControlsState *s = &twc_console_controls_state;
    if (!(keys & 0x0f000f00u)) s->chord_latched = 0;
    if (s->chord_latched ||
        ((keys & 0x0f000000u) != 0x0f000000u &&
         (keys & 0x00000f00u) != 0x00000f00u)) return 0;
    s->chord_latched = 1;
    return 1;
}

static void consume_actions(void)
{
    unsigned sr = twc_pad_irq_lock();
    twc_pending_start_edges = 0;
    TWC_CONSOLE_R16(0x06077f6cu) &= (TwcConsoleU16)~KEY_ACTIONS;
    TWC_CONSOLE_R16(0x06077f6eu) &= (TwcConsoleU16)~KEY_ACTIONS;
    twc_pad_irq_restore(sr);
}

void twc_console_controls_timing(unsigned command)
{
    unsigned bit = command < 2u ? 4u : ((command & 1u) ? 2u : 1u);
    if (command == 0u || (command & 0xf0u) == 0x10u)
        twc_console_controls_state.timing_active |= bit;
    else twc_console_controls_state.timing_active &= ~bit;
}

/* Every original688 call remains real. These bits only prevent an explicit
 * return-to-title from closing an interval the original controller closed. */
void twc_console_abort_task(void)
{
    unsigned open = twc_console_controls_state.timing_active;
    unsigned player;
    for (player = 0; player < 2u; ++player)
        if (open & (1u << player))
            TWC_CONSOLE_EPR(ControlsCommand, TWC_CONSOLE_R32(0x06003d88u))(0x20u + player);
    if (open & 4u)
        TWC_CONSOLE_EPR(ControlsCommand, TWC_CONSOLE_R32(0x06003d88u))(1u);
    TWC_CONSOLE_EPR(ControlsVoid, 0x0600454au)();
    TWC_CONSOLE_EPR(ControlsVoid, 0x06006df2u)();
    /* The title's original clear covers rows0..49. Remove the retired join
     * invitation in52..53 without changing other scenes' map ownership. */
    TWC_CONSOLE_EPR(ControlsClear, 0x06009f58u)(0u,50u,88u,6u);
    /* Restore normal coordinator057a6 state before skipping to its title. */
    TWC_CONSOLE_EPR(ControlsCommand, 0x060532d0u)(TWC_CONSOLE_R8(0x0607652bu) ? 2u : 1u);
    TWC_CONSOLE_R8(0x060792beu) = 0;
    TWC_CONSOLE_R16(0x06097148u) = 0;
    TWC_CONSOLE_R8(0x060792afu) = 0;
    TWC_CONSOLE_STATE->auto_open = 0;
    TWC_CONSOLE_STATE->requested_players = 0;
    TWC_CONSOLE_STATE->screen = TWC_CONSOLE_GAME;
    consume_actions();
    twc_console_title_tail();
}

static void request_title(void)
{
    unsigned task;
    ++twc_console_controls_state.returns;
    TWC_CONSOLE_STATE->screen = TWC_CONSOLE_RETURNING;
    TWC_CONSOLE_STATE->last_action = TWC_CONSOLE_ACTION_RETURN;
    consume_actions();
    /* The call site is outside all tasks. Retire the scene immediately, keep
     * its audio/RTC service coroutines, and allocate task1's original stack.
     * Cleanup6df2 yields, so it runs only in the newly created task. */
    for (task = 0; task < 37u; ++task)
        if (task != 12u && task != 13u)
            TWC_CONSOLE_EPR(ControlsCommand, 0x06005578u)(task);
    TWC_CONSOLE_EPR(ControlsCreate, 0x060054f0u)(1u, twc_console_abort_task);
}

static unsigned pause_menu(unsigned players)
{
    volatile TwcConsoleControlsState *s = &twc_console_controls_state;
    unsigned selected = 0, release = 1, resume = 0;
    unsigned keys, pressed, held, sr, old_gate, cookie;
    cookie = twc_rtc_guard_begin();
    sr = twc_pad_irq_lock();
    old_gate = TWC_CONSOLE_R32(0x06003f00u);
    TWC_CONSOLE_R32(0x06003f00u) = 1;
    twc_pad_irq_restore(sr);
    ++s->pauses;
    s->pause_players = players;
    TWC_CONSOLE_STATE->screen = TWC_CONSOLE_PAUSE;
    TWC_CONSOLE_STATE->last_action = TWC_CONSOLE_ACTION_PAUSE;
    twc_console_pause_begin();
    twc_console_pause_draw(0u);
    for (;;) {
        TWC_CONSOLE_WAIT_FRAME();
        keys = read_keys();
        pressed = player_keys(keys & ~s->last_keys, players);
        s->last_keys = keys;
        if (chord(keys)) { selected = 1; break; }
        held = player_keys(keys, players);
        if (release || resume) {
            if (held & KEY_ACTIONS) continue;
            if (resume) break;
            release = 0;
            continue;
        }
        if ((pressed & (KEY_UP | KEY_DOWN)) == KEY_UP ||
            (pressed & (KEY_UP | KEY_DOWN)) == KEY_DOWN) {
            selected ^= 1u;
            twc_console_pause_draw(selected);
        }
        if (pressed & KEY_B) { selected = 0; resume = 1; }
        else if (pressed & (KEY_A | KEY_START)) {
            if (selected) break;
            resume = 1;
        }
    }
    twc_console_pause_end();
    (void)twc_rtc_guard_end(cookie, 0);
    sr = twc_pad_irq_lock();
    TWC_CONSOLE_R32(0x06003f00u) = old_gate;
    twc_pad_irq_restore(sr);
    consume_actions();
    s->pause_players = 0;
    TWC_CONSOLE_STATE->screen = TWC_CONSOLE_GAME;
    if (!selected) {
        ++s->resumes;
        TWC_CONSOLE_STATE->last_action = TWC_CONSOLE_ACTION_RESUME;
    }
    return selected;
}

void twc_console_scheduler(void)
{
    unsigned keys = read_keys();
    unsigned scene = TWC_CONSOLE_R8(0x060792a5u);
    unsigned players = TWC_CONSOLE_R16(0x06097148u);
    unsigned start = 0;
    twc_console_controls_state.last_keys = keys;
    if (chord(keys)) {
        if (scene == 1u) {
            ++twc_console_controls_state.bios_exits;
            TWC_CONSOLE_STATE->last_action = TWC_CONSOLE_ACTION_BIOS;
            /* Retained retail SYS_EXECDMP; disable the SH2 null-pointer
             * breakpoint before the ROM accesses its own low addresses. */
            TWC_CONSOLE_R16(0xffffff48u) = 0;
            TWC_CONSOLE_EPR(ControlsVoid, TWC_CONSOLE_R32(0x0600026cu))();
            twc_console_fault(0xc9010001u, 0x0600026cu);
        }
        if (scene == 5u) request_title();
    } else if (scene == 5u && players && players <= 3u &&
               TWC_CONSOLE_STATE->screen == TWC_CONSOLE_GAME &&
               TWC_CONSOLE_R8(0x060792afu) == 1u &&
               /* Join can retain match_active while task2 becomes selector.
                * Retirement clears status but deliberately retains entry. */
               TWC_CONSOLE_R16(0x06078058u) != 0u &&
               TWC_CONSOLE_R32(0x06078060u) == 0x0600d114u) {
        if (players & 1u) start = TWC_CONSOLE_R16(0x06077f6cu);
        if (players & 2u) start |= TWC_CONSOLE_R16(0x06077f6eu);
        if ((start & KEY_START) && pause_menu(players)) request_title();
    }
    TWC_CONSOLE_EPR(ControlsVoid, 0x060053e0u)();
}
