#include <assert.h>
#include <stdio.h>
#include "twc_pad.h"

static unsigned char registers[128];
static unsigned short pads[2] = {0xffff, 0xffff};
static unsigned connected = 3, unsupported, locked, writes, waits;
static unsigned expected_sel[4] = {0x60, 0x20, 0x40, 0};
static unsigned phase[2];

unsigned twc_pad_test_lock(void)
{
    assert(!locked); locked = 1; return 0x61u;
}
void twc_pad_test_restore(unsigned sr)
{
    assert(locked && sr == 0x61u);
    assert(registers[0x7d] == 0 && registers[0x79] == 0 && registers[0x7b] == 0);
    locked = 0;
}
void twc_pad_test_wait(void) { assert(locked); ++waits; }
void twc_pad_test_write(unsigned reg, unsigned value)
{
    assert(locked);
    assert(reg == 0x75 || reg == 0x77 || reg == 0x79 ||
           reg == 0x7b || reg == 0x7d || reg == 0x7f);
    registers[reg] = (unsigned char)value;
    ++writes;
}
unsigned twc_pad_test_read(unsigned reg)
{
    unsigned port, sel, value;
    assert(locked);
    if (reg != 0x75 && reg != 0x77) {
        assert(reg == 0x61 || reg == 0x63);
        return registers[reg];
    }
    port = reg == 0x77;
    assert(registers[0x7d] == 3);
    assert(registers[0x79 + port * 2] == 0x60);
    sel = registers[reg];
    assert(phase[port] < 4 && sel == expected_sel[phase[port]]);
    ++phase[port];
    if (!(connected & (1u << port))) return sel | 0x1f;
    if (unsupported & (1u << port)) return sel | 0x10;
    if (sel == 0x60) value = (pads[port] & 8u) | 0x14u;
    else if (sel == 0x20) value = ((pads[port] >> 12) & 15u) | 0x10u;
    else if (sel == 0x40) value = ((pads[port] >> 8) & 15u) | 0x10u;
    else value = ((pads[port] >> 4) & 15u) | 0x10u;
    return sel | value;
}

static void begin(void)
{
    writes = waits = phase[0] = phase[1] = 0;
}

int main(void)
{
    static const unsigned saturn[] = {0x8000,0x4000,0x2000,0x1000,0x0400,0x0100,0x0200};
    static const unsigned jamma[] = {0x40,0x80,0x10,0x20,0x01,0x02,0x04};
    TwcPadState state;
    unsigned logical[6], i, count = 0;
    twc_pad_init(&state);
    assert(state.raw[0] == 0xffffu && state.raw[1] == 0xffffu);
    for (i = 0; i < 7; ++i) {
        begin(); pads[0] = (unsigned short)~saturn[i]; pads[1] = 0xffff;
        assert(twc_pad_poll(&state, logical) == 0);
        assert(logical[0] == jamma[i] && logical[1] == 0 && logical[2] == 0);
        assert(logical[3] == 0 && logical[4] == 0 && logical[5] == 0);
        assert(state.raw[0] == pads[0] && state.connected == 3);
        assert(waits == 5 && phase[0] == 4 && phase[1] == 4 && !locked);
        ++count;
    }
    begin(); pads[0] = (unsigned short)~(0x0800u | 8u); pads[1] = (unsigned short)~(0x0800u | 8u);
    assert(twc_pad_poll(&state, logical) == 0);
    assert(logical[0] == 0 && logical[1] == 0 && logical[2] == 0x33);
    ++count;
    begin(); registers[0x63] = 1;
    assert(twc_pad_poll(&state, logical) == 1);
    assert(writes == 0 && waits == 0 && !locked && logical[2] == 0x33);
    assert(state.busy == 1);
    registers[0x63] = 0;
    ++count;
    begin(); connected = 0;
    assert(twc_pad_poll(&state, logical) == 0);
    assert(state.connected == 0 && state.unsupported == 0);
    assert(logical[0] == 0 && logical[1] == 0 && logical[2] == 0);
    ++count;
    begin(); connected = 3; unsupported = 1; pads[1] = (unsigned short)~0x0100u;
    assert(twc_pad_poll(&state, logical) == 0);
    assert(state.connected == 2 && state.unsupported == 1);
    assert(logical[0] == 0 && logical[1] == 2 && logical[2] == 0);
    ++count;
    begin(); unsupported = 0; pads[0] = pads[1] = (unsigned short)~0x00f0u;
    assert(twc_pad_poll(&state, logical) == 0);
    assert(logical[0] == 0 && logical[1] == 0 && logical[2] == 0);
    ++count;
    printf("pad protocol/mapping: %u scenarios passed\n", count);
    return 0;
}
