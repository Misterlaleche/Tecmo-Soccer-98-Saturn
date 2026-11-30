/* Register/event model of the actual production driver.
 * Includes the configured burst bound and all-partition data-reset contract. This verifies ordering
 * and error handling, not Saturn/ODE electrical or optical timing. */
#include "twc_cd_internal.h"
#include <stdio.h>
#include <string.h>

#define HIRQ_ADDR 0x25890008u
#define CR_BASE 0x25890018u
#define CMOK 1u
#define DRDY 2u
#define CSCT 4u
#define ESEL 0x40u
#define EHST 0x80u

TwcCdReport twc_cd_status;
static unsigned checks, failures;
static unsigned other_partition_sectors, global_resets;
static unsigned hirq, cr[4], cmd, available, wanted, reading, count_queries;
static unsigned irq, locks, restores, unlocked_commands, locked_fifo, vdp_reads;
static unsigned clocks, words, arrivals, fake_vblank, drop_events, never_arrive;
static unsigned final_during_response, reject_command, timeout_command, no_drdy;
static unsigned too_many, reset_calls, no_ehst, expected_sr, bad_fifo_address, coalesced;
static twc_cd_u32 destination[TWC_CD_BATCH_SECTORS * 512 + 1];

int twc_cd_fail(twc_cd_u32 code) { twc_cd_status.code = code; return -1; }
void twc_cd_reader_reset(void) { ++reset_calls; }

static void check(int yes, const char *name)
{
    ++checks;
    if (!yes) { ++failures; printf("FAIL %s\n", name); }
}

static void reset(void)
{
    memset(&twc_cd_status, 0, sizeof(twc_cd_status));
    memset(destination, 0, sizeof(destination));
    memset(cr, 0, sizeof(cr));
    hirq = CMOK | ESEL | EHST;
    cmd = available = wanted = reading = count_queries = 0;
    irq = locks = restores = unlocked_commands = locked_fifo = vdp_reads = 0;
    clocks = words = arrivals = fake_vblank = drop_events = never_arrive = 0;
    final_during_response = reject_command = timeout_command = no_drdy = 0;
    too_many = reset_calls = no_ehst = bad_fifo_address = coalesced = 0;
    other_partition_sectors = global_resets = 0;
    expected_sr = 0x12340000u;
}

twc_cd_u32 twc_cd_test_irq_lock(void)
{
    unsigned saved = irq;
    ++locks;
    irq = 1;
    return 0x12340000u | saved;
}

void twc_cd_test_irq_restore(twc_cd_u32 saved)
{
    check(saved == expected_sr, "restore complete original SR");
    ++restores;
    irq = saved & 1u;
}

twc_cd_u16 twc_cd_test_read16(twc_cd_u32 address)
{
    if (address == HIRQ_ADDR) {
        /* CD sector events can wake the enabled-IRQ wait independently of
         * commands; no amount of command querying creates a sector itself. */
        if (reading && !irq && !never_arrive && available < wanted && available < 200 - other_partition_sectors && ++clocks % 16 == 0) {
            if (drop_events) --drop_events;
            else { ++available; ++arrivals; }
            hirq |= CSCT;
        }
        return (twc_cd_u16)hirq;
    }
    if (address == 0x25f80000u) { ++vdp_reads; return 0x8000; }
    if (address == 0x25f80004u) { ++vdp_reads; fake_vblank ^= 8; return (twc_cd_u16)fake_vblank; }
    if (address >= CR_BASE && address <= CR_BASE + 12 && !(address & 3)) {
        unsigned index = (address - CR_BASE) / 4;
        unsigned value = cr[index];
        if (index == 3 && cmd == 0x5100 && final_during_response && available + 1 == wanted) {
            /* The response is already latched. A final arrival now must not
             * be erased by clearing CSCT after reading the old response. */
            ++available; ++arrivals; hirq |= CSCT;
            final_during_response = 0;
        }
        return (twc_cd_u16)value;
    }
    check(0, "unexpected 16-bit register read");
    return 0;
}

