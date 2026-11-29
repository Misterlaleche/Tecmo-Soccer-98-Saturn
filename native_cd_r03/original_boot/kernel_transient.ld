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
