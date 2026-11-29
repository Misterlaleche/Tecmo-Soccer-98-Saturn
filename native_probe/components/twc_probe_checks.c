#include "twc_probe_internal.h"

static int mismatch(TwcProbeReport *out, uint32_t offset,
                     uint32_t expected, uint32_t actual)
{
    out->failure_offset = offset;
    out->expected = expected;
    out->actual = actual;
    return 0;
}

uint32_t twc_probe_fnv1a32(const void *data, unsigned size)
{
    const unsigned char *bytes = (const unsigned char *)data;
    uint32_t hash = UINT32_C(0x811c9dc5);
    unsigned i;
    for (i = 0; i < size; ++i)
        hash = (hash ^ bytes[i]) * UINT32_C(0x01000193);
    return hash;
}

uint32_t twc_probe_read_be32(const volatile unsigned char *bytes)
{
    return ((uint32_t)bytes[0] << 24) | ((uint32_t)bytes[1] << 16)
         | ((uint32_t)bytes[2] << 8) | bytes[3];
}

int twc_probe_matrix_state(const TwcProbeWorkspace *work,
                           const unsigned char *original, uint32_t matrix_address,
                           TwcProbeReport *out)
{
    static const uint32_t identity[12] = {
        UINT32_C(0x10000), 0, 0, 0, 0, UINT32_C(0x10000),
        0, 0, 0, 0, UINT32_C(0x10000), 0
    };
    const volatile unsigned char *code = work->matrix;
    const volatile unsigned char *scratch = work->scratch;
    unsigned i;
    for (i = 0; i < TWC_MATRIX_DATA_OFFSET; ++i)
        if (code[i] != original[i])
            return mismatch(out, i, original[i], code[i]);
    for (i = 0; i < TWC_MATRIX_WORDS; ++i) {
        const unsigned at = TWC_MATRIX_DATA_OFFSET + i * 4;
        const uint32_t actual = twc_probe_read_be32(code + at);
        if (actual != identity[i]) return mismatch(out, at, identity[i], actual);
    }
    for (i = 0; i < TWC_SCRATCH_BYTES; ++i) {
        unsigned expected = TWC_SCRATCH_VALUE;
        if (i >= 0x1c && i < 0x20)
            expected = (matrix_address >> ((0x1f - i) * 8)) & 255u;
        else if (i == 0x20) expected = 0;
        if (scratch[i] != expected)
            return mismatch(out, UINT32_C(0x10000) + i, expected, scratch[i]);
    }
    return 1;
}

int twc_probe_flag_state(const TwcProbeWorkspace *work,
                         const unsigned char *original, uint16_t flag_expected,
                         TwcProbeReport *out)
{
    const volatile unsigned char *code = work->flag;
    const volatile unsigned char *scratch = work->scratch;
    unsigned i;
    for (i = 0; i < TWC_FLAG_BYTES; ++i)
        if (code[i] != original[i])
            return mismatch(out, i, original[i], code[i]);
    for (i = 0; i < TWC_SCRATCH_BYTES; ++i) {
        unsigned expected = TWC_SCRATCH_VALUE;
        if (i == 0xc0) expected = flag_expected >> 8;
        else if (i == 0xc1) expected = flag_expected & 255u;
        if (scratch[i] != expected)
            return mismatch(out, UINT32_C(0x10000) + i, expected, scratch[i]);
    }
    return 1;
}

int twc_probe_guards(const TwcProbeWorkspace *work, TwcProbeReport *out)
{
    const volatile unsigned char *regions[6];
    unsigned region, i;
    regions[0] = (const volatile unsigned char *)work->matrix_before;
    regions[1] = (const volatile unsigned char *)work->matrix_after;
    regions[2] = (const volatile unsigned char *)work->flag_before;
    regions[3] = (const volatile unsigned char *)work->flag_after;
    regions[4] = (const volatile unsigned char *)work->scratch_before;
    regions[5] = (const volatile unsigned char *)work->scratch_after;
    for (region = 0; region < 6; ++region)
        for (i = 0; i < TWC_GUARD_BYTES; ++i)
            if (regions[region][i] != TWC_GUARD_VALUE)
                return mismatch(out, UINT32_C(0x20000) + region * 16 + i,
                                TWC_GUARD_VALUE, regions[region][i]);
    for (i = TWC_FLAG_BYTES; i < TWC_FLAG_PADDED_BYTES; ++i)
        if (((const volatile unsigned char *)work->flag)[i] != TWC_GUARD_VALUE)
            return mismatch(out, UINT32_C(0x20060) + i - TWC_FLAG_BYTES,
                            TWC_GUARD_VALUE,
                            ((const volatile unsigned char *)work->flag)[i]);
    return 1;
}

int twc_probe_call_context(const TwcCallTrace *call, TwcProbeReport *out)
{
    if (call->gbr_before != call->gbr_after)
        return mismatch(out, UINT32_C(0x30000), call->gbr_before, call->gbr_after);
    if (call->sp_before != call->sp_after)
        return mismatch(out, UINT32_C(0x30004), call->sp_before, call->sp_after);
    if (call->sr_before != call->sr_after)
        return mismatch(out, UINT32_C(0x30008), call->sr_before, call->sr_after);
    return 1;
}
