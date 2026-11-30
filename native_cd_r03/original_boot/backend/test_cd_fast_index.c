/* Host ISO fixture independent of the reader's packed storage representation. */
#include "twc_cd_internal.h"
#include <stdio.h>
#include <string.h>

static unsigned char pvd[2048], directory[8192];
static unsigned used, io, failed_lba, checks, failures;
static void check(int yes, const char *label)
{ ++checks; if (!yes) { ++failures; printf("FAIL %s\n", label); } }
static void both(unsigned char *p, unsigned value)
{
    p[0]=value; p[1]=value>>8; p[2]=value>>16; p[3]=value>>24;
    p[4]=value>>24; p[5]=value>>16; p[6]=value>>8; p[7]=value;
}
static unsigned add(const char *name, unsigned lba, unsigned bytes)
{
    unsigned len=(unsigned)strlen(name), count=(33+len+2+1)&~1u, at;
    unsigned char *p;
    if ((used&2047)+count>2048) used=(used+2047)&~2047u;
    at=used; p=directory+at; p[0]=(unsigned char)count;
    both(p+2,lba); both(p+10,bytes); p[32]=(unsigned char)(len+2);
    memcpy(p+33,name,len); p[33+len]=';'; p[34+len]='1'; used+=count;
    return at;
}
int twc_cd_hw_read_sectors(twc_cd_u32 lba, twc_cd_u32 n, twc_cd_u32 *dst)
{
    ++io;
    if (lba==failed_lba) return twc_cd_fail(0xfeed);
    if (n!=1) return twc_cd_fail(0xbad);
    if (lba==16) memcpy(dst,pvd,2048);
    else if (lba>=20 && lba<24) memcpy(dst,directory+(lba-20)*2048,2048);
    else return twc_cd_fail(0xbad);
    return 0;
}
int twc_cd_hw_read_sectors_exact(twc_cd_u32 lba, twc_cd_u32 n, twc_cd_u32 *dst, twc_cd_u32 bytes)
{ if (bytes!=2048) return twc_cd_fail(0xbad); return twc_cd_hw_read_sectors(lba,n,dst); }

static void fixture(void)
{
    static const char *named[]={"PROGRAM.BIN","CONSOLE.BIN","MSG_OUT.DAT","SG_DRV.DAT",
        "SE_06.BIN","SE_06.SEQ","CEL_OUT.DAT","TEXGM.DAT","MOTION.DAT","CUP_CEL.DAT",
        "POL_CUP.DAT","CEL_VIEW.DAT","MSG_VIEW.DAT","FIELD6.DAT","MSG_IN.DAT",
        "TEXSTDM1.DAT","STDM1.DAT","CEL_VS.DAT","MSG_VS.DAT","SE_00.BIN",
        "SE_00.SEQ","SE_03.BIN","SE_03.SEQ"};
    unsigned i; char name[32];
    memset(directory,0,sizeof(directory)); memset(pvd,0,sizeof(pvd));
    used=io=failed_lba=0; twc_cd_reader_reset();
    pvd[0]=1; memcpy(pvd+1,"CD001",5); pvd[6]=1;
    pvd[156]=34; pvd[181]=2; both(pvd+158,20); both(pvd+166,8192);
    add("OTHER.DAT",77,8); add("OTHER.DAT",78,12);
    add("STREAMS.BIN",90,8192);
    for(i=0;i<23;++i) add(named[i],100+i,4096+i*4);
    for(i=0;i<19;++i) {
        sprintf(name,"TEXTM%u.DAT",i); add(name,200+i,55668);
        sprintf(name,"TEXHM%u.DAT",i); add(name,300+i,55668);
        sprintf(name,"BG_TM%02u.BIN",i); add(name,400+i,8000+i*4);
    }
    for(i=0;i<5;++i) { sprintf(name,"SORA%u.DAT",i); add(name,500+i,16000); }
    for(i=0;i<3;++i) { sprintf(name,"TEXGK%u.DAT",i); add(name,600+i,32000); }
    add("TEXTM1.DAT",999,16); /* First match must remain authoritative. */
    add("TEXTM01.DAT",700,12); add("BG_TM1.BIN",701,16);
    add("TEXTM19.DAT",702,20); add("TEXTM1.BIN",703,24);
}

