/* Compile the generated Jo default error handler and its real START loop.
   VBlank publishes TVMD, even when requested and hardware states differ. */
#include <assert.h>
#include <stdbool.h>
#include <limits.h>
#include <stddef.h>

#define JO_NULL NULL
#define JO_UNUSED_ARG(x) (void)(x)
#define JO_ZERO(x) ((x) = 0, (void)(x))
#define JO_COLOR_Blue 1
#define JO_COLOR_Red 2
#define JO_COLOR_INDEX_Red 3
#define JO_KEY_START 4

static unsigned short tvmd;
static unsigned field, toggles, painted, suspended, cleared, custom;
static bool hardware_on, before_on, reserve_ok;
static void (*__jo_core_error_handler)(const char *, const char *);
void jo_core_suspend(void);
static const unsigned short *jo_vdp2_get_registers(void) { return &tvmd; }
static unsigned jo_core_get_vblank_count(void) { return field; }
static void __jo_core_pause(void) { ++field; hardware_on = (tvmd & 0x8000u) != 0; }
static void __jo_vdp2_set_tv_display(bool on)
{
    assert(painted);
    ++toggles;
    tvmd = (tvmd & 0x7fffu) | (on ? 0x8000u : 0u);
}
static void __jo_core_synch(void)
{
    __jo_core_pause();
    assert(hardware_on && painted);
    ++suspended;
}
static bool jo_is_pad1_available(void) { return true; }
static bool jo_is_pad1_key_down(int key) { assert(key == JO_KEY_START); return suspended == 3; }
static void handle(const char *msg, const char *func) { assert(msg && func); ++custom; }

#ifdef JO_COMPILE_WITH_PRINTF_SUPPORT
static void jo_core_error_background(int color) { assert(color == JO_COLOR_Blue); ++painted; }
#define jo_printf(...) ((void)0)
#define jo_printf_with_color(...) ((void)0)
#define jo_set_printf_color_index(x) ((void)(x))
#define jo_core_error_show_usage(y) ((void)(y))
static void jo_clear_screen(void) { assert(hardware_on == before_on); ++cleared; }
#else
static bool __jo_vdp2_reserve_nbg1_bitmap(void) { return reserve_ok; }
static void jo_vdp2_clear_bitmap_nbg1(int color) { assert(reserve_ok && color == JO_COLOR_Red); ++painted; }
static void jo_set_default_background_color(int color) { assert(!reserve_ok && color == JO_COLOR_Red); ++painted; }
#endif

#include "error.inc"

int main(void)
{
    for (unsigned flags = 0; flags < 8; ++flags) {
        before_on = (flags & 1u) != 0;
        hardware_on = (flags & 2u) != 0;
        reserve_ok = (flags & 4u) != 0;
        tvmd = before_on ? 0x8101u : 0x0101u;
        field = UINT_MAX;
        toggles = painted = suspended = cleared = 0;
        __jo_core_error_handler = NULL;
        __jo_core_error("Fail to initialize filesystem", "jo_core_init");
        assert(toggles == (before_on ? 0u : 2u));
        assert(hardware_on == before_on && tvmd == (before_on ? 0x8101u : 0x0101u));
        assert(suspended == 3 && painted == 1);
#ifdef JO_COMPILE_WITH_PRINTF_SUPPORT
        assert(cleared == 1);
#else
        assert(cleared == 0);
#endif
    }
    __jo_core_error_handler = handle;
    toggles = painted = suspended = cleared = 0;
    __jo_core_error("message", "function");
    assert(custom == 1 && !toggles && !painted && !suspended && !cleared);
}
