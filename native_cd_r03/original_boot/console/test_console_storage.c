#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include "console_storage.h"

#ifndef TWC_TARGET_SAROO
#define TWC_TARGET_SAROO 0
#endif

#ifndef TWC_CONSOLE_STORAGE_HOST_TEST
#error "Build with TWC_CONSOLE_STORAGE_HOST_TEST and TWC_CONSOLE_STORAGE_WAIT_LIMIT=32"
#endif

enum { SF=0x20100063u, SR=0x20100061u, COM=0x2010001fu,
       OREG0=0x20100021u, OREG31=0x2010005fu,
       IREG0=0x20100001u, IREG1=0x20100003u, IREG2=0x20100005u };
static const unsigned char filename[12] = TWC_CONSOLE_STORAGE_NAME;
#if TWC_TARGET_SAROO
#define VALID_INITIALIZER 0x0007d600u
#else
#define VALID_INITIALIZER 0x00012340u
#endif
static unsigned checks, failed;
static const char *test_name;
#define CHECK(x) do { ++checks; if (!(x)) { \
    fprintf(stderr, "%s:%d: %s\n", test_name, __LINE__, #x); ++failed; return; \
} } while (0)

static struct Model {
    TwcConsoleBupDir file;
    unsigned char data[20], sf, sr, oreg0, oreg31, iregs[3];
    unsigned driver, original_driver, init_entry, bad_driver, bad_entry_offset, bad_entry_value;
    unsigned exists, initial_disabled, disabled, locked, locks, restores;
    unsigned init_calls, stat_calls, dir_calls, read_calls, write_calls, verify_calls;
    unsigned driver_restores, writes8, commands[16], command_count;
    unsigned live_initializer_reads, rom_initializer_reads;
    unsigned active_command, command_ticks, timeout_command, wrong_response;
    unsigned busy_reads, pending_reads, stuck_busy, stuck_pending, race_on_lock;
    unsigned free_files, bad_config, corrupt_write, verify_lies, post_write_size;
    unsigned read_error_at, reenter;
    int forced_dir_count, stat_result, read_result, write_result, verify_result;
} m;

static unsigned char read8(unsigned address)
{
    if (address == SF) {
        if (m.stuck_busy) return 1;
        if (m.busy_reads) { if (!m.locked) --m.busy_reads; return 1; }
        if (m.active_command) {
            if (m.timeout_command == m.active_command) return 1;
            if (m.command_ticks) { --m.command_ticks; return 1; }
            if (m.active_command == 0x10) {
                m.oreg0 = m.disabled ? 0x40 : 0; m.sr = 0x40;
            } else if (m.active_command == 0x1a) m.disabled = 1;
            else if (m.active_command == 0x19) m.disabled = 0;
            else assert(!"Unexpected SMPC command");
            m.oreg31 = m.wrong_response == m.active_command ? 0xff : (unsigned char)m.active_command;
            m.active_command = 0; m.sf = 0;
        }
        return m.sf;
    }
    if (address == SR) {
        if (m.stuck_pending) return 0x20;
        if (m.pending_reads) { if (!m.locked) --m.pending_reads; return 0x20; }
        return m.sr;
    }
    if (address == OREG0) return m.oreg0;
    if (address == OREG31) return m.oreg31;
    assert(!"Unexpected byte read"); return 0;
}

static void write8(unsigned address, unsigned char value)
{
    assert(m.locked); ++m.writes8;
    if (address == SF) {
        assert(value == 1 && !m.sf && !m.active_command && !m.busy_reads);
        assert(!m.pending_reads && !m.stuck_pending);
        m.sf = 1; return;
    }
    if (address == IREG0 || address == IREG1 || address == IREG2) {
        assert(m.sf == 1); m.iregs[(address - IREG0) / 2] = value; return;
    }
    assert(address == COM && m.sf == 1 && !m.active_command);
    assert(value == 0x10 || value == 0x1a || value == 0x19);
    if (value == 0x10) assert(m.iregs[0] == 1 && m.iregs[1] == 0 && m.iregs[2] == 0xf0);
    assert(m.command_count < 16);
    m.commands[m.command_count++] = value;
    m.active_command = value; m.command_ticks = 2;
}

static unsigned read32(unsigned address)
{
    if (address == 0x06000354u) return m.driver;
    if (address == 0x06000358u) {
        ++m.live_initializer_reads;
        return TWC_TARGET_SAROO ? 0x02001234u : m.init_entry;
    }
    if (address == 0x20000958u) {
        ++m.rom_initializer_reads;
        return TWC_TARGET_SAROO ? m.init_entry : 0x02001234u;
    }
    assert(address >= 0x00214000u && address < 0x0021402cu);
    address -= 0x00214000u;
    /* Reading a Format/Delete slot is a test failure, even without calling it. */
    assert(address == 12 || address == 16 || address == 20 || address == 28 || address == 32);
    return address == m.bad_entry_offset ? m.bad_entry_value : 0x00210100u + address;
}

