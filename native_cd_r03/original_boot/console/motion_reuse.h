#ifndef TWC_MOTION_REUSE_H
#define TWC_MOTION_REUSE_H
#include "../kernel.h"

/* Only for packed catalog entries. A miss preserves both staging and record. */
unsigned twc_motion_reuse(volatile TwcFsRecord *record, unsigned capacity);
#endif
