#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "twc_start_edges.h"
#include "twc_native_input.h"

volatile unsigned int twc_pending_start_edges;
volatile unsigned char twc_test_private_window[0x300];
volatile unsigned int twc_test_game_edges;
unsigned int twc_test_sr;
static TwcNativeInputState native_input;
static unsigned checks;

static void eq(unsigned a, unsigned b) { ++checks; assert(a == b); }
static void reset(void)
{
    memset((void *)twc_test_private_window,0,sizeof(twc_test_private_window));
    twc_pending_start_edges=twc_test_game_edges=0;
    twc_test_sr=0x00000001u;
    eq(twc_input_init(twc_test_private_window,&native_input,0x4000u),0);
}
/* Run the REAL native input recorder, then the new pending-edge producer.
 * A busy hardware sample retains its previous logical port value; this
 * recorder still runs and replaces the press word rather than retaining it.
 */
static void poll(unsigned logical_system)
{
    unsigned ports[6]={0,0,0,0,0,0};
    ports[2]=logical_system;
    eq(twc_input_poll(twc_test_private_window,&native_input,ports),0);
    twc_start_edges_latch();
}
static void consume(unsigned expected)
{
    unsigned saved=twc_test_sr;
    twc_start_edges_consume();
    eq(twc_test_game_edges,expected);
    eq(twc_pending_start_edges,0);
    eq(twc_test_sr,saved);
}
int main(void)
{
    unsigned i;
    reset(); twc_start_edges_latch(); consume(0);
    poll(0); consume(0);
    poll(0x10); eq(twc_pending_start_edges,0x10); consume(0x08000000u);
    /* Held/repeated busy samples do not reassert after acknowledgement. */
    twc_test_game_edges=0;
    for(i=0;i<120;i++) poll(0x10);
    eq(twc_test_private_window[0x12d],0); consume(0);
    poll(0); consume(0); /* release gives no pressed edge */
    /* Press then release while CD blocks main: pending survives. */
    poll(0x10); poll(0);
    for(i=0;i<120;i++) poll(0);
    consume(0x08000000u);
    twc_test_game_edges=0; poll(0x10); consume(0x08000000u);
    twc_test_game_edges=0; poll(0x30); consume(0x00000800u);
    poll(0); twc_test_game_edges=0; poll(0x30); consume(0x08000800u);
    /* Coins/unrelated logical bits are never converted to START. */
    poll(0); twc_test_game_edges=0; poll(0xcf); consume(0);
    /* Preserve original snapshot output while adding a retained START. */
    twc_test_game_edges=0x04000020u; poll(0x10); consume(0x0c000020u);
    /* Distinct presses before one snapshot coalesce into one pending bit. */
    poll(0); poll(0x10); poll(0); poll(0x10);
    twc_test_game_edges=0; consume(0x08000000u);
    /* An event after atomic acknowledgement stays for the next snapshot. */
    poll(0); twc_test_game_edges=0; consume(0);
    poll(0x20); eq(twc_pending_start_edges,0x20); consume(0x00000800u);
    /* Original SGL may publish the SAME press a frame after native delivery.
       Its delayed START must not cause a second accepted transaction. */
    twc_test_game_edges=0x08000800u; consume(0);
    /* The consumer cannot convert non-START bits in a corrupt pending word. */
    twc_pending_start_edges=~0x30u; twc_test_game_edges=0; consume(0);
    printf("{\"passed\":true,\"assertions\":%u,\"cases\":15}\n",checks);
    return 0;
}
