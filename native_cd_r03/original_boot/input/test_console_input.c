#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include "twc_stv_bridge.h"

#if !defined(TWC_CONSOLE_MODE) || !TWC_CONSOLE_MODE
#error "Build this test with -DTWC_CONSOLE_MODE=1"
#endif

/* The hardware boundary is modeled; pad decoding, the JAMMA shadow, input
 * publication and slot664 transactions all use the production implementation.
 * Actual SMPC ordering remains covered by the historical test_pad.c suite.
 */
static unsigned short raw[2];
static unsigned busy, connected, unsupported, locked, locks, restores;
static unsigned checks, failed_cases;
static const char *case_name;

#define CHECK(x) do { ++checks; if (!(x)) { \
    fprintf(stderr, "%s:%d: %s\n", case_name, __LINE__, #x); \
    ++failed_cases; return; \
} } while (0)

unsigned int twc_pad_irq_lock(void)
{
    assert(!locked); locked = 1; ++locks; return 0x61u;
}

void twc_pad_irq_restore(unsigned int sr)
{
    assert(locked && sr == 0x61u); locked = 0; ++restores;
}

int twc_pad_hw_sample(unsigned char phases[2][4], unsigned *sf, unsigned *sr)
{
    unsigned i;
    *sf = busy; *sr = 0;
    if (busy) return 1;
    for (i = 0; i < 2; ++i) {
        if (!(connected & (1u << i)) || (unsupported & (1u << i))) {
            unsigned k;
            for (k = 0; k < 4; ++k)
                phases[i][k] = (unsupported & (1u << i)) ? 0x10u : 0x1fu;
        } else {
            phases[i][0] = (raw[i] & 8u) | 0x14u;
            phases[i][1] = ((raw[i] >> 12) & 15u) | 0x10u;
            phases[i][2] = ((raw[i] >> 8) & 15u) | 0x10u;
            phases[i][3] = ((raw[i] >> 4) & 15u) | 0x10u;
        }
    }
    return 0;
}

typedef struct Fixture {
    unsigned before;
    unsigned char window[TWC_INPUT_WINDOW_BYTES];
    unsigned after;
    TwcNativeInputState input;
    TwcStvFrameState frame;
} Fixture;

static unsigned read16(const unsigned char *w, unsigned at)
{
    return ((unsigned)w[at] << 8) | w[at + 1];
}

static int fresh(Fixture *f)
{
    memset(f, 0, sizeof(*f));
    f->before = 0x13579bdfu; f->after = 0x2468ace0u;
    f->window[0x10] = 0x12; f->window[0x11] = 0x34;
    f->window[0x12] = 0x56; f->window[0x13] = 0x78;
    raw[0] = raw[1] = 0xffffu;
    busy = unsupported = locked = locks = restores = 0;
    connected = 3;
    return twc_bridge_init(f->window, &f->input, &f->frame, 0x1000u);
}

static int tick(Fixture *f)
{
    return twc_bridge_tick(f->window, &f->input, &f->frame);
}

static int coins_are_zero(const Fixture *f)
{
    const TwcNativeInputState *s = &f->input;
    unsigned i;
    if (s->coins[0] || s->coins[1] || s->coins_processed ||
        s->credits_awarded || s->credits || s->remainder ||
        s->dropped_notifications || f->window[0x140] || f->window[0x141] ||
        f->window[0x21c]) return 0;
    for (i = 0x154; i < 0x158; ++i) if (f->window[i]) return 0;
    for (i = 0x15c; i < 0x180; ++i) if (f->window[i]) return 0;
    return 1;
}

static void initialization_and_abi(void)
{
    Fixture f;
    CHECK(sizeof(TwcNativeInputState) == 88);
    CHECK(offsetof(TwcNativeInputState, raw_ports) == 16);
    CHECK(offsetof(TwcNativeInputState, coins) == 40);
    CHECK(offsetof(TwcNativeInputState, starts) == 56);
    CHECK(offsetof(TwcNativeInputState, credits) == 80);
    CHECK(sizeof(TwcPadState) == 32 && sizeof(TwcStvFrameState) == 48);
    CHECK(fresh(&f) == 0);
    CHECK(f.input.credit_limit == 9 && coins_are_zero(&f));
    CHECK(read16(f.window, 0x10) == 0x1234 && read16(f.window, 0x12) == 0x5678);
    CHECK(f.window[0x143] == 2 && f.window[0x147] == 2);
    CHECK(f.window[0x142] == 1 && f.window[0x19b] == 0xfd);
    CHECK(f.input.starts[0] == 0 && f.input.starts[1] == 0);
    CHECK(twc_input_init(f.window, &f.input, 0x4000u) == 0);
    CHECK(f.input.credit_limit == 24 && coins_are_zero(&f));
    CHECK(f.window[0x143] == 2 && f.window[0x147] == 2);
    CHECK(f.before == 0x13579bdfu && f.after == 0x2468ace0u);
}

