#ifndef TWC_KIT_CACHE_H
#define TWC_KIT_CACHE_H

#define TWC_KIT_CACHE_BASE 0x002c0000u
#define TWC_KIT_CACHE_END 0x002f0000u
#define TWC_KIT_CACHE_BYTES 55668u
#define TWC_KIT_CACHE_SLOTS 3u
#define TWC_KIT_CACHE_META 0x002effc0u

/* The only persistent state outside the audited selector-only reservation.
 * Zero means inactive;1..3 mean active and encode the next FIFO slot plus one.
 * Reset drops ownership; it must never touch low RAM outside that lifetime. */
extern volatile unsigned twc_kit_cache_active;
void twc_kit_cache_reset(void);

/* Call for EVERY ordinary file read before any write to dst, not just kits.
 * Every non-kit read and any other lifetime/staging base invalidates ownership.
 * A hit copies exactly 55668 bytes to an original kit staging base with enough room
 * and supplies the original verified FNV. The reader must hash dst and compare
 * it with that FNV before publishing success or allowing an importer to run.
 * The kernel's capacity may extend beyond that exact write; it is not file size.
 * Miss returns 0 without modifying dst or expected_fnv. No CD calls occur here.
 * Only the exact P1/P2 single-player selector wait frames are accelerated. */
unsigned twc_kit_cache_get(const char *name, void *dst, unsigned capacity,
                          unsigned *expected_fnv);

/* Publish only after successful real read/decompression and FNV verification.
 * Exact TEXTM/TEXHM0..18.DAT names, size 55668 and original staging bases
 *0028c000/0029a000 are required. No failed or partial read is put. Three slots
 * use FIFO replacement; hits and updates of existing keys preserve its cursor. */
void twc_kit_cache_put(const char *name, const void *src, unsigned size,
                       unsigned verified_fnv);

#endif
