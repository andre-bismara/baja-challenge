; Poeira e Pulo - original SNES homebrew (LoROM 32 KB)
.p816
.smart
.macro A8
  sep #$20
.endmacro
.macro A16
  rep #$20
.endmacro
.macro POKE reg, val
  lda #val
  sta reg
.endmacro
.macro DMA src, len, mode, bbus
  ldx #.loword(src)
  stx $4302
  stz $4304
  ldx #len
  stx $4305
  POKE $4300, mode
  POKE $4301, bbus
  POKE $420B, 1
.endmacro
.macro VRAM addr, src, len
  ldx #addr
  stx $2116
  DMA src, len, 1, $18
.endmacro

.zeropage
state:  .res 2   ; 0 title, 1 platform, 2 race, 3 win, 4 boss
bx:     .res 2
bdir:   .res 2
hp:     .res 2
inv:    .res 2
px:     .res 2
py:     .res 2   ; 12.4 fixed
vy:     .res 2
ground: .res 2
camx:   .res 2
pad:    .res 2
prev:   .res 2
new:    .res 2
ex:     .res 6   ; scorpions x
edir:   .res 6
ealive: .res 6
rx:     .res 6   ; rocks
ry:     .res 6
prog:   .res 2
scroll: .res 2
rng:    .res 2
nmi:    .res 2
oami:   .res 2
tmp:    .res 4
.bss
oam:    .res 544

.code
reset:
  sei
  clc
  xce
  rep #$38
  ldx #$1FFF
  txs
  A8
  POKE $2100, $8F
  stz $4200
  stz $420C
  ldx #$2105
: stz a:0,x
  inx
  cpx #$2134
  bne :-
  A16
  ldx #0
: stz a:0,x
  inx
  inx
  cpx #$0200
  bne :-
  A8
  A16
  jsr spc_upload
  A8
  POKE $2115, $80
  stz $2121
  DMA bgpal, bgpal_len, 0, $22
  POKE $2121, 128
  DMA obpal, obpal_len, 0, $22
  VRAM $0000, bgt, bgt_len
  VRAM $6000, obt, obt_len
  POKE $2105, 1
  stz $210B
  POKE $2101, 3
  POKE $212C, $11
  A16
  lda #$1234
  sta rng
  jsr to_title

main:
  A16
  lda nmi
: cmp nmi
  beq :-
  lda pad
  eor prev
  and pad
  sta new
  lda pad
  sta prev
  jsr clear_oam
  lda state
  asl a
  tax
  jsr (states,x)
  bra main
states: .word s_title, s_platform, s_race, s_win, s_boss

; ---- screen loading (forced blank) ----
blank_on:
  A8
  stz $4200
  POKE $2100, $8F
  A16
  rts
blank_off:
  A8
  POKE $2100, $0F
  POKE $4200, $81
  A16
  stz camx
  stz scroll
  rts
.macro LOAD map, len, size
  jsr blank_on
  A8
  POKE $2107, size
  VRAM $4000, map, len
  A16
  jsr blank_off
.endmacro
to_title:
  stz state
  LOAD title, title_len, $40
  rts
to_platform:
  lda #1
  sta state
  jsr respawn
  ldx #4
: lda estart,x
  sta ex,x
  lda #1
  sta edir,x
  sta ealive,x
  dex
  dex
  bpl :-
  LOAD level, level_len, $41
  rts
estart: .word 180, 300, 420
respawn:
  lda #16
  sta px
  lda #(150*16)
  sta py
  stz vy
  stz camx
  rts
to_race:
  lda #2
  sta state
  stz prog
  lda #120
  sta px
  ldx #4
: lda rxs,x
  sta rx,x
  lda rys,x
  sta ry,x
  dex
  dex
  bpl :-
  LOAD road, road_len, $40
  rts
rxs: .word 80, 120, 160
rys: .word $FFF0, $FFB0, $FF70
to_win:
  lda #3
  sta state
  LOAD win, win_len, $40
  rts

s_title:
  lda new
  and #$1000
  beq :+
  jsr to_platform
: rts
s_win:
  lda new
  and #$1000
  beq :+
  jsr to_title
: rts

; ---- platform stage ----
solid_at:            ; X = pixel x, A = pixel y -> A nonzero if solid
  and #$00F8
  asl a
  asl a
  asl a              ; (y/8)*64
  sta tmp
  txa
  lsr a
  lsr a
  lsr a
  clc
  adc tmp
  tax
  lda colmap,x
  and #$00FF
  rts
s_platform:
  lda pad
  and #$0100
  beq :+
  lda px
  cmp #494
  bcs :+
  inc px
  inc px
: lda pad
  and #$0200
  beq :+
  lda px
  cmp #3
  bcc :+
  dec px
  dec px
