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
mulb:    .res 2
op:      .res 2
carx:    .res 2
cary:    .res 2
gptr:    .res 3
prog:    .res 2          ; player: lap * 128 + waypoint
state:   .res 2          ; 0 countdown, 1 race, 2 finished
timer:   .res 2
place:   .res 2
offr:    .res 2
final:   .res 2
tick:    .res 2
sl:      .res 2
bx:      .res 2
by:      .res 2
bt:      .res 2
row:     .res 2
col:     .res 2
t0:      .res 2
t1:      .res 2
t2:      .res 2
t3:      .res 2
oamp:    .res 2          ; next free sprite * 4
ready:   .res 2

.segment "BSS"
oam:     .res 544
rtot:    .res 6          ; rivals: lap * 128 + waypoint
rfrac:   .res 6
rspd:    .res 6
rx:      .res 6
ry:      .res 6
rf:      .res 6          ; forward distance from the camera
rsx:     .res 6
rwait:   .res 6
done:    .res 6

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
        lda #$42                ; sprites 8/64, tiles at word $4000
        sta $2101               
        rep #$30
        ldx #$0FFE
@bss:   stz $0200,x
        dex
        dex
        bpl @bss
        sep #$20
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
        jsr game
        jsr sprites
        sep #$20
        rep #$10
        lda hit+1
        bit #$20                ; select: next track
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
        bra main
@nt:    lda hit
        bit #$40                ; X: next car
        beq @ns
        rep #$20
        lda car
        inc a
        cmp #6
        bcc @sc
        lda #0
@sc:    sta car
        sep #$20
        jsr load_track
        bra main
@ns:    lda hit+1
        bit #$10                ; start after the finish: again
        beq main
        lda state
        cmp #2
        bne main
        jsr load_track
        bra main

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
        ldx #0
        stx $2102
        stz $4300
        lda #$04
        sta $4301
        ldx #.loword(oam)
        stx $4302
        stz $4304
        ldx #544
        stx $4305
        lda #1
        sta $420B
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
        jsr load_cars
        jsr new_race
        jsr sprites
        sep #$20
        jmp resume

; four cars (player = car, rivals = the next three) into OBJ VRAM, then the font into the holes
load_cars:
        sep #$20
        rep #$10
        lda #$80
        sta $2115
        lda #$01
        sta $4300
        lda #$18
        sta $4301
        rep #$30
        stz t0                  ; slot
        lda car
        sta t1                  ; car of this slot
@next:  lda t0
        xba                     ; slot * 256
        asl a
        asl a
        asl a                   ; slot * $800
        clc
        adc #$4000
        sta $2116
        lda t1
        asl a
        tax
        lda car_lo,x
        sta $4302
        lda #4096
        sta $4305
        sep #$20
        lda #^cars
        sta $4304
        lda #1
        sta $420B
        lda t0                  ; palette 128 + slot * 16
        asl a
        asl a
        asl a
        asl a
        ora #$80
        sta $2121
        stz $4300
        lda #$22
        sta $4301
        rep #$20
        lda t1
        xba
        lsr a
        lsr a
        lsr a                   ; car * 32
        clc
        adc #.loword(cpals)
        sta $4302
        lda #32
        sta $4305
        sep #$20
        lda #^cpals
        sta $4304
        lda #1
        sta $420B
        lda #$01
        sta $4300
        lda #$18
        sta $4301
        rep #$20
        lda t1
        inc a
        cmp #6
        bcc @c
        lda #0
@c:     sta t1
        inc t0
        lda t0
        cmp #4
        bcc @next
        ; font: 8 rows of 4 tiles, tile slot*128 + 64 + ... (columns 12..15, rows 4..7 of blocks 0 and 1)
        ldx #0