static void l_is_inert_on_both_pads(void)
{
    Fixture f;
    unsigned ports, frame;
    for (ports = 1; ports <= 3; ++ports) {
        CHECK(fresh(&f) == 0);
        raw[0] = (unsigned short)~((ports & 1u) ? 8u : 0u);
        raw[1] = (unsigned short)~((ports & 2u) ? 8u : 0u);
        for (frame = 0; frame < 40; ++frame) {
            CHECK(tick(&f) == 0);
            CHECK(twc_jamma_mmio_shadow[4] == 0xffu);
            CHECK(read16(f.window, 0x128) == 0);
            CHECK(read16(f.window, 0x12c) == 0 && read16(f.window, 0x12e) == 0);
            CHECK(f.window[0x130] == 0xffu && coins_are_zero(&f));
            CHECK(f.frame.private_commits == 0 && f.window[0x53] == 0);
        }
        /* Busy SMPC retains the held physical sample; it must remain inert. */
        busy = 1; raw[0] = raw[1] = 0xffffu;
        CHECK(tick(&f) == 0 && f.frame.pad.busy == 1);
        CHECK(twc_jamma_mmio_shadow[4] == 0xffu && coins_are_zero(&f));
        busy = 0;
        for (frame = 0; frame < 40; ++frame) CHECK(tick(&f) == 0);
        CHECK(coins_are_zero(&f));
        CHECK(read16(f.window, 0x12e) == 0 && f.frame.private_commits == 0);
        CHECK(f.input.starts[0] == 0 && f.input.starts[1] == 0);
    }
}

static void caller_authorizes_each_start(void)
{
    Fixture f;
    unsigned frame;
    CHECK(fresh(&f) == 0);
    raw[0] = raw[1] = (unsigned short)~0x0800u;
    for (frame = 0; frame < 40; ++frame) CHECK(tick(&f) == 0);
    CHECK(read16(f.window, 0x108) == 0x400 && read16(f.window, 0x110) == 0x400);
    /* Opening with START, cancelling with B and pressing A alone are input,
       not an authorization to begin a match. The title UI owns that decision. */
    raw[0] = raw[1] = (unsigned short)~0x0100u;
    CHECK(tick(&f) == 0);
    raw[0] = raw[1] = (unsigned short)~0x0400u;
    CHECK(tick(&f) == 0);
    raw[0] = raw[1] = 0xffffu;
    CHECK(tick(&f) == 0);
    CHECK(f.input.starts[0] == 0 && f.input.starts[1] == 0);
    CHECK(f.frame.private_commits == 0 && coins_are_zero(&f));
    f.window[0x214] = f.window[0x215] = 0xff;
    f.window[0x216] = f.window[0x217] = 0xff;
    CHECK(twc_bridge_start(f.window, &f.input, 0) == 1);
    CHECK(f.input.starts[0] == 1 && f.input.starts[1] == 0);
    CHECK(f.input.continues[0] == 0 && coins_are_zero(&f));
    CHECK(read16(f.window, 0x214) == 0 && read16(f.window, 0x216) == 0);
    CHECK(locks == 1 && restores == 1 && !locked);
    raw[0] = (unsigned short)~(0x0800u | 8u);
    for (frame = 0; frame < 40; ++frame) CHECK(tick(&f) == 0);
    CHECK(f.input.starts[0] == 1 && f.input.starts[1] == 0);
    CHECK(f.frame.private_commits == 1 && coins_are_zero(&f));
    f.window[0x229] = 1;
    CHECK(twc_bridge_start(f.window, &f.input, 1) == 1);
    CHECK(f.input.starts[1] == 1 && f.input.continues[1] == 1);
    CHECK(coins_are_zero(&f));
    /* A new explicit call remains eligible without inventing a credit. */
    CHECK(twc_bridge_start(f.window, &f.input, 0) == 1);
    CHECK(f.input.starts[0] == 2 && f.input.starts[1] == 1);
    f.input.starts[1] = f.input.continues[1] = 0xffffffffu;
    CHECK(twc_bridge_start(f.window, &f.input, 1) == 1);
    CHECK(f.input.starts[1] == 0xffffffffu && f.input.continues[1] == 0xffffffffu);
    CHECK(locks == restores && !locked && coins_are_zero(&f));
}

