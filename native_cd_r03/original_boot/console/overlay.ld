OUTPUT_FORMAT("elf32-sh")
OUTPUT_ARCH(sh)
ENTRY(_twc_console_overlay_entry)
SECTIONS {
  . = 0x00200000;
  _console_overlay_start = .;
  .image : {
    LONG(0x54434f38)
    LONG(1)
    LONG(_console_overlay_initialized_end - _console_overlay_start)
    LONG(_twc_console_overlay_entry)
    KEEP(*(.text.entry))
    *(.text*) *(.rodata*) *(.data*)
    . = ALIGN(4);
    _console_overlay_initialized_end = .;
  }
  .bss (NOLOAD) : {
    _console_overlay_bss_start = .;
    *(.bss*) *(COMMON)
    . = ALIGN(4);
    _console_overlay_bss_end = .;
  }
  _console_overlay_end = .;
  /DISCARD/ : { *(.comment*) *(.note*) *(.eh_frame*) }
}
ASSERT(_twc_console_overlay_entry == 0x00200010, "Overlay entry moved")
ASSERT(_console_overlay_end <= 0x00210000, "Console UI overlaps BIOS backup workspace")
ASSERT(_console_overlay_bss_start <= _console_overlay_bss_end, "Invalid overlay BSS")
