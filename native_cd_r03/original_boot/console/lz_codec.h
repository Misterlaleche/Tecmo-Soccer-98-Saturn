#ifndef TWC_LZ_CODEC_H
#define TWC_LZ_CODEC_H
#define TWC_LZ_MAGIC 0x54575a31u /* TWZ1, backwards stream, footer v1. */
#define TWC_MOTION_MAGIC 0x54575a32u /* TWZ2, MOTION residuals with original logical FNV. */
#define TWC_LZ_ERROR (~0u)
/* Read a complete wrapped asset into destination, then expand in place.
 * capacity is the ownership boundary, not just the size of the CD file.
 * Success changes *bytes to original size and returns its expected FNV32.
 * The caller must compare that FNV before publishing READ_DONE.
 * Zero and all-ones FNV are reserved and rejected by the encoder/decoder. */
/* Word-aligned destination and stored byte count; invalid input writes nothing
 * until alignment, footer and capacity have been checked. */
unsigned twc_lz_unpack(void *destination, unsigned *bytes, unsigned capacity);
#endif