static void write32(unsigned address, unsigned value)
{
    assert(address == 0x06000354u && value == m.original_driver);
    m.driver = value; ++m.driver_restores;
}

static unsigned irq_lock(void)
{
    assert(!m.locked); m.locked = 1; ++m.locks;
    if (m.race_on_lock) { m.race_on_lock = 0; m.pending_reads = 2; }
    return 0x203u;
}

static void irq_restore(unsigned sr)
{
    assert(m.locked && sr == 0x203u); m.locked = 0; ++m.restores;
}

static void init(unsigned entry, unsigned library, unsigned workspace,
                  TwcConsoleBupConfig config[3])
{
    assert(entry == m.init_entry && library == 0x00210000u && workspace == 0x00214000u);
    assert(m.disabled); ++m.init_calls;
    memset(config, 0, sizeof(*config) * 3);
    config[0].unit_id = m.bad_config ? 0 : 1; config[0].partition = 1;
    /* BIOS library entry stores R4 (workspace), not its code address, at354. */
    m.driver = m.bad_driver ? m.bad_driver : workspace;
    if (m.reenter) {
        TwcConsolePreferences p;
        m.reenter = 0;
        assert(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_BUSY);
    }
}

static int stat(unsigned entry, unsigned device, unsigned size, TwcConsoleBupStat *s)
{
    assert(entry == 0x0021010cu && device == 0 && size == 20 && m.disabled);
    ++m.stat_calls; memset(s, 0, sizeof(*s)); s->datanum = m.free_files;
    return m.stat_result;
}

static int dir(unsigned entry, unsigned device, const unsigned char *name,
               unsigned short count, TwcConsoleBupDir *d)
{
    assert(entry == 0x0021011cu && device == 0 && count == 1 && m.disabled);
    assert(memcmp(name, filename, 12) == 0); ++m.dir_calls;
    if (m.forced_dir_count != 999) return m.forced_dir_count;
    if (!m.exists) return 0;
    *d = m.file;
    if (m.post_write_size && m.write_calls) d->datasize = m.post_write_size;
    return 1;
}

static int read_file(unsigned entry, unsigned device, const unsigned char *name, unsigned char *data)
{
    assert(entry == 0x00210114u && device == 0 && m.disabled);
    assert(memcmp(name, filename, 12) == 0);
    assert(m.file.datasize == 20 && m.exists); ++m.read_calls;
    if (!m.read_error_at || m.read_error_at == m.read_calls) {
        if (m.read_result) return m.read_result;
    }
    memcpy(data, m.data, 20); return 0;
}

static int write_file(unsigned entry, unsigned device, TwcConsoleBupDir *d,
                      const unsigned char *data, unsigned char check)
{
    assert(entry == 0x00210110u && device == 0 && m.disabled);
    assert(d->datasize == 20 && memcmp(d->filename, filename, 12) == 0);
    assert(check == (m.exists ? 0 : 1)); ++m.write_calls;
    if (m.write_result) return m.write_result;
    m.file = *d; memcpy(m.data, data, 20); m.exists = 1;
    if (m.corrupt_write) m.data[6] ^= 1u;
    return 0;
}

static int verify(unsigned entry, unsigned device, const unsigned char *name,
                   const unsigned char *data)
{
    assert(entry == 0x00210120u && device == 0 && m.disabled);
    assert(memcmp(name, filename, 12) == 0); ++m.verify_calls;
    if (m.verify_result) return m.verify_result;
    return m.verify_lies || memcmp(data, m.data, 20) == 0 ? 0 : 7;
}

const TwcConsoleStorageBus twc_console_storage_bus = {
    read8, write8, read32, write32, irq_lock, irq_restore,
    init, stat, dir, read_file, write_file, verify
};

static void reset_model(unsigned exists)
{
    TwcConsolePreferences p;
    memset(&m, 0, sizeof(m)); m.exists = exists;
    m.driver = m.original_driver = 0x06001234u; m.init_entry = VALID_INITIALIZER;
    m.bad_entry_offset = 0xffffffffu; m.forced_dir_count = 999; m.free_files = 1;
    memcpy(m.file.filename, filename, 12); m.file.datasize = 20; m.file.date = 12345;
    twc_console_defaults(&p); p.x = -3; p.y = 7; p.config[0] = 3;
    twc_console_encode(m.data, &p);
}

