#ifndef TWC_RUNTIME_H
#define TWC_RUNTIME_H

#include "twc_import.h"

enum {
    TWC_PHASE_BOOT = 0,
    TWC_PHASE_BLACK = 1,
    TWC_PHASE_LOADING = 2,
    TWC_PHASE_FADE_IN = 3,
    TWC_PHASE_HOLD = 4,
    TWC_PHASE_FADE_OUT = 5,
    TWC_PHASE_ERROR = 255
};

typedef struct TwcRuntimeEvidence {
    TwcU32 magic;
    TwcU32 version;
    TwcU32 bytes;
    TwcU32 phase;
    TwcU32 frame;
    TwcU32 phase_frame;
    TwcU32 resource_id;
    TwcU32 pending_id;
    TwcU32 transition_requests;
    TwcU32 resources_completed;
    TwcU32 completed_resource_mask;
    TwcU32 error;
    TwcU32 keys_down;
    TwcU32 keys_held;
    TwcU32 manual_transitions;
    TwcU32 auto_transitions;
    TwcU32 diagnostics;
    TwcU32 screen_width;
    TwcU32 screen_height;
    TwcU32 brightness_signed;
    TwcU32 cd_physical_bytes;
    TwcU32 cd_files;
    TwcU32 cd_vblanks;
    TwcU32 logical_bytes_loaded;
    TwcU32 last_logical_bytes;
    TwcU32 last_fnv1a32;
    TwcU32 held_frames;
    TwcU32 texture_count;
    TwcU32 heap_percent;
    TwcU32 resident_cpu_resource_bytes;
} TwcRuntimeEvidence;

extern volatile TwcRuntimeEvidence twc_runtime;

#endif
