#ifndef TWC_CRT_MATH_H
#define TWC_CRT_MATH_H

/* Pure arithmetic over ordinary RAM. No MMIO, global state, DMA, or addresses.
 * A logical CRT step is two output dots/lines in this game's 704x448 mode;
 * the rotational background evaluates one sample for that same step. */
typedef unsigned char TwcCrtByte;
typedef unsigned int TwcCrtWord;
typedef char TwcCrtWordIs32Bits[(sizeof(TwcCrtWord) == 4u) ? 1 : -1];

#define TWC_CRT_ROTATION_TABLE_BYTES 0x60u

/* Translate one Sega big-endian rotation parameter table in ordinary RAM.
 * Changes only Xst (+00), Yst (+04), KAst (+54). A/B tables must both be
 * processed, each from an unmodified source every published frame.
 * The increments' unused bits are ignored exactly as by the VDP2.
 * This routine is not a VRAM byte writer: the caller must publish the three
 * changed words using legal MMIO widths after the original DMA completes. */
void twc_crt_transform(TwcCrtByte rotation_table[TWC_CRT_ROTATION_TABLE_BYTES],
                       int dx_logical, int dy_logical);

/* SCXIN/SCXDN or SCYIN/SCYDN packed as a native unsigned 32-bit value.
 * increment is the corresponding ZMXIN/ZMXDN or ZMYIN/ZMYDN pair.
 * native_offset is in output dots/lines, so callers use 2*logical_offset.
 * Y applies when vertical line scrolling is disabled. With vertical line
 * scrolling enabled the table values already determine source Y instead.
 * Horizontal line zoom needs per-row compensation and is not covered by
 * this constant-increment helper. Original TWC uses SCRCTL=0x0202. */
TwcCrtWord twc_crt_normal_scroll(TwcCrtWord original_scroll,
                                TwcCrtWord coordinate_increment,
                                int native_offset);

/* Rebase one NBG line-scroll table; original_address is the packed LSTA
 * register value (word address, NOT a byte pointer). control is that NBG's
 * SCRCTL byte. Native Y units are as above. Returns 1 if the phase can be
 * represented exactly, 0 if a coarser interval needs an unrepresentable
 * phase; on 0, *translated_address is left unchanged.
 * Only computes an address: caller must ensure clipped exposed margins and
 * valid table storage. It does not translate scroll values or row zoom. */
int twc_crt_line_scroll_translate(TwcCrtWord original_address,
                                  unsigned control, int native_y_offset,
                                  TwcCrtWord *translated_address);

#endif
