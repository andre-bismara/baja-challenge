# BAJA CHALLENGE - Nintendo 64 entry point (the libdragon IPL3 jumps here at 0x80000400).
    .set noreorder
    .section .text.boot, "ax"
    .globl _start
_start:
    lui   $t0, 0x3000              # Status: CU0 | CU1 on (FPU), kernel mode, no interrupts
    mtc0  $t0, $12
    nop
    ctc1  $zero, $31               # FPU: round to nearest, no traps
    lui   $sp, 0x803F              # stack at 0x803F0000 (top of the 4 MiB base RAM)
    la    $t0, __bss_start
    la    $t1, __bss_end
1:  beq   $t0, $t1, 2f
    nop
    sw    $zero, 0($t0)
    b     1b
    addiu $t0, $t0, 4
2:  jal   main
    nop
3:  b     3b
    nop