static void controls_keep_their_mapping(void)
{
    static const unsigned saturn[] = {0x8000,0x4000,0x2000,0x1000,0x0400,0x0100,0x0200};
    static const unsigned jamma[] = {0x40,0x80,0x10,0x20,0x01,0x02,0x04};
    Fixture f;
    unsigned player, button;
    CHECK(fresh(&f) == 0);
    for (player = 0; player < 2; ++player) {
        for (button = 0; button < 7; ++button) {
            raw[0] = raw[1] = 0xffffu;
            raw[player] = (unsigned short)~(saturn[button] | 8u);
            CHECK(tick(&f) == 0);
            CHECK(twc_jamma_mmio_shadow[player * 2] == (unsigned char)~jamma[button]);
            CHECK(twc_jamma_mmio_shadow[(1 - player) * 2] == 0xffu);
            CHECK(twc_jamma_mmio_shadow[4] == 0xffu && coins_are_zero(&f));
        }
    }
    raw[0] = (unsigned short)~0x5c08u; /* Up, Left, A, START, L */
    raw[1] = (unsigned short)~0xab08u; /* Down, Right, B, C, START, L */
    CHECK(tick(&f) == 0);
    CHECK(twc_jamma_mmio_shadow[0] == 0x5e && twc_jamma_mmio_shadow[2] == 0xa9);
    CHECK(twc_jamma_mmio_shadow[4] == 0xcf);
    CHECK(read16(f.window, 0x108) == 0x681 && read16(f.window, 0x110) == 0x546);
    CHECK(read16(f.window, 0x128) == 0x30 && read16(f.window, 0x12c) == 0x30);
    CHECK(tick(&f) == 0 && read16(f.window, 0x12c) == 0);
    raw[0] = raw[1] = 0xffffu;
    CHECK(tick(&f) == 0 && read16(f.window, 0x12e) == 0x30);
    raw[0] = raw[1] = (unsigned short)~0x00f0u; /* X/Y/Z/R remain unmapped. */
    CHECK(tick(&f) == 0);
    CHECK(twc_jamma_mmio_shadow[0] == 0xff && twc_jamma_mmio_shadow[2] == 0xff);
    CHECK(twc_jamma_mmio_shadow[4] == 0xff && coins_are_zero(&f));
    connected = 0;
    CHECK(tick(&f) == 0 && f.frame.pad.connected == 0);
    connected = 3; unsupported = 1; raw[1] = (unsigned short)~0x0108u;
    CHECK(tick(&f) == 0);
    CHECK(f.frame.pad.connected == 2 && f.frame.pad.unsupported == 1);
    CHECK(twc_jamma_mmio_shadow[0] == 0xff && twc_jamma_mmio_shadow[2] == 0xfd);
    CHECK(twc_jamma_mmio_shadow[4] == 0xff && coins_are_zero(&f));
}

static void logical_coins_cannot_bypass_policy(void)
{
    Fixture f;
    unsigned ports[6] = {0,0,3,0,0,0};
    unsigned frame;
    CHECK(fresh(&f) == 0);
    for (frame = 0; frame < 20; ++frame) {
        CHECK(twc_input_poll(f.window, &f.input, ports) == 0);
        CHECK((f.input.raw_ports[2] & 3u) == 0);
        CHECK(read16(f.window, 0x128) == 0 && f.window[0x130] == 0xff);
        CHECK(twc_credit_tick(f.window, &f.input) == 0);
        CHECK(twc_credit_tick(f.window, &f.input) == 0);
        CHECK(f.input.credited_sequence == f.input.poll_sequence);
        CHECK(twc_state_publish(f.window, &f.input) == 0 && coins_are_zero(&f));
    }
    ports[2] = 0;
    CHECK(twc_input_poll(f.window, &f.input, ports) == 0);
    CHECK(read16(f.window, 0x12e) == 0);
    CHECK(twc_credit_tick(f.window, &f.input) == 0 && coins_are_zero(&f));
    CHECK(f.window[0x53] == 0 && f.input.starts[0] == 0 && f.input.starts[1] == 0);
}

