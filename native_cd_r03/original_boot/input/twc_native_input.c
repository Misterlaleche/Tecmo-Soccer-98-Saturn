#include "twc_be.h"
#include "twc_native_input.h"

static TwcInputU16 get16(const volatile TwcInputU8 *w, unsigned p)
{
    return (TwcInputU16)(((unsigned)w[p] << 8) | w[p + 1u]);
}


static void put16(volatile TwcInputU8 *w, unsigned p, TwcInputU32 x)
{
    w[p] = (TwcInputU8)(x >> 8); w[p + 1u] = (TwcInputU8)x;
}

static int fail(TwcNativeInputState *s, int code)
{
    if (s) s->last_error = (TwcInputU32)(-code);
    return code;
}

static int validate(volatile TwcInputU8 *w, TwcNativeInputState *s)
{
    if (!w || !s || s->magic != TWC_INPUT_MAGIC)
        return fail(s, TWC_INPUT_BAD_STATE);
    if (w[0x50] != 0u || (twc_read_be32(w, 0x198) & 3u) != 1u ||
        w[0x195] != 0u || w[0x190] != 1u || w[0x191] != 0u ||
        w[0x192] != 1u || w[0x193] != 1u)
        return fail(s, TWC_INPUT_UNSUPPORTED_PROFILE);
    if ((s->credit_limit != 9u && s->credit_limit != 24u) ||
#if TWC_CONSOLE_MODE
        s->credits != 0u || s->remainder != 0u)
#else
        s->credits > s->credit_limit || s->remainder != 0u)
#endif
        return fail(s, TWC_INPUT_BAD_STATE);
    if (w[0x15c] >= 16u || w[0x15d] >= 16u ||
        w[0x15e] >= 16u || w[0x15f] >= 16u)
        return fail(s, TWC_INPUT_BAD_QUEUE);
    return 0;
}

static void sat_inc(TwcInputU32 *value)
{
    if (*value != 0xffffffffu) ++*value;
}

static void record(volatile TwcInputU8 *w, unsigned p, TwcInputU32 now)
{
    TwcInputU32 old = get16(w, p);
    put16(w, p + 2u, old);
    put16(w, p, now);
    put16(w, p + 4u, ~old & now);
    put16(w, p + 6u, old & ~now);
}

#if !TWC_CONSOLE_MODE
static void ring(volatile TwcInputU8 *w, TwcNativeInputState *s,
                 unsigned read_offset, unsigned base, TwcInputU8 event)
{
    unsigned write = w[read_offset + 1u], next = (write + 1u) & 15u;
    if (next == w[read_offset]) {
        sat_inc(&s->dropped_notifications);
        return;
    }
    w[base + write] = event;
    w[read_offset + 1u] = (TwcInputU8)next;
}
#endif

int twc_input_init(volatile TwcInputU8 *w, TwcNativeInputState *s,
                   TwcInputU32 region_word)
{
    static const TwcInputU8 system_config[16] = {
        0,0,0,0, 1,0,1,1, 0,0,0,0, 0,8,8,0xfd
    };
    static const TwcInputU8 game_profile[10] = {
        0x1a,1, 1,1,1,1,1,1,0,0
    };
    unsigned i;
    if (!w || !s) return fail(s, TWC_INPUT_BAD_STATE);
    for (i = 0; i < sizeof(*s); ++i) ((TwcInputU8 *)s)[i] = 0;
    s->magic = TWC_INPUT_MAGIC;
    s->credit_limit = ((region_word >> 12) & 15u) == 4u ? 24u : 9u;
    /* Only owned data ranges are initialized; installed service pointers are
       preserved. The outer kernel owns and zeros other unimplemented state. */
    for (i = 0x108; i < 0x180; ++i) w[i] = 0;
    for (i = 0x214; i < 0x220; ++i) w[i] = 0;
    for (i = 0x228; i < 0x22c; ++i) w[i] = 0;
    w[0x50] = 0; w[0x53] = 0; /* explicit fresh logical game slot0 */
    w[0x130] = 0xffu;         /* original no-coin auxiliary publication */
    w[0x180] = 'S'; w[0x181] = 'E'; w[0x182] = 'G'; w[0x183] = 'A';
    for (i = 0; i < sizeof(system_config); ++i) w[0x18c + i] = system_config[i];
    for (i = 0; i < sizeof(game_profile); ++i) w[0x19c + i] = game_profile[i];
    w[0xb8] = 0x1a; w[0xb9] = 1; /* header's verified slot0 profile identifier */
    return twc_state_publish(w, s);
}