: lda new          ; B or A
  and #$8080
  beq :+
  lda ground
  beq :+
  lda #.loword(-84)
  sta vy
: lda vy
  clc
  adc #4
  bmi :+
  cmp #64
  bcc :+
  lda #64
: sta vy
  clc
  adc py
  sta py
  stz ground
  lda vy
  bmi @air
  lda py            ; feet = y + 15
  lsr a
  lsr a
  lsr a
  lsr a
  clc
  adc #15
  sta tmp+2
  and #7
  cmp #6            ; only land when near the tile top
  bcs @air
  lda px
  clc
  adc #7
  tax
  lda tmp+2
  jsr solid_at
  beq @air
  lda tmp+2
  and #$00F8
  sec
  sbc #15
  asl a
  asl a
  asl a
  asl a
  sta py
  stz vy
  lda #1
  sta ground
@air:
  lda py
  cmp #(225*16)
  bcc :+
  jmp respawn
: lsr a
  lsr a
  lsr a
  lsr a
  sta tmp+2         ; hero screen y
  lda px
  sec
  sbc #120
  bpl :+
  lda #0
: cmp #256
  bcc :+
  lda #256
: sta camx
  ; scorpions
  ldx #4
@e:
  lda ealive,x
  beq @next
  lda ex,x
  clc
  adc edir,x
  sta ex,x
  sec
  sbc estart,x
  cmp #20
  beq @turn
  cmp #.loword(-20)
  bne @hit
@turn:
  lda edir,x
  eor #$FFFF
  inc a
  sta edir,x
@hit:
  lda ex,x
  sec
  sbc px
  clc
  adc #11
  cmp #23
  bcs @draw
  lda tmp+2         ; scorpion top is 177
  cmp #164
  bcc @draw
  cmp #192
  bcs @draw
  lda vy
  bmi @die
  beq @die
  stz ealive,x
  lda #.loword(-56)
  sta vy
  bra @next
@die:
  jmp respawn
@draw:
  lda ex,x
  sec
  sbc camx
  cmp #256
  bcs @next
  phx
  tax
  lda #$3002        ; tile 2, priority 3
  ldy #177
  jsr sprite
  plx
@next:
  dex
  dex
  bpl @e
  lda px
  sec
  sbc camx
  tax
  lda #$3000
  ldy tmp+2
  jsr sprite
  lda px
  cmp #484
  bcc :+
  jsr to_race
: rts

; ---- race stage ----
s_race:
  lda pad
  and #$0100
  beq :+
  lda px
  cmp #176
  bcs :+
  inc px
  inc px
  inc px
: lda pad
  and #$0200
  beq :+
  lda px
  cmp #68
  bcc :+
  dec px
  dec px
  dec px
: lda scroll
  sec
  sbc #4
  sta scroll
  inc prog
  lda prog
  cmp #1200
  bcc :+
  jmp to_boss
: ldx #4
@r:
  lda ry,x
  clc
  adc #3
  sta ry,x
  bmi @next
  cmp #224
  bcc @on
  lda rng           ; new lane: 16-bit LFSR
  lsr a
  bcc :+
  eor #$B400
: sta rng
  and #$007F
  clc
  adc #64
  sta rx,x
  lda #.loword(-32)
  sta ry,x
  bra @next
@on:
  lda rx,x
  sec
  sbc px
  clc
  adc #12
  cmp #25
  bcs @draw
  lda ry,x
  cmp #166
  bcc @draw
  cmp #194
  bcs @draw
  lda prog          ; crash: lose 3 s, rock goes away
  sec
  sbc #180
  bpl :+
  lda #0
: sta prog
  lda #.loword(-64)
  sta ry,x
  bra @next
@draw:
  phx
  ldy ry,x
  lda rx,x
  tax
  lda #$3006
  jsr sprite
  plx
@next:
  dex
  dex
  bpl @r
  ldx px
  ldy #180
  lda #$3004
  jsr sprite
  lda prog          ; progress marker climbing the right edge
  lsr a
  lsr a
  lsr a
  sta tmp
  lda #200
  sec
  sbc tmp
  tay
  ldx #232
  lda #$3000
  jmp sprite

; ---- music: send the program + sample to the sound CPU ----
spc_upload:
  A16
  lda #$BBAA
: cmp $2140
  bne :-
  lda #$0200
  sta $2142
  A8
  POKE $2141, 1
  POKE $2140, $CC
: cmp $2140
  bne :-
  ldx #0
@l:
  lda f:spcdata,x
  sta $2141
  txa
  sta $2140
: cmp $2140
  bne :-
  inx
  cpx #spc_len
  bne @l
  stz $2141
  ldy #$0200
  sty $2142
  txa
  inc a
  bne :+
  inc a
