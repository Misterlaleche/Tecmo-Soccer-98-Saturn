/* Host tests of the real verifier, not a simulated claim of SH-2 execution.
 * Breaks caught: wrong matrix/flag state, collateral writes, a modified code
 * byte, guard corruption, and failure to restore caller GBR/SP/SR.
 */
#include "twc_probe_internal.h"
#include <stdio.h>
#include <string.h>

static unsigned failures;
static unsigned checks;
static TwcProbeWorkspace work;
static TwcProbeReport report;
static unsigned char matrix_original[TWC_MATRIX_BYTES];
static unsigned char flag_original[TWC_FLAG_BYTES];

static void expect(int condition, const char *name)
{
    ++checks;
    if (!condition) { ++failures; printf("FAIL: %s\n", name); }
}

static void be32(unsigned char *p, uint32_t v)
{
    p[0] = (unsigned char)(v >> 24); p[1] = (unsigned char)(v >> 16);
    p[2] = (unsigned char)(v >> 8); p[3] = (unsigned char)v;
}

static void fixture(void)
{
    static const uint32_t identity[12] = {
        0x10000, 0, 0, 0, 0, 0x10000, 0, 0, 0, 0, 0x10000, 0
    };
    unsigned i;
    memset(&work, TWC_GUARD_VALUE, sizeof(work));
    memset(&report, 0, sizeof(report));
    for (i = 0; i < sizeof(matrix_original); ++i)
        matrix_original[i] = (unsigned char)(i ^ 0x73u);
    for (i = 0; i < sizeof(flag_original); ++i)
        flag_original[i] = (unsigned char)(i ^ 0x29u);
    memcpy(work.matrix, matrix_original, sizeof(matrix_original));
    memcpy(work.flag, flag_original, sizeof(flag_original));
    memset(work.scratch, TWC_SCRATCH_VALUE, sizeof(work.scratch));
    be32(work.scratch + 0x1c, 0x0600806c);
    work.scratch[0x20] = 0;
    for (i = 0; i < 12; ++i)
        be32(work.matrix + TWC_MATRIX_DATA_OFFSET + i * 4, identity[i]);
}

int main(void)
{
    TwcCallTrace call = {0x060ffc00, 0x060ffc00,
                         0x060ffb00, 0x060ffb00, 0x00000001, 0x00000001};
    expect(twc_probe_fnv1a32("", 0) == 0x811c9dc5, "empty FNV basis");
    expect(twc_probe_fnv1a32("hello", 5) == 0x4f9f2cab, "known FNV vector");
    fixture();
    expect(twc_probe_matrix_state(&work, matrix_original, 0x0600806c, &report),
           "valid identity matrix and GBR effects");
    work.matrix[TWC_MATRIX_DATA_OFFSET + 7] = 1;
    expect(!twc_probe_matrix_state(&work, matrix_original, 0x0600806c, &report),
           "nonzero off-diagonal detected");
    fixture(); work.scratch[0x1f] ^= 1;
    expect(!twc_probe_matrix_state(&work, matrix_original, 0x0600806c, &report),
           "wrong relocated matrix pointer detected");
    fixture(); work.scratch[0x80] = 0;
    expect(!twc_probe_matrix_state(&work, matrix_original, 0x0600806c, &report),
           "unexpected matrix scratch write detected");
    fixture(); work.matrix[4] ^= 1;
    expect(!twc_probe_matrix_state(&work, matrix_original, 0x0600806c, &report),
           "unexpected instruction-byte mutation detected");
    fixture(); memset(work.scratch, TWC_SCRATCH_VALUE, sizeof(work.scratch));
    work.scratch[0xc0] = 0x92; work.scratch[0xc1] = 0x34;
    expect(twc_probe_flag_state(&work, flag_original, 0x9234, &report),
           "valid flag setter result preserves unrelated bytes");
    work.scratch[0xc2] = 0;
    expect(!twc_probe_flag_state(&work, flag_original, 0x9234, &report),
           "flag collateral write detected");
    work.scratch[0xc2] = TWC_SCRATCH_VALUE; work.scratch[0xc1] = 0x35;
    expect(!twc_probe_flag_state(&work, flag_original, 0x9234, &report),
           "changed non-flag bit detected");
    fixture(); expect(twc_probe_guards(&work, &report), "all guard regions intact");
    ((unsigned char *)work.matrix_after)[0] = 0;
    expect(!twc_probe_guards(&work, &report), "matrix overrun detected");
    fixture(); work.flag[TWC_FLAG_BYTES] = 0;
    expect(!twc_probe_guards(&work, &report), "flag padding overrun detected");
    fixture(); ((unsigned char *)work.scratch_before)[15] = 0;
    expect(!twc_probe_guards(&work, &report), "scratch underrun detected");
    expect(twc_probe_call_context(&call, &report), "matching caller context accepted");
    call.gbr_after ^= 4;
    expect(!twc_probe_call_context(&call, &report), "unrestored GBR detected");
    call.gbr_after = call.gbr_before; call.sp_after -= 4;
    expect(!twc_probe_call_context(&call, &report), "unbalanced stack detected");
    call.sp_after = call.sp_before; call.sr_after ^= 0xf0;
    expect(!twc_probe_call_context(&call, &report), "unrestored interrupt mask detected");
    printf("%u checks, %u failures\n", checks, failures);
    return failures != 0;
}
