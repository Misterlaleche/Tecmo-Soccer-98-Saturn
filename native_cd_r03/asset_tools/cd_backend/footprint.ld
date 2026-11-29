/* Candidate-address size check only. This file does not reserve or install RAM. */
OUTPUT_FORMAT("elf32-sh")
OUTPUT_ARCH(sh)
ENTRY(_twc_cd_init)
SECTIONS
{
    . = 0x06000d00;
    _twc_cd_component_start = .;
    .text : { *(.text*) *(.rodata*) }
    . = ALIGN(4);
    .data : { *(.data*) }
    . = ALIGN(4);
    .bss : { *(.bss*) *(COMMON) }
    . = ALIGN(4);
    _twc_cd_component_end = .;
    /DISCARD/ : { *(.comment*) *(.note*) *(.eh_frame*) }
    ASSERT(_twc_cd_component_end <= 0x06004000, "CD component exceeds candidate resident window")
}
