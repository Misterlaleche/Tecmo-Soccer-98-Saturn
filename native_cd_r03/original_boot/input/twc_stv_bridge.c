#include "twc_stv_bridge.h"
#include "twc_stv_clock.h"

volatile unsigned char twc_jamma_mmio_shadow[12];

static unsigned get32(const volatile unsigned char *w, unsigned p)
{
    return ((unsigned)w[p] << 24) | ((unsigned)w[p + 1] << 16) |
           ((unsigned)w[p + 2] << 8) | w[p + 3];
}

static void put32(volatile unsigned char *w, unsigned p, unsigned value)
{
    w[p] = (unsigned char)(value >> 24); w[p + 1] = (unsigned char)(value >> 16);
    w[p + 2] = (unsigned char)(value >> 8); w[p + 3] = (unsigned char)value;
}

static int result(TwcStvFrameState *f, int code)
{
    f->last_error = code < 0 ? (unsigned)-code : 0;
    return code;
}

int twc_bridge_init(volatile unsigned char *w, TwcNativeInputState *s,
                    TwcStvFrameState *f, unsigned region)
{
    unsigned i;
    int error;
    if (!w || !s || !f) return TWC_INPUT_BAD_STATE;
    twc_pad_init(&f->pad);
    f->frames = f->clock_counter = f->last_error = f->private_commits = 0;
    for (i = 0; i < 12; ++i) twc_jamma_mmio_shadow[i] = 0xffu;
    error = twc_input_init(w, s, region);
    return result(f, error);
}

int twc_bridge_tick(volatile unsigned char *w, TwcNativeInputState *s,
                    TwcStvFrameState *f)
{
    unsigned ports[6], fraction;
    int error;
    ++f->frames;
    (void)twc_pad_poll(&f->pad, ports);
    twc_jamma_mmio_shadow[0] = (unsigned char)~ports[0];
    twc_jamma_mmio_shadow[2] = (unsigned char)~ports[1];
    twc_jamma_mmio_shadow[4] = (unsigned char)~ports[2];
    twc_jamma_mmio_shadow[8] = (unsigned char)~ports[3];
    twc_jamma_mmio_shadow[10] = (unsigned char)~ports[4];
    error = twc_input_poll(w, s, ports);
    if (error) return result(f, error);
    /* The original input poll is unconditional;800 gates clock/credit/state
     * work afterward. The fresh supported profile leaves this word zero.
     */
    if (get32(w, 0x200) == 0) {
        if ((get32(w, 0x198) & 0x20u) == 0)
            return result(f, TWC_BRIDGE_UNSUPPORTED_SYSTEM_PROFILE);
        fraction = get32(w, TWC_STV_CLOCK_FRACTION_OFFSET);
        (void)twc_stv_clock_advance(&fraction, &f->clock_counter);
        put32(w, TWC_STV_CLOCK_FRACTION_OFFSET, fraction);
        error = twc_credit_tick(w, s);
        if (error) return result(f, error);
        error = twc_state_publish(w, s);
        if (error) return result(f, error);
    }
    /* Home-console policy: private counters already record accepted coins and
     * starts. A dirty accounting update is committed only to that volatile
     * state. We do not reproduce arcade EEPROM checksums, mirror writes or
     * coin-meter/lockout electrical pulses on Saturn controller pins.
     */
    if (w[0x53]) { ++f->private_commits; w[0x53] = 0; }
    return result(f, 0);
}

int twc_bridge_start(volatile unsigned char *w, TwcNativeInputState *s, int player)
{
    unsigned sr = twc_pad_irq_lock();
    int started = twc_start_consume(w, s, player);
    twc_pad_irq_restore(sr);
    return started;
}
