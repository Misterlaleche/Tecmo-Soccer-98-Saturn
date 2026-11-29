#ifndef TWC_GAME_ADAPTERS_H
#define TWC_GAME_ADAPTERS_H

typedef struct {
    unsigned magic, error, sound_calls, sound_off_calls, sound_on_calls;
    unsigned sound_last_shadow, sound_last_command, sound_last_response;
    unsigned table_calls, table_last_raw_offset, table_last_bytes;
    unsigned table_last_fnv1a32, table_completed;
} TwcGameAdapterReport;

extern volatile TwcGameAdapterReport twc_game_adapter_report;
/* Assembly entry: preserves every register and SR, consumes original R0. */
void twc_sound_port_bridge(void);
/* Internal C half; call only through the register-preserving assembly entry. */
void twc_sound_port_command(unsigned shadow);
/* Native replacement for the two explicit odd-lane cartridge table copies. */
void twc_load_acct_table(void);
void twc_load_capa_table(void);

#endif
