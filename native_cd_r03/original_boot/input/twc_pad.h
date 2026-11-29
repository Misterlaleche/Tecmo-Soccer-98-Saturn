#ifndef TWC_PAD_H
#define TWC_PAD_H

typedef struct TwcPadState {
    unsigned int raw[2];       /* standard-pad active-low16-bit words */
    unsigned int samples;
    unsigned int busy;
    unsigned int connected;    /* port bitmask */
    unsigned int unsupported;  /* port bitmask; neutral input for these ports */
    unsigned int last_sf;
    unsigned int last_sr;
} TwcPadState;

void twc_pad_init(TwcPadState *state);

/* Two standard digital pads, temporary SH2 direct mode. Dpad/A/B/C/Start map
 * naturally to JAMMA; L is a coin switch only in the historical arcade
 * profile. TWC_CONSOLE_MODE disables it, including its logical coin port.
 * X/Y/Z/R are currently unmapped. Six output words are ACTIVE-HIGH logical
 * ports A,B,C,E,F,D in the order consumed by twc_input_poll.
 * Returns0 for a completed sample,1 if SMPC is executing a command (last
 * sample is retained). Disconnected/unsupported devices are neutral and are
 * reported separately. Call init first; caller owns state and output storage.
 */
int twc_pad_poll(TwcPadState *state, unsigned int logical_ports[6]);

/* Small native primitives shared by slot664 transaction serialization. */
unsigned int twc_pad_irq_lock(void);
void twc_pad_irq_restore(unsigned int saved_sr);

#endif
