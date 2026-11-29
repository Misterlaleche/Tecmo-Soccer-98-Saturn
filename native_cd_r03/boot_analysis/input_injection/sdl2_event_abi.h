#ifndef TWC_SDL2_EVENT_ABI_H
#define TWC_SDL2_EVENT_ABI_H

#include <stddef.h>
#include <stdint.h>

/* Narrow public SDL2 ABI used by the supplied Linux x86_64 Mednafen build.
 * No SDL implementation is copied. See source_provenance.json / README.md. */
typedef struct TwcSdlKeysym {
    int32_t scancode;
    int32_t sym;
    uint16_t mod;
    uint32_t unused;
} TwcSdlKeysym;

typedef struct TwcSdlKeyboardEvent {
    uint32_t type;
    uint32_t timestamp;
    uint32_t window_id;
    uint8_t state, repeat, padding2, padding3;
    TwcSdlKeysym keysym;
} TwcSdlKeyboardEvent;

typedef union TwcSdlEvent {
    uint32_t type;
    TwcSdlKeyboardEvent key;
    uint8_t bytes[56];
    uint64_t alignment;
} TwcSdlEvent;

_Static_assert(sizeof(void *) == 8, "This probe supports Linux x86_64 only");
_Static_assert(sizeof(TwcSdlEvent) == 56, "SDL2 event ABI size");
_Static_assert(sizeof(TwcSdlKeyboardEvent) == 32, "SDL2 keyboard event ABI size");
_Static_assert(offsetof(TwcSdlKeyboardEvent, keysym) == 16, "SDL2 keysym ABI offset");

#define TWC_SDL_KEYDOWN 0x300u
#define TWC_SDL_KEYUP 0x301u

#endif
