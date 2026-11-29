#include "twc_pad.h"
#include "twc_native_input.h"

int twc_pad_hw_sample(unsigned char phases[2][4],
                       unsigned int *sf, unsigned int *sr);

void twc_pad_init(TwcPadState *s)
{
    s->raw[0] = s->raw[1] = 0xffffu;
    s->samples = s->busy = s->connected = s->unsupported = 0;
    s->last_sf = s->last_sr = 0;
}

static unsigned actions(unsigned pressed)
{
    return ((pressed >> 7) & 0xa6u) | ((pressed >> 9) & 0x50u) |
           ((pressed >> 10) & 1u);
}

static unsigned system_bits(unsigned pressed)
{
#if TWC_CONSOLE_MODE
    return (pressed >> 7) & 0x10u; /* START only; L has no console function. */
#else
    return ((pressed >> 7) & 0x10u) | ((pressed >> 3) & 1u);
#endif
}

int twc_pad_poll(TwcPadState *s, unsigned int p[6])
{
    unsigned char phases[2][4];
    unsigned i, port_bit;
    int result = twc_pad_hw_sample(phases, &s->last_sf, &s->last_sr);
    if (result) {
        ++s->busy;
    } else {
        ++s->samples;
        s->connected = s->unsupported = 0;
        for (i = 0, port_bit = 1; i < 2; ++i, port_bit += port_bit) {
            const unsigned char *v = phases[i];
            s->raw[i] = 0xffffu;
            if ((v[0] & 0x17u) == 0x17u) continue; /* no pad */
            if ((v[0] & 0x17u) != 0x14u ||
                ((v[1] & v[2] & v[3]) & 0x10u) == 0) {
                s->unsupported |= port_bit;
                continue;
            }
            s->connected |= port_bit;
            s->raw[i] = ((unsigned)(v[1] & 15u) << 12) |
                        ((unsigned)(v[2] & 15u) << 8) |
                        ((unsigned)(v[3] & 15u) << 4) | (v[0] & 8u) | 7u;
        }
    }
    p[0] = actions(~s->raw[0]);
    p[1] = actions(~s->raw[1]);
    p[2] = system_bits(~s->raw[0]) | (system_bits(~s->raw[1]) << 1);
    p[3] = p[4] = p[5] = 0;
    return result;
}
