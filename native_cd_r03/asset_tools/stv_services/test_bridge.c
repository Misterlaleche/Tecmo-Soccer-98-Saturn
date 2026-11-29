#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "twc_stv_bridge.h"

static unsigned checks, locked, locks, restores, busy;
static unsigned short raw[2] = {0xffff, 0xffff};
static unsigned connected = 3;
#define CHECK(x) do { ++checks; if (!(x)) { \
    fprintf(stderr,"check failed at line%d: %s\n",__LINE__,#x); exit(1); \
} } while (0)

unsigned int twc_pad_irq_lock(void)
{
    CHECK(!locked); locked = 1; ++locks; return 0x61;
}
void twc_pad_irq_restore(unsigned int sr)
{
    CHECK(locked && sr == 0x61); locked = 0; ++restores;
}

/* Primary-document phase response model; production pad decoder is linked.
 * The production MMIO transaction/order is tested separately by test_pad.c.
 */
int twc_pad_hw_sample(unsigned char phases[2][4], unsigned *sf, unsigned *sr)
{
    unsigned i;
    *sf = busy; *sr = 0;
    if (busy) return 1;
    for (i = 0; i < 2; ++i) {
        if (!(connected & (1u << i))) {
            unsigned k;
            for (k = 0; k < 4; ++k) phases[i][k] = 0x1f;
        } else {
            phases[i][0] = (raw[i] & 8u) | 0x14u;
            phases[i][1] = ((raw[i] >> 12) & 15u) | 0x10u;
            phases[i][2] = ((raw[i] >> 8) & 15u) | 0x10u;
            phases[i][3] = ((raw[i] >> 4) & 15u) | 0x10u;
        }
    }
    return 0;
}

static unsigned read16(const volatile unsigned char *w, unsigned at)
{ return ((unsigned)w[at] << 8) | w[at + 1]; }
static unsigned read32(const volatile unsigned char *w, unsigned at)
{ return (read16(w, at) << 16) | read16(w, at + 2); }