static int restored(void)
{
    return m.driver == m.original_driver && !m.locked && m.locks == m.restores &&
           m.disabled == m.initial_disabled;
}

static void valid_load_and_layouts(void)
{
    TwcConsolePreferences p, want;
    reset_model(1); twc_console_defaults(&p);
    CHECK(sizeof(TwcConsoleBupDir) == 36 && offsetof(TwcConsoleBupDir, date) == 24);
    CHECK(offsetof(TwcConsoleBupDir, datasize) == 28 && offsetof(TwcConsoleBupDir, blocksize) == 32);
    CHECK(sizeof(TwcConsoleBupStat) == 24 && sizeof(TwcConsoleBupConfig) == 4);
    CHECK(TWC_CONSOLE_BUP_WORK_BYTES == 8312 &&
          TWC_CONSOLE_BUP_WORK_ADDRESS + TWC_CONSOLE_BUP_WORK_BYTES <= TWC_CONSOLE_BUP_RESERVED_END);
    CHECK(twc_console_decode(&want, m.data, 20) == 1);
    CHECK(twc_console_storage_load(&p) == 0);
    CHECK(memcmp(&p, &want, sizeof(p)) == 0 && restored());
    CHECK(m.init_calls == 1 && m.stat_calls == 1 && m.dir_calls == 1 && m.read_calls == 1);
    CHECK(m.write_calls == 0 && m.verify_calls == 0 && m.driver_restores == 1);
    CHECK(m.command_count == 3 && m.commands[0] == 0x10 && m.commands[1] == 0x1a && m.commands[2] == 0x19);
}

static void absent_and_bad_loads_keep_destination(void)
{
    TwcConsolePreferences p, before;
    twc_console_defaults(&before); before.x = 12; before.config[4] = 2;
    reset_model(0); p = before;
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_MISSING);
    CHECK(memcmp(&p, &before, sizeof(p)) == 0 && restored() && m.read_calls == 0);
    reset_model(1); p = before; m.data[19] ^= 1;
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_BAD_PACKET);
    CHECK(memcmp(&p, &before, sizeof(p)) == 0 && restored());
    reset_model(1); p = before; m.read_result = 8;
    CHECK(twc_console_storage_load(&p) == -0x7208);
    CHECK(memcmp(&p, &before, sizeof(p)) == 0 && restored());
    reset_model(1); p = before; m.read_result = 5;
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_MISSING);
    CHECK(memcmp(&p, &before, sizeof(p)) == 0 && restored());
}

static void directory_checks_precede_reads_and_writes(void)
{
    static const unsigned sizes[] = {0,19,21,0xffffffffu};
    TwcConsolePreferences p, before;
    unsigned i;
    twc_console_defaults(&before);
    for (i = 0; i < 4; ++i) {
        reset_model(1); p = before; m.file.datasize = sizes[i];
        CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_BAD_DIRECTORY);
        CHECK(memcmp(&p, &before, sizeof(p)) == 0 && restored() && m.read_calls == 0);
        CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_BAD_DIRECTORY);
        CHECK(restored() && m.write_calls == 0 && m.read_calls == 0);
    }
    reset_model(1); p = before; m.file.filename[10] = 'X';
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_FOREIGN_FILE);
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_FOREIGN_FILE);
    CHECK(restored() && m.read_calls == 0 && m.write_calls == 0);
    reset_model(1); m.file.filename[11] = 'X';
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_FOREIGN_FILE);
    CHECK(restored() && m.read_calls == 0 && m.write_calls == 0);
    reset_model(1); m.forced_dir_count = -2;
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_BAD_DIRECTORY);
    CHECK(restored() && m.read_calls == 0);
    reset_model(1); m.forced_dir_count = 2;
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_BAD_DIRECTORY);
    CHECK(restored() && m.write_calls == 0);
}

static void create_and_overwrite_own_file(void)
{
    TwcConsolePreferences p;
    unsigned char expected[20];
    unsigned exists;
    twc_console_defaults(&p); p.config[1] = 0; p.config[4] = 2; p.x = 16; p.y = -16;
    twc_console_encode(expected, &p);
    for (exists = 0; exists < 2; ++exists) {
        reset_model(exists);
        CHECK(twc_console_storage_save(&p) == 0);
        CHECK(restored() && m.exists && memcmp(m.data, expected, 20) == 0);
        CHECK(memcmp(m.file.filename, filename, 12) == 0 && m.file.datasize == 20);
        CHECK(m.write_calls == 1 && m.verify_calls == 1 && m.dir_calls == 2);
        CHECK(m.read_calls == 1 + exists);
    }
    reset_model(1); m.free_files = 0;
    CHECK(twc_console_storage_save(&p) == 0 && restored());
    reset_model(0); m.free_files = 0;
    CHECK(twc_console_storage_save(&p) == -0x7204);
    CHECK(restored() && !m.exists && m.write_calls == 0);
}

