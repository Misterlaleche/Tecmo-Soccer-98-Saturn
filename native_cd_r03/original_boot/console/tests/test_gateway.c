/* Host boundary model for the real resident gateway. No Saturn code executes.
 * Regressions covered: consuming START on menu entry, bypassing title cleanup,
 * losing P2/both-player masks, publishing a failed start, and wrong close path.
 */
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../twc_console.h"

static unsigned char ram[0x100000];
static jmp_buf fault_jump;
static unsigned fault_code, fault_detail, fault_armed;
static unsigned ui_result, ui_calls, ui_mode, ui_players;
static unsigned start_calls, start_players[2], start_results[2];
static unsigned prompt_calls, prompt_status, queue_calls, dma_calls;
static unsigned title_calls, game_calls, game_result, boundary_error;

static void *regptr(unsigned address)
{
    if (address < 0x06000000u || address >= 0x06100000u) abort();
    return ram + address - 0x06000000u;
}

#undef TWC_CONSOLE_STATE
#define TWC_CONSOLE_STATE ((volatile TwcConsoleState *)regptr(0x06009480u))
#define TWC_CONSOLE_R8(address) (*(volatile TwcConsoleU8 *)regptr(address))
#define TWC_CONSOLE_R16(address) (*(volatile TwcConsoleU16 *)regptr(address))
#define TWC_CONSOLE_R32(address) (*(volatile TwcConsoleU32 *)regptr(address))

static void model_prompt(unsigned status, unsigned layout)
{
    ++prompt_calls;
    prompt_status = status;
    if (layout != 0u) boundary_error = 1;
}

static void model_queue(void *queue)
{
    ++queue_calls;
    if ((unsigned long)queue != 0x06079304u ||
        TWC_CONSOLE_R16(0x06079304u) != 0u ||
        TWC_CONSOLE_R8(0x06079306u) != 7u ||
        TWC_CONSOLE_R8(0x06079307u) != 8u) boundary_error = 2;
}

static void model_dma(void) { ++dma_calls; }

static int model_start(unsigned player)
{
    if (start_calls >= 2u || player > 1u) abort();
    start_players[start_calls] = player;
    ++start_calls;
    /* Session publication belongs to gateway after all requests succeed. */
    if (TWC_CONSOLE_R16(0x06097148u) != 0u) boundary_error = 3;
    return (int)start_results[player];
}

static int model_title(void)
{
    ++title_calls;
    TWC_CONSOLE_R8(0x060792a5u) = 1;
    return twc_console_poll();
}

static int model_game(void)
{
    ++game_calls;
    if (TWC_CONSOLE_R16(0x06097148u) == 0u) boundary_error = 4;
    TWC_CONSOLE_R8(0x060792a5u) = 5;
    return (int)game_result;
}

static void (*epr_function(unsigned address))(void)
{
    switch (address) {
    case 0x06008daau: return (void (*)(void))model_prompt;
    case 0x0605d3ccu: return model_dma;
    case 0x06006bccu: return (void (*)(void))model_title;
    case 0x06005a88u: return (void (*)(void))model_game;
    case 0x00000664u: return (void (*)(void))model_start;
    case 0x0000066cu: return (void (*)(void))model_queue;
    default: abort();
    }
}
#define TWC_CONSOLE_EPR(type, address) ((type)epr_function(address))

unsigned twc_console_call_ui(unsigned mode, unsigned players)
{
    ++ui_calls;
    ui_mode = mode;
    ui_players = players;
    if (TWC_CONSOLE_STATE->magic != 0x54434338u ||
        TWC_CONSOLE_STATE->version != 1u || start_calls ||
        TWC_CONSOLE_R16(0x06097148u) != 0u) boundary_error = 5;
    if (mode == 0) {
        TWC_CONSOLE_STATE->config[0] = 2;
        TWC_CONSOLE_STATE->x = -7;
        TWC_CONSOLE_STATE->load_status = 1;
    } else if (TWC_CONSOLE_STATE->screen != TWC_CONSOLE_MENU || !dma_calls) {
        boundary_error = 6;
    }
    return ui_result;
}

void __attribute__((noreturn)) twc_console_fault(unsigned code, unsigned detail)
{
    fault_code = code;
    fault_detail = detail;
    if (!fault_armed) abort();
    longjmp(fault_jump, 1);
}

#include "../console_gateway.c"

#define CHECK(condition) do { if (!(condition)) { \
    fprintf(stderr, "%s:%d: %s\n", __func__, __LINE__, #condition); return 1; \
} } while (0)