: sta $2140
: cmp $2140
  bne :-
  A16
  rts

; ---- boss ----
to_boss:
  lda #4
  sta state
  lda #3
  sta hp
  jsr boss_reset
  LOAD arena, arena_len, $40
  rts
boss_reset:
  lda #16
  sta px
  lda #(177*16)
  sta py
  stz vy
  lda #200
  sta bx
  lda #.loword(-1)
  sta bdir
  lda #60
  sta inv
  lda #3
  sta hp
  rts
s_boss:
  lda inv
  beq :+
  dec inv
: lda pad
  and #$0100
  beq :+
  lda px
  cmp #238
  bcs :+
  inc px
  inc px
: lda pad
  and #$0200
  beq :+
  lda px
  cmp #3
  bcc :+
  dec px
  dec px
: lda new
  and #$8080
  beq :+
  lda ground
  beq :+
  lda #.loword(-84)
  sta vy
: lda vy
  clc
  adc #4
  bmi :+
  cmp #64
  bcc :+
  lda #64
: sta vy
  clc
  adc py
  sta py
  stz ground
  cmp #(177*16)
  bcc :+
  lda #(177*16)
  sta py
  stz vy
  lda #1
  sta ground
: lda py
  lsr a
  lsr a
  lsr a
  lsr a
  sta tmp+2
  ; boss walks faster after each hit
  lda #4
  sec
  sbc hp
  tax
@walk:
  lda bx
  clc
  adc bdir
  sta bx
  cmp #9
  bcs :+
  lda #1
  sta bdir
: lda bx
  cmp #216
  bcc :+
  lda #.loword(-1)
  sta bdir
: dex
  bne @walk
  ; hero (16 wide) against boss (32 wide)
  lda px
  sec
  sbc bx
  clc
  adc #13
  cmp #42
  bcs @draw
  lda tmp+2
  cmp #146
  bcc @draw
  lda inv
  bne @draw
  lda vy
  bmi @die
  beq @die
  lda tmp+2
  cmp #170
  bcs @die
  lda #.loword(-72)
  sta vy
  lda #45
  sta inv
  dec hp
  bne @draw
  jmp to_win
@die:
  jsr boss_reset
@draw:
  lda inv            ; blink while invulnerable
  and #4
  bne @hud
  ldx bx
  ldy #160
  lda #$3008
  jsr sprite
  lda bx
  clc
  adc #16
  tax
  ldy #160
  lda #$300A
  jsr sprite
  ldx bx
  ldy #176
  lda #$300C
  jsr sprite
  lda bx
  clc
  adc #16
  tax
  ldy #176
  lda #$300E
  jsr sprite
@hud:
  lda hp             ; remaining boss life
  asl a
  asl a
  asl a
  asl a
  asl a
  sta tmp
: ldx tmp
  ldy #80
  lda #$3006
  jsr sprite
  lda tmp
  sec
  sbc #32
  sta tmp
  bne :-
  ldx px
  ldy tmp+2
  lda #$3000
  jmp sprite

; ---- sprites ----
clear_oam:
  ldx #510
  lda #$F0F0
: sta oam,x
  dex
  dex
  bpl :-
  ldx #30
  lda #$AAAA        ; all 16x16
: sta oam+512,x
  dex
  dex
  bpl :-
  stz oami
  rts
sprite:             ; X = x, Y = y, A = tile|attr
  pha
  phx
  ldx oami
  pla
  A8
  sta oam,x
  tya
  sta oam+1,x
  A16
  pla
  sta oam+2,x
  inx
  inx
  inx
  inx
  stx oami
  rts

vblank:
  rep #$30
  pha
  phx
  phy
  A8
  lda $4210
  ldx #0
  stx $2102
  ldx #.loword(oam)
  stx $4302
  stz $4304
  ldx #544
  stx $4305
  stz $4300
  POKE $4301, $04
  POKE $420B, 1
  lda camx
  sta $210D
  lda camx+1
  sta $210D
  lda scroll
  sta $210E
  lda scroll+1
  sta $210E
: lda $4212
  lsr a
  bcs :-
  A16
  lda $4218
  sta pad
  inc nmi
  ply
  plx
  pla
irq:
  rti

.segment "RODATA"
.include "data.inc"
.segment "AUDIO"
.include "audio.inc"

.segment "HEADER"
  .byte "POEIRA E PULO        "   ; 21
  .byte $20,$00,$06,$00,$01,$00,$00
  .word $FFFF,$0000
.segment "VECTORS"
  .word 0,0,irq,irq,irq,vblank,0,irq
  .word 0,0,irq,irq,irq,irq,reset,irq
