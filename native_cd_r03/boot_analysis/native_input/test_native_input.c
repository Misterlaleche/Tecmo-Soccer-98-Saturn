#include "twc_native_input.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

static unsigned checks;
#define CHECK(X) do { if (!(X)) { fprintf(stderr,"FAIL line%d: %s\n",__LINE__,#X); exit(1); } ++checks; } while (0)
static TwcInputU8 w[0x300];
static TwcNativeInputState s;

static unsigned word(unsigned p) { return ((unsigned)w[p] << 8) | w[p+1]; }
static void fresh(unsigned region) {
    memset(w,0,sizeof(w));
    w[0x60]=0xa5; w[0x61]=0x5a; w[0x62]=0x12; w[0x63]=0x34;
    CHECK(twc_input_init(w,&s,region)==0);
}
static void sample(unsigned a,unsigned b,unsigned c) {
    TwcInputU32 p[6]={a,b,c,0,0,0};
    CHECK(twc_input_poll(w,&s,p)==0);
    CHECK(twc_credit_tick(w,&s)==0);
    CHECK(twc_state_publish(w,&s)==0);
}
static void coin(unsigned mask) { sample(0,0,mask); sample(0,0,0); }

int main(void) {
    unsigned i,old_checks;
    static const unsigned char snapshot[20]={0,0,1,0, 0,0,0,0, 0,0,0,0, 0,0,0,0, 8,0x11,0,0};
    static const unsigned char profile[10]={0x1a,1,1,1,1,1,1,1,0,0};
    TwcInputU32 p[6]={0,0,0,0,0,0};
    fresh(0);
    CHECK(sizeof(s)==88);
    CHECK(s.credit_limit==9 && s.credits==0 && s.remainder==0);
    CHECK(memcmp(w+0x140,snapshot,20)==0);
    CHECK(memcmp(w+0x19c,profile,10)==0);
    CHECK(w[0x60]==0xa5 && w[0x61]==0x5a && w[0x62]==0x12 && w[0x63]==0x34);
    CHECK(w[0x130]==0xff && word(0xb8)==0x1a01);
    CHECK(twc_start_consume(w,&s,0)==0 && twc_start_consume(w,&s,1)==0);
    CHECK(twc_start_consume(w,&s,-1)==0);
    CHECK(twc_start_consume(w,&s,2)==TWC_INPUT_BAD_PLAYER && s.credits==0);

    /* Explicit source-format expectations: current/previous/press/release. */
    sample(0x21,0x84,0x30); /* P1 Up+A+Start; P2 Left+C+Start. */
    CHECK(word(0x108)==0x0481 && word(0x110)==0x0604);
    CHECK(word(0x10a)==0 && word(0x10c)==0x0481 && word(0x10e)==0);
    CHECK(word(0x112)==0 && word(0x114)==0x0604 && word(0x116)==0);
    CHECK(word(0x128)==0x30 && word(0x12c)==0x30);
    CHECK(s.credits==0); /* Start must not manufacture a credit. */
    sample(0x21,0x84,0x30);
    CHECK(word(0x10a)==0x0481 && word(0x10c)==0 && word(0x10e)==0);
    sample(0,0,0);
    CHECK(word(0x10e)==0x0481 && word(0x116)==0x0604 && word(0x12e)==0x30);
    for (i=0x118;i<0x128;++i) CHECK(w[i]==0);

    /* Coin crediting occurs on release; holding cannot repeat. */
    sample(0,0,1);
    sample(0,0,1);
    CHECK(s.credits==0 && s.coins_processed==0);
    sample(0,0,0);
    CHECK(s.credits==1 && s.coins[0]==1 && s.coins[1]==0 && s.credits_awarded==1);
    CHECK(w[0x15f]==1 && w[0x170]==2 && w[0x15d]==1 && w[0x160]==0);
    CHECK(w[0x140]==1 && w[0x143]==2 && w[0x147]==2 && w[0x53]==1);
    CHECK(twc_credit_tick(w,&s)==0 && s.credits==1 && s.coins_processed==1);
    CHECK(twc_start_consume(w,&s,0)==1 && s.credits==0 && s.starts[0]==1);
    CHECK(w[0x140]==1); /* Original service publishes before it decrements. */
    CHECK(twc_state_publish(w,&s)==0 && w[0x143]==0 && w[0x147]==0);
    CHECK(twc_start_consume(w,&s,1)==0 && s.starts[1]==0);
    coin(3);
    CHECK(s.credits==2 && s.coins[0]==2 && s.coins[1]==1);
    w[0x229]=1; w[0x214]=1; w[0x216]=1;
    CHECK(twc_start_consume(w,&s,1)==1 && s.credits==1 && s.continues[1]==1);
    CHECK(word(0x214)==0 && word(0x216)==0);

    /* Cap and queue-full accounting are distinct from credit awards. */
    fresh(0);
    for (i=0;i<20;++i) coin(1);
    CHECK(s.credits==9 && s.credits_awarded==9 && s.coins_processed==20);
    CHECK(s.dropped_notifications==5 && w[0x15d]==15 && w[0x15f]==9);
    fresh(0x4000);
    for (i=0;i<25;++i) coin(2);
    CHECK(s.credit_limit==24 && s.credits==24 && s.credits_awarded==24);
    CHECK(s.coins[1]==25 && s.starts[0]==0 && s.starts[1]==0);

    /* Unsupported or corrupt state stops before a transaction. */
    fresh(0); w[0x195]=1;
    CHECK(twc_input_poll(w,&s,p)==TWC_INPUT_UNSUPPORTED_PROFILE && s.poll_sequence==0);
    CHECK(twc_start_consume(w,&s,0)==TWC_INPUT_UNSUPPORTED_PROFILE && s.credits==0);
    fresh(0); w[0x15e]=16;
    CHECK(twc_credit_tick(w,&s)==TWC_INPUT_BAD_QUEUE && s.credits==0);
    fresh(0); w[0x227]=0x80;
    CHECK(twc_input_poll(w,&s,p)==TWC_INPUT_UNSUPPORTED_SCSP_LATCH && s.poll_sequence==0);
    fresh(0); s.credits=10;
    CHECK(twc_state_publish(w,&s)==TWC_INPUT_BAD_STATE);
    fresh(0); s.coins[0]=0xffffffffu; coin(1);
    CHECK(s.coins[0]==0xffffffffu && s.credits==1);
    old_checks=checks;
    printf("{\"status\":\"passed\",\"checks\":%u,\"state_bytes\":%u,\"cpu_execution\":false}\n",old_checks,(unsigned)sizeof(s));
    return 0;
}