@f:     lda font_vram,x
        sta $2116
        txa
        xba
        lsr a
        lsr a                   ; row * 128 (x = row * 2)
        clc
        adc #.loword(fonte)
        sta $4302
        lda #128
        sta $4305
        sep #$20
        lda #^fonte
        sta $4304
        lda #1
        sta $420B
        rep #$20
        inx
        inx
        cpx #16
        bcc @f
        sep #$20                ; HUD palette 4: white with a dark shadow
        lda #193
        sta $2121
        lda #$FF
        sta $2122
        lda #$7F
        sta $2122
        lda #$21
        sta $2122
        lda #$04
        sta $2122
        rts
font_vram: .word $44C0,$45C0,$46C0,$47C0,$4CC0,$4DC0,$4EC0,$4FC0

resume: lda #$81                ; NMI and automatic joypad read
        sta $4200
        rts

; ---- driving. A 16-bit, X 16-bit
.a16
.i16
drive:  lda pad
        bit #$8000              ; B
        beq @nogas
        lda car
        asl a
        tax
        lda car_top,x
        ldy offr
        beq @lim
        lsr a                   ; off road: half the top speed
@lim:   sta t0
        lda speed
        cmp t0
        bcs @over
        adc car_acc,x
        bra @set
@over:  sbc #10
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
        lda car
        asl a
        tax
        lda pad
        bit #$0200              ; left
        beq @r
        lda head
        sec
        sbc car_turn,x
        sta head
@r:     lda pad
        bit #$0100              ; right
        beq @move
        lda head
        clc
        adc car_turn,x
        sta head
@move:  lda speed
        sta mulb
        lda head+1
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
        lda mulb
        sta $4203
        nop
        nop
        nop
        rep #$20
        lda $4216
        sta tmp
        sep #$20
        lda mulb+1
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

; A = signed 8.8 factor, op = signed value: A = factor * op / 256
mulv:   pha
        lda op
        bpl @p
        eor #$FFFF
        inc a
        sta mulb
        pla
        eor #$FFFF
        inc a
        bra @go
@p:     sta mulb
        pla
@go:    jsr scale
        lda tmp+1
        rts

; shortest difference on the 1024 texel torus
wrapd:  and #$03FF
        cmp #$0200
        bcc @r
        ora #$FC00
@r:     rts

new_race:
        rep #$30
        lda #127
        sta prog
        stz state
        lda #180
        sta timer
        stz offr
        lda #4
        sta place
        ldx #4
@r:     txa
        clc
        adc #130                ; lap 1, waypoints 2, 4, 6
        sta rtot,x
        stz rfrac,x
        stz rspd,x
        stz rwait,x
        dex
        dex
        bpl @r
        lda track
        asl a
        tax
        lda grid_lo,x
        sta gptr
        sep #$20
        ldx track
        lda grid_bank,x
        sta gptr+2
        rep #$20
        jsr car_point
        jsr rivals_place
        rts

; the car is 28 texels in front of the camera
.a16
car_point:
        lda #28
        sta op
        lda head+1
        and #$00FF
        asl a
        tax
        lda sine,x
        jsr mulv
        clc
        adc posx+2
        and #$03FF
        sta carx
        lda sine+128,x
        jsr mulv
        sta t0
        lda posy+2
        sec
        sbc t0
        and #$03FF
        sta cary
        rts

; manhattan distance from the car to waypoint A (middle line)
wpdist: and #127
        asl a
        sta t2
        lda track
        asl a
        sta t3
        asl a
        adc t3                  ; track * 6
        tax
        lda way_x+4,x
        clc
        adc t2
        sta t3
        lda (t3)
        sec
        sbc carx
        jsr wrapd
        bpl @a
        eor #$FFFF
        inc a
@a:     sta t1
        lda way_y+4,x
        clc
        adc t2
        sta t3
        lda (t3)
        sec
        sbc cary
        jsr wrapd
        bpl @b
        eor #$FFFF
        inc a
@b:     clc
        adc t1
        rts

game:   lda state
        bne @go
        dec timer
        bne @idle
        lda #1
        sta state
@idle:  rts
@go:    cmp #2
        bne @run
        lda speed               ; finished: roll to a stop
        beq @rs
        sec
        sbc #6
        bpl @s
        lda #0
