| BAJA CHALLENGE - Neo Geo startup: vector table, program header and C runtime.
  .section .vectors,"a"
  .long 0x0010F300, 0x00C00402
  .long 0x00C00408, 0x00C0040E, 0x00C00414, 0x00C00426, 0x00C00426, 0x00C00426
  .long 0x00C0041A, 0x00C00420, 0x00C00426, 0x00C00426, 0x00C0042C, 0x00C00426
  .long 0x00C00426, 0x00C00432
  .rept 8
  .long 0x00C00426
  .endr
  .long 0x00C00432                              | spurious
  .long _vblank, _timer, _irq3, _ignore, _ignore, _ignore, _ignore
  .rept 32
  .long _ignore
  .endr
  .section .header,"a"
  .ascii "NEO-GEO"
  .byte 0
  .word 0x0BA1                                  | game number (homebrew)
  .long 0x00100000                              | P ROM size
  .long 0x00100000                              | backup RAM block
  .word 0
  .byte 2, 0                                    | no eyecatcher
  .long _dip, _dip, _dip
  jmp _user
  jmp _return
  jmp _return
  jmp _return
  .org 0x182 - 0x100
  .long _security
  .long 0, 0, _dip
_dip:
  .ascii "BAJA CHALLENGE         "
  .word 0xFFFF, 0xFFFF
  .byte 0, 0
  .byte 0,0,0,0,0,0,0,0,0,0
  .align 2
| The original system programs compare this area with a check routine of their own
| before starting a cartridge. That routine belongs to SNK and is not distributed
| here: copiar_verificacao.py copies it from a BIOS file that you own.
  .global _security
_security:
  .rept 128
  rts
  .endr
  .text
| USER: request 0 = first time setup (give control back), anything else = play
_user:
  move.b %d0, 0x300001                          | watchdog
  tst.b 0x10FDAE
  bne.s 1f
  jmp 0x00C00444                                | SYSTEM_RETURN
1:
  move.w #0x2700, %sr
  lea 0x0010F300, %sp
  move.b %d0, 0x3A001B                          | cartridge fix layer and sound program
  move.b #2, 0x10FDAF                           | tell the system a game is running
  bset #7, 0x10FD80                             | the game handles the vertical blank
  lea _sbss, %a0
2:
  cmpa.l #_ebss, %a0
  bcc.s 3f
  clr.w (%a0)+
  bra.s 2b
3:
  lea _sidata, %a0
  lea _sdata, %a1
4:
  cmpa.l #_edata, %a1
  bcc.s 5f
  move.w (%a0)+, (%a1)+
  bra.s 4b
5:
  jsr main
_return:
  rts
_vblank:
  btst #7, 0x10FD80                             | system program busy?
  bne.s 1f
  jmp 0x00C00438                                | SYSTEM_INT1
1:
  move.w #4, 0x3C000C
  move.b %d0, 0x300001
  addq.w #1, vblanks
  rte
_timer:
  move.w #2, 0x3C000C
  rte
_irq3:
  move.w #1, 0x3C000C
_ignore:
  rte
