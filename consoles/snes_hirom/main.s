; BAJA CHALLENGE - SNES HiROM base (stages 1 and 2): Mode 7 tracks built from the PC data,
; perspective tables per angle in ROM (HDMA, almost no CPU), cars rendered from the PC models.
; B gas, Y brake, left/right steer, SELECT next track, X next car.
.p816
.smart

.segment "ZEROPAGE"
frame:   .res 2
pad:     .res 2
prev:    .res 2
hit:     .res 2
posx:    .res 4          ; 16.16 map texels
posy:    .res 4
head:    .res 2          ; 0..65535 = one turn, 0 = north
speed:   .res 2          ; 8.8 texels per frame
track:   .res 2
car:     .res 2
tmp:     .res 4
sgn:     .res 2

.segment "CODE"
.macro DMA0 mode, reg, src, len
        lda #mode
        sta $4300
        lda #reg
        sta $4301
        ldx #.loword(src)
        stx $4302
        lda #^src
        sta $4304
        ldx #len
        stx $4305
        lda #1
        sta $420B
.endmacro

reset:  sei
        clc
        xce
        jml fast                ; run from bank $00
fast:   rep #$30
        ldx #$1FFF
        txs
        lda #0
        tcd
        sep #$20
        pha
        plb
        lda #$8F
        sta $2100
        stz $4200
        stz $420C
        ldx #$2101
@clr:   stz a:$0000,x
        stz a:$0000,x
        inx
        cpx #$2134
        bne @clr
        rep #$20
        ldx #$00FE
@zp:    stz $00,x
        dex
        dex
        bpl @zp
        sep #$20
        lda #$07
        sta $2105               ; mode 7
        stz $211A               ; outside the map: wrap around
        lda #$A2
        sta $2101               ; sprites 32/64, tiles at word $4000
        ; all sprites off screen, sprite 0 = player car
        stz $2102
        stz $2103
        lda #96
        sta $2104
        lda #150
        sta $2104
        stz $2104
        lda #$30
        sta $2104
        ldx #127
@oam:   stz $2104
        lda #240
        sta $2104
        stz $2104
        stz $2104
        dex
        bne @oam
        lda #$02                ; sprite 0 large
        sta $2104
        ldx #31
@oam2:  stz $2104
        dex
        bne @oam2
        ; HDMA 1: M7A+M7B, 2: M7C+M7D, 3: main screen (sky has no BG)
        lda #$03
        sta $4310
        sta $4320
        lda #$1B
        sta $4311
        lda #$1D
        sta $4321
        stz $4330
        lda #$2C
        sta $4331
        ldx #.loword(tm_table)
        stx $4332
        stz $4334
        jsr load_track
        jsr load_car

main:   jsr wait_vblank
        jsr video
        lda $4212
        and #1
        bne *-5
        rep #$30
        lda pad
        sta prev
        lda $4218
        sta pad
        eor prev
        and pad
        sta hit
        jsr drive
        sep #$20
        rep #$10
        lda hit+1
        bit #$20                ; select
        beq @nt
        rep #$20
        lda track
        inc a
        cmp #5
        bcc @st
        lda #0
@st:    sta track
        sep #$20
        jsr load_track
@nt:    lda hit
        bit #$40                ; X
        beq @nc
        rep #$20
        lda car
        inc a
        cmp #6
        bcc @sc
        lda #0
@sc:    sta car
        sep #$20
        jsr load_car
@nc:    bra main

wait_vblank:
        sep #$20
        lda frame
@w:     cmp frame
        beq @w
        rts

; vertical blank: camera and the HDMA tables of the current angle
.a8
.i16
video:  stz $420C
        lda posx+2
        sta $211F
        lda posx+3
        sta $211F
        lda posy+2
        sta $2120
        lda posy+3
        sta $2120
        rep #$20
        lda posx+2
        sec
        sbc #128
        sta tmp
        lda posy+2
        sec
        sbc #256
        sta tmp+2
        sep #$20
        lda tmp
        sta $210D
        lda tmp+1
        sta $210D
        lda tmp+2
        sta $210E
        lda tmp+3
        sta $210E
        rep #$30
        lda head+1
        and #$00FF
        and #$00FE              ; angle (0..127) * 2
        tax
        lda persp_lo,x
        sta $4312
        clc
        adc #PERSP_HALF
        sta $4322
        txa
        lsr a
        tax
        sep #$20
        lda persp_bank,x
        sta $4314
        sta $4324
        lda #$0E
        sta $420C
        lda #$11
        sta $212C
        lda #$0F
        sta $2100
        rts

