#ifndef TWC_PROBE_INTERNAL_H
#define TWC_PROBE_INTERNAL_H

#include "twc_probe.h"

#define TWC_GUARD_BYTES 16u
#define TWC_SCRATCH_BYTES 256u
#define TWC_MATRIX_DATA_OFFSET 0x6cu
#define TWC_FLAG_PADDED_BYTES 28u
#define TWC_GUARD_VALUE 0xd7u
#define TWC_SCRATCH_VALUE 0xa5u

typedef struct TwcProbeWorkspace {
    uint32_t matrix_before[4];
    unsigned char matrix[TWC_MATRIX_BYTES];
    uint32_t matrix_after[4];
    uint32_t flag_before[4];
    unsigned char flag[TWC_FLAG_PADDED_BYTES];
    uint32_t flag_after[4];
    uint32_t scratch_before[4];
    unsigned char scratch[TWC_SCRATCH_BYTES];
    uint32_t scratch_after[4];
} TwcProbeWorkspace;

uint32_t twc_probe_fnv1a32(const void *bytes, unsigned size);
uint32_t twc_probe_read_be32(const volatile unsigned char *bytes);
int twc_probe_matrix_state(const TwcProbeWorkspace *work,
                           const unsigned char *original, uint32_t matrix_address,
                           TwcProbeReport *out);
int twc_probe_flag_state(const TwcProbeWorkspace *work,
                         const unsigned char *original, uint16_t expected,
                         TwcProbeReport *out);
int twc_probe_guards(const TwcProbeWorkspace *work, TwcProbeReport *out);
int twc_probe_call_context(const TwcCallTrace *call, TwcProbeReport *out);

/* Only these two verified snippets may be passed; this is not a generic ABI. */
uint32_t twc_probe_call_original(const void *entry, void *gbr,
                                  TwcCallTrace *trace);

#endif