static void foreign_or_corrupt_existing_data_is_not_replaced(void)
{
    TwcConsolePreferences p;
    unsigned char before[20];
    twc_console_defaults(&p);
    reset_model(1); m.data[0] = 'X'; memcpy(before, m.data, 20);
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_BAD_PACKET);
    CHECK(restored() && m.write_calls == 0 && memcmp(before, m.data, 20) == 0);
    reset_model(1); m.data[4] = 2; memcpy(before, m.data, 20);
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_BAD_PACKET);
    CHECK(restored() && m.write_calls == 0 && memcmp(before, m.data, 20) == 0);
}

static void driver_errors_never_become_success(void)
{
    static const int statuses[] = {1,2,3,4,8};
    TwcConsolePreferences p, before;
    unsigned i;
    twc_console_defaults(&before);
    for (i = 0; i < 5; ++i) {
        reset_model(1); p = before; m.stat_result = statuses[i];
        CHECK(twc_console_storage_load(&p) == -0x7200 - statuses[i]);
        CHECK(memcmp(&p, &before, sizeof(p)) == 0 && restored() && m.dir_calls == 0);
        reset_model(1); m.write_result = statuses[i];
        CHECK(twc_console_storage_save(&p) == -0x7200 - statuses[i]);
        CHECK(restored() && m.verify_calls == 0);
    }
    reset_model(1); m.stat_result = 256;
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_BAD_DRIVER && restored());
    reset_model(1); m.verify_result = 7;
    CHECK(twc_console_storage_save(&p) == -0x7207 && restored());
    reset_model(0); m.read_error_at = 1; m.read_result = 8;
    CHECK(twc_console_storage_save(&p) == -0x7208 && restored());
}

static void verify_requires_actual_saved_bytes(void)
{
    TwcConsolePreferences p;
    twc_console_defaults(&p);
    reset_model(1); m.corrupt_write = 1; m.verify_lies = 1;
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_VERIFY_MISMATCH);
    CHECK(restored() && m.write_calls == 1 && m.verify_calls == 1 && m.read_calls == 2);
    reset_model(1); m.post_write_size = 21;
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_BAD_DIRECTORY);
    CHECK(restored() && m.write_calls == 1 && m.read_calls == 1);
}

static void pointers_and_device_are_validated(void)
{
    static const unsigned invalid_bases[] = {
        0x00100000u,0x00210000u,0x00214004u,0x40214000u
    };
    static const unsigned entries[] = {12,16,20,28,32};
    TwcConsolePreferences p;
    unsigned i;
    twc_console_defaults(&p);
    reset_model(1); m.init_entry = 0;
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_BAD_DRIVER);
    CHECK(restored() && m.init_calls == 0 && m.command_count == 0);
    reset_model(1); m.init_entry = 0x12341;
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_BAD_DRIVER);
    CHECK(restored() && m.init_calls == 0 && m.command_count == 0);
    reset_model(1); m.init_entry = 0x40012340u;
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_BAD_DRIVER);
    CHECK(restored() && m.init_calls == 0 && m.command_count == 0);
    for (i = 0; i < 4; ++i) {
        reset_model(1); m.bad_driver = invalid_bases[i];
        CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_BAD_DRIVER);
        CHECK(restored() && m.stat_calls == 0 && m.driver_restores == 1);
    }
    for (i = 0; i < 5; ++i) {
        reset_model(1); m.bad_entry_offset = entries[i];
        CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_BAD_DRIVER);
        CHECK(restored());
    }
    reset_model(1); m.bad_entry_offset = 16; m.bad_entry_value = 0x40210110u;
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_BAD_DRIVER);
    CHECK(restored() && m.write_calls == 0);
    reset_model(1); m.bad_config = 1;
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_BAD_DRIVER);
    CHECK(restored() && m.stat_calls == 0);
}

