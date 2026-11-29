#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "twc_action_edges.h"
#include "twc_native_input.h"

#define ACTION_MASK 0x0f000f00u
volatile unsigned int twc_pending_start_edges;
volatile unsigned char twc_test_private_window[0x300];
volatile unsigned int twc_test_game_edges;
unsigned int twc_test_sr;
static TwcNativeInputState state;
static unsigned checks, cases;

static void eq(unsigned actual, unsigned expected)
{ ++checks; assert(actual == expected); }

static unsigned be16(unsigned offset)
{
    return ((unsigned)twc_test_private_window[offset] << 8) |
           twc_test_private_window[offset + 1u];
}

static void reset(void)
{
    memset((void *)twc_test_private_window, 0, sizeof(twc_test_private_window));
    twc_pending_start_edges = twc_test_game_edges = 0;
    twc_test_sr = 0x000003f1u;
    eq(twc_input_init(twc_test_private_window, &state, 0x4000u), 0);
}

static void poll(unsigned p1, unsigned p2, unsigned system)
{
    unsigned ports[6] = { p1, p2, system, 0, 0, 0 };
    eq(twc_input_poll(twc_test_private_window, &state, ports), 0);
    /* Independently require the native player's duplicated START edge to
     * equal the system recorder used by the released START-only adapter. */
    eq(((be16(0x10c) & 0x400u) ? 0x10u : 0u) |
       ((be16(0x114) & 0x400u) ? 0x20u : 0u),
       be16(0x12c) & 0x30u);
    twc_start_edges_latch();
}

static void consume(unsigned expected)
{
    unsigned saved = twc_test_sr;
    twc_start_edges_consume();
    eq(twc_test_game_edges, expected);
    eq(twc_pending_start_edges, 0);
    eq(twc_test_sr, saved);
}

static unsigned expected_actions(unsigned p1, unsigned p2, unsigned system)
{
    /* Explicit original-formatter truth table, independent of the proposed
     * packed-word shift arithmetic: none,A,B,AB,C,AC,BC,ABC. */
    static const unsigned table[8] = {
        0x0000u, 0x0400u, 0x0100u, 0x0500u,
        0x0200u, 0x0600u, 0x0300u, 0x0700u
    };
    unsigned hi = table[p1 & 7u] | ((system & 0x10u) ? 0x0800u : 0);
    unsigned lo = table[p2 & 7u] | ((system & 0x20u) ? 0x0800u : 0);
    return (hi << 16) | lo;
}

int main(void)
{
    unsigned combination, player, button, i;
    const unsigned other = 0xf0a5d05au & ~ACTION_MASK;

    /* Every simultaneous A/B/C/START combination for both players. */
    for (combination = 0; combination < 256; ++combination) {
        unsigned p1 = combination & 7u;
        unsigned p2 = (combination >> 3) & 7u;
        unsigned system = ((combination & 0x40u) ? 0x10u : 0u) |
                          ((combination & 0x80u) ? 0x20u : 0u);
        unsigned expected = expected_actions(p1, p2, system);
        reset(); poll(p1, p2, system);
        eq(twc_pending_start_edges, expected);
        twc_test_game_edges = other;
        consume(other | expected);
        /* Held values, including repeated busy-sample retention, do not
         * generate another native edge. Delayed SGL must not duplicate it. */
        poll(p1, p2, system);
        twc_test_game_edges = other | expected;
        consume(other);
        poll(0, 0, 0); consume(other);
        ++cases;
    }

    /* A complete press and release while synchronous CD blocks the main
     * snapshot. 120 neutral VBlanks later it is still delivered once. */
    for (player = 0; player < 2; ++player) {
        for (button = 0; button < 4; ++button) {
            unsigned p1 = player == 0 && button < 3 ? 1u << button : 0u;
            unsigned p2 = player == 1 && button < 3 ? 1u << button : 0u;
            unsigned system = button == 3 ? (0x10u << player) : 0u;
            unsigned expected = expected_actions(p1, p2, system);
            reset(); poll(p1, p2, system); poll(0, 0, 0);
            for (i = 0; i < 120; ++i) poll(0, 0, 0);
            twc_test_game_edges = other;
            consume(other | expected);
            twc_test_game_edges = other | expected; /* old SGL packet */
            consume(other);
            ++cases;
        }
    }

    /* Directions, coin bits and unrelated fields never enter this latch;
     * the current original snapshot's other bits remain unchanged. */
    reset(); poll(0xf8u, 0xf8u, 0xcfu);
    eq(twc_pending_start_edges, 0);
    twc_test_game_edges = other; consume(other); ++cases;

    /* Multiple equal transitions before one snapshot coalesce; a later
     * transition after acknowledgement remains available to the next one. */
    reset(); poll(1, 0, 0); poll(0, 0, 0); poll(1, 0, 0);
    twc_test_game_edges = 0; consume(0x04000000u);
    poll(0, 0, 0); poll(0, 4, 0);
    twc_test_game_edges = 0; consume(0x00000200u); ++cases;

    /* Full SR, including entry T and interrupt mask, survives recognition. */
    for (i = 0; i < 256; ++i) {
        twc_test_sr = 0x00000200u | i;
        twc_pending_start_edges = ACTION_MASK;
        twc_test_game_edges = other;
        consume(other | ACTION_MASK);
    }
    ++cases;
    twc_pending_start_edges = ~ACTION_MASK;
    twc_test_game_edges = 0; consume(0); ++cases;
    printf("{\"passed\":true,\"assertions\":%u,\"cases\":%u}\n", checks, cases);
    return 0;
}
