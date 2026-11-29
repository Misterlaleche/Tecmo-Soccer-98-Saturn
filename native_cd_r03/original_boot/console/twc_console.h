#ifndef TWC_CONSOLE_H
#define TWC_CONSOLE_H

typedef unsigned char TwcConsoleU8;
typedef signed char TwcConsoleS8;
typedef unsigned short TwcConsoleU16;
typedef unsigned int TwcConsoleU32;

#define TWC_CONSOLE_MAGIC 0x54434338u
#define TWC_CONSOLE_ABI 1u
#define TWC_CONSOLE_STATE_ADDRESS 0x06009480u
#define TWC_CONSOLE_OVERLAY_ADDRESS 0x00200000u
#define TWC_CONSOLE_OVERLAY_LIMIT 0x00210000u
#define TWC_CONSOLE_OVERLAY_MAGIC 0x54434f38u
#define TWC_CONSOLE_CRT_MIN (-16)
#define TWC_CONSOLE_CRT_MAX 16
#define TWC_CONSOLE_PACKET_BYTES 20u

enum {
    TWC_CONSOLE_GAME = 0,
    TWC_CONSOLE_MENU = 1,
    TWC_CONSOLE_OPTIONS = 2,
    TWC_CONSOLE_CRT = 3
};

typedef struct TwcConsolePreferences {
    TwcConsoleU8 config[8];
    TwcConsoleS8 x, y;
} TwcConsolePreferences;

/* Placed in the audited former credit renderer, outside original cleared BSS.
 * The overlay is transient; this 64-byte state and all return paths are not. */
typedef struct TwcConsoleState {
    TwcConsoleU32 magic;
    TwcConsoleU8 config[8];
    TwcConsoleS8 x, y;
    TwcConsoleU8 screen, requested_players;
    TwcConsoleU32 auto_open;
    TwcConsoleU32 module_loads;
    TwcConsoleU32 menu_opens;
    TwcConsoleU32 new_games;
    int save_status;
    TwcConsoleU32 save_writes;
    int load_status;
    TwcConsoleU32 last_action;
    TwcConsoleU32 version;
    TwcConsoleU32 scene_returns;
    TwcConsoleU32 crt_applies;
    TwcConsoleU32 reserved;
} TwcConsoleState;

typedef char TwcConsoleStateSize[(sizeof(TwcConsoleState) == 64u) ? 1 : -1];
typedef char TwcConsolePreferencesSize[(sizeof(TwcConsolePreferences) == 10u) ? 1 : -1];

#define TWC_CONSOLE_STATE ((volatile TwcConsoleState *)TWC_CONSOLE_STATE_ADDRESS)

void twc_console_defaults(TwcConsolePreferences *p);
int twc_console_preferences_valid(const TwcConsolePreferences *p);
void twc_console_encode(TwcConsoleU8 output[TWC_CONSOLE_PACKET_BYTES],
                        const TwcConsolePreferences *p);
int twc_console_decode(TwcConsolePreferences *p, const TwcConsoleU8 *input,
                        unsigned size);

/* mode0: restore settings/defaults at native FS initialization.
 * mode1: title menu; returns selected player mask1..3 or0 for Back.
 * Resident callers validate the complete module before invoking this entry. */
int twc_console_overlay(unsigned mode, unsigned players);
unsigned twc_console_call_ui(unsigned mode, unsigned players);
void twc_console_fault(unsigned code, unsigned detail) __attribute__((noreturn));
void twc_console_boot(void);
int twc_console_poll(void);
unsigned twc_console_dispatch(void);
void twc_console_crt_apply(void);

#endif
