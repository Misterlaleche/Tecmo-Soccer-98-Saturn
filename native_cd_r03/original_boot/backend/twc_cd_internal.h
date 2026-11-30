#ifndef TWC_CD_INTERNAL_H
#define TWC_CD_INTERNAL_H
#include "twc_cd.h"
typedef __UINTPTR_TYPE__ twc_cd_uptr;
extern twc_cd_u8 twc_cd_scratch[TWC_CD_SECTOR_BYTES];
void twc_cd_reader_reset(void);
int twc_cd_fail(twc_cd_u32 code);
int twc_cd_hw_read_sectors(twc_cd_u32 lba, twc_cd_u32 sectors, twc_cd_u32 *destination);
#if TWC_CONSOLE_MODE
int twc_cd_hw_read_sectors_exact(twc_cd_u32 lba, twc_cd_u32 sectors,
                               twc_cd_u32 *destination, twc_cd_u32 copy_bytes);
#endif
#endif
