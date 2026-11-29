#include <jo/jo.h>
#include <stddef.h>
#include "twc_probe_internal.h"

/* Linker-owned storage avoids both original game addresses and Jo's heap. */
static TwcProbeWorkspace workspace __attribute__((aligned(4)));
typedef char trace_layout_check[(sizeof(TwcCallTrace) == 24
    && offsetof(TwcCallTrace, gbr_after) == 4
    && offsetof(TwcCallTrace, sp_before) == 8
    && offsetof(TwcCallTrace, sp_after) == 12
    && offsetof(TwcCallTrace, sr_before) == 16
    && offsetof(TwcCallTrace, sr_after) == 20) ? 1 : -1];
typedef char workspace_layout_check[(sizeof(TwcProbeWorkspace) == 536
    && offsetof(TwcProbeWorkspace, matrix) % 4 == 0
    && offsetof(TwcProbeWorkspace, flag) % 4 == 0
    && offsetof(TwcProbeWorkspace, scratch) % 4 == 0) ? 1 : -1];

static int fail(TwcProbeReport *out, unsigned code,
                uint32_t expected, uint32_t actual)
{
    out->code = code;
    out->expected = expected;
    out->actual = actual;
    return (int)code;
}

static int checked_failure(TwcProbeReport *out, unsigned code)
{
    out->code = code;
    return (int)code;
}

int twc_probe_run(const void *matrix, unsigned matrix_bytes,
                  const void *flag, unsigned flag_bytes, TwcProbeReport *out)
{
    static const uint16_t flag_before[TWC_FLAG_CASES] = {
        0x0000, 0x1234, 0x8001, 0xffff
    };
    static const uint16_t flag_after[TWC_FLAG_CASES] = {
        0x8000, 0x9234, 0x8001, 0xffff
    };
    static const uint32_t flag_return[TWC_FLAG_CASES] = {
        UINT32_C(0xffff8000), UINT32_C(0xffff9234),
        UINT32_C(0xffff8001), UINT32_C(0xffffffff)
    };
    unsigned i;
    if (out == 0) return TWC_PROBE_BAD_ARGUMENT;
    jo_memset(out, 0, sizeof(*out));
    out->failed_case = UINT32_MAX;
    if (matrix == 0 || flag == 0)
        return fail(out, TWC_PROBE_BAD_ARGUMENT, 1, 0);
    if (matrix_bytes != TWC_MATRIX_BYTES)
        return fail(out, TWC_PROBE_BAD_SIZE, TWC_MATRIX_BYTES, matrix_bytes);
    if (flag_bytes != TWC_FLAG_BYTES)
        return fail(out, TWC_PROBE_BAD_SIZE, TWC_FLAG_BYTES, flag_bytes);
    out->matrix_fingerprint = twc_probe_fnv1a32(matrix, matrix_bytes);
    out->flag_fingerprint = twc_probe_fnv1a32(flag, flag_bytes);
    if (out->matrix_fingerprint != TWC_MATRIX_FNV1A32)
        return fail(out, TWC_PROBE_BAD_FINGERPRINT,
                    TWC_MATRIX_FNV1A32, out->matrix_fingerprint);
    if (out->flag_fingerprint != TWC_FLAG_FNV1A32)
        return fail(out, TWC_PROBE_BAD_FINGERPRINT,
                    TWC_FLAG_FNV1A32, out->flag_fingerprint);
    if (((uintptr_t)workspace.matrix & 3u) != 0
        || ((uintptr_t)workspace.flag & 3u) != 0
        || ((uintptr_t)workspace.scratch & 3u) != 0)
        return fail(out, TWC_PROBE_BAD_ALIGNMENT, 0,
                    (uint32_t)((uintptr_t)&workspace & 3u));
    out->passed_checks = TWC_CHECK_INPUTS;

    jo_memset(&workspace, TWC_GUARD_VALUE, sizeof(workspace));
    jo_memcpy(workspace.matrix, matrix, matrix_bytes);
    jo_memcpy(workspace.flag, flag, flag_bytes);
    jo_memset(workspace.scratch, TWC_SCRATCH_VALUE, TWC_SCRATCH_BYTES);
    out->matrix_address = (uint32_t)(uintptr_t)
        (workspace.matrix + TWC_MATRIX_DATA_OFFSET);

    /* Shared SH-2 instruction/data cache; use the SDK's documented purge. */
    jo_cpu_cache_purge();
    out->matrix_return = twc_probe_call_original(workspace.matrix,
                                                  workspace.scratch,
                                                  &out->calls[0]);
    out->calls_completed = 1;
    for (i = 0; i < TWC_MATRIX_WORDS; ++i)
        out->matrix_values[i] = twc_probe_read_be32(
            workspace.matrix + TWC_MATRIX_DATA_OFFSET + i * 4);
    if (!twc_probe_call_context(&out->calls[0], out))
        return checked_failure(out, TWC_PROBE_CALL_CONTEXT);
    if (!twc_probe_guards(&workspace, out))
        return checked_failure(out, TWC_PROBE_MATRIX_GUARD);
    if (out->matrix_return != 1)
        return fail(out, TWC_PROBE_MATRIX_RETURN, 1, out->matrix_return);
    if (!twc_probe_matrix_state(&workspace, (const unsigned char *)matrix,
                                out->matrix_address, out))
        return checked_failure(out, TWC_PROBE_MATRIX_STATE);
    out->passed_checks |= TWC_CHECK_MATRIX;

    for (i = 0; i < TWC_FLAG_CASES; ++i) {
        const unsigned call = i + 1;
        out->failed_case = i;
        out->flag_before[i] = flag_before[i];
        jo_memset(workspace.scratch, TWC_SCRATCH_VALUE, TWC_SCRATCH_BYTES);
        workspace.scratch[0xc0] = (unsigned char)(flag_before[i] >> 8);
        workspace.scratch[0xc1] = (unsigned char)flag_before[i];
        out->flag_return[i] = twc_probe_call_original(workspace.flag,
                                                      workspace.scratch,
                                                      &out->calls[call]);
        out->calls_completed = call + 1;
        out->flag_after[i] = ((uint32_t)workspace.scratch[0xc0] << 8)
                            | workspace.scratch[0xc1];
        if (!twc_probe_call_context(&out->calls[call], out))
            return checked_failure(out, TWC_PROBE_CALL_CONTEXT);
        if (!twc_probe_guards(&workspace, out))
            return checked_failure(out, TWC_PROBE_FLAG_GUARD);
        if (out->flag_return[i] != flag_return[i])
            return fail(out, TWC_PROBE_FLAG_RETURN,
                        flag_return[i], out->flag_return[i]);
        if (!twc_probe_flag_state(&workspace, (const unsigned char *)flag,
                                  flag_after[i], out))
            return checked_failure(out, TWC_PROBE_FLAG_STATE);
    }
    out->failed_case = UINT32_MAX;
    out->passed_checks |= TWC_CHECK_FLAGS | TWC_CHECK_CONTEXT | TWC_CHECK_GUARDS;
    out->code = TWC_PROBE_PASS;
    return TWC_PROBE_PASS;
}
