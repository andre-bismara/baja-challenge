OUTPUT_ARCH(mips)
ENTRY(_start)
SECTIONS {
  . = 0x80000400;
  .text : { *(.text.boot) *(.text .text.*) }
  .rodata : { *(.rodata .rodata.*) *(.sdata2 .sdata2.*) }
  .data : { *(.data .data.*) *(.sdata .sdata.*) }
  . = ALIGN(16);
  __bss_start = .;
  .bss : { *(.sbss .sbss.*) *(.bss .bss.*) *(COMMON) }
  . = ALIGN(16);
  __bss_end = .;
  /DISCARD/ : { *(.note*)  *(.MIPS.abiflags) *(.reginfo) *(.comment) *(.gnu.attributes) *(.pdr) *(.mdebug*) }
}