load_track:
        sep #$20
        rep #$10
        stz $4200
        stz $420C
        lda #$8F
        sta $2100
        lda #$80
        sta $2115
        ldx #0
        stx $2116
        lda #$01
        sta $4300
        lda #$18
        sta $4301
        rep #$30
        lda track
        asl a
        tax
        lda map_lo,x
        sta $4302
        lda start_x,x
        sta posx+2
        lda start_y,x
        sta posy+2
        lda start_h,x
        sta head
        stz posx
        stz posy
        stz speed
        sep #$20
        ldx track
        lda map_bank,x
        sta $4304
        ldx #$8000
        stx $4305
        lda #1
        sta $420B
        stz $2121
        rep #$30
        lda track
        xba                     ; 256 bytes per palette
        and #$FF00
        clc
        adc #.loword(pals)
        sta $4302
        sep #$20
        stz $4300
        lda #$22
        sta $4301
        lda #^pals
        sta $4304
        ldx #256
        stx $4305
        lda #1
        sta $420B
        bra resume

load_car:
        sep #$20
        rep #$10
        stz $4200
        stz $420C
        lda #$8F
        sta $2100
        lda #$80
        sta $2115
        ldx #$4000
        stx $2116
        rep #$30
        lda car
        asl a
        tax
        lda car_lo,x
        sta $4302
        sep #$20
        lda #$01
        sta $4300
        lda #$18
        sta $4301
        lda #^cars
        sta $4304
        ldx #4096
        stx $4305
        lda #1
        sta $420B
        lda #128
        sta $2121
        rep #$30
        lda car
        asl a
        asl a
        asl a
        asl a
        asl a
        clc
        adc #.loword(cpals)
        sta $4302
        sep #$20
        stz $4300
        lda #$22
        sta $4301
        lda #^cpals
        sta $4304
        ldx #32
        stx $4305
        lda #1
        sta $420B
resume: lda #$81                ; NMI and automatic joypad read
        sta $4200
        rts

; ---- driving. A 16-bit, X 16-bit
.a16
.i16
drive:  lda pad
        bit #$8000              ; B
        beq @nogas
        lda speed
        clc
        adc #6
        cmp #$0300
        bcc @set
        lda #$0300
        bra @set
@nogas: bit #$4000              ; Y
        beq @roll
        lda speed
        sec
        sbc #16
        bpl @set
        lda #0
        bra @set
@roll:  lda speed
        beq @set
        dec a
        dec a
        bpl @set
        lda #0
@set:   sta speed
        beq @move
        lda pad
        bit #$0200              ; left
        beq @r
        lda head
        sec
        sbc #320
        sta head
@r:     lda pad
        bit #$0100              ; right
        beq @move
        lda head
        clc
        adc #320
        sta head
@move:  lda head+1
        and #$00FF
        asl a
        tax
        lda sine,x
        jsr scale               ; tmp = sine * speed, signed 16.16
        lda posx
        clc
        adc tmp
        sta posx
        lda posx+2
        adc tmp+2
        and #$03FF
        sta posx+2
        lda sine+128,x          ; cosine
        jsr scale
        lda posy
        sec
        sbc tmp
        sta posy
        lda posy+2
        sbc tmp+2
        and #$03FF
        sta posy+2
        rts

; A = signed 8.8 (-256..256), tmp = A * speed as signed 32 bits (16.16). Keeps X.
; Uses the CPU multiplier on 8x8 parts (magnitude / 2 fits 8 bits).
scale:  stz sgn
        cmp #0
        bpl @pos
        eor #$FFFF
        inc a
        dec sgn
@pos:   lsr a                   ; 0..128
        sep #$20
        sta $4202
        lda speed
        sta $4203
        nop
        nop
        nop
        rep #$20
        lda $4216
        sta tmp
        sep #$20
        lda speed+1
        sta $4203
        nop
        nop
        nop
        rep #$20
        stz tmp+2
        lda $4216
        xba
        pha
        and #$FF00
        clc
        adc tmp
        sta tmp
        pla
        and #$00FF
        adc #0
        sta tmp+2
        asl tmp                 ; back the halving
        rol tmp+2
        lda sgn
        beq @done
        lda #0
        sec
        sbc tmp
        sta tmp
        lda #0
        sbc tmp+2
        sta tmp+2
@done:  rts

.segment "CODE"
nmi:    rep #$20
        pha
        sep #$20
        lda f:$004210
        rep #$20
        lda f:frame
        inc a
        sta f:frame
        pla
irq:    rti

tm_table: .byte 64, $10, 1, $11, 0

.include "build/dados.inc"

.segment "HEADER"
        .byte "BAJA CHALLENGE HIROM "
        .byte $21, $00, $09, $00, $01, $00, $00
        .word $FFFF, $0000
        .word 0, 0, irq, irq, irq, nmi, 0, irq
        .word 0, 0, irq, 0, irq, irq, reset, irq
