#include "transport.h"
#include "lz_codec.h"
#include "twc_cd.h"
#include "twc_console.h"

struct TwcStreamPart { unsigned offset, stored, raw, fnv; };
#include "streams_generated.h"

void twc_transport_unpack(unsigned index, void *destination)
{
    const struct TwcStreamPart *part;
    TwcCdFile file;
    unsigned bytes, expected;
    if (index >= sizeof(parts) / sizeof(parts[0]))
        twc_console_fault(0x54424001u, index);
    part = &parts[index];
    if (twc_cd_find_root("STREAMS.BIN", &file))
        twc_console_fault(0x54424002u, twc_cd_status.code);
    if (file.size != TWC_STREAM_FILE_BYTES || (file.lba & TWC_CD_FILE_PACKED))
        twc_console_fault(0x54424003u, index);
    bytes = part->stored;
    /* read_at checks offset, remaining file bytes, destination and capacity
     * before transferring. The same logical span bounds the in-place decoder. */
    if (twc_cd_read_at(file.lba, file.size, part->offset, destination, bytes, part->raw))
        twc_console_fault(0x54424004u, twc_cd_status.code);
    expected = twc_lz_unpack(destination, &bytes, part->raw);
    if (bytes != part->raw || expected != part->fnv)
        twc_console_fault(0x54424005u, index);
}