static void reset(void)
{
    memset(ram, 0, sizeof(ram));
    fault_code = fault_detail = fault_armed = 0;
    ui_result = ui_calls = ui_mode = ui_players = 0;
    start_calls = prompt_calls = prompt_status = queue_calls = dma_calls = 0;
    title_calls = game_calls = game_result = boundary_error = 0;
    start_players[0] = start_players[1] = 99;
    start_results[0] = start_results[1] = 1;
    TWC_CONSOLE_STATE->magic = 0x54434338u;
    TWC_CONSOLE_STATE->version = 1;
    TWC_CONSOLE_R8(0x060792a5u) = 1;
    TWC_CONSOLE_R32(0x06003d64u) = 0x664;
    TWC_CONSOLE_R32(0x06003d6cu) = 0x66c;
}

static int boot(void)
{
    memset((void *)TWC_CONSOLE_STATE, 0xa5, 64);
    twc_console_boot();
    CHECK(ui_calls == 1 && ui_mode == 0 && ui_players == 0);
    CHECK(TWC_CONSOLE_STATE->magic == 0x54434338u);
    CHECK(TWC_CONSOLE_STATE->version == 1 && TWC_CONSOLE_STATE->menu_opens == 0);
    CHECK(TWC_CONSOLE_STATE->new_games == 0 && TWC_CONSOLE_STATE->auto_open == 0);
    CHECK(TWC_CONSOLE_STATE->config[0] == 2 && TWC_CONSOLE_STATE->x == -7);
    CHECK(TWC_CONSOLE_STATE->load_status == 1 && TWC_CONSOLE_STATE->last_action == 1);
    CHECK(start_calls == 0 && boundary_error == 0);
    return 0;
}

static int title_cancel(void)
{
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    CHECK(twc_console_poll() == 0);
    CHECK(ui_calls == 1 && ui_mode == 1 && ui_players == 1);
    CHECK(start_calls == 0 && TWC_CONSOLE_R16(0x06097148u) == 0);
    CHECK(TWC_CONSOLE_STATE->menu_opens == 1 && TWC_CONSOLE_STATE->new_games == 0);
    CHECK(TWC_CONSOLE_STATE->screen == TWC_CONSOLE_GAME);
    CHECK(TWC_CONSOLE_STATE->last_action == 4 && boundary_error == 0);
    return 0;
}

static int attract_request(void)
{
    TWC_CONSOLE_R8(0x060792a5u) = 0;
    TWC_CONSOLE_R16(0x06077f6eu) = 0x0800;
    CHECK(twc_console_poll() == 1);
    CHECK(TWC_CONSOLE_STATE->requested_players == 2 && TWC_CONSOLE_STATE->auto_open == 1);
    CHECK(TWC_CONSOLE_STATE->last_action == 2 && prompt_status == 0);
    CHECK(ui_calls == 0 && start_calls == 0 && TWC_CONSOLE_R16(0x06097148u) == 0);
    CHECK(TWC_CONSOLE_STATE->new_games == 0 && boundary_error == 0);
    return 0;
}

static int title_auto_p2(void)
{
    TWC_CONSOLE_STATE->requested_players = 2;
    TWC_CONSOLE_STATE->auto_open = 1;
    CHECK(twc_console_poll() == 0);
    CHECK(ui_calls == 1 && ui_players == 2 && prompt_status == 2);
    CHECK(TWC_CONSOLE_STATE->auto_open == 0 && start_calls == 0);
    CHECK(TWC_CONSOLE_STATE->menu_opens == 1 && boundary_error == 0);
    return 0;
}

static int new_game_both(void)
{
    TWC_CONSOLE_R16(0x06077f6cu) = TWC_CONSOLE_R16(0x06077f6eu) = 0x0800;
    ui_result = 3;
    CHECK(twc_console_poll() == 1);
    CHECK(ui_players == 3 && start_calls == 2);
    CHECK(start_players[0] == 0 && start_players[1] == 1);
    CHECK(TWC_CONSOLE_R16(0x06097148u) == 3);
    CHECK(TWC_CONSOLE_STATE->new_games == 1 && TWC_CONSOLE_STATE->last_action == 5);
    CHECK(TWC_CONSOLE_STATE->screen == TWC_CONSOLE_GAME && boundary_error == 0);
    return 0;
}

static int bad_start(void)
{
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    ui_result = 3;
    start_results[1] = (unsigned)-9;
    fault_armed = 1;
    if (setjmp(fault_jump) == 0) { (void)twc_console_poll(); CHECK(0); }
    CHECK(fault_code == 0xc8010003u && fault_detail == (unsigned)-9);
    CHECK(start_calls == 2 && TWC_CONSOLE_R16(0x06097148u) == 0);
    CHECK(TWC_CONSOLE_STATE->new_games == 0 && boundary_error == 0);
    return 0;
}