int main(void)
{
    struct { unsigned before; unsigned char window[0x300]; unsigned after; } guard;
    TwcNativeInputState input;
    TwcStvFrameState frame;
    volatile unsigned char *w = guard.window;
    unsigned i, before_clock, before_fraction;
    memset(&guard, 0, sizeof(guard));
    guard.before = 0x13579bdf; guard.after = 0x2468ace0;
    w[0x10] = 0x12; w[0x11] = 0x34; w[0x12] = 0x56; w[0x13] = 0x78;
    CHECK(sizeof(TwcPadState) == 32 && sizeof(TwcStvFrameState) == 48);
    CHECK(sizeof(TwcNativeInputState) == 88);
    CHECK(twc_bridge_init(w, &input, &frame, 0x1000) == 0);
    CHECK(read32(w, 0x10) == 0x12345678); /* installed pointer preserved */
    for (i = 0; i < 12; ++i) CHECK(twc_jamma_mmio_shadow[i] == 0xff);
    CHECK(input.credits == 0 && input.credit_limit == 9);
    CHECK(w[0x140] == 0 && w[0x142] == 1 && w[0x143] == 0);
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(frame.clock_counter == 3 && frame.frames == 2);

    raw[0] = (unsigned short)~0x5400u; /* Up,Left,A */
    raw[1] = (unsigned short)~0x0800u; /* Start2 */
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(twc_jamma_mmio_shadow[0] == 0x5e);
    CHECK(twc_jamma_mmio_shadow[2] == 0xff && twc_jamma_mmio_shadow[4] == 0xdf);
    CHECK(read16(w, 0x108) == 0x281 && read16(w, 0x110) == 0x400);
    CHECK(input.credits == 0 && input.starts[0] == 0 && input.starts[1] == 0);
    raw[0] = raw[1] = 0xffff;
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);

    raw[0] = (unsigned short)~8u; /* L1 coin switch down */
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(input.credits == 0 && read16(w, 0x128) == 1);
    CHECK(twc_jamma_mmio_shadow[4] == 0xfe);
    for (i = 0; i < 40; ++i) CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(input.credits == 0 && input.coins_processed == 0 && w[0x15f] == 0);
    busy = 1; raw[0] = 0xffff; /* unavailable new sample must not release coin */
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(input.credits == 0 && frame.pad.busy == 1 && twc_jamma_mmio_shadow[4] == 0xfe);
    busy = 0;
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(input.credits == 1 && input.coins_processed == 1 && input.coins[0] == 1);
    CHECK(w[0x140] == 1 && w[0x143] == 2 && w[0x147] == 2);
    CHECK(w[0x15f] == 1 && w[0x170] == 2 && w[0x53] == 0);
    CHECK(frame.private_commits == 1 && twc_jamma_mmio_shadow[4] == 0xff);
    CHECK(input.starts[0] == 0); /* coin never starts by itself */

    raw[0] = (unsigned short)~0x0800u;
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(input.credits == 1 && read16(w, 0x108) == 0x400);
    CHECK(twc_bridge_start(w, &input, 0) == 1);
    CHECK(input.credits == 0 && input.starts[0] == 1 && w[0x140] == 1);
    CHECK(locks == 1 && restores == 1 && !locked);
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(w[0x140] == 0 && w[0x143] == 0 && frame.private_commits == 2);
    CHECK(twc_bridge_start(w, &input, 0) == 0 && input.starts[0] == 1);

    raw[0] = 0xffff; raw[1] = (unsigned short)~8u;
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    raw[1] = 0xffff;
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(input.coins[1] == 1 && input.credits == 1);
    w[0x229] = 1;
    CHECK(twc_bridge_start(w, &input, 1) == 1);
    CHECK(input.starts[1] == 1 && input.continues[1] == 1 && input.credits == 0);
    CHECK(twc_bridge_start(w, &input, -1) == 0);
    CHECK(twc_bridge_start(w, &input, 2) == TWC_INPUT_BAD_PLAYER);
    CHECK(locks == restores && !locked);

    before_clock = frame.clock_counter; before_fraction = read32(w, 0x158);
    w[0x200] = 1; raw[0] = (unsigned short)~0x0100u;
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(read16(w, 0x108) == 2 && frame.clock_counter == before_clock);
    CHECK(read32(w, 0x158) == before_fraction); /* original800 gate */
    w[0x200] = 0;
    w[0x195] = 1;
    CHECK(twc_bridge_tick(w, &input, &frame) == TWC_INPUT_UNSUPPORTED_PROFILE);
    CHECK(frame.last_error == (unsigned)-TWC_INPUT_UNSUPPORTED_PROFILE);
    w[0x195] = 0; w[0x15f] = 16;
    CHECK(twc_bridge_tick(w, &input, &frame) == TWC_INPUT_BAD_QUEUE);
    w[0x15f] = 2; w[0x227] = 0x80;
    CHECK(twc_bridge_tick(w, &input, &frame) == TWC_INPUT_UNSUPPORTED_SCSP_LATCH);
    w[0x227] = 0; w[0x19b] &= (unsigned char)~0x20u;
    CHECK(twc_bridge_tick(w, &input, &frame) == TWC_BRIDGE_UNSUPPORTED_SYSTEM_PROFILE);
    w[0x19b] |= 0x20u;
    connected = 0;
    CHECK(twc_bridge_tick(w, &input, &frame) == 0);
    CHECK(frame.pad.connected == 0 && frame.last_error == 0);
    for (i = 0; i < 12; ++i) CHECK(twc_jamma_mmio_shadow[i] == 0xff);
    CHECK(guard.before == 0x13579bdf && guard.after == 0x2468ace0);
    printf("bridge: %u assertions passed (pad/shadow/credit/start/clock/errors)\n", checks);
    return 0;
}
