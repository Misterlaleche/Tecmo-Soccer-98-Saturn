#include <jo/jo.h>
#include "components/twc_probe.h"

/* Named symbols permit an independent check in an emulator save state. */
typedef struct TwcRuntimeEvidence {
    unsigned magic;
    unsigned version;
    unsigned phase; /* 0 waiting, 1 CD read / native call, 2 completed. */
    unsigned runs;
    unsigned load_error; /* 1 matrix file, 2 flag file, 3 invalid file length. */
    unsigned total_original_calls;
    unsigned cd_bytes;
    unsigned cd_files;
    unsigned cd_vblanks;
} TwcRuntimeEvidence;

TwcProbeReport twc_report __attribute__((used, externally_visible));
volatile TwcRuntimeEvidence twc_runtime __attribute__((used, externally_visible)) = {
    0x54574331u, 1u, 0u, 0u, 0u, 0u, 0u, 0u, 0u
};
static unsigned startup_frame;

static const char *check_name(unsigned bit)
{
    return (twc_report.passed_checks & bit) ? "PASS" : "----";
}

static void draw_report(void)
{
    unsigned i;
    jo_clear_screen();
    jo_printf(1, 1, "TECMO WORLD CUP 98 / R01");
    jo_printf(1, 2, "SATURN MODE/CD NATIVE PROBE");
    jo_printf(1, 4, "Diagnostic only - no game startup");
    if (twc_runtime.phase != 2u) {
        jo_printf(1, 7, "Preparing original SH-2 routines...");
        return;
    }
    if (twc_runtime.load_error != 0u) {
        jo_printf(1, 7, "CD LOAD FAILED: %u", twc_runtime.load_error);
        jo_printf(1, 9, "Need MATINIT.BIN and FLAGSET.BIN");
    } else {
        jo_printf(1, 6, "%s  Run:%u  Original calls:%u",
                  twc_report.code == TWC_PROBE_PASS ? "PASS" : "FAIL",
                  twc_runtime.runs, twc_report.calls_completed);
        jo_printf(1, 8, "CD payload identity    %s", check_name(TWC_CHECK_INPUTS));
        jo_printf(1, 9, "Original matrix init   %s", check_name(TWC_CHECK_MATRIX));
        jo_printf(1, 10, "Original flag setter   %s", check_name(TWC_CHECK_FLAGS));
        jo_printf(1, 11, "GBR / SP / SR restored %s", check_name(TWC_CHECK_CONTEXT));
        jo_printf(1, 12, "Memory guards          %s", check_name(TWC_CHECK_GUARDS));
        if (twc_report.code == TWC_PROBE_PASS) {
            jo_printf(1, 14, "Matrix: 3 x 4 identity, 16.16");
            for (i = 0; i < TWC_FLAG_CASES; ++i)
                jo_printf(1, 15 + (int)i, "Flag %04X -> %04X",
                          twc_report.flag_before[i], twc_report.flag_after[i]);
        } else {
            jo_printf(1, 14, "Code:%u Case:%u Offset:%08X", twc_report.code,
                      twc_report.failed_case, twc_report.failure_offset);
            jo_printf(1, 16, "Expected:%08X", twc_report.expected);
            jo_printf(1, 17, "Actual:  %08X", twc_report.actual);
        }
    }
    jo_printf(1, 20, "CD: %u files / %u bytes total",
              twc_runtime.cd_files, twc_runtime.cd_bytes);
    jo_printf(1, 21, "Native calls total: %u", twc_runtime.total_original_calls);
    jo_printf(1, 23, "2 auto runs. A: repeat from CD");
    jo_printf(1, 24, "START: Saturn CD player");
}

static void run_probe(void)
{
    int matrix_bytes = 0, flag_bytes = 0;
    char *matrix, *flag = JO_NULL;
    unsigned vblanks, bytes, files;
    twc_runtime.phase = 1;
    twc_runtime.load_error = 0;
    jo_memset(&twc_report, 0, sizeof(twc_report));
    matrix = jo_fs_read_file("MATINIT.BIN", &matrix_bytes);
    if (matrix == JO_NULL) {
        twc_runtime.load_error = 1;
    } else {
        flag = jo_fs_read_file("FLAGSET.BIN", &flag_bytes);
        if (flag == JO_NULL)
            twc_runtime.load_error = 2;
        else if (matrix_bytes <= 0 || flag_bytes <= 0)
            twc_runtime.load_error = 3;
        else {
            twc_probe_run(matrix, (unsigned)matrix_bytes, flag,
                          (unsigned)flag_bytes, &twc_report);
            twc_runtime.total_original_calls += twc_report.calls_completed;
        }
    }
    if (flag != JO_NULL) jo_free(flag);
    if (matrix != JO_NULL) jo_free(matrix);
    jo_fs_get_read_stats(&vblanks, &bytes, &files, false);
    twc_runtime.cd_bytes = bytes;
    twc_runtime.cd_files = files;
    twc_runtime.cd_vblanks = vblanks;
    ++twc_runtime.runs;
    twc_runtime.phase = 2;
    draw_report();
}

static void tick(void)
{
    if (startup_frame < 120u) {
        ++startup_frame;
        if (startup_frame == 30u || startup_frame == 120u)
            run_probe();
    }
    if (jo_is_pad1_key_down(JO_KEY_A)) run_probe();
    if (jo_is_pad1_key_down(JO_KEY_START)) jo_core_exit_to_multiplayer();
}

void jo_main(void)
{
    jo_core_init(JO_COLOR_Black);
    jo_fs_get_read_stats(JO_NULL, JO_NULL, JO_NULL, true);
    draw_report();
    jo_core_add_callback(tick);
    jo_core_run();
}
