#ifndef TWC_NATIVE_INPUT_H
#define TWC_NATIVE_INPUT_H

typedef unsigned char TwcInputU8;
typedef unsigned short TwcInputU16;
typedef unsigned int TwcInputU32;

#ifndef TWC_CONSOLE_MODE
#define TWC_CONSOLE_MODE 0
#endif

#define TWC_INPUT_MAGIC 0x54494e31u /* TIN1 */
#define TWC_INPUT_WINDOW_BYTES 0x300u

enum {
    TWC_INPUT_OK = 0,
    TWC_INPUT_BAD_STATE = -0x6101,
    TWC_INPUT_UNSUPPORTED_PROFILE = -0x6102,
    TWC_INPUT_BAD_QUEUE = -0x6103,
    TWC_INPUT_BAD_PLAYER = -0x6104,
    TWC_INPUT_UNSUPPORTED_SCSP_LATCH = -0x6105
};

/* Caller-owned native state. No physical Saturn backup memory is accessed.
 * Accounting is private home-console bookkeeping, not a serialized ST-V EEPROM.
 * The historical profile has two players, shared credits, one coin per credit,
 * no bonus and no free play: the verified source factory configuration.
 * TWC_CONSOLE_MODE=1 keeps that validated source configuration and the 88-byte
 * state ABI, but disables coin input/accounting and allows starts without
 * credits. Coin counters, credits and remainder stay zero; no credits are
 * fabricated to make the original start path eligible.
 */
typedef struct TwcNativeInputState {
    TwcInputU32 magic;
    TwcInputU32 poll_sequence;
    TwcInputU32 credited_sequence;
    TwcInputU32 last_error;
    TwcInputU32 raw_ports[6];
    TwcInputU32 coins[2];
    TwcInputU32 coins_processed;
    TwcInputU32 credits_awarded;
    TwcInputU32 starts[2];
    TwcInputU32 continues[2];
    TwcInputU32 dropped_notifications;
    TwcInputU32 credit_limit;
    TwcInputU32 credits;
    TwcInputU32 remainder;
} TwcNativeInputState;

/* Window represents original06000600..060008ff and defaults in this port to
 * 06003d00. Use the SAME cache alias as the original game's relocated reads.
 * These functions use ordinary SH2 C ABI; they perform no MMIO and do not
 * change SR/GBR/VBR. Caller serializes tick/start transactions (e.g. masks
 * interrupts around slot664) and traps a negative return rather than faking
 * success. Service660/668/66c can retain the already verified assembly leaves.
 */
int twc_input_init(volatile TwcInputU8 *window, TwcNativeInputState *state,
                   TwcInputU32 region_word);

/* Six ACTIVE-HIGH logical JAMMA ports, order corresponding to original
 * 2864,2868,286c,2870,2874,2878. Supported two-player protocol:
 * ports0/1 low3 = actions; bits4..7 = directions; port2 bits4/5 = Start;
 * port2 bits0/1 = physical coin switches (credits awarded on release in the
 * historical mode; masked in console mode). The hardware adapter maps Saturn
 * D-pad/A/B/C/Start; L maps to coins only when TWC_CONSOLE_MODE=0.
 */
int twc_input_poll(volatile TwcInputU8 *window, TwcNativeInputState *state,
                   const TwcInputU32 logical_ports[6]);

/* Call once after each poll, followed by publish. Repeated calls with the same
 * poll sequence are idempotent. A held coin button cannot auto-repeat credits.
 * Console mode only acknowledges the sequence, with no coin queues or dirty
 * accounting update.
 */
int twc_credit_tick(volatile TwcInputU8 *window, TwcNativeInputState *state);
int twc_state_publish(volatile TwcInputU8 *window, TwcNativeInputState *state);

/* Original slot664's gameplay transaction: publish/check eligibility, consume
 * one shared credit in historical mode and return1, else return0. Console mode
 * accepts either player without a credit transaction. Only an actual caller
 * request records a start: the title/menu caller must authorize New Game,
 * and the poller never starts a game by itself. Player0/1 supported.
 * Original signed player=-1 probes byte73f; with fresh state this returns0.
 */
int twc_start_consume(volatile TwcInputU8 *window, TwcNativeInputState *state,
                      int player);

#endif
