#ifndef TWC_TRANSPORT_H
#define TWC_TRANSPORT_H

enum { TWC_STREAM_ACCT, TWC_STREAM_CAPA, TWC_STREAM_MOTION_PREFIX, TWC_STREAM_MOTION_PATCH };
/* Destination owns the selected part's full logical span. Success returns
 * decoded bytes in place. The importer still verifies the destination FNV. */
void twc_transport_unpack(unsigned index, void *destination);

#endif
