#include "twc_console.h"

static TwcConsoleU32 packet_hash(const TwcConsoleU8 *p)
{
    TwcConsoleU32 hash = 2166136261u;
    unsigned i;
    for (i = 0; i < 16u; ++i) hash = (hash ^ p[i]) * 16777619u;
    return hash;
}

void twc_console_defaults(TwcConsolePreferences *p)
{
    unsigned i;
    if (!p) return;
    for (i = 0; i < 8u; ++i) p->config[i] = i < 6u ? 1u : 0u;
    p->x = p->y = 0;
}

int twc_console_preferences_valid(const TwcConsolePreferences *p)
{
    return p && p->config[0] < 4u && p->config[1] < 4u &&
           p->config[2] < 4u && p->config[3] < 3u && p->config[4] < 3u &&
           p->config[5] < 3u && p->config[6] == 0u && p->config[7] == 0u &&
           p->x >= TWC_CONSOLE_CRT_MIN && p->x <= TWC_CONSOLE_CRT_MAX &&
           p->y >= TWC_CONSOLE_CRT_MIN && p->y <= TWC_CONSOLE_CRT_MAX;
}

void twc_console_encode(TwcConsoleU8 output[TWC_CONSOLE_PACKET_BYTES],
                        const TwcConsolePreferences *p)
{
    TwcConsoleU32 hash;
    unsigned i;
    if (!output || !twc_console_preferences_valid(p)) return;
    output[0] = 'T'; output[1] = 'W'; output[2] = 'C'; output[3] = 'O';
    output[4] = 1u; output[5] = 8u;
    output[6] = (TwcConsoleU8)p->x; output[7] = (TwcConsoleU8)p->y;
    for (i = 0; i < 8u; ++i) output[8u + i] = p->config[i];
    hash = packet_hash(output);
    output[16] = (TwcConsoleU8)(hash >> 24);
    output[17] = (TwcConsoleU8)(hash >> 16);
    output[18] = (TwcConsoleU8)(hash >> 8);
    output[19] = (TwcConsoleU8)hash;
}

int twc_console_decode(TwcConsolePreferences *p, const TwcConsoleU8 *input,
                        unsigned size)
{
    TwcConsolePreferences candidate;
    TwcConsoleU32 stored_hash;
    unsigned i;
    if (!p || !input || size != TWC_CONSOLE_PACKET_BYTES ||
        input[0] != 'T' || input[1] != 'W' || input[2] != 'C' ||
        input[3] != 'O' || input[4] != 1u || input[5] != 8u) return 0;
    stored_hash = ((TwcConsoleU32)input[16] << 24) |
                  ((TwcConsoleU32)input[17] << 16) |
                  ((TwcConsoleU32)input[18] << 8) | input[19];
    if (packet_hash(input) != stored_hash) return 0;
    for (i = 0; i < 8u; ++i) candidate.config[i] = input[8u + i];
    candidate.x = (TwcConsoleS8)input[6]; candidate.y = (TwcConsoleS8)input[7];
    if (!twc_console_preferences_valid(&candidate)) return 0;
    for (i = 0; i < 8u; ++i) p->config[i] = candidate.config[i];
    p->x = candidate.x; p->y = candidate.y;
    return 1;
}
