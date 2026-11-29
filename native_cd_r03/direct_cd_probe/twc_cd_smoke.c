#include "twc_cd_smoke.h"

#define TITLE_BYTES 315936u
#define TITLE_FNV 0x70595bddu
#define GUARD_A 0x74637733u
#define GUARD_B 0xa5c35a3cu

volatile TwcCdSmokeEvidence twc_cd_smoke __attribute__((used, externally_visible)) = {
    .magic = 0x54434333u, /* TCC3 */
    .version = 1u,
    .bytes = sizeof(TwcCdSmokeEvidence),
    .required_bytes = TITLE_BYTES,
    .expected_fnv1a32 = TITLE_FNV,
    .init_result = 0xffffffffu,
    .find_result = 0xffffffffu,
    .read_result = 0xffffffffu
};

static void snapshot_backend(void)
{
    TwcU32 i;
    const volatile TwcU32 *source = (const volatile TwcU32 *)&twc_cd_status;
    volatile TwcU32 *target = (volatile TwcU32 *)&twc_cd_smoke.backend;
    for (i = 0u; i < sizeof(TwcCdReport) / sizeof(TwcU32); ++i)
        target[i] = source[i];
}

void twc_cd_smoke_run(TwcU32 frame, TwcU32 sdk_files, TwcU32 sdk_bytes)
{
    TwcCdFile file;
    unsigned char *allocation = JO_NULL;
    unsigned char *payload = JO_NULL;
    TwcU32 *before = JO_NULL, *after = JO_NULL;
    int result;

    if (twc_cd_smoke.attempts != 0u)
        return;
    twc_cd_smoke.attempts = 1u;
    twc_cd_smoke.started_frame = frame;
    twc_cd_smoke.sdk_cd_files_at_takeover = sdk_files;
    twc_cd_smoke.sdk_cd_bytes_at_takeover = sdk_bytes;
    twc_cd_smoke.phase = TWC_CD_SMOKE_INIT;
    twc_cd_smoke.takeover_started = 1u;
    result = twc_cd_init();
    twc_cd_smoke.init_result = (TwcU32)result;
    if (result != 0) {
        twc_cd_smoke.error = TWC_CD_SMOKE_INIT_FAILED;
        goto finished;
    }
    twc_cd_smoke.phase = TWC_CD_SMOKE_FIND;
    result = twc_cd_find_root("TITLE_W.BIN", &file);
    twc_cd_smoke.find_result = (TwcU32)result;
    if (result != 0) {
        twc_cd_smoke.error = TWC_CD_SMOKE_FIND_FAILED;
        goto finished;
    }
    twc_cd_smoke.file_lba = file.lba;
    twc_cd_smoke.file_bytes = file.size;
    if (file.size != TITLE_BYTES) {
        twc_cd_smoke.error = TWC_CD_SMOKE_BAD_LENGTH;
        goto finished;
    }

    twc_cd_smoke.phase = TWC_CD_SMOKE_ALLOCATE;
    /* Eight guard bytes on each side. The trailing guard also supplies at
     * least one spare byte; the native backend must never write a terminator. */
    allocation = jo_malloc(TITLE_BYTES + 16u);
    if (allocation == JO_NULL) {
        twc_cd_smoke.error = TWC_CD_SMOKE_NO_MEMORY;
        goto finished;
    }
    payload = allocation + 8u;
    before = (TwcU32 *)allocation;
    after = (TwcU32 *)(payload + TITLE_BYTES);
    before[0] = GUARD_A;
    before[1] = GUARD_B;
    after[0] = GUARD_B;
    after[1] = GUARD_A;
    jo_memset(payload, 0xa5, TITLE_BYTES);
    twc_cd_smoke.allocation_base = (TwcU32)allocation;
    twc_cd_smoke.payload_address = (TwcU32)payload;
    twc_cd_smoke.allocation_bytes = TITLE_BYTES + 16u;
    twc_cd_smoke.capacity = TITLE_BYTES;
    twc_cd_smoke.phase = TWC_CD_SMOKE_READ;
    result = twc_cd_read_bytes(file.lba, file.size, payload, TITLE_BYTES);
    twc_cd_smoke.read_result = (TwcU32)result;
    twc_cd_smoke.phase = TWC_CD_SMOKE_VERIFY;
    twc_cd_smoke.guard_before_a = before[0];
    twc_cd_smoke.guard_before_b = before[1];
    twc_cd_smoke.guard_after_a = after[0];
    twc_cd_smoke.guard_after_b = after[1];
    twc_cd_smoke.guards_intact = before[0] == GUARD_A && before[1] == GUARD_B &&
                                after[0] == GUARD_B && after[1] == GUARD_A;
    if (result != 0)
        twc_cd_smoke.error = TWC_CD_SMOKE_READ_FAILED;
    else {
        twc_cd_smoke.actual_fnv1a32 = twc_fnv1a32(payload, TITLE_BYTES);
        if (twc_cd_smoke.actual_fnv1a32 != TITLE_FNV)
            twc_cd_smoke.error = TWC_CD_SMOKE_BAD_FINGERPRINT;
    }
    if (twc_cd_smoke.guards_intact == 0u && twc_cd_smoke.error == 0u)
        twc_cd_smoke.error = TWC_CD_SMOKE_BAD_GUARDS;
    jo_free(allocation);
    twc_cd_smoke.buffer_released = 1u;

finished:
    snapshot_backend();
    twc_cd_smoke.passed = twc_cd_smoke.error == 0u && twc_cd_smoke.read_result == 0u &&
                          twc_cd_smoke.actual_fnv1a32 == TITLE_FNV &&
                          twc_cd_smoke.guards_intact != 0u && twc_cd_smoke.buffer_released != 0u;
    /* This call is synchronous within one game callback: these frame values
     * bracket the callback, not elapsed VBLANK time. Hardware counters below
     * measure the actual native commands and sector transfers. */
    twc_cd_smoke.finished_frame = frame;
    twc_cd_smoke.phase = TWC_CD_SMOKE_FINISHED;
}