int twc_input_poll(volatile TwcInputU8 *w, TwcNativeInputState *s,
                   const TwcInputU32 p[6])
{
    TwcInputU32 current, c, aux, now;
    unsigned i;
    int error = validate(w, s);
    if (error) return error;
    if (!p) return fail(s, TWC_INPUT_BAD_STATE);
    /* A request to take coin history from SCSP is not a standard-pad poll.
       Stop explicitly until that sound-resident handshake is implemented. */
    if (twc_read_be32(w, 0x224) & 0x80u)
        return fail(s, TWC_INPUT_UNSUPPORTED_SCSP_LATCH);
    for (i = 0; i < 6u; ++i) s->raw_ports[i] = p[i] & 255u;
#if TWC_CONSOLE_MODE
    /* Also reject logical coin input supplied without the Saturn adapter. */
    s->raw_ports[2] &= ~3u;
#endif
    c = s->raw_ports[2]; aux = s->raw_ports[4];
    for (i = 0; i < 2u; ++i) {
        TwcInputU32 port = s->raw_ports[i];
        now = (port & 7u) | ((port << 2) & 0x3c0u) |
              ((c << (i ? 5 : 6)) & 0x400u) |
              ((i ? aux >> 1 : aux << 3) & 0x38u);
        record(w, 0x108u + i * 8u, now);
    }
    for (i = 0x118; i < 0x128; ++i) w[i] = 0;
    current = ((s->raw_ports[5] << 8) & 0x600u) |
              ((c << 7) & 0x4000u) | (c & 0x3fu);
    if (twc_read_be32(w, 0x198) & 4u) current |= (c << 7) & 0x2000u;
    record(w, 0x128u, current);
    w[0x130] = (TwcInputU8)~(((s->raw_ports[0] >> 1) & 4u) |
                            (c & 3u) | (s->raw_ports[1] & 8u));
    ++s->poll_sequence;
    return 0;
}

int twc_credit_tick(volatile TwcInputU8 *w, TwcNativeInputState *s)
{
#if !TWC_CONSOLE_MODE
    TwcInputU32 released;
    unsigned slot;
#endif
    int error = validate(w, s);
    if (error) return error;
#if !TWC_CONSOLE_MODE
    if (s->credited_sequence == s->poll_sequence) return 0;
    released = get16(w, 0x12e);
    /* Original018ac queues coin SWITCH RELEASE edges, not held/repeated input. */
    if (released & 1u) ++w[0x154];
    if (released & 2u) ++w[0x155];
    w[0x156] = 0; w[0x157] = 0;
    for (slot = 0; slot < 2u; ++slot) {
        if (!w[0x154 + slot]) continue;
        --w[0x154 + slot];
        ring(w, s, 0x15c, 0x160, (TwcInputU8)slot);
        sat_inc(&s->coins[slot]); sat_inc(&s->coins_processed);
        if (s->credits < s->credit_limit) {
            ++s->credits;
            sat_inc(&s->credits_awarded);
            ring(w, s, 0x15e, 0x170, 2u);
        }
        ++w[0x21c]; /* bounded coin-output count, retained as private state */
        w[0x53] = 1u;
    }
#endif
    s->credited_sequence = s->poll_sequence;
    return 0;
}

int twc_state_publish(volatile TwcInputU8 *w, TwcNativeInputState *s)
{
    unsigned player;
    TwcInputU8 status;
    int error = validate(w, s);
    if (error) return error;
    w[0x140] = (TwcInputU8)s->credits;
    w[0x141] = (TwcInputU8)s->remainder;
    w[0x142] = w[0x190];
#if TWC_CONSOLE_MODE
    status = 2u; /* Both players are eligible; credits remain zero. */
#else
    status = s->credits ? 2u : 0u;
#endif
    for (player = 0; player < 2u; ++player) w[0x143 + 4u * player] = status;
    w[0x150] = 8u; w[0x151] = 0x11u;
    return 0;
}

int twc_start_consume(volatile TwcInputU8 *w, TwcNativeInputState *s, int player)
{
    int error = twc_state_publish(w, s);
    if (error) return error;
    if (player == -1 && w[0x13f] != 2u) return 0;
    if (player < 0 || player > 1) return fail(s, TWC_INPUT_BAD_PLAYER);
    if (w[0x143 + 4u * (unsigned)player] != 2u) return 0;
#if !TWC_CONSOLE_MODE
    /* Profile guard proves a one-credit, shared-bank transaction. */
    if (!s->credits) return fail(s, TWC_INPUT_BAD_STATE);
    --s->credits;
#endif
    sat_inc(&s->starts[player]);
    if (w[0x228 + (unsigned)player]) sat_inc(&s->continues[player]);
    put16(w, 0x214, 0u); put16(w, 0x216, 0u);
    w[0x53] = 1u;
    /* Original016b0 publishes before decrement; the next tick refreshes it. */
    return 1;
}
