#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include "twc_stv_clock.h"

static uint32_t sat_counter(uint32_t initial, uint64_t crossings)
{
    uint64_t total = (uint64_t)initial + crossings * 3u;
    return total > UINT32_MAX ? UINT32_MAX : (uint32_t)total;
}

int main(void)
{
    static const uint32_t starts[] = {
        0, 1, 0x2a6d6052u, 0x2a6d6053u, 0x7fffffffu,
        0x80000000u, 0xaa6d6053u, 0xfffffffeu, 0xffffffffu
    };
    static const uint32_t counters[] = {
        0, 1, 0x7fffffffu, 0xfffffffbu, 0xfffffffcu,
        0xfffffffdu, 0xfffffffeu, 0xffffffffu
    };
    unsigned i, j, n, checks = 0;
    for (i = 0; i < sizeof(starts) / sizeof(starts[0]); i++) {
        for (j = 0; j < sizeof(counters) / sizeof(counters[0]); j++) {
            struct {
                uint32_t before, fraction, between, counter, after;
            } guarded = {0x31415926u, starts[i], 0xa5a55a5au,
                         counters[j], 0x27182818u};
            uint64_t prior_crossings = 0;
            for (n = 1; n <= 10000; n++) {
                uint64_t total = (uint64_t)starts[i] +
                                 (uint64_t)n * UINT64_C(0x55929fad);
                uint64_t crossings = ((total + UINT64_C(0x80000000)) >> 32) -
                                     (((uint64_t)starts[i] + UINT64_C(0x80000000)) >> 32);
                unsigned event = twc_stv_clock_advance(&guarded.fraction,
                                                       &guarded.counter);
                assert(guarded.fraction == (uint32_t)total);
                assert(guarded.counter == sat_counter(counters[j], crossings));
                assert(event == (unsigned)(crossings - prior_crossings));
                assert(guarded.before == 0x31415926u);
                assert(guarded.between == 0xa5a55a5au);
                assert(guarded.after == 0x27182818u);
                prior_crossings = crossings;
                checks++;
            }
        }
    }
    printf("clock model: %u guarded steps passed across72 boundary scenarios\n", checks);
    return 0;
}
