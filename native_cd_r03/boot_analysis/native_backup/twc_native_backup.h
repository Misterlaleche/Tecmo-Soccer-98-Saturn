#ifndef TWC_NATIVE_BACKUP_H
#define TWC_NATIVE_BACKUP_H

/* Native, volatile home-console replacement for the audited ST-V score and
 * statistics services. All addresses below are logical tokens, never Saturn
 * pointers. The caller serializes these operations against slot610/664. */
typedef unsigned char TwcBackupU8;
typedef unsigned int TwcBackupU32;

#define TWC_BACKUP_GAME_BASE 0x20180100u
#define TWC_BACKUP_STATS_BASE 0x20183d80u
#define TWC_BACKUP_GAME_BYTES 512u
#define TWC_BACKUP_STATS_BYTES 32u

#define TWC_BACKUP_BAD_SLOT 0x63c1u
#define TWC_BACKUP_BAD_MODE 0x6441u
#define TWC_BACKUP_BAD_ADDRESS 0x6442u
#define TWC_BACKUP_BAD_COMMAND 0x6881u

typedef struct TwcNativeBackup {
    TwcBackupU8 game[TWC_BACKUP_GAME_BYTES];
    TwcBackupU8 stats[TWC_BACKUP_STATS_BYTES];
    TwcBackupU32 elapsed_total;
    TwcBackupU32 last_error;
} TwcNativeBackup;

/* b and window must be valid, non-overlapping caller-owned objects. window is
 * the same cached 0x300-byte private ST-V window used by the input bridge.
 * init clears scores and total time, then installs selected statistics ID.
 * A zero score block is deliberately INVALID to original checksum4a20, so the
 * original game initializes its own defaults. No physical backup is accessed. */
int twc_backup_init(TwcNativeBackup *b, const volatile TwcBackupU8 *window);

/* 63c: only fresh slot0 is implemented. 0 plus nonzero last_error on failure.
 * 644: modes0/1 read16/32, modes2/3 write16/32 through the odd-byte bus layout.
 * game and selected statistics tokens are bounded; others report an error.
 * last_error is reset on EVERY invocation; the wrapper must trap on nonzero.
 * Successful write16 returns the observed original dispatch-table token;
 * write32 returns0. Other caller-clobbered registers/T are not an ABI promise. */
TwcBackupU32 twc_backup_base(TwcNativeBackup *b, unsigned slot);
TwcBackupU32 twc_backup_access(TwcNativeBackup *b, unsigned mode,
                              TwcBackupU32 address, TwcBackupU32 value);

/* 674: reset only the selected32-byte statistics record; game scores and
 * global elapsed time remain intact. ID comes from window+0xb8, corresponding
 * to original W060006b8. Physical checksum/mirror is replaced by private RAM. */
int twc_backup_reset_stats(TwcNativeBackup *b,
                           const volatile TwcBackupU8 *window);

/* 688: commands00,01,10,11,20,21 are the audited game call set. Pass the
 * canonical TwcStvFrameState.clock_counter by value. Timestamp cells are
 * window+230/+234/+240; successful calls set original dirty byte window+53.
 * Slot640 itself should return that same frame.clock_counter directly.
 * Both functions return0 on success or a negative diagnostic error.
 * Units are BIOS clock units; no conversion to seconds is assumed. */
int twc_backup_timing(TwcNativeBackup *b, volatile TwcBackupU8 *window,
                      unsigned command, TwcBackupU32 clock_counter);

/* Optional slot664 integration: after an accepted start, count one start and
 * a continue when session byte828/829 was nonzero before consumption. Call
 * once only after the original gameplay transaction has succeeded. */
void twc_backup_record_start(TwcNativeBackup *b, unsigned continued);

#endif
