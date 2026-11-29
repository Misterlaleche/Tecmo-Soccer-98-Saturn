ENTRY(_twc_start_edges_latch)
SECTIONS { . = 0x06003000; .text : { KEEP(*(.text*)) } .data : { *(.data*) } .bss : { *(.bss*) } _twc_pending_start_edges = 0x06003130; /DISCARD/ : { *(.comment) *(.note*) } }