static void check_title_extents(void)
{
    TwcCdFile file;
    unsigned before, first, malformed;

    fixture();
    add("TECMO.DAT",800,8192);
    add("CEL_IN.DAT",801,16384);
    add("TITLE_W.BIN",8190,1048572);
    add("TECMO.DAT",803,4096);
    check(twc_cd_find_root("OTHER.DAT",&file)==0 && io==5,
          "unrelated lookup validates the entire root before title lookups");
    before=io;
    check(twc_cd_find_root("TECMO.DAT",&file)==0 && file.lba==800 && file.size==8192,
          "TECMO keeps the first matching extent");
    check(twc_cd_find_root("CEL_IN.DAT",&file)==0 && file.lba==801 && file.size==16384,
          "CEL_IN has its own extent");
    check(twc_cd_find_root("TITLE_W.BIN",&file)==0 && file.lba==8190 && file.size==1048572,
          "TITLE_W keeps the largest representable raw extent exact");
#if TWC_CONSOLE_CD_COMPRESSION
    check(io==before,"title extents are cached after the first validated root scan");
#else
    check(io>before,"raw mode resolves title extents through the root scan");
#endif

    fixture();
    first=add("TECMO.DAT",800,8192);
    malformed=add("TITLE_W.BIN",801,16384);
    directory[malformed+6]^=1;
#if TWC_CONSOLE_CD_COMPRESSION
    check(twc_cd_find_root("OTHER.DAT",&file)<0 && twc_cd_status.code==TWC_CD_BAD_DIRECTORY,
          "mismatched byte orders in a title extent block unrelated cold lookups");
#else
    check(twc_cd_find_root("OTHER.DAT",&file)==0,"raw mode skips unrelated extents");
    check(twc_cd_find_root("TITLE_W.BIN",&file)<0 && twc_cd_status.code==TWC_CD_BAD_DIRECTORY,
          "raw title lookup rejects mismatched extent byte orders");
#endif
    directory[malformed+6]^=1;
    both(directory+first+2,802);
    before=io;
#if TWC_CONSOLE_CD_COMPRESSION
    check(twc_cd_find_root("TECMO.DAT",&file)==0 && file.lba==802 && io-before==4,
          "retry discards title extents from a partial root scan");
#else
    check(twc_cd_find_root("TECMO.DAT",&file)==0 && file.lba==802 && io>before,
          "raw mode reads the title extent from the directory");
#endif
    check(twc_cd_find_root("CEL_IN.DAT",&file)<0 && twc_cd_status.code==TWC_CD_NOT_FOUND,
          "absent title extent reports file not found");
}

static void check_unrepresentable_title_extents(void)
{
    TwcCdFile file;
    unsigned before;

    fixture();
    add("TECMO.DAT",800,8193);
    add("CEL_IN.DAT",801,1048576);
    add("TITLE_W.BIN",8191,16384);
    check(twc_cd_find_root("OTHER.DAT",&file)==0,"prewarm root with unrepresentable title extents");
    before=io;
    check(twc_cd_find_root("TECMO.DAT",&file)==0 && file.lba==800 && file.size==8193 && io>before,
          "unaligned title extent falls back to the exact root entry");
    before=io;
    check(twc_cd_find_root("CEL_IN.DAT",&file)==0 && file.lba==801 && file.size==1048576 && io>before,
          "oversize title extent falls back to the exact root entry");
    before=io;
    check(twc_cd_find_root("TITLE_W.BIN",&file)==0 && file.lba==8191 && file.size==16384 && io>before,
          "large title LBA falls back to the exact root entry");
}