void twc_cd_test_write16(twc_cd_u32 address, twc_cd_u16 value)
{
    if (address == HIRQ_ADDR) { hirq &= value; return; }
    if (address >= CR_BASE && address <= CR_BASE + 12 && !(address & 3)) {
        unsigned index = (address - CR_BASE) / 4;
        cr[index] = value;
        if (index != 3) return;
        cmd = cr[0];
        if (!irq) ++unlocked_commands;
        if (cmd == 0x4800 || cmd == 0x4804) {
            available = reading = 0;
            if (cmd == 0x4804) { other_partition_sectors = 0; ++global_resets; }
            hirq |= ESEL;
        }
        else if ((cmd & 0xff80) == 0x1080) {
            wanted = value; reading = 1;
            if (coalesced) { available = arrivals = wanted; hirq |= CSCT; }
        }
        else if (cmd == 0x5100) { ++count_queries; cr[3] = available + too_many; }
        else if (cmd == 0x6300) {
            check(available == wanted && value == wanted, "transfer only exact requested sectors");
            if (!no_drdy) hirq |= DRDY;
        }
        else if (cmd == 0x0600) { if (!no_ehst) hirq |= EHST; reading = 0; }
        else hirq |= ESEL;
        cr[0] = cmd == reject_command ? 0xff00 : 0x0100;
        if (cmd != timeout_command) hirq |= CMOK;
        return;
    }
    check(0, "unexpected 16-bit register write");
}

twc_cd_u32 twc_cd_test_read32(twc_cd_u32 address)
{
    if (irq) ++locked_fifo;
    if (address != 0x25818000u) ++bad_fifo_address;
    return 0x98760000u | words++;
}