static void smpc_waits_preserve_the_original_controller_flow(void)
{
    TwcConsolePreferences p;
    twc_console_defaults(&p);
    reset_model(1); m.busy_reads = 3; m.pending_reads = 3; m.race_on_lock = 1;
    CHECK(twc_console_storage_load(&p) == 0);
    CHECK(restored() && m.locks > 3 && m.command_count == 3);
    reset_model(1); m.stuck_busy = 1;
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_SMPC_TIMEOUT);
    CHECK(restored() && m.writes8 == 0 && m.init_calls == 0);
    reset_model(1); m.stuck_pending = 1;
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_SMPC_TIMEOUT);
    CHECK(restored() && m.writes8 == 0 && m.init_calls == 0 && m.write_calls == 0);
    reset_model(1); m.timeout_command = 0x10;
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_SMPC_TIMEOUT);
    CHECK(!m.locked && m.locks == m.restores && m.init_calls == 0 && m.driver == m.original_driver);
    reset_model(1); m.wrong_response = 0x10;
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_SMPC_RESPONSE);
    CHECK(restored() && m.init_calls == 0);
    reset_model(1); m.wrong_response = 0x1a;
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_SMPC_RESPONSE);
    CHECK(restored() && m.init_calls == 0 && m.write_calls == 0);
}

static void reset_mode_is_restored_and_cleanup_errors_fail(void)
{
    TwcConsolePreferences p, before;
    twc_console_defaults(&p); before = p;
    reset_model(1); m.initial_disabled = m.disabled = 1;
    CHECK(twc_console_storage_load(&p) == 0 && restored());
    CHECK(m.command_count == 2 && m.commands[0] == 0x10 && m.commands[1] == 0x1a);
    reset_model(0); m.initial_disabled = m.disabled = 1;
    CHECK(twc_console_storage_save(&p) == 0 && restored());
    CHECK(m.command_count == 2 && m.commands[1] == 0x1a);
    reset_model(1); p = before; m.wrong_response = 0x19;
    CHECK(twc_console_storage_load(&p) == TWC_CONSOLE_STORAGE_SMPC_RESPONSE);
    CHECK(memcmp(&p, &before, sizeof(p)) == 0 && m.driver == m.original_driver);
    CHECK(!m.locked && m.locks == m.restores);
    reset_model(1); m.timeout_command = 0x19;
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_SMPC_TIMEOUT);
    CHECK(m.write_calls == 1 && m.driver == m.original_driver && !m.locked);
}

static void validation_and_reentry_are_side_effect_free(void)
{
    TwcConsolePreferences p;
    twc_console_defaults(&p); reset_model(1);
    CHECK(twc_console_storage_load(NULL) == TWC_CONSOLE_STORAGE_BAD_ARGUMENT);
    CHECK(twc_console_storage_save(NULL) == TWC_CONSOLE_STORAGE_BAD_ARGUMENT);
    p.config[7] = 1;
    CHECK(twc_console_storage_save(&p) == TWC_CONSOLE_STORAGE_BAD_ARGUMENT);
    CHECK(m.init_calls == 0 && m.writes8 == 0 && m.driver_restores == 0);
    reset_model(1); m.reenter = 1;
    CHECK(twc_console_storage_load(&p) == 0 && restored());
    CHECK(m.init_calls == 1);
}

static void initializer_is_selected_without_calling_the_other_target(void)
{
    TwcConsolePreferences p;
    reset_model(1);
    CHECK(twc_console_storage_load(&p) == 0 && restored());
    CHECK(m.live_initializer_reads == (TWC_TARGET_SAROO ? 0u : 1u));
    CHECK(m.rom_initializer_reads == (TWC_TARGET_SAROO ? 1u : 0u));
    CHECK(m.init_calls == 1 && m.driver_restores == 1);
#if TWC_TARGET_SAROO
    /* A valid ROM descriptor must not be pinned to one BIOS revision. */
    reset_model(1); m.init_entry = 0x00012340u;
    CHECK(twc_console_storage_load(&p) == 0 && restored());
    CHECK(m.init_calls == 1 && m.live_initializer_reads == 0 && m.rom_initializer_reads == 1);
#endif
}

int main(void)
{
#define RUN(test) do { test_name = #test; test(); } while (0)
    RUN(valid_load_and_layouts); RUN(absent_and_bad_loads_keep_destination);
    RUN(directory_checks_precede_reads_and_writes); RUN(create_and_overwrite_own_file);
    RUN(foreign_or_corrupt_existing_data_is_not_replaced); RUN(driver_errors_never_become_success);
    RUN(verify_requires_actual_saved_bytes); RUN(pointers_and_device_are_validated);
    RUN(smpc_waits_preserve_the_original_controller_flow);
    RUN(reset_mode_is_restored_and_cleanup_errors_fail); RUN(validation_and_reentry_are_side_effect_free);
    RUN(initializer_is_selected_without_calling_the_other_target);
    printf("console storage: %u checks, %u/12 cases passed\n", checks, 12 - failed);
    return failed ? 1 : 0;
}
