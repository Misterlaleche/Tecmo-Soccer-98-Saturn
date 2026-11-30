#include <assert.h>
#include <stdio.h>
#include <string.h>

static unsigned char bytes[272];
static const volatile unsigned char *first, *limit;
static unsigned byte_reads, word_reads;

unsigned char read_byte(const volatile unsigned char *p)
{
    assert(p >= first && p < limit); ++byte_reads; return *p;
}
unsigned read_word(const volatile unsigned char *p)
{
    unsigned word;
    assert(!((unsigned long)p & 3u) && p >= first && p+4 <= limit);
    ++word_reads; memcpy(&word,(const void *)p,4); return word;
}
#define TWC_FNV_READ8(p) read_byte(p)
#define TWC_FNV_READ32(p) read_word(p)
#include "twc_fnv.h"

static unsigned reference(const unsigned char *p, unsigned n)
{
    unsigned h=2166136261u;
    while(n--) h=(h^*p++)*16777619u;
    return h;
}

int main(void)
{
    unsigned offset,n,i,head;
    for(i=0;i<sizeof(bytes);++i) bytes[i]=(unsigned char)(i*73u+19u);
    for(offset=0;offset<4;++offset) for(n=0;n<=260;++n) {
        first=bytes+offset;limit=first+n;byte_reads=word_reads=0;
        assert(twc_fnv1a32(first,n)==reference(bytes+offset,n));
        head=(4u-((unsigned long)first&3u))&3u;if(head>n)head=n;
        assert(word_reads==(n-head)/4u);
        assert(byte_reads==head+(n-head)%4u);
    }
    first=(const unsigned char *)"hello";limit=first+5;
    assert(twc_fnv1a32(first,5)==0x4f9f2cabu);
    assert(twc_fnv1a32(0,0)==0x811c9dc5u);
    puts("1044 alignment/length cases: exact FNV, bounded reads, aligned wide access");
    return 0;
}
