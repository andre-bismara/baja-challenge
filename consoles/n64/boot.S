# BAJA CHALLENGE - Nintendo 64 entry point (the libdragon IPL3 jumps here at 0x80000400).
    .set noreorder
    .section .text.boot, "ax"
    .globl _start
_start:
    lui   $t0, 0x3000              # Status: CU0 | CU1 on (FPU), kernel mode, no interrupts
    mtc0  $t0, $12
    nop
    lui   $t0, 0x0100              # FPU: round to nearest, no traps, denormal results flush to zero
    ctc1  $t0, $31                 # (without FS the VR4300 raises an exception on them)
    lui   $sp, 0x803F              # stack at 0x803F0000 (top of the 4 MiB base RAM)
    la    $t0, __bss_start
    la    $t1, __bss_end
1:  beq   $t0, $t1, 2f
    nop
    sw    $zero, 0($t0)
    b     1b
    addiu $t0, $t0, 4
2:  lui   $t0, 0x8000              # write back and invalidate the whole D-cache (8 KB): lines left dirty by
    addiu $t1, $t0, 0x2000         # the clear above would later overwrite the RDP list, audio and PIF
    .set push                      # buffers, which are written uncached (emulators without cache hide it)
    .set mips3
4:  cache 0x01, 0($t0)
    addiu $t0, $t0, 16
    bne   $t0, $t1, 4b
    nop
    .set pop
    jal   main
    nop
3:  b     3b
    nop
