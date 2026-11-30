#ifndef TWC_AUDIO_REUSE_H
#define TWC_AUDIO_REUSE_H
#include "../kernel.h"

/* Call after the normal file lookup and capacity check. On a miss there
 * are no writes. On a hit, restore only the audited padding, mark LBA=0
 * and return the FNV required by the common whole-file verification. */
unsigned twc_audio_reuse(volatile TwcFsRecord *record);
#endif