int main(void)
{
    TwcCdFile file; unsigned i, before, malformed; char name[32];
    fixture();
    check(twc_cd_kit_key(0)==0 && twc_cd_kit_key("")==0,"empty kit key rejected");
    for (i=0;i<19;++i) {
        sprintf(name,"TEXTM%u.DAT",i);
        check(twc_cd_kit_key(name)==i+1,"home exact key");
        sprintf(name,"TEXHM%u.DAT",i);
        check(twc_cd_kit_key(name)==i+20,"away exact key");
    }
    check(twc_cd_kit_key("TEXTM01.DAT")==0 && twc_cd_kit_key("TEXTM19.DAT")==0
          && twc_cd_kit_key("TEXTM1.BIN")==0 && twc_cd_kit_key("textm1.dat")==0
          && twc_cd_kit_key("BG_TM00.BIN")==0,"invalid names cannot alias a kit");
    check(twc_cd_kit_key("TECMO.DAT")==0 && twc_cd_kit_key("CEL_IN.DAT")==0
          && twc_cd_kit_key("TITLE_W.BIN")==0,"title singletons cannot alias a kit");
    check(twc_cd_find_root("OTHER.DAT",&file)==0 && file.lba==77, "cold unknown keeps first duplicate");
    check(io==5,"cold lookup reads PVD and entire four-sector directory once");
    before=io;
    for(i=0;i<19;++i) {
        sprintf(name,"TEXTM%u.DAT",i);
        check(twc_cd_find_root(name,&file)==0 && file.lba==200+i && file.size==55668,"home kits exact extent");
        sprintf(name,"TEXHM%u.DAT",i);
        check(twc_cd_find_root(name,&file)==0 && file.lba==300+i,"away kits exact extent");
        sprintf(name,"BG_TM%02u.BIN",i);
        check(twc_cd_find_root(name,&file)==0 && file.lba==400+i,"two-digit team banners exact extent");
    }
    check(twc_cd_find_root("MSG_VS.DAT",&file)==0 && file.lba==118,"VS message cached");
    check(twc_cd_find_root("CEL_VS.DAT",&file)==0 && file.lba==117,"VS cells cached");
    check(twc_cd_find_root("SORA4.DAT",&file)==0 && file.lba==504,"last SORA extent cached");
    check(twc_cd_find_root("TEXGK2.DAT",&file)==0 && file.lba==602,"last goalkeeper extent cached");
#if TWC_CONSOLE_CD_COMPRESSION
    check(twc_cd_find_root("STREAMS.BIN",&file)==0 && file.lba==90, "stream container extent cached");
#else
    check(twc_cd_find_root("PROGRAM.BIN",&file)==0 && file.lba==100, "raw program extent cached");
#endif
    check(io==before,"all hot lookups issue no metadata read after prewarm");
    check(twc_cd_find_root("TEXTM01.DAT",&file)==0 && file.lba==700,"leading zero cannot alias TEXTM1");
    check(twc_cd_find_root("BG_TM1.BIN",&file)==0 && file.lba==701,"short banner cannot alias BG_TM01");
    check(twc_cd_find_root("TEXTM19.DAT",&file)==0 && file.lba==702,"out-of-family numeric name falls back");
    check(twc_cd_find_root("TEXTM1.BIN",&file)==0 && file.lba==703,"extension cannot alias cached DAT");
    check(twc_cd_find_root("textm1.dat",&file)<0 && twc_cd_status.code==TWC_CD_NOT_FOUND,"case remains exact");
    fixture(); failed_lba=22;
    check(twc_cd_find_root("TEXTM0.DAT",&file)<0 && twc_cd_status.code==0xfeed,"late directory I/O failure propagates");
    failed_lba=0; before=io;
    check(twc_cd_find_root("TEXTM0.DAT",&file)==0 && file.lba==200 && io-before==4,"partial cache never published");
    fixture(); malformed=add("LATE.DAT",800,16); directory[malformed]=1;
    check(twc_cd_find_root("TEXTM0.DAT",&file)<0 && twc_cd_status.code==TWC_CD_BAD_DIRECTORY,"late malformed record blocks publication");
    directory[malformed]=0; before=io;
    check(twc_cd_find_root("TEXTM0.DAT",&file)==0 && io-before==4,"retry validates the full directory");
    twc_cd_reader_reset(); before=io;
    check(twc_cd_find_root("TEXTM0.DAT",&file)==0 && io-before==5,"mount reset invalidates metadata and extents");
    fixture();
    /* The first directory entry can be made a supported name with an odd size. */
    memcpy(directory+33,"SORA9.DAT",9);
    check(twc_cd_find_root("SORA9.DAT",&file)==0 && file.lba==77,"unknown numeric family member does not alias");
    check(twc_cd_find_root(0,&file)<0 && twc_cd_status.code==TWC_CD_BAD_NAME,"null name rejected");
#if TWC_CONSOLE_CD_COMPRESSION
    fixture();
    for (i=0;i<used;++i) if (i+12<=used && !memcmp(directory+i,"TEXTM1.DAT;1",12)) directory[i+11]='2';
    check(twc_cd_find_root("TEXTM1.DAT",&file)==0 && file.lba==(TWC_CD_FILE_PACKED|201),"version2 cold lookup carries explicit encoding bit");
    before=io;
    check(twc_cd_find_root("TEXTM1.DAT",&file)==0 && file.lba==(TWC_CD_FILE_PACKED|201) && io==before,"encoding flag survives cached extent");
    check(twc_cd_find_root("TEXHM1.DAT",&file)==0 && file.lba==301,"raw file never acquires encoding bit");
    fixture();
    for (i=0;i<used;++i) if (i+12<=used && !memcmp(directory+i,"TEXTM1.DAT;1",12)) {
        both(directory+i-31,8191); directory[i+11]='2'; break;
    }
    check(twc_cd_find_root("TEXTM1.DAT",&file)==0 && file.lba==(TWC_CD_FILE_PACKED|8191),"large packed extent falls back without aliasing");
    before=io;
    check(twc_cd_find_root("TEXTM1.DAT",&file)==0 && file.lba==(TWC_CD_FILE_PACKED|8191) && io>before,"large cached sentinel retains packed metadata on scan");
    fixture();
    for (i=0;i<used;++i) if (i+12<=used && !memcmp(directory+i,"TEXTM1.DAT;1",12)) {
        both(directory+i-31,8190); break;
    }
    check(twc_cd_find_root("TEXTM1.DAT",&file)==0 && file.lba==8190,"last representable raw extent exact");
    before=io;
    check(twc_cd_find_root("TEXTM1.DAT",&file)==0 && file.lba==8190 && io==before,"last raw extent never acquires packed flag");
#endif
    check_title_extents();
    check_unrepresentable_title_extents();
    printf("%u checks, %u failures (exact-name ISO cache)\n",checks,failures);
    return failures!=0;
}
