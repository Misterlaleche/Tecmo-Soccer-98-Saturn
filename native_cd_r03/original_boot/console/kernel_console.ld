OUTPUT_FORMAT("elf32-sh")
OUTPUT_ARCH(sh)
ENTRY(_twc_kernel_entry)
SECTIONS {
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
ASSERT(_transfer_end <= 0x00300000, "Temporary boot exceeds last low-RAM page")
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
