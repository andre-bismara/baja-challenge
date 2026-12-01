OUTPUT_ARCH(m68k)
MEMORY { rom (rx) : ORIGIN = 0, LENGTH = 1M
         ram (rw) : ORIGIN = 0x00100000, LENGTH = 0xE000 }
SECTIONS {
  .text : { KEEP(*(.vectors)) KEEP(*(.header)) *(.text*) *(.rodata*) . = ALIGN(2); } > rom
  .data : { _sdata = .; *(.data*) . = ALIGN(2); _edata = .; } > ram AT > rom
  _sidata = LOADADDR(.data);
  .bss (NOLOAD) : { _sbss = .; *(.bss*) *(COMMON) . = ALIGN(2); _ebss = .; } > ram
  /DISCARD/ : { *(.note*) *(.comment) *(.eh_frame) }
}
