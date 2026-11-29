/* Link-only proof of the leaves. This is not a complete boot image. */
OUTPUT_ARCH(sh)
ENTRY(_twc_stv_copy20)
_twc_stv_window = 0x06003d00;
SECTIONS {
    . = 0x06002000;
    .text : { *(.text*) *(.rodata*) }
    .data : { *(.data*) }
    .bss : { *(.bss*) *(COMMON) }
    /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.text) <= 128, "leaf code unexpectedly grew")
ASSERT(SIZEOF(.data) == 0 && SIZEOF(.bss) == 0, "unexpected leaf data allocation")