@s:     sta speed
@rs:    lda pad
        pha
        stz pad
        jsr drive
        pla
        sta pad
        bra @after
@run:   jsr drive
@after: jsr car_point
        ; surface under the car
        lda cary
        and #$03F8
        asl a
        asl a
        asl a
        asl a                   ; row * 128
        sta t0
        lda carx
        lsr a
        lsr a
        lsr a
        ora t0
        tay
        lda [gptr],y
        and #$00FF
        eor #1
        sta offr
        ; progress along the lap: move on when a waypoint ahead is nearer
        lda prog
        jsr wpdist
        sta final
        lda prog
        inc a
        jsr wpdist
        cmp final
        bcc @adv
        lda prog
        inc a
        inc a
        jsr wpdist
        cmp final
        bcs @np
        inc prog
@adv:   inc prog
@np:    jsr rivals_move
        jsr rivals_place
        lda #1
        sta t0
        ldx #4
@pl:    lda rtot,x
        cmp prog
        bcc @pn
        inc t0
@pn:    dex
        dex
        bpl @pl
        lda state
        cmp #1
        bne @end
        lda t0
        sta place
        lda prog
        cmp #4*128              ; three laps done
        bcc @end
        lda #2
        sta state
@end:   rts

rivals_move:
        ldx #4
@l:     lda rwait,x             ; bump pause: counts down, the rival keeps accelerating
        beq @acc
        dec rwait,x
@acc:   txa                     ; target: pace of its car, each rival a bit slower
        lsr a
        inc a
        clc
        adc car
        cmp #6
        bcc @c
        sbc #6
@c:     sta t0
        lda track
        asl a
        asl a
        sta t1
        lda track
        asl a
        adc t1                  ; track * 6
        adc t0
        asl a
        tay
        lda rival_spd,y
        sta t0
        lsr a
        lsr a
        lsr a
        lsr a                   ; 1/16
        sta t1
        lda t0
        sec
        sbc t1
        sta t0
        txa
        asl a
        sta t1
        lda t0
        sec
        sbc t1
        sta t0
        lda rspd,x
        cmp t0
        bcs @mv
        inc tick
        lda tick
        and #7
        bne @mv
        inc rspd,x
@mv:    lda rfrac,x
        clc
        adc rspd,x
        cmp #256
        bcc @k
        sec
        sbc #256
        inc rtot,x
@k:     sta rfrac,x
        dex
        dex
        bpl @l
        rts

; world position of every rival, its distance and screen column; bumps into the player
rivals_place:
        ldx #4
@l:     phx
        lda track
        asl a
        sta t0
        asl a
        adc t0                  ; track * 6
        sta t0
        txa
        clc
        adc t0
        tay                     ; lane table of this rival
        lda rtot,x
        and #127
        asl a
        sta t1
        lda way_x,y
        clc
        adc t1
        sta t2
        lda way_y,y
        clc
        adc t1
        sta t3
        lda rfrac,x
        sta mulb
        ldy #2
        lda (t2),y
        sec
        sbc (t2)
        jsr wrapd
        jsr scale
        lda tmp+1
        clc
        adc (t2)
        and #$03FF
        sta rx,x
        lda (t3),y
        sec
        sbc (t3)
        jsr wrapd
        jsr scale
        lda tmp+1
        clc
        adc (t3)
        and #$03FF
        sta ry,x
        ; bump
        lda rx,x
        sec
        sbc carx
        jsr wrapd
        clc
        adc #14
        cmp #29
        bcs @nb
        lda ry,x
        sec
        sbc cary
        jsr wrapd
        clc
        adc #14
        cmp #29
        bcs @nb
        lda rwait,x
        bne @nb
        lda speed
        lsr a
        sta speed
        lda #40                 ; no second bump for a moment; the rival keeps its pace
        sta rwait,x
