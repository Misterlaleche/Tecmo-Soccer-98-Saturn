/* Link-only proof of optional slot634. Not a complete boot image. */
OUTPUT_ARCH(sh)
ENTRY(_twc_stv_copy8)
_twc_stv_window = 0x06003d00;
SECTIONS {
    . = 0x06002000;
    .text : { *(.text*) *(.rodata*) }
    .data : { *(.data*) }
    .bss : { *(.bss*) *(COMMON) }
    /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.text) == 56, "slot634 code size changed")
ASSERT(SIZEOF(.data) == 0 && SIZEOF(.bss) == 0, "unexpected config leaf data")
