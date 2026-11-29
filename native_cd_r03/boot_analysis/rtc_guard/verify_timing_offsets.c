/* Compile-only proof of the linker alias offsets used by begin688. */
#include "twc_stv_bridge.h"
#include "twc_native_backup.h"
typedef char frame_clock_is_at_36[
    __builtin_offsetof(TwcStvFrameState, clock_counter) == 36 ? 1 : -1];
typedef char backup_error_is_at_548[
    __builtin_offsetof(TwcNativeBackup, last_error) == 548 ? 1 : -1];
typedef char frame_stays_48_bytes[sizeof(TwcStvFrameState) == 48 ? 1 : -1];
typedef char backup_stays_552_bytes[sizeof(TwcNativeBackup) == 552 ? 1 : -1];