@nb:    ; camera space
        stz rf,x
        lda rx,x
        sec
        sbc posx+2
        jsr wrapd
        sta t0
        clc
        adc #320
        cmp #640
        bcc *+5
        jmp @far
        lda ry,x
        sec
        sbc posy+2
        jsr wrapd
        sta t1
        clc
        adc #320
        cmp #640
        bcs @far
        lda head+1
        and #$00FF
        asl a
        tax
        lda t0
        sta op
        lda sine,x
        jsr mulv
        sta t2                  ; dx sin
        lda sine+128,x
        jsr mulv
        sta t3                  ; dx cos
        lda t1
        sta op
        lda sine+128,x
        jsr mulv
        sta t0
        lda t2
        sec
        sbc t0
        sta t2                  ; forward
        lda sine,x
        jsr mulv
        clc
        adc t3
        sta t3                  ; right
        lda t2
        bmi @far
        cmp #24
        bcc @far
        cmp #300
        bcs @far
        clc
        adc #0
        asl a
        tax
        lda t3
        clc
        adc #200
        cmp #400
        bcs @far
        lda xtab,x
        sta mulb
        lda t3                  ; |right| < 256: use it as the factor
        jsr scale
        lda tmp+1
        clc
        adc #128
        plx
        sta rsx,x
        lda t2
        sta rf,x
        bra @next
@far:   plx
@next:  dex
        dex
        bmi @done
        jmp @l
@done:  rts

; ---- sprites: HUD, player, rivals from near to far
; t0 = x, t1 = y, A = tile | attributes << 8, Y = 1 for a 64 pixel sprite
put:    ldx oamp
        sta oam+2,x
        sep #$20
        lda t0
        sta oam,x
        lda t1
        sta oam+1,x
        rep #$20
        txa
        lsr a
        lsr a
        pha
        lsr a
        lsr a
        tax                     ; byte of the high table
        pla
        and #3
        sta t2
        tya
        beq @sz
        lda #2
@sz:    sta t3
        lda t0
        and #$0100
        beq @nx
        inc t3
@nx:    ldy t2
        beq @or
@sh:    asl t3
        asl t3
        dey
        bne @sh
@or:    sep #$20
        lda oam+512,x
        ora t3
        sta oam+512,x
        rep #$20
        inc oamp
        inc oamp
        inc oamp
        inc oamp
        rts

; HUD character A (index in "0123456789/VPFIMKH") at t0, t1
char:   cmp #16
        bcc @a
        sbc #16
        clc
        adc #128                ; second hole, block 1
@a:     pha
        and #$008C              ; block and row (4 glyphs per row)
        sta t2
        and #$000C
        asl a
        asl a
        sta t3
        lda t2
        and #$0080
        ora t3
        sta t3
        pla
        and #3
        ora t3
        clc
        adc #$384C              ; tile 76 of the block, palette 4, priority 3
        ldy #0
        jsr put
        lda t0
        clc
        adc #8
        sta t0
        rts

.macro CH n
        lda #n
        jsr char
.endmacro
.macro AT x_, y_
        lda #x_
        sta t0
        lda #y_
        sta t1
.endmacro

hud:    AT 8, 8
        CH 11
        lda prog
        xba
        and #$00FF              ; prog / 256
        asl a
        sta t2
        lda prog
        and #$0080
        beq @e
        inc t2
@e:     lda t2
        bne @n0
        lda #1
@n0:    cmp #4
        bcc @n1
        lda #3
