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

/* Test-only observer: collect the real SDL queue without sharing the injector's
 * allowlist or parsing its event script to derive an expected result. */
int main(void)
{
    const struct timespec nap = {0, 1000000};
    unsigned count = 0, device_state_unchanged = 1;
    unsigned long long start;
    TwcSdlEvent event;
    void *window;
    if (SDL_Init(0x20u) != 0) { fprintf(stderr, "%s\n", SDL_GetError()); return 2; }
    window = SDL_CreateWindow("SDL two-pad event probe", 0, 0, 32, 32, 0);
    if (!window) { fprintf(stderr, "%s\n", SDL_GetError()); return 3; }
    start = milliseconds();
    fputs("{\"events\":[", stdout);
    while (milliseconds() - start < 250u) {
        while (SDL_PollEvent(&event)) {
            if (event.type != TWC_SDL_KEYDOWN && event.type != TWC_SDL_KEYUP) continue;
            if (event.key.keysym.scancode < 0 || event.key.keysym.scancode >= 512) return 4;
            device_state_unchanged &= SDL_GetKeyboardState(NULL)[event.key.keysym.scancode] == 0;
            printf("%s{\"scancode\":%d,\"down\":%u,\"sym\":%d,\"repeat\":%u,\"type\":%u}",
                   count ? "," : "", event.key.keysym.scancode, event.key.state,
                   event.key.keysym.sym, event.key.repeat, event.type);
            ++count;
        }
        nanosleep(&nap, NULL);
    }
    printf("],\"sdl_device_state_unchanged\":%s}\n", device_state_unchanged ? "true" : "false");
    SDL_DestroyWindow(window);
    SDL_Quit();
    return 0;
}
