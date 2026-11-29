OUTPUT_FORMAT("elf32-sh")
OUTPUT_ARCH(sh)
ENTRY(twc_transition_entry)
SECTIONS {
  . = 0x002f0000;
  .text : { *(.text*) *(.rodata*) }
  /DISCARD/ : { *(.comment*) *(.note*) *(.eh_frame*) }
}
ASSERT(twc_transition_entry == 0x002f0000, "Unexpected transition address")
ASSERT(twc_first_service_trap == 0x002f0200, "Unexpected first-service trap address")
ASSERT(twc_terminal_loop == 0x002f0500, "Unexpected terminal loop address")
ASSERT(SIZEOF(.text) < 0x1000, "Transition exceeds owned low-RAM code page")