@n1:    jsr char
        CH 10
        CH 3
        AT 216, 8
        CH 12
        lda place
        jsr char
        CH 10
        CH 4
        ; speed in km/h: (speed / 4) * 200 / 256
        lda speed
        lsr a
        lsr a
        sep #$20
        sta $4202
        lda #200
        sta $4203
        nop
        nop
        nop
        rep #$20
        lda $4217
        and #$00FF
        sta $4204
        sep #$20
        lda #100
        sta $4206
        rep #$20
        .repeat 8
        nop
        .endrepeat
        lda $4214
        sta row                 ; hundreds
        lda $4216
        sta $4204
        sep #$20
        lda #10
        sta $4206
        rep #$20
        .repeat 8
        nop
        .endrepeat
        lda $4214
        sta col
        lda $4216
        sta bt
        AT 8, 24
        lda row
        jsr char
        lda col
        jsr char
        lda bt
        jsr char
        lda t0
        clc
        adc #4
        sta t0
        CH 16
        CH 15
        CH 17
        lda state
        bne @s1
        AT 124, 80              ; countdown 3 2 1
        lda timer
        ldx #1
        cmp #61
        bcc @d
        inx
        cmp #121
        bcc @d
        inx
@d:     txa
        jmp char
@s1:    cmp #2
        bne @s2
        AT 116, 72
        CH 13
        CH 14
        CH 15
        AT 120, 88
        CH 12
        lda place
        jmp char
@s2:    rts

sprites:
        ldx #0
@c:     lda #$F000              ; y = 240
        sta oam,x
        stz oam+2,x
        inx
        inx
        inx
        inx
        cpx #512
        bcc @c
        ldx #30
@h:     stz oam+512,x
        dex
        dex
        bpl @h
        stz oamp
        jsr hud
        ; player
        AT 96, 152
        lda offr
        beq @st
        lda posx+2
        and #2
        clc
        adc #151
        sta t1
@st:    lda #$3000
        ldy #1
        jsr put
        ; rivals, nearest first (lower sprite numbers are in front)
        stz done
        stz done+2
        stz done+4
        lda #3
        sta sl
@pick:  ldx #4
        lda #$7FFF
        sta bt
        ldy #$FFFF
@f:     lda rf,x
        beq @nf
        lda done,x
        bne @nf
        lda rf,x
        cmp bt
        bcs @nf
        sta bt
        txy
@nf:    dex
        dex
        bpl @f
        cpy #$FFFF
        beq @end
        tyx
        inc done,x
        jsr rival_sprite
        dec sl
        bne @pick
@end:   rts

; rival X (0, 2, 4)
rival_sprite:
        txa
        inc a                   ; (x + 1) ...
        and #$00FE
        clc
        adc #2                  ; ... slot * 2 = x + 2
        sta t0
        xba
        lsr a
        lsr a                   ; slot * 128
        sta bt
        lda t0
        xba                     ; slot << 9: palette bits
        ora #$3000
        ora bt
        sta bt                  ; first tile and attributes of this car
        lda rsx,x
        sta bx
        ldy rf,x
        sep #$20
        lda ytab,y
        rep #$20
        and #$00FF
        sta by                  ; screen line of the wheels
        lda rf,x
        cmp #40
        bcs @small
        lda bx
        sec
        sbc #32
        sta t0
        lda by
        sec
        sbc #62
        sta t1
        lda bt
        ldy #1
        jmp put
@small: ldy #8                  ; 32 px picture
        cmp #70
        bcc @g
        ldy #12                 ; 20 px
        cmp #130
        bcc @g
        ldy #72                 ; 12 px (row 4, column 8)
@g:     tya
        clc
        adc bt
        sta bt
        lda bx
        sec
        sbc #16
        sta bx
        lda by
        sec
        sbc #32
        sta by
        stz row
@r:     stz col
@k:     lda col
        asl a
        asl a
        asl a
        clc
        adc bx
        sta t0
        lda row
        asl a
        asl a
        asl a
        clc
        adc by
        sta t1
        cmp #224
        bcs @skip
        lda row
        asl a
        asl a
        asl a
        asl a
        clc
        adc col
        adc bt
        ldy #0
        jsr put
@skip:  inc col
        lda col
        cmp #4
        bcc @k
        inc row
        lda row
        cmp #4
        bcc @r
        rts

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
        .byte $21, $00, $0A, $00, $01, $00, $00
        .word $FFFF, $0000
        .word 0, 0, irq, irq, irq, nmi, 0, irq
        .word 0, 0, irq, 0, irq, irq, reset, irq
