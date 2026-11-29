#ifndef TWC_CD_SMOKE_H
#define TWC_CD_SMOKE_H

#include "twc_import.h"
#include "backend/twc_cd.h"

enum {
    TWC_CD_SMOKE_WAITING = 0,
    TWC_CD_SMOKE_INIT = 1,
    TWC_CD_SMOKE_FIND = 2,
    TWC_CD_SMOKE_ALLOCATE = 3,
    TWC_CD_SMOKE_READ = 4,
    TWC_CD_SMOKE_VERIFY = 5,
    TWC_CD_SMOKE_FINISHED = 6
};

enum {
    TWC_CD_SMOKE_OK = 0,
    TWC_CD_SMOKE_INIT_FAILED = 1,
    TWC_CD_SMOKE_FIND_FAILED = 2,
    TWC_CD_SMOKE_BAD_LENGTH = 3,
    TWC_CD_SMOKE_NO_MEMORY = 4,
    TWC_CD_SMOKE_READ_FAILED = 5,
    TWC_CD_SMOKE_BAD_FINGERPRINT = 6,
    TWC_CD_SMOKE_BAD_GUARDS = 7
};

/* All words are unsigned 32-bit, in native big-endian order. */
typedef struct TwcCdSmokeEvidence {
    TwcU32 magic;
    TwcU32 version;
    TwcU32 bytes;
    TwcU32 phase;
    TwcU32 attempts;
    TwcU32 error;
    TwcU32 started_frame;
    TwcU32 finished_frame;
    TwcU32 takeover_started;
    TwcU32 init_result;
    TwcU32 find_result;
    TwcU32 read_result;
    TwcU32 file_lba;
    TwcU32 file_bytes;
    TwcU32 required_bytes;
    TwcU32 expected_fnv1a32;
    TwcU32 actual_fnv1a32;
    TwcU32 allocation_base;
    TwcU32 payload_address;
    TwcU32 allocation_bytes;
    TwcU32 capacity;
    TwcU32 guard_before_a;
    TwcU32 guard_before_b;
    TwcU32 guard_after_a;
    TwcU32 guard_after_b;
    TwcU32 guards_intact;
    TwcU32 buffer_released;
    TwcU32 passed;
    TwcU32 sdk_cd_files_at_takeover;
    TwcU32 sdk_cd_bytes_at_takeover;
    TwcCdReport backend;
} TwcCdSmokeEvidence;

extern volatile TwcCdSmokeEvidence twc_cd_smoke;
void twc_cd_smoke_run(TwcU32 frame, TwcU32 sdk_files, TwcU32 sdk_bytes);

#endif
