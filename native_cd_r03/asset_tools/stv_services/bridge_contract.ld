/* Link-only footprint/ABI check. Actual placement belongs to the kernel. */
OUTPUT_ARCH(sh)
ENTRY(_twc_bridge_tick)
SECTIONS {
    . = 0x06000d00;
    .text : { *(.text*) *(.rodata*) }
    .data : { *(.data*) }
    .bss : { *(.bss*) *(COMMON) }
    /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.text) < 0x1000, "bridge plus input exceeds expected footprint")
ASSERT(SIZEOF(.data) == 0, "unexpected initialized writable data")
ASSERT(SIZEOF(.bss) == 12, "only JAMMA shadow should be allocated here")