int main(void)
{
    reset();
    check(twc_cd_hw_read_sectors(100, 32, destination) == 0, "32-sector read completes");
    check(arrivals == 32 && words == 32 * 512, "exact arrivals and FIFO words");
    check(destination[0] == 0x98760000u && destination[32 * 512 - 1] == (0x98760000u | (32 * 512 - 1)), "FIFO payload preserved");
    check(count_queries <= 32, "count queries bounded by sector events");
    check(vdp_reads == 0, "CD readiness does not wait for display frames");
    check(!unlocked_commands && locks == restores && locks > 0 && !irq, "each transaction protected and SR restored");
    check(!locked_fifo && !bad_fifo_address, "data copy uses FIFO with interrupts enabled");
    check(twc_cd_status.batches == 1 && twc_cd_status.sectors_read == 32 && twc_cd_status.fifo_bytes == 65536, "completed transfer accounting");

    reset(); coalesced = 1;
    check(twc_cd_hw_read_sectors(200, 32, destination) == 0 && count_queries == 1 && words == 32 * 512, "coalesced arrivals during PLAY need one count query");

    reset(); final_during_response = 1;
    check(twc_cd_hw_read_sectors(200, 2, destination) == 0 && count_queries == 2, "arrival during count response is not lost");
    reset(); drop_events = 3;
    check(twc_cd_hw_read_sectors(200, 1, destination) == 0 && count_queries == 4 && arrivals == 1, "discard events do not imply data readiness");
    reset(); never_arrive = 1;
    check(twc_cd_hw_read_sectors(200, 1, destination) < 0 && !words && !count_queries, "no sector event times out without command flooding");
    check(!irq && locks == restores, "sector timeout leaves IRQ restored");
    reset(); timeout_command = 0x5100;
    check(twc_cd_hw_read_sectors(200, 1, destination) < 0 && twc_cd_status.code == 0x35100 && !words, "CMOK response timeout surfaces");
    check(!irq && locks == restores, "response timeout restores IRQ");
    reset(); reject_command = 0x5100;
    check(twc_cd_hw_read_sectors(200, 1, destination) < 0 && twc_cd_status.code == 0x45100 && !words, "rejected command surfaces");
    check(!irq && locks == restores, "rejected response restores IRQ");
    reset(); no_drdy = 1;
    check(twc_cd_hw_read_sectors(200, 1, destination) < 0 && twc_cd_status.code == 0x70000 && !words, "missing DRDY cannot copy unread data");
    check(!irq && locks == restores, "DRDY timeout leaves IRQ restored");
    reset(); no_drdy = 1; hirq |= DRDY;
    check(twc_cd_hw_read_sectors(200, 1, destination) < 0 && twc_cd_status.code == 0x70000 && !words, "stale DRDY cannot authorize a new transfer");
    reset(); no_ehst = 1;
    check(twc_cd_hw_read_sectors(200, 1, destination) < 0 && twc_cd_status.code == 0x80000, "stale EHST cannot complete the next transfer");
    reset(); too_many = 1;
    check(twc_cd_hw_read_sectors(200, 1, destination) < 0 && twc_cd_status.code == 0x62002 && !words, "unexpected extra sector rejected");
    reset();
    check(twc_cd_hw_read_sectors(TWC_CD_MAX_LBA, 2, destination) < 0 && !twc_cd_status.commands, "LBA overflow rejected before hardware");
    check(twc_cd_hw_read_sectors(100, TWC_CD_BATCH_SECTORS + 1, destination) < 0 && !twc_cd_status.commands, "oversized batch rejected before hardware");
    reset();
    check(twc_cd_init() == 0 && reset_calls == 1 && !unlocked_commands && locks == restores && !irq, "init invalidates reader cache and protects commands");
    reset(); irq = 1; expected_sr |= 1;
    check(twc_cd_init() == 0 && irq == 1 && locks == restores, "already masked caller keeps its original SR");
    reset();
    check(twc_cd_hw_read_sectors(100, 0, destination) < 0 && !twc_cd_status.commands, "zero sectors rejected before hardware");
    reset();
    check(twc_cd_hw_read_sectors(100, 128, destination) == 0, "128-sector transport burst is supported");
    reset();
    check(twc_cd_hw_read_sectors(100, TWC_CD_BATCH_SECTORS, destination) == 0, "full configured cap succeeds");
    check(arrivals == TWC_CD_BATCH_SECTORS && words == TWC_CD_BATCH_SECTORS * 512, "full cap exact arrivals/words");
    check(destination[0] == 0x98760000u && destination[TWC_CD_BATCH_SECTORS * 512 - 1] == (0x98760000u | (TWC_CD_BATCH_SECTORS * 512 - 1)), "full cap FIFO endpoints preserved");
    check(destination[TWC_CD_BATCH_SECTORS * 512] == 0, "full cap destination guard preserved");
    check(count_queries == TWC_CD_BATCH_SECTORS, "one query per model sector at full cap");
    check(!irq && locks == restores && !locked_fifo, "full cap waits/FIFO preserve IRQ behavior");
    reset(); coalesced = 1;
    check(twc_cd_hw_read_sectors(100, TWC_CD_BATCH_SECTORS, destination) == 0 && count_queries == 1, "full cap coalesced event accepted");
    reset(); final_during_response = 1;
    check(twc_cd_hw_read_sectors(100, TWC_CD_BATCH_SECTORS, destination) == 0 && arrivals == TWC_CD_BATCH_SECTORS, "full cap final sector race retained");
    reset();
    check(twc_cd_hw_read_sectors(TWC_CD_MAX_LBA - TWC_CD_BATCH_SECTORS + 1, TWC_CD_BATCH_SECTORS, destination) == 0, "maximum legal LBA span accepted");
    reset();
    check(twc_cd_hw_read_sectors(TWC_CD_MAX_LBA - TWC_CD_BATCH_SECTORS + 2, TWC_CD_BATCH_SECTORS, destination) < 0 && !twc_cd_status.commands, "one-sector LBA overflow rejected");
    reset();
    other_partition_sectors = 200 - (TWC_CD_BATCH_SECTORS - 1);
    check(twc_cd_hw_read_sectors(100, TWC_CD_BATCH_SECTORS, destination) == 0 && global_resets == 1 && !other_partition_sectors, "global data reset frees inherited partitions");
#if TWC_CONSOLE_MODE
    reset();
    check(twc_cd_hw_read_sectors_exact(100, 28, destination, 55668) == 0, "equipment exact tail completes in one transfer");
    check(words == 28*512 && destination[55668/4] == 0, "padding drained without overwriting destination guard");
    check(destination[55668/4-1] == (0x98760000u | (55668/4-1)), "last logical word copied");
    check(twc_cd_status.fifo_bytes == 28*2048 && twc_cd_status.batches == 1, "physical tail accounting");
    reset();
    check(twc_cd_hw_read_sectors_exact(100, 28, destination, 55667) < 0 && !words && !locks, "unaligned tail rejected before I/O");
    check(twc_cd_hw_read_sectors_exact(100, 28, destination, 28*2048+4) < 0 && !locks, "overlong tail rejected before I/O");
    check(twc_cd_hw_read_sectors_exact(100, 28, destination, 27*2048) < 0 && !locks, "unused complete tail sector rejected");
    check(twc_cd_hw_read_sectors_exact(100, 28, 0, 55668) < 0 && !locks, "null destination rejected");
#endif
    printf("%u checks, %u failures (register model, not physical hardware)\n", checks, failures);
    return failures != 0;
}
