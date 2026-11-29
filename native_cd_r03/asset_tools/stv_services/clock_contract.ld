OUTPUT_ARCH(sh)
ENTRY(_twc_stv_clock_advance)
SECTIONS {
    . = 0x06002000;
    .text : { *(.text*) *(.rodata*) }
    .data : { *(.data*) }
    .bss : { *(.bss*) *(COMMON) }
    /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.text) <= 128, "clock model code unexpectedly grew")
ASSERT(SIZEOF(.data) == 0 && SIZEOF(.bss) == 0, "unexpected clock state allocation")
