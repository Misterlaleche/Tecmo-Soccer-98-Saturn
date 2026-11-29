OUTPUT_FORMAT("elf32-sh")
OUTPUT_ARCH(sh)
ENTRY(twc_transition_entry)
SECTIONS {
  . = 0x002ff000;
  .text : { *(.text*) *(.rodata*) }
  /DISCARD/ : { *(.comment*) *(.note*) *(.eh_frame*) }
}
ASSERT(twc_transition_entry == 0x002ff000, "Unexpected transition address")
ASSERT(SIZEOF(.text) <= 0x1000, "Transition exceeds last low-RAM page")
