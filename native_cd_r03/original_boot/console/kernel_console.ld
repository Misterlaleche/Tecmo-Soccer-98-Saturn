OUTPUT_FORMAT("elf32-sh")
OUTPUT_ARCH(sh)
ENTRY(_twc_kernel_entry)
SECTIONS {
  /* This page prefix becomes CD/pause scratch only after the one-shot boot
   * has jumped to the original program. It must not enter kernel BSS clear. */
  .cd_scratch 0x002ff000 (NOLOAD) : {
    _cd_scratch_start = .;
    KEEP(*(.bss.twc_cd_scratch .cd_scratch))
    _cd_scratch_end = .;
  }
  . = 0x002ff000;
  _transfer_start = .;
  .transfer : {
    KEEP(*(.text.transfer))
    . = ALIGN(4);
    _boot_body_start = .;
    KEEP(*(.text.boot))
    _boot_body_end = .;
  }
  _transfer_end = .;
  /* The old idle poll is replaced at all four external pointer literals.
   * Three literal cells shared with preceding code move to the end here;
   * four original MOV.L displacements are adjusted by the patch contract. */
  . = 0x06008a9e;
  .console_aux 0x06008a9e : {
    _console_aux_start = .;
    SHORT(0x0009)
    KEEP(*console_console_gateway.o(.text.twc_console_boot .text.twc_console_dispatch))
    _console_aux_code_end = .;
    . = 0xf2;
    LONG(0x06003d3c) LONG(0x06003d44) LONG(0x06004a6c)
    . = 0x102;
    _console_aux_end = .;
  }
  /* The three obsolete credit renderers have19 audited direct callers:
   * three disappear with the idle poll; the remaining16 target one RTS. */
  . = 0x06008e88;
  .console : {
    _console_resident_start = .;
    _twc_console_credit_noop = .;
    SHORT(0x000b) SHORT(0x0009)
    KEEP(*console_console_gateway.o(.text* .rodata*))
    *console_console_crt.o(.text.twc_console_vdp1_publish .text.twc_console_crt_apply)
    KEEP(*console_console_crt_hook.o(.text*))
    KEEP(*(.console.name))
    . = ALIGN(4);
    _console_crt_mutable_start = .;
    *(.console_crt_data)
    _console_crt_mutable_end = .;
    _console_code_end = .;
    . = 0x5f8;
    _console_state = .;
    LONG(0)
    . += 60;
    _console_state_end = .;
    . = 0x644;
    _console_resident_end = .;
  }
  /* Original FS entries retain their guarded12-byte jumps. Their retired
   * bodies are separate caves, including their private name helper/literals. */
  .console_fs_init 0x06009620 : {
    _console_fs_init_start = .;
    *console_console_controls.o(.text.chord .text.consume_actions)
    *input_twc_pad_hw.o(.rodata.select.*)
    *adapters_twc_game_adapters.o(.text.fail)
#if TWC_CONSOLE_CD_COMPRESSION
    *backend_twc_cd_hw.o(.text.twc_cd_hw_read_sectors)
#endif
    _console_fs_init_used_end = .;
    . = 0x9c;
    _console_fs_init_end = .;
  }
  .console_fs_read 0x060096c8 : {
    _console_fs_read_start = .;
    *console_console_controls.o(.text.twc_console_controls_timing)
    *backend_twc_cd_reader.o(.text.le32)
    *console_kit_cache.o(.text.twc_kit_cache_put)
    *input_twc_native_input.o(.rodata.system_config.* .rodata.game_profile.*)
    *kernel.o(.text.native_clock_service)
    _console_fs_read_used_end = .;
    . = 0x9c;
    _console_fs_read_end = .;
  }
  .console_fs_protected 0x06009770 : {
    _console_fs_protected_start = .;
#if TWC_CONSOLE_CD_COMPRESSION
    /* PROGRAM is installed before bridge_init. These existing bodies fit
     * the retired FS body; the expanded index stays in resident rodata. */
    *adapters_twc_game_adapters.o(.text.load_table)
    *input_twc_stv_bridge.o(.text.twc_bridge_init)
#else
    *backend_twc_cd_reader.o(.rodata.fast_names)
#endif
    _console_fs_protected_used_end = .;
    . = 0x114;
    _console_fs_protected_end = .;
  }
  .console_statistics 0x06006c64 : {
    _console_statistics_start = .;
    KEEP(*console_demo_stop.o(.text.twc_demo_stop))
    *kernel.o(.text.native_start_service .text.native_backup_access_service)
#if TWC_CONSOLE_CD_COMPRESSION
    /* Keep the same installed pad tail even with demo stop disabled. */
    . = 0x98;
    *input_twc_pad.o(.text.twc_pad_init)
#endif
    _console_statistics_used_end = .;
    . = 0xb6;
    _console_statistics_end = .;
  }
  /* Native filename lookups start after PROGRAM takeover. The Jo bootstrap
   * uses its own reader; the retired statistics pool is then persistent. */
  .console_statistics_pool_b 0x06006d7c : {
    _console_statistics_pool_b_start = .;
    *backend_twc_cd_reader.o(.text.name_size)
    _console_statistics_pool_b_used_end = .;
    . = 0x1c;
    _console_statistics_pool_b_end = .;
  }
  .console_credit_data 0x06064930 : {
    _console_credit_data_start = .;
    *console_kit_cache.o(.text.eligible .text.twc_kit_cache_get)
    _console_credit_data_used_end = .;
    . = 0x74;
    _console_credit_data_end = .;
  }
  .console_fs_error 0x060649ac : {
    _console_fs_error_start = .;
    *console_kit_cache.o(.text.twc_kit_cache_reset)
    _console_fs_error_used_end = .;
    . = 0x10;
    _console_fs_error_end = .;
  }
  .console_acct_tail 0x06009ad4 : {
    _console_acct_tail_start = .;
    *kernel.o(.text.twc_console_fault)
    _console_acct_tail_used_end = .;
    . = 0x18;
    _console_acct_tail_end = .;
  }
  .console_capa_tail 0x06009af8 : {
    _console_capa_tail_start = .;
    *backend_twc_cd_reader.o(.text.twc_cd_fail)
    *adapters_twc_game_adapters.o(.rodata.load_table.str1.4)
#if TWC_CONSOLE_CD_COMPRESSION
    *console_transport.o(.rodata.twc_transport_unpack.str1.4)
#endif
    _console_capa_tail_used_end = .;
    . = 0x18;
    _console_capa_tail_end = .;
  }
  .console_table_pool 0x06009b2c : {
    _console_table_pool_start = .;
    *backend_twc_cd_reader.o(.text.twc_cd_read_bytes)
    _console_table_pool_used_end = .;
    . = 0x1c;
    _console_table_pool_end = .;
  }
  /* ACCT decoder ends exactly at6648; CAPA begins at7000. The blob is
   * carried in original FF bytes at rawfa000 and installed after takeover. */
  .console_runtime 0x002f6648 : {
    _console_runtime_start = .;
    KEEP(*console_console_runtime.o(.text* .rodata* .data*))
    *console_console_controls.o(.text.read_keys .text.player_keys .text.twc_console_abort_task)
    KEEP(*console_console_controls_tail.o(.text*))
    *console_lz_codec.o(.text.twc_lz_unpack)
    *console_transport.o(.text* .rodata*)
    *console_kit_cache.o(.text.access_cache)
    *console_audio_reuse.o(.text* .rodata*)
    *console_motion_reuse.o(.text* .rodata*)
    *kernel.o(.text.twc_kernel_fnv)
    *kernel.o(.text.native_backup_reset_service)
    *kernel.o(.text.backup_result)
    . = ALIGN(4);
    _console_runtime_binary_end = .;
  }
  .console_runtime_bss (NOLOAD) : {
    _console_runtime_bss_start = .;
    *(.bss.console_runtime .console_runtime_bss)
    . = ALIGN(4);
    _console_runtime_bss_end = .;
  }
  _console_runtime_end = .;
  . = 0x06000d00;
  _kernel_start = .;
  .text : {
    KEEP(*(.text.entry))
    KEEP(*(.text.twc_fs_init))
    KEEP(*(.text.twc_fs_read))
    KEEP(*(.text.twc_fs_read_protected))
    KEEP(*(.text.twc_load_acct_table))
    KEEP(*(.text.twc_load_capa_table))
    KEEP(*(.text.twc_sound_port_bridge))
    KEEP(*(.text.twc_start_edges_consume))
    KEEP(*(.text.twc_console_scheduler))
    *(.text.stv_wrappers)
    *(.text.twc_stv_leaves)
    *(.text.twc_stv_config)
    *(.text.twc_trap_*)
    *(.text.twc_service_trap)
    *(.text*)
    *(.rodata*)
  }
  . = ALIGN(4);
  .data : { *(.data*) }
  . = ALIGN(4);
  _kernel_binary_end = .;
  .bss (NOLOAD) : {
    _kernel_bss_start = .;
    *(.bss.report)
    *(.bss*) *(COMMON)
    . = ALIGN(4);
    _kernel_bss_end = .;
  }
  _kernel_end = .;
  _twc_stv_window = 0x06003d00;
  PROVIDE(_twc_pending_start_edges = _twc_kernel_report + 68);
  PROVIDE(_twc_timing_clock = _twc_native_frame_state + 36);
  PROVIDE(_twc_timing_backup_error = _twc_native_backup_state + 548);
  /DISCARD/ : { *(.comment*) *(.note*) *(.eh_frame*) }
}
ASSERT(_twc_kernel_entry == 0x06000d00, "Resident entry stub moved")
ASSERT(twc_transition_entry == 0x002ff000, "Transition entry moved")
ASSERT(_boot_body_start == 0x002ff054, "Original transition size changed")
ASSERT(_twc_kernel_boot == _boot_body_start, "Temporary boot body moved")
ASSERT(_boot_body_end > _boot_body_start, "Temporary boot body is missing")
ASSERT(_transfer_end <= 0x002ff800, "Temporary boot exceeds consumed scratch prefix")
ASSERT(_cd_scratch_start == 0x002ff000, "CD scratch start moved")
ASSERT(_cd_scratch_end == 0x002ff800, "CD scratch must be exactly2048 bytes")
ASSERT(_console_runtime_start == 0x002f6648, "Runtime start exceeds ACCT allocation proof")
ASSERT(_console_runtime_binary_end > _console_runtime_start, "Runtime export is missing")
ASSERT(_console_runtime_end <= 0x002f7000, "Runtime overlaps original CAPA data")
ASSERT(_console_fs_init_start == 0x06009620 && _console_fs_init_end == 0x060096bc, "FS init tail moved")
ASSERT(_console_fs_read_start == 0x060096c8 && _console_fs_read_end == 0x06009764, "FS read tail moved")
ASSERT(_console_fs_protected_start == 0x06009770 && _console_fs_protected_end == 0x06009884, "FS protected tail moved")
ASSERT(_console_fs_init_used_end <= _console_fs_init_end, "FS init tail overflow")
ASSERT(_console_fs_read_used_end <= _console_fs_read_end, "FS read tail overflow")
ASSERT(_console_fs_protected_used_end <= _console_fs_protected_end, "FS protected tail overflow")
ASSERT(_console_statistics_start == 0x06006c64 && _console_statistics_end == 0x06006d1a, "Statistics cave moved")
ASSERT(_console_credit_data_start == 0x06064930 && _console_credit_data_end == 0x060649a4, "Credit data cave moved")
ASSERT(_console_fs_error_start == 0x060649ac && _console_fs_error_end == 0x060649bc, "FS error cave moved")
ASSERT(_console_acct_tail_start == 0x06009ad4 && _console_acct_tail_end == 0x06009aec, "ACCT tail cave moved")
ASSERT(_console_capa_tail_start == 0x06009af8 && _console_capa_tail_end == 0x06009b10, "CAPA tail cave moved")
ASSERT(_console_table_pool_start == 0x06009b2c && _console_table_pool_end == 0x06009b48, "Table pool cave moved")
ASSERT(_console_statistics_used_end <= _console_statistics_end, "Statistics cave overflow")
ASSERT(_console_statistics_pool_b_start == 0x06006d7c && _console_statistics_pool_b_end == 0x06006d98, "Statistics pool B moved")
ASSERT(_console_statistics_pool_b_used_end <= _console_statistics_pool_b_end, "Statistics pool B overflow")
ASSERT(_console_credit_data_used_end <= _console_credit_data_end, "Credit data cave overflow")
ASSERT(_console_fs_error_used_end <= _console_fs_error_end, "FS error cave overflow")
ASSERT(_console_acct_tail_used_end <= _console_acct_tail_end, "ACCT tail cave overflow")
ASSERT(_console_capa_tail_used_end <= _console_capa_tail_end, "CAPA tail cave overflow")
ASSERT(_console_table_pool_used_end <= _console_table_pool_end, "Table pool cave overflow")
ASSERT(_kernel_start >= 0x06000d00, "Kernel overwrites retained retail BIOS")
ASSERT(_kernel_end <= 0x06003d00, "Resident code/data/scratch overlaps private STV window")
ASSERT(_twc_stv_window + 0x300 == 0x06004000, "Incorrect private window end")

ASSERT(_console_resident_start == 0x06008e88, "Console cave start moved")
ASSERT(_console_aux_start == 0x06008a9e, "Console auxiliary region moved")
ASSERT(_console_aux_code_end <= 0x06008b90, "Console auxiliary code overwrites shared literals")
ASSERT(_console_aux_end == 0x06008ba0, "Console auxiliary region overwrites join routine")
ASSERT(_console_crt_mutable_end - _console_crt_mutable_start == 64, "CRT command buffers must be64 bytes")
ASSERT(_console_code_end <= 0x06009480, "Console code overlaps persistent state")
ASSERT(_console_state == 0x06009480, "Console state ABI moved")
ASSERT(_console_state_end == 0x060094c0, "Console state ABI size differs")
ASSERT(_console_resident_end == 0x060094cc, "Console overwrites following original function")
