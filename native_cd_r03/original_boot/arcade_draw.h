#ifndef TWC_ARCADE_DRAW_H
#define TWC_ARCADE_DRAW_H

/* Code-native artwork at320x224. The caller owns the target and clipping;
 * the built-in loading screen emits only bounded positive rectangles. */
typedef void (*TwcArcadeRect)(void *, unsigned, unsigned, unsigned, unsigned, unsigned short);
#define TWC_ARCADE_RGB(R,G,B) ((unsigned short)(0x8000u | ((R)>>3) | (((G)>>3)<<5) | (((B)>>3)<<10)))
#define TWC_ARCADE_NAVY TWC_ARCADE_RGB(6,12,35)
#define TWC_ARCADE_GOLD TWC_ARCADE_RGB(255,216,48)
#define TWC_ARCADE_ORANGE TWC_ARCADE_RGB(255,139,24)

static inline const unsigned char *twc_arcade_glyph(unsigned c)
{
    static const unsigned char letters[26][7] = {
        {14,17,17,31,17,17,17},{30,17,17,30,17,17,30},{14,17,16,16,16,17,14},
        {30,17,17,17,17,17,30},{31,16,16,30,16,16,31},{31,16,16,30,16,16,16},
        {14,17,16,23,17,17,15},{17,17,17,31,17,17,17},{31,4,4,4,4,4,31},
        {7,2,2,2,18,18,12},{17,18,20,24,20,18,17},{16,16,16,16,16,16,31},
        {17,27,21,21,17,17,17},{17,25,21,19,17,17,17},{14,17,17,17,17,17,14},
        {30,17,17,30,16,16,16},{14,17,17,17,21,18,13},{30,17,17,30,20,18,17},
        {15,16,16,14,1,1,30},{31,4,4,4,4,4,4},{17,17,17,17,17,17,14},
        {17,17,17,17,17,10,4},{17,17,17,21,21,21,10},{17,17,10,4,10,17,17},
        {17,17,10,4,4,4,4},{31,1,2,4,8,16,31}
    };
    static const unsigned char numbers[10][7] = {
        {14,17,19,21,25,17,14},{4,12,4,4,4,4,14},{14,17,1,2,4,8,31},
        {30,1,1,14,1,1,30},{2,6,10,18,31,2,2},{31,16,16,30,1,1,30},
        {14,16,16,30,17,17,14},{31,1,2,4,8,8,8},{14,17,17,14,17,17,14},
        {14,17,17,15,1,1,14}
    };
    static const unsigned char blank[7] = {0,0,0,0,0,0,0};
    static const unsigned char quote[7] = {4,4,8,0,0,0,0};
    if (c >= 'A' && c <= 'Z') return letters[c-'A'];
    if (c >= '0' && c <= '9') return numbers[c-'0'];
    return c == '\'' ? quote : blank;
}

static inline unsigned twc_arcade_width(const char *text, unsigned scale)
{
    unsigned count=0;
    while (text[count]) ++count;
    return count ? (6u*count-1u)*scale : 0u;
}

static inline void twc_arcade_text(TwcArcadeRect rectangle, void *context,
    const char *text, unsigned x, unsigned y, unsigned scale,
    unsigned short top, unsigned short bottom, unsigned slant)
{
    while (*text) {
        const unsigned char *glyph=twc_arcade_glyph((unsigned char)*text++);
        unsigned row,column;
        for (row=0; row<7u; ++row)
            for (column=0; column<5u; ++column)
                if (glyph[row] & (16u>>column))
                    rectangle(context,x+column*scale+(slant ? (6u-row)/2u : 0u),
                              y+row*scale,scale,scale,row<3u ? top : bottom);
        x += 6u*scale;
    }
}

/* Exact floor(done*32/total), without32-bit multiplication overflow. */
static inline unsigned twc_arcade_progress_cells(unsigned done,unsigned total)
{
    unsigned count=0,whole,remainder;
    if (!total) return 0;
    if (done >= total) return 32u;
    whole=total/32u; remainder=total%32u;
    while (count<32u) {
        unsigned n=count+1u;
        if (done < whole*n+(remainder*n+31u)/32u) break;
        count=n;
    }
    return count;
}

static inline void twc_arcade_draw_progress(TwcArcadeRect rectangle,void *context,
                                            unsigned done,unsigned total)
{
    unsigned i,filled=twc_arcade_progress_cells(done,total);
    for (i=0;i<32u;++i) {
        unsigned x=44u+i*232u/32u;
        unsigned width=44u+(i+1u)*232u/32u-x-1u;
        unsigned short top=i<filled ? TWC_ARCADE_GOLD : TWC_ARCADE_RGB(12,26,53);
        unsigned short bottom=i<filled ? TWC_ARCADE_ORANGE : TWC_ARCADE_RGB(9,19,43);
        rectangle(context,x,138u,width,3u,top);
        rectangle(context,x,141u,width,5u,bottom);
    }
}

static inline void twc_arcade_draw_loading(TwcArcadeRect rectangle,void *context,
                                           unsigned done,unsigned total)
{
    unsigned y;
    const char *title="TECMO WORLD CUP '98";
    const char *loading="LOADING";
    const char *wait="PLEASE WAIT";
    rectangle(context,0,0,320,224,TWC_ARCADE_NAVY);
    for (y=0;y<224u;y+=8u)
        rectangle(context,0,y,320,1,TWC_ARCADE_RGB(10,20,48));
    rectangle(context,24,38,272,1,TWC_ARCADE_RGB(39,62,94));
    rectangle(context,24,38,16,1,TWC_ARCADE_GOLD);
    rectangle(context,24,186,272,1,TWC_ARCADE_RGB(39,62,94));
    rectangle(context,280,186,16,1,TWC_ARCADE_GOLD);
    twc_arcade_text(rectangle,context,title,(320u-twc_arcade_width(title,1))/2u,57,1,
                    TWC_ARCADE_RGB(174,191,219),TWC_ARCADE_RGB(174,191,219),0);
    twc_arcade_text(rectangle,context,loading,80,85,4,
                    TWC_ARCADE_RGB(1,3,13),TWC_ARCADE_RGB(1,3,13),1);
    twc_arcade_text(rectangle,context,loading,78,82,4,
                    TWC_ARCADE_GOLD,TWC_ARCADE_ORANGE,1);
    rectangle(context,40,134,240,16,TWC_ARCADE_RGB(84,116,159));
    rectangle(context,41,135,238,14,TWC_ARCADE_RGB(11,24,47));
    twc_arcade_draw_progress(rectangle,context,done,total);
    twc_arcade_text(rectangle,context,wait,(320u-twc_arcade_width(wait,1))/2u,165,1,
                    TWC_ARCADE_RGB(137,169,205),TWC_ARCADE_RGB(137,169,205),0);
}
#endif
