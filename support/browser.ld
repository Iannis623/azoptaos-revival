SECTIONS
{
    .text 0x54d000 : { *(.text) *(.text.*) *(.rodata*) }
    /DISCARD/ : { *(*) }
}