static int invalid_ui(void)
{
    TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    ui_result = 4;
    fault_armed = 1;
    if (setjmp(fault_jump) == 0) { (void)twc_console_poll(); CHECK(0); }
    CHECK(fault_code == 0xc8010002u && fault_detail == 4);
    CHECK(start_calls == 0 && TWC_CONSOLE_R16(0x06097148u) == 0);
    return 0;
}

static int bad_state(void)
{
    TWC_CONSOLE_STATE->version = 2;
    fault_armed = 1;
    if (setjmp(fault_jump) == 0) { (void)twc_console_poll(); CHECK(0); }
    CHECK(fault_code == 0xc8010001u && ui_calls == 0 && start_calls == 0);
    return 0;
}

static int dispatch_to_title(void)
{
    TWC_CONSOLE_R8(0x060792a5u) = 3;
    TWC_CONSOLE_R16(0x06077f6eu) = 0x0800;
    CHECK(twc_console_poll() == 1);
    TWC_CONSOLE_R16(0x06077f6eu) = 0;
    ui_result = 2;
    CHECK(twc_console_dispatch() == 0x060057a6u);
    CHECK(title_calls == 1 && ui_calls == 1 && game_calls == 1);
    CHECK(ui_players == 2 && start_calls == 1 && start_players[0] == 1);
    CHECK(TWC_CONSOLE_R16(0x06097148u) == 2);
    CHECK(TWC_CONSOLE_STATE->new_games == 1 && TWC_CONSOLE_STATE->scene_returns == 1);
    CHECK(TWC_CONSOLE_STATE->auto_open == 0 && boundary_error == 0);
    return 0;
}

static int dispatch_cancel(void)
{
    TWC_CONSOLE_R8(0x060792a5u) = 4;
    TWC_CONSOLE_STATE->requested_players = 1;
    TWC_CONSOLE_STATE->auto_open = 1;
    CHECK(twc_console_dispatch() == 0x060057a6u);
    CHECK(title_calls == 1 && ui_calls == 1 && game_calls == 0 && start_calls == 0);
    CHECK(TWC_CONSOLE_STATE->scene_returns == 0 && boundary_error == 0);
    return 0;
}

static int dispatch_game_return(void)
{
    TWC_CONSOLE_R16(0x06097148u) = 2;
    game_result = 0x101;
    CHECK(twc_console_dispatch() == 0x06005878u);
    CHECK(title_calls == 0 && game_calls == 1 && start_calls == 0);
    CHECK(TWC_CONSOLE_STATE->scene_returns == 1 && TWC_CONSOLE_STATE->last_action == 6);
    TWC_CONSOLE_R8(0x060792a5u) = 1;
    game_result = 0;
    CHECK(twc_console_dispatch() == 0x060057a6u);
    CHECK(TWC_CONSOLE_STATE->scene_returns == 2 && boundary_error == 0);
    return 0;
}

static int prompt_queue(void)
{
    TWC_CONSOLE_R8(0x060792a5u) = 0;
    TWC_CONSOLE_R8(0x06079304u) = 1;
    TWC_CONSOLE_R8(0x06079305u) = 2;
    TWC_CONSOLE_R8(0x06079306u) = 7;
    TWC_CONSOLE_R8(0x06079307u) = 8;
    CHECK(twc_console_poll() == 0 && prompt_status == 0 && queue_calls == 1);
    TWC_CONSOLE_R8(0x060792a5u) = 1;
    CHECK(twc_console_poll() == 0 && prompt_status == 2 && queue_calls == 1);
    CHECK(ui_calls == 0 && start_calls == 0 && boundary_error == 0);
    return 0;
}

int main(int argc, char **argv)
{
    static const struct { const char *name; int (*run)(void); } cases[] = {
        {"boot", boot}, {"title_cancel", title_cancel},
        {"attract_request", attract_request}, {"title_auto_p2", title_auto_p2},
        {"new_game_both", new_game_both}, {"bad_start", bad_start},
        {"invalid_ui", invalid_ui}, {"bad_state", bad_state},
        {"dispatch_to_title", dispatch_to_title}, {"dispatch_cancel", dispatch_cancel},
        {"dispatch_game_return", dispatch_game_return}, {"prompt_queue", prompt_queue}
    };
    unsigned i;
    if (argc != 2) return 2;
    for (i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {
        if (strcmp(argv[1], cases[i].name) == 0) {
            reset();
            return cases[i].run();
        }
    }
    return 2;
}
