#define _GNU_SOURCE
#include "sdl2_event_abi.h"

#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

typedef struct ScheduledKey { unsigned ms, scancode, down; } ScheduledKey;
static ScheduledKey schedule[128];
static unsigned schedule_count, next_key;
static int initialized, enabled;
static uint64_t origin_ms;
static FILE *log_file;
static int (*real_poll)(TwcSdlEvent *);
static int (*real_push)(TwcSdlEvent *);
static uint32_t (*real_ticks)(void);

static uint64_t monotonic_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) != 0) abort();
    return (uint64_t)t.tv_sec * 1000u + (uint64_t)t.tv_nsec / 1000000u;
}

static int allowed_scancode(unsigned s)
{
    /* Captured P1 controls plus the separate P2 profile's F13..F21. The
     * launcher checks that those added keys do not overlap command bindings.
     * No reset/debug/quit keys or modifiers are accepted. */
    return s == 4u || s == 7u || s == 22u || s == 26u || s == 40u ||
           (s >= 89u && s <= 95u) || s == 97u || (s >= 104u && s <= 112u);
}

static void fail(const char *reason)
{
    enabled = 0;
    fprintf(log_file ? log_file : stderr,
            "{\"type\":\"injector_error\",\"reason\":\"%s\"}\n", reason);
    fflush(log_file ? log_file : stderr);
}

static void initialize(void)
{
    const char *script_path = getenv("TWC_SDL_EVENT_SCRIPT");
    const char *log_path = getenv("TWC_SDL_EVENT_LOG");
    FILE *script;
    char line[160];
    unsigned held[512] = {0};
    initialized = 1;
    real_poll = (int (*)(TwcSdlEvent *))dlsym(RTLD_NEXT, "SDL_PollEvent");
    real_push = (int (*)(TwcSdlEvent *))dlsym(RTLD_NEXT, "SDL_PushEvent");
    real_ticks = (uint32_t (*)(void))dlsym(RTLD_NEXT, "SDL_GetTicks");
    if (!real_poll || !real_push || !real_ticks) {
        fail("SDL2 symbols unavailable");
        abort();
    }
    if (!script_path || !*script_path) return; /* Transparent without opt-in. */
    log_file = log_path && *log_path ? fopen(log_path, "wx") : stderr;
    if (!log_file) { fail("Cannot create a new event log"); return; }
    script = fopen(script_path, "r");
    if (!script) { fail("Cannot open event script"); return; }
    while (fgets(line, sizeof(line), script)) {
        unsigned ms, sc, down;
        char extra, *s = line;
        while (*s == ' ' || *s == '\t') ++s;
        if (*s == '#' || *s == '\n' || !*s) continue;
        if (schedule_count == 128u || sscanf(s, "%u %u %u %c", &ms, &sc, &down, &extra) != 3 ||
            ms > 600000u || !allowed_scancode(sc) || down > 1u ||
            (schedule_count && ms <= schedule[schedule_count - 1u].ms) ||
            held[sc] == down) {
            fclose(script); fail("Invalid, unordered or unbalanced event script"); return;
        }
        schedule[schedule_count++] = (ScheduledKey){ ms, sc, down };
        held[sc] = down;
    }
    if (ferror(script)) { fclose(script); fail("Event script read failure"); return; }
    fclose(script);
    for (unsigned i = 0; i < 512u; ++i)
        if (held[i]) { fail("Event script must release every pressed key"); return; }
    if (!schedule_count) { fail("Empty event script"); return; }
    origin_ms = monotonic_ms();
    enabled = 1;
    fprintf(log_file,
            "{\"type\":\"injector_started\",\"pid\":%ld,\"origin_monotonic_ms\":%llu,\"events\":%u,\"event_api\":\"SDL2_PushEvent\"}\n",
            (long)getpid(), (unsigned long long)origin_ms, schedule_count);
    fflush(log_file);
}

/* Mednafen calls this on the main SDL thread. Original events retain priority;
 * scheduled input is submitted through SDL's actual queue after it is drained.
 * No emulated-memory pointer or emulator-private input variable is accessed. */
int SDL_PollEvent(TwcSdlEvent *event)
{
    uint64_t now;
    int result;
    if (!initialized) initialize();
    result = real_poll(event);
    if (result || !event || !enabled || next_key == schedule_count) return result;
    now = monotonic_ms();
    if (now - origin_ms < schedule[next_key].ms) return 0;
    {
        const ScheduledKey *key = &schedule[next_key];
        TwcSdlEvent synthetic;
        memset(&synthetic, 0, sizeof(synthetic));
        synthetic.key.type = key->down ? TWC_SDL_KEYDOWN : TWC_SDL_KEYUP;
        synthetic.key.timestamp = real_ticks();
        synthetic.key.state = (uint8_t)key->down;
        synthetic.key.keysym.scancode = (int32_t)key->scancode;
        /* Correct default keycodes; Mednafen's gamepad path uses scancodes. */
        synthetic.key.keysym.sym = key->scancode == 40u ? 13 :
            key->scancode == 4u ? 'a' : key->scancode == 7u ? 'd' :
            key->scancode == 22u ? 's' : key->scancode == 26u ? 'w' :
            (int32_t)(0x40000000u | key->scancode);
        result = real_push(&synthetic);
        fprintf(log_file,
                "{\"type\":\"key_event\",\"index\":%u,\"scheduled_ms\":%u,\"monotonic_ms\":%llu,\"elapsed_ms\":%llu,\"scancode\":%u,\"down\":%u,\"push_result\":%d}\n",
                next_key, key->ms, (unsigned long long)now,
                (unsigned long long)(now - origin_ms), key->scancode, key->down, result);
        fflush(log_file);
        if (result != 1) { fail("SDL rejected a scheduled event"); return 0; }
        ++next_key;
        if (next_key == schedule_count) {
            fputs("{\"type\":\"script_complete\",\"all_scheduled_keys_released\":true}\n", log_file);
            fflush(log_file);
        }
    }
    return real_poll(event);
}
