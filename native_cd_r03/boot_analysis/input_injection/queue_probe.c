#define _POSIX_C_SOURCE 200809L
#include "sdl2_event_abi.h"
#include <stdio.h>
#include <time.h>

extern int SDL_Init(uint32_t flags);
extern const char *SDL_GetError(void);
extern int SDL_PollEvent(TwcSdlEvent *event);
extern void *SDL_CreateWindow(const char *, int, int, int, int, uint32_t);
extern void SDL_DestroyWindow(void *);
extern void SDL_Quit(void);
extern const uint8_t *SDL_GetKeyboardState(int *);

static unsigned long long milliseconds(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) != 0) return 0;
    return (unsigned long long)t.tv_sec * 1000u + (unsigned)t.tv_nsec / 1000000u;
}

int main(void)
{
    const unsigned expected_scancode[4] = {95,95,40,40};
    const unsigned expected_down[4] = {1,0,1,0};
    const struct timespec nap = {0, 1000000};
    unsigned count = 0, own_state_array_stayed_clear = 1;
    unsigned long long start;
    TwcSdlEvent event;
    void *window;
    if (SDL_Init(0x20u) != 0) { fprintf(stderr, "%s\n", SDL_GetError()); return 2; }
    window = SDL_CreateWindow("SDL event-only probe", 0, 0, 32, 32, 0);
    if (!window) { fprintf(stderr, "%s\n", SDL_GetError()); return 3; }
    start = milliseconds();
    while (milliseconds() - start < 700u && count < 4u) {
        while (SDL_PollEvent(&event)) {
            if (event.type != TWC_SDL_KEYDOWN && event.type != TWC_SDL_KEYUP) continue;
            if (count == 4u || event.key.keysym.scancode != (int)expected_scancode[count] ||
                event.key.state != expected_down[count] || event.key.repeat != 0u ||
                event.type != (expected_down[count] ? TWC_SDL_KEYDOWN : TWC_SDL_KEYUP)) return 4;
            own_state_array_stayed_clear &= SDL_GetKeyboardState(NULL)[expected_scancode[count]] == 0;
            ++count;
        }
        nanosleep(&nap, NULL);
    }
    SDL_DestroyWindow(window);
    SDL_Quit();
    printf("{\"passed\":%s,\"keyboard_events_received\":%u,\"sdl_device_state_unchanged\":%s,\"game_or_emulator_launched\":false}\n",
           count == 4u ? "true" : "false", count,
           own_state_array_stayed_clear ? "true" : "false");
    return count == 4u ? 0 : 5;
}