static void validation_and_signed_probe(void)
{
    static const unsigned profile_offsets[] = {0x50,0x195,0x190,0x191,0x192,0x193,0x19b};
    Fixture f;
    unsigned ports[6] = {0,0,0,0,0,0}, i;
    CHECK(fresh(&f) == 0);
    CHECK(twc_bridge_start(f.window, &f.input, -1) == 0);
    f.window[0x13f] = 2;
    CHECK(twc_bridge_start(f.window, &f.input, -1) == TWC_INPUT_BAD_PLAYER);
    CHECK(twc_bridge_start(f.window, &f.input, -2) == TWC_INPUT_BAD_PLAYER);
    CHECK(twc_bridge_start(f.window, &f.input, 2) == TWC_INPUT_BAD_PLAYER);
    CHECK(f.input.starts[0] == 0 && f.input.starts[1] == 0);
    CHECK(locks == restores && !locked);
    for (i = 0; i < sizeof(profile_offsets) / sizeof(profile_offsets[0]); ++i) {
        CHECK(fresh(&f) == 0);
        f.window[profile_offsets[i]] ^= 1u;
        CHECK(twc_bridge_start(f.window, &f.input, 0) == TWC_INPUT_UNSUPPORTED_PROFILE);
        CHECK(twc_input_poll(f.window, &f.input, ports) == TWC_INPUT_UNSUPPORTED_PROFILE);
        CHECK(f.input.last_error == (unsigned)-TWC_INPUT_UNSUPPORTED_PROFILE);
    }
    for (i = 0x15c; i < 0x160; ++i) {
        CHECK(fresh(&f) == 0); f.window[i] = 16;
        CHECK(twc_input_poll(f.window, &f.input, ports) == TWC_INPUT_BAD_QUEUE);
        CHECK(twc_credit_tick(f.window, &f.input) == TWC_INPUT_BAD_QUEUE);
        CHECK(twc_bridge_start(f.window, &f.input, 0) == TWC_INPUT_BAD_QUEUE);
        CHECK(f.window[i] == 16 && f.input.starts[0] == 0);
    }
    CHECK(fresh(&f) == 0); f.window[0x227] = 0x80;
    CHECK(twc_input_poll(f.window, &f.input, ports) == TWC_INPUT_UNSUPPORTED_SCSP_LATCH);
    CHECK(fresh(&f) == 0); f.input.credit_limit = 8;
    CHECK(twc_state_publish(f.window, &f.input) == TWC_INPUT_BAD_STATE);
    CHECK(fresh(&f) == 0); f.input.remainder = 1;
    CHECK(twc_bridge_start(f.window, &f.input, 0) == TWC_INPUT_BAD_STATE);
    CHECK(fresh(&f) == 0); f.input.credits = 1;
    CHECK(twc_bridge_start(f.window, &f.input, 0) == TWC_INPUT_BAD_STATE);
    CHECK(f.input.credits == 1 && f.input.starts[0] == 0); /* No hidden repair/debit. */
    CHECK(fresh(&f) == 0); f.input.magic = 0;
    CHECK(twc_input_poll(f.window, &f.input, ports) == TWC_INPUT_BAD_STATE);
    CHECK(fresh(&f) == 0);
    CHECK(twc_input_poll(f.window, &f.input, NULL) == TWC_INPUT_BAD_STATE);
    CHECK(twc_input_poll(NULL, &f.input, ports) == TWC_INPUT_BAD_STATE);
    CHECK(twc_state_publish(f.window, NULL) == TWC_INPUT_BAD_STATE);
    CHECK(f.before == 0x13579bdfu && f.after == 0x2468ace0u);
}

static void bridge_clock_and_gate_remain_active(void)
{
    Fixture f;
    unsigned fraction_hi, fraction_lo, sequence;
    CHECK(fresh(&f) == 0);
    CHECK(tick(&f) == 0 && tick(&f) == 0);
    CHECK(f.frame.frames == 2 && f.frame.clock_counter == 3);
    fraction_hi = read16(f.window, 0x158); fraction_lo = read16(f.window, 0x15a);
    sequence = f.input.credited_sequence;
    f.window[0x200] = 1;
    raw[0] = (unsigned short)~0x0808u;
    CHECK(tick(&f) == 0);
    CHECK(read16(f.window, 0x108) == 0x400 && twc_jamma_mmio_shadow[4] == 0xef);
    CHECK(f.frame.clock_counter == 3 && f.input.credited_sequence == sequence);
    CHECK(read16(f.window, 0x158) == fraction_hi && read16(f.window, 0x15a) == fraction_lo);
    CHECK(f.input.starts[0] == 0 && coins_are_zero(&f));
    f.window[0x200] = 0; raw[0] = 0xffffu;
    CHECK(tick(&f) == 0 && f.input.credited_sequence == f.input.poll_sequence);
    CHECK(coins_are_zero(&f));
    f.window[0x19b] &= (unsigned char)~0x20u;
    CHECK(tick(&f) == TWC_BRIDGE_UNSUPPORTED_SYSTEM_PROFILE);
    CHECK(f.frame.last_error == (unsigned)-TWC_BRIDGE_UNSUPPORTED_SYSTEM_PROFILE);
}

int main(void)
{
#define RUN(test) do { case_name = #test; test(); } while (0)
    RUN(initialization_and_abi);
    RUN(l_is_inert_on_both_pads);
    RUN(caller_authorizes_each_start);
    RUN(controls_keep_their_mapping);
    RUN(logical_coins_cannot_bypass_policy);
    RUN(validation_and_signed_probe);
    RUN(bridge_clock_and_gate_remain_active);
    printf("console input: %u checks, %u/7 cases passed\n", checks, 7 - failed_cases);
    return failed_cases ? 1 : 0;
}
