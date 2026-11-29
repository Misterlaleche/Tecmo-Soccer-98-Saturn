#ifndef TWC_PROBE_H
#define TWC_PROBE_H

#include <stdint.h>

#define TWC_MATRIX_BYTES 156u
#define TWC_FLAG_BYTES 26u
#define TWC_MATRIX_WORDS 12u
#define TWC_FLAG_CASES 4u
#define TWC_PROBE_CALLS (1u + TWC_FLAG_CASES)
#define TWC_MATRIX_FNV1A32 UINT32_C(0x23e7bfa6)
#define TWC_FLAG_FNV1A32 UINT32_C(0xafc344a6)

#define TWC_CHECK_INPUTS 0x01u
#define TWC_CHECK_MATRIX 0x02u
#define TWC_CHECK_FLAGS 0x04u
#define TWC_CHECK_CONTEXT 0x08u
#define TWC_CHECK_GUARDS 0x10u
#define TWC_CHECK_ALL 0x1fu

typedef enum TwcProbeCode {
    TWC_PROBE_PASS = 0,
    TWC_PROBE_BAD_ARGUMENT = 1,
    TWC_PROBE_BAD_SIZE = 2,
    TWC_PROBE_BAD_FINGERPRINT = 3,
    TWC_PROBE_BAD_ALIGNMENT = 4,
    TWC_PROBE_MATRIX_RETURN = 10,
    TWC_PROBE_MATRIX_STATE = 11,
    TWC_PROBE_MATRIX_GUARD = 12,
    TWC_PROBE_FLAG_RETURN = 20,
    TWC_PROBE_FLAG_STATE = 21,
    TWC_PROBE_FLAG_GUARD = 22,
    TWC_PROBE_CALL_CONTEXT = 30
} TwcProbeCode;

/* Assembly layout: six consecutive 32-bit words; do not reorder. */
typedef struct TwcCallTrace {
    uint32_t gbr_before;
    uint32_t gbr_after;
    uint32_t sp_before;
    uint32_t sp_after;
    uint32_t sr_before;
    uint32_t sr_after;
} TwcCallTrace;

typedef struct TwcProbeReport {
    uint32_t code;
    uint32_t passed_checks;
    uint32_t calls_completed;
    uint32_t failed_case; /* UINT32_MAX for matrix/input/general failure. */
    uint32_t failure_offset;
    uint32_t expected;
    uint32_t actual;
    uint32_t matrix_fingerprint;
    uint32_t flag_fingerprint;
    uint32_t matrix_return;
    uint32_t matrix_address;
    uint32_t matrix_values[TWC_MATRIX_WORDS];
    uint32_t flag_before[TWC_FLAG_CASES];
    uint32_t flag_after[TWC_FLAG_CASES];
    uint32_t flag_return[TWC_FLAG_CASES];
    TwcCallTrace calls[TWC_PROBE_CALLS];
} TwcProbeReport;

/*
 * Synchronous main-CPU diagnostic, called after Jo Engine initialization.
 * Input files: MATINIT.BIN (156 bytes), FLAGSET.BIN (26 bytes).
 * A loader-added trailing NUL is allowed in its allocation, but the supplied
 * byte counts must describe the files themselves, not that terminator.
 * The input buffers are never modified. Code and GBR data are copied into a
 * small guarded, four-byte-aligned BSS workspace: no fixed game RAM addresses.
 * Jo's jo_memcpy() and jo_cpu_cache_purge() are used by the implementation.
 * Maskable interrupts are masked during each bounded original-code invocation;
 * the wrapper restores the caller's GBR, SR, PR and stack.
 * No cartridge, BIOS, display/sound register, or expansion RAM access is made
 * by either invoked helper. This is not a complete game startup.
 * Non-reentrant: call from the main CPU only, never an interrupt handler.
 * Returns a TwcProbeCode and also stores it in out->code when out is nonnull.
 */
int twc_probe_run(const void *matrix, unsigned matrix_bytes,
                  const void *flag, unsigned flag_bytes,
                  TwcProbeReport *out);

#endif
