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
mptr:    .res 4
mring:   .res 2
msong:   .res 2
mtick:   .res 2
mseq:    .res 2          ; offset into songseq
mrem:    .res 2          ; bytes left in the current piece
seqp:    .res 4
seqleft: .res 2
seqclk:  .res 2
seqlast: .res 2
kon:     .res 2
it:      .res 2          ; intro: 30 Hz tick
spcn:    .res 2
sa:      .res 2
sx:      .res 2
beepn:   .res 2
air:     .res 2
safe:    .res 2
oprog:   .res 2
oi:      .res 2
oc:      .res 2
ocnt:    .res 2
loops:   .res 2
fps:     .res 2
last:    .res 2
showfps: .res 2
sub2:    .res 2
lastv:   .res 2
row_:    .res 2          ; cursor of the menu or the pause
laps:    .res 2
champ:   .res 2
stage:   .res 2
pstate:  .res 2
mph:     .res 2
sp:      .res 2
wins:    .res 2
ahead:   .res 2
kk:      .res 2
mvol:    .res 2          ; music volume 0..4
svol:    .res 2          ; effects volume 0..4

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
points:  .res 8          ; championship: sum of places, player then rivals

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
        jml $800000+fast        ; FastROM mirror
fast:   sep #$20
        lda #1
        sta $00420D
        rep #$30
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
        rep #$30
        jsr spc_boot
        stz spcn
        sep #$20
        rep #$30
        lda #3
        sta laps
        lda #4
        sta mvol
        sta svol
        lda #$FFFF
        sta msong
        sep #$20
        jsr intro
        jsr load_track
        rep #$20
        lda #3
        sta state               ; title menu
        sep #$20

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
        jsr ui
        lda #1                  ; 30 pictures a second, two logic steps for each
        sta sub2
        jsr game
        stz sub2
        jsr game
        jsr sound
        jsr sprites
        jsr meter
        sep #$20
        lda hit
        bpl @nf                 ; A: show frames per second
        lda showfps
        eor #1
        sta showfps
@nf:    jmp main

; ---- menu, pause and finish screens. A 16, X 16
.a16
.i16
reload: sep #$20
        jsr load_track
        rep #$30
        rts

to_menu:
        stz stage
        jsr reload
        lda #3
        sta state
        stz row_
        rts

ui:     lda state
        cmp #3
        beq menu
        cmp #4
        bne @n4
        jmp paused
@n4:    cmp #2
        bne @n2
        jmp finished
@n2:    cmp #5
        bne @race
        lda hit
        bit #$1000
        beq @r
        jmp to_menu
@race:  lda hit
        bit #$1000              ; start: pause
        beq @r
        lda state
        sta pstate
        lda #4
        sta state
        stz row_
        jsr beep
@r:     rts

menu:   lda hit
        bit #$1000
        beq @nst
        stz stage
        stz wins
        stz points
        stz points+2
        stz points+4
        stz points+6
        lda champ
        beq @go
        stz track
@go:    jmp reload              ; new race: countdown
@nst:   bit #$0800              ; up
        beq @nu
        lda row_
        dec a
        and #3
        sta row_
        jmp beep
@nu:    bit #$0400              ; down
        beq @nd
        lda row_
        inc a
        and #3
        sta row_
        jmp beep
@nd:    ldx #1
        bit #$0100              ; right
        bne @chg
        ldx #$FFFF
        bit #$0200              ; left
        bne @chg
        rts
@chg:   stx sp
        lda row_
        bne @nt
        lda track               ; track
        clc
        adc sp
        bpl @t1
        lda #4
@t1:    cmp #5
        bcc @t2
        lda #0
@t2:    sta track
        bra @rl
@nt:    cmp #1
        bne @nc
        lda car
        clc
        adc sp
        bpl @c1
        lda #5
@c1:    cmp #6
        bcc @c2
        lda #0
@c2:    sta car
@rl:    jsr reload
        lda #3
        sta state
        rts
@nc:    cmp #2
        bne @mode
        lda laps
        clc
        adc sp
        bne @l1
        lda #10
@l1:    cmp #11
        bcc @l2
        lda #1
@l2:    sta laps
        jmp beep
@mode:  lda champ
        eor #1
        sta champ
        jmp beep

paused: lda hit
        bit #$1000
        bne @resume
        bit #$0800
        beq @nu
        lda row_
        bne @u
        lda #5
@u:     dec a
        sta row_
        jmp beep
@nu:    bit #$0400
        beq @nd
        lda row_
        inc a
        cmp #5
        bcc @d
        lda #0
@d:     sta row_
        jmp beep
@nd:    bit #$8380              ; B, A, left, right
        beq @r
        lda row_
        beq @resume
        cmp #1
        bne @vol
        lda mph
        eor #1
        sta mph
        jmp beep
@vol:   cmp #4
        beq @quit
        dec a
        dec a                   ; 0 = music, 1 = effects
        asl a
        tax
        lda hit
        bit #$0200              ; left lowers, the others raise
        bne @down
        lda mvol,x
        cmp #4
        bcs @r
        inc mvol,x
        jmp beep
@down:  lda mvol,x
        beq @r
        dec mvol,x
        jmp beep
@quit:  lda hit
        bit #$8080
        beq @r
        jmp to_menu
@resume:
        lda pstate
        sta state
        jmp beep
@r:     rts

finished:
        lda hit
        bit #$1000
        beq @r
        lda champ
        bne @c
        jmp to_menu
@c:     lda stage
        cmp #4
        bcs @end
        inc stage
        lda stage
        sta track
        jmp reload
@end:   lda #5
        sta state
@r:     rts

; place of every racer at the flag, added to the championship
score:  lda champ
        beq @r
        lda place
        clc
        adc points
        sta points
        lda place
        cmp #1
        bne @nw
        inc wins
@nw:    ldx #4
@i:     lda #1
        sta t0
        lda prog
        cmp rtot,x
        bcc @p
        inc t0
@p:     ldy #4
@j:     lda rtot,y
        cmp rtot,x
        bcc @n
        beq @n
        inc t0
@n:     dey
        dey
        bpl @j
        lda points+2,x
        clc
        adc t0
        sta points+2,x
        dex
        dex
        bpl @i
@r:     rts

; final position: 1 + rivals with fewer points (a tie goes to the player with two wins)
champ_place:
        lda #1
        sta t0
        ldx #4
@l:     lda points+2,x
        cmp points
        bcc @b
        bne @n
        lda wins
        cmp #2
        bcs @n
@b:     inc t0
@n:     dex
        dex
        bpl @l
        lda t0
        rts

wait_vblank:                    ; next vertical blank, at least two after the last one
        sep #$20
@a:     lda frame
@w:     cmp frame
        beq @w
        lda frame
        sec
        sbc lastv
        cmp #2
        bcc @a
        lda frame
        sta lastv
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
        jsr load_props
        rep #$30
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
load_props:
        sep #$20
        lda #$80
        sta $2115
        lda #$01
        sta $4300
        lda #$18
        sta $4301
        lda #^props
        sta $4304
        rep #$20
        lda track
        xba
        asl a
        asl a                   ; track * 1024
        clc
        adc #.loword(props)
        sta t0
        lda track
        xba                     ; track * 256
        clc
        adc #.loword(props16)
        sta t1
        ldx #0
@b:     lda prop_vram,x
        sta $2116
        lda t0
        sta $4302
        clc
        adc #128
        sta t0
        lda #128
        sta $4305
        sep #$20
        lda #1
        sta $420B
        rep #$20
        inx
        inx
        cpx #16
        bcc @b
@s:     lda prop_vram,x
        sta $2116
        lda t1
        sta $4302
        clc
        adc #64
        sta t1
        lda #64
        sta $4305
        sep #$20
        lda #1
        sta $420B
        rep #$20
        inx
        inx
        cpx #24
        bcc @s
        sep #$20
        lda #208
        sta $2121
        stz $4300
        lda #$22
        sta $4301
        rep #$20
        lda track
        asl a
        asl a
        asl a
        asl a
        asl a
        clc
        adc #.loword(ppals)
        sta $4302
        lda #32
        sta $4305
        sep #$20
        lda #1
        sta $420B
        rts
prop_vram: .word $54C0,$55C0,$56C0,$57C0, $5CC0,$5DC0,$5EC0,$5FC0, $5480,$5580, $5C80,$5D80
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
@r:     cmp #0                  ; N and Z must describe the result
        rts

new_race:
        rep #$30
        stz air
        stz safe
        stz beepn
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
        cmp #3
        bcc @live
        bne @frozen             ; pause and final table
        lda head                ; menu: the camera looks around
        clc
        adc #40
        sta head
        lda sub2
        bne @frozen
        jsr car_point
        jsr rivals_place
@frozen:
        rts
@live:  lda state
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
@run:   lda safe
        beq @ns
        dec safe
@ns:    lda air
        beq @gr
        dec air
        bne @fly
        jsr thud
@fly:   lda pad
        pha
        and #$FCFF              ; no steering in the air
        sta pad
        jsr drive
        pla
        sta pad
        bra @after
@gr:    jsr drive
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
        ldx air
        beq @of
        lda #0
@of:    sta offr
        lda prog
        sta oprog
        ; progress along the lap: jump to the nearest of the next six waypoints if nearer
        lda prog
        jsr wpdist
        sta final
        stz ahead
        lda #1
        sta kk
@wl:    lda prog
        clc
        adc kk
        jsr wpdist
        cmp final
        bcs @wn
        sta final
        lda kk
        sta ahead
@wn:    inc kk
        lda kk
        cmp #7
        bcc @wl
        lda prog
        clc
        adc ahead
        sta prog
@np:    jsr jumps
        jsr rivals_move
        lda sub2
        bne @sk
        jsr crashes
        jsr rivals_place
@sk:        lda #1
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
        lda laps
        inc a
        xba                     ; * 256
        lsr a                   ; * 128
        sta t1
        lda prog
        cmp t1
        bcc @end
        lda #2
        sta state
        jsr score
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
@l:     nop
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
        phx
        jsr thud
        plx
@nb:    stz rf,x
        lda rx,x
        sta t0
        lda ry,x
        sta t1
        phx
        jsr project
        plx
        cmp #0
        beq @next
        sta rf,x
        lda t3
        sta rsx,x
@next:  dex
        dex
        bmi @done
        jmp @l
@done:  rts

; world point t0, t1 -> A = distance ahead (0 = not visible), t3 = screen column
project:
        lda t0
        sec
        sbc posx+2
        jsr wrapd
        sta t0
        clc
        adc #320
        cmp #640
        bcc @x
        jmp @far
@x:     lda t1
        sec
        sbc posy+2
        jsr wrapd
        sta t1
        clc
        adc #320
        cmp #640
        bcc @y
        jmp @far
@y:     lda head+1
        and #$00FF
        asl a
        tax
        lda t0
        sta op
        lda sine,x
        jsr mulv
        sta t2
        lda sine+128,x
        jsr mulv
        sta t3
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
        asl a
        tax
        lda t3
        clc
        adc #200
        cmp #400
        bcs @far
        lda xtab,x
        sta mulb
        lda t3
        jsr scale
        lda tmp+1
        clc
        adc #128
        sta t3
        lda t2
        rts
@far:   lda #0
        rts

; jumps of the PC track: crossing one at speed throws the car in the air
jumps:  lda prog
        sec
        sbc oprog
        beq @r
        sta t0
        lda track
        asl a
        sta t1
        asl a
        adc t1
        tax
        ldy #3
@l:     lda jump_t,x
        cmp #999
        beq @n
        clc
        sbc oprog               ; jump - oprog - 1
        and #127
        cmp t0
        bcs @n
        lda speed
        cmp #$0180
        bcc @n
        lda #32
        sta air
@n:     inx
        inx
        dey
        bne @l
@r:     rts

; first scenery entry near the car: oi = index * 2
first_obj:
        lda track
        asl a
        tax
        lda of_t,x
        sta t2
        lda prog
        and #127
        asl a
        tay
        lda (t2),y
        sta oi
        rts

; A = word of table (X = address of the per track table list) at entry oi
.macro OBJ list
        lda track
        asl a
        tax
        lda list,x
        sta t2
        ldy oi
        lda (t2),y
.endmacro

next_obj:
        inc oi
        inc oi
        lda track
        asl a
        tax
        lda oi
        cmp onum,x
        bcc @r
        stz oi
@r:     rts

crashes:
        lda air
        ora safe
        bne @r
        jsr first_obj
        lda #4
        sta ocnt
@l:     OBJ ox_t
        sec
        sbc carx
        jsr wrapd
        clc
        adc #9
        cmp #19
        bcs @n
        OBJ oy_t
        sec
        sbc cary
        jsr wrapd
        clc
        adc #9
        cmp #19
        bcs @n
        stz speed
        lda #75                 ; time to drive away
        sta safe
        jsr thud
@r:     rts
@n:     jsr next_obj
        dec ocnt
        bne @l
        rts

; up to four trees or rocks ahead
scenery:
        jsr first_obj
        lda #7
        sta ocnt
        stz oc
@l:     OBJ ox_t
        sta t0
        OBJ oy_t
        sta t1
        jsr project
        cmp #0
        beq @n
        sta by
        lda t3
        sta bx
        OBJ ok_t
        sta col
        jsr prop_sprite
        inc oc
        lda oc
        cmp #4
        bcs @r
@n:     jsr next_obj
        dec ocnt
        bne @l
@r:     rts

; by = distance, bx = screen column, col = kind
prop_sprite:
        ldy by
        sep #$20
        lda ytab,y
        rep #$20
        and #$00FF
        sta by
        cpy #64
        bcs @sm
        ldy #4                  ; 4x4 tiles
        lda #$3B4C              ; tile 332 (tree), palette 5
        ldx col
        beq @go
        lda #$3BCC              ; tile 460 (rock)
        bra @go
@sm:    ldy #2
        lda #$3B48              ; tile 328
        ldx col
        beq @go
        lda #$3BC8              ; tile 456
@go:    sta bt
        sty sl
        tya
        asl a
        asl a
        sta t0                  ; half width in pixels
        lda bx
        sec
        sbc t0
        sta bx
        lda by
        sec
        sbc t0
        sec
        sbc t0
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
        bcs @s
        lda t0
        clc
        adc #8
        cmp #264
        bcs @s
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
@s:     inc col
        lda col
        cmp sl
        bcc @k
        inc row
        lda row
        cmp sl
        bcc @r
        rts

; frames per second: game loops counted over 60 vertical blanks
meter:  inc loops
        lda frame
        sec
        sbc last
        cmp #60
        bcc @r
        lda frame
        sta last
        lda loops
        sta fps
        stz loops
@r:     rts

; ------------------------------------------------------------------ sound
spc_boot:
@w1:    ldx $2140
        cpx #$BBAA
        bne @w1
        ldx #$0200
        stx $2142
        sep #$20
        lda #$01
        sta $2141
        lda #$CC
        sta $2140
@w2:    cmp $2140
        bne @w2
        ldx #0
@send:  lda f:spc_image,x
        sta $2141
        txa
        sta $2140
@ack:   cmp $2140
        bne @ack
        inx
        cpx #SPC_LEN
        bne @send
        ldx #$0200
        stx $2142
        stz $2141
        txa
        lda #<SPC_LEN
        inc a
        sta $2140
@w3:    cmp $2140
        bne @w3
        rep #$20
        ldx #0
@init:  lda dsp_init,x
        cmp #$FFFF
        beq @done
        phx
        jsr dsp
        plx
        inx
        inx
        bra @init
@done:  rts
dsp_init:                       ; register low, value high
        .word $206C, $005C, $7F0C, $7F1C, $002C, $003C, $004D, $003D, $002D, $035D
        .word $0100, $0101, $0104, $0005, $7F07
        .word $4810, $4811, $0214, $0015, $7F17, $0012, $0513
        .word $3030, $3031, $0034, $0035, $7F37
        .word $4040, $4041, $0044, $FF45, $1A46, $103D
        .word $0002, $0003, $0032, $0033, $014C, $FFFF

dsp:    sta $2140               ; A = value << 8 | register
        sep #$20
        lda spcn
        inc a
        and #$7F
        sta spcn
        ora #$80
        sta $2142
        ldx #2000
@w:     cmp $2142
        beq @ok
        dex
        bne @w
@ok:    rep #$20
        rts

send_music:
        lda [mptr]
        ldx mring
        cpx #4086
        bne @p
        ora #$0003
@p:     sta $2140
        ldy #2
        sep #$20
        lda [mptr],y
        sta $2143
        lda spcn
        inc a
        and #$7F
        sta spcn
        sta $2142
        ldx #2000
@w:     cmp $2142
        beq @ok
        dex
        bne @w
@ok:    rep #$20
        lda mring
        clc
        adc #3
        cmp #4095
        bcc @r
        lda #0
@r:     sta mring
        lda mptr
        clc
        adc #3
        sta mptr
        lda mptr+2
        adc #0
        sta mptr+2
        lda mrem
        sec
        sbc #3
        sta mrem
        bne @in
        lda track
        asl a
        asl a
        tax
        lda mseq
        clc
        adc #4
        cmp song_end,x
        bcc @nx
        lda song_start,x
@nx:    sta mseq
        jsr piece
@in:    rts

sound:  lda svol              ; beep and crash voices
        asl a
        tax
        lda beep_vol,x
        ora #$0030
        phx
        jsr dsp
        plx
        lda beep_vol,x
        ora #$0031
        phx
        jsr dsp
        plx
        lda thud_vol,x
        ora #$0040
        phx
        jsr dsp
        plx
        lda thud_vol,x
        ora #$0041
        jsr dsp
        lda mvol
        asl a
        tax
        lda music_vol,x
        tax
        txa
        ora #$0010
        phx
        jsr dsp
        pla
        ora #$0011
        jsr dsp
        lda car                 ; engine: pitch from the car and its speed
        xba
        lsr a
        sta t0                  ; car * 128
        lda speed
        lsr a
        lsr a
        lsr a
        and #$00FE
        clc
        adc t0
        tax
        lda engine_tab,x
        sta sa
        and #$00FF
        xba
        ora #$0002
        jsr dsp
        lda sa
        and #$FF00
        ora #$0003
        jsr dsp
        lda svol
        asl a
        tax
        lda engine_vol,x
        tax
        lda state
        cmp #3
        bcc @ve
        ldx #0
@ve:    txa
        phx
        jsr dsp
        pla
        ora #$0001
        jsr dsp
        lda state               ; countdown beeps
        bne @nb
        lda timer
        cmp #178
        beq @b
        cmp #118
        beq @b
        cmp #58
        bne @nb
@b:     jsr beep
@nb:    lda beepn
        beq @m
        dec beepn
        bne @m
        lda #$085C
        jsr dsp
@m:     lda track
        cmp #5
        beq @st
        jmp seq
@st:    cmp msong
        beq @feed
        sta msong
        lda #$025C
        jsr dsp
        lda #$0080
        jsr dsp
        stz mring
        stz mtick
        lda track
        asl a
        asl a
        tax
        lda song_start,x
        sta mseq
        jsr piece
        lda #720
@fill:  pha
        jsr send_music
        pla
        dec a
        bne @fill
        lda #$005C
        jsr dsp
        lda #$024C
        jmp dsp
@feed:  sep #$20
        lda $2141
        cmp mtick
        rep #$20
        beq @done
        sep #$20
        inc mtick
        rep #$20
        lda #30
@send:  pha
        jsr send_music
        pla
        dec a
        bne @send
        bra @feed
@done:  rts

; sequencer of the race songs: voices 2 (bass in the data order: bass 5, lead 2, chord 6) and 7 (drums)
seq:    lda track
        cmp msong
        beq @run
        sta msong
        lda #$025C              ; the intro stream voice stops
        jsr dsp
        ldy #0
@ini:   lda seq_init,y
        phy
        jsr dsp
        ply
        iny
        iny
        cpy #seq_init_end-seq_init
        bne @ini
        jsr seq_rewind
        stz seqclk
        lda frame
        sta seqlast
@run:   lda frame
        tax
        sec
        sbc seqlast
        stx seqlast
        cmp #9
        bcc @el
        lda #8
@el:    xba
        and #$FF00
        clc
        adc seqclk
        sta seqclk
        lda track
        asl a
        tax
        lda seqclk
        cmp seq_tempo,x
        bcs @step
        rts
@step:  sbc seq_tempo,x
        sta seqclk
        stz kon
        ldy #0
@v:     lda [seqp],y
        and #$00FF
        beq @nx
        cmp #255
        beq @nx
        asl a
        tax
        lda seq_pitch,x
        sta t0
        tya
        asl a
        tax
        lda seq_reg,x
        sta t1                  ; voice * $10
        lda t0
        and #$00FF
        xba
        ora t1
        ora #$0002
        phy
        jsr dsp
        lda t0
        and #$FF00
        ora t1
        ora #$0003
        jsr dsp
        ply
        jsr seq_vol
        lda seq_bit,x
        tsb kon
@nx:    iny
        cpy #3
        bne @v
        lda [seqp],y
        and #$00FF
        beq @go
        clc
        adc #5                  ; 1 -> sample 6 (kick), 2 -> 7 (snare)
        xba
        ora #$0074
        phy
        jsr dsp
        ply
        lda #$0070
        sta t1
        jsr seq_vol
        lda #$0080
        tsb kon
@go:    lda mvol
        beq @adv
        lda kon
        beq @adv
        xba
        ora #$004C
        jsr dsp
@adv:   lda seqp
        clc
        adc #4
        sta seqp
        lda seqp+2
        adc #0
        sta seqp+2
        dec seqleft
        bne @out
        jsr seq_rewind
@out:   rts
seq_rewind:
        lda track
        asl a
        tax
        lda seq_n,x
        sta seqleft
        txa
        asl a
        tax
        lda seq_ini,x
        sta seqp
        lda seq_ini+2,x
        sta seqp+2
        rts
; both volumes of the voice in t1, Y = part (0..3); returns X = Y * 2
seq_vol:
        tya
        asl a
        tax
        lda mvol
        xba
        lsr a                   ; mvol * 128
        sta t0
        txa
        clc
        adc t0
        lsr t0
        lsr t0
        lsr t0                  ; mvol * 16
        tax
        lda seq_base,y
        and #$00FF
        sta t0
        lda #0
        ldx mvol
        beq @z
@mu:    clc
        adc t0
        dex
        bne @mu
@z:     lsr a
        lsr a
        xba
        and #$FF00
        sta t0
        ora t1
        phy
        pha
        jsr dsp
        pla
        ora #$0001
        jsr dsp
        ply
        tya
        asl a
        tax
        rts
seq_reg:  .word $0050, $0020, $0060, $0070
seq_bit:  .word $0020, $0004, $0040, $0080
seq_base: .byte 56, 40, 22, 64
seq_init: .word $0454, $0324, $0564, $BF55, $7056, $BF25, $6E26, $9C65, $4C66, $FF75, $E076, $0072, $0873
seq_init_end:

; mptr and mrem from the piece at mseq of the current song
piece:  ldx mseq
        lda songseq,x
        sta mptr
        lda songseq+2,x
        sta mptr+2
        lda track
        asl a
        asl a
        tax
        lda song_len,x
        sta mrem
        rts

; 10 s intro before the title: Mode 7 as a 96x56 bitmap scaled 2.5 times, sound is song 5. Start or B skips.
.a8
intro:  lda #$80
        sta $2115
        sta $211A               ; outside the map: black
        ldx #0
        stx $2116
        DMA0 $09, $18, zero, 0   ; 64 KB of zeros
        stz $2115
        ldx #0
        stx $2116
        rep #$20
        lda #1
        sta t0                  ; tile
        stz t1                  ; map address of the row
@row:   sep #$20
        ldx t1
        stx $2116
        ldy #12
@col:   lda t0
        sta $2118
        inc t0
        dey
        bne @col
        rep #$20
        lda t1
        clc
        adc #128
        sta t1
        cmp #896
        bcc @row
        sep #$20
        stz $2121
        DMA0 $00, $22, intro_pal, 512
        .repeat 2, I
        lda #$66
        sta $211B+I*3
        stz $211B+I*3
        .endrepeat
        stz $211C
        stz $211C
        stz $211D
        stz $211D
        stz $211F
        stz $211F
        stz $2120
        stz $2120
        lda #<-8
        sta $210D
        lda #>-8
        sta $210D
        lda #<-42
        sta $210E
        lda #>-42
        sta $210E
        lda #1
        sta $212C
        lda #$81
        sta $4200
        rep #$30
        lda #5
        sta track
        lda #3
        sta state
        stz it
@loop:  jsr wait_vblank
        .a8
        lda #$8F
        sta $2100
        rep #$20
        lda it
        ldx #0
@div:   cmp #5
        bcc @got
        sbc #5
        inx
        bra @div
@got:   sep #$20
        lda intro_bank,x
        sta $4304
        rep #$20
        txa
        asl a
        tax
        lda intro_lo,x
        sta $4302
        lda #64
        sta $2116
        sep #$20
        lda #$80
        sta $2115
        stz $4300
        lda #$19
        sta $4301
        ldx #5376
        stx $4305
        lda #1
        sta $420B
        lda #$0F
        sta $2100
        rep #$30
        jsr sound
        inc it
        lda it
        cmp #300
        bcs @end
        sep #$20
        lda $4212
        and #1
        bne *-5
        rep #$20
        lda $4219-1
        and #$9000
        beq @loop
@end:   sep #$20
        lda #$8F
        sta $2100
        stz $4200
        stz $211A
        rep #$20
        stz track
        sep #$20
        rts
zero:   .word 0
.a16

music_vol:  .word $0000, $1200, $2400, $3600, $4800
engine_vol: .word $0000, $0800, $1000, $1800, $2000
beep_vol:   .word $0000, $0C00, $1800, $2400, $3000
thud_vol:   .word $0000, $1000, $2000, $3000, $4000

beep:   lda #$005C
        jsr dsp
        lda #$0032
        jsr dsp
        lda #$1033
        jsr dsp
        lda #$084C
        jsr dsp
        lda #10
        sta beepn
        rts

thud:   lda #$2C6C
        jsr dsp
        lda #$104C
        jmp dsp

; ---- sprites: HUD, player, rivals from near to far
; t0 = x, t1 = y, A = tile | attributes << 8, Y = 1 for a 64 pixel sprite
put:    ldx oamp
        cpx #512
        bcc @room
        rts
@room:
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

; zero ended string of glyph indices: Y = address, printed at t0, t1
print:  sty sp
@l:     lda (sp)
        and #$00FF
        inc sp
        cmp #254
        beq @r
        cmp #255
        bne @c
        lda t0
        clc
        adc #8
        sta t0
        bra @l
@c:     jsr char
        bra @l
@r:     rts

.macro STR s_, x_, y_
        AT x_, y_
        ldy #s_
        jsr print
.endmacro

number2:                        ; A = 0..99 at t0, t1
        sta $4204
        sep #$20
        lda #10
        sta $4206
        rep #$20
        .repeat 8
        nop
        .endrepeat
        lda $4216
        sta bt
        lda $4214
        jsr char
        lda bt
        jmp char

cursor: lda row_                ; y = Y + row * 16
        asl a
        asl a
        asl a
        asl a
        sta t1
        tya
        clc
        adc t1
        sta t1
        lda #56
        sta t0
        ldy #s_cur
        jmp print

menu_screen:
        STR s_title, 72, 16
        STR s_pista, 72, 72
        AT 128, 72
        lda track
        inc a
        jsr char
        STR s_carro, 72, 88
        AT 128, 88
        lda car
        inc a
        jsr char
        STR s_voltas, 72, 104
        AT 128, 104
        lda laps
        jsr number2
        AT 72, 120
        ldy #s_livre
        lda champ
        beq @m
        ldy #s_camp
@m:     jsr print
        STR s_start, 108, 184
        ldy #72
        jmp cursor

pause_screen:
        STR s_pausa, 108, 64
        STR s_cont, 72, 88
        AT 72, 104
        ldy #s_kmh
        lda mph
        beq @u
        ldy #s_mph
@u:     jsr print
        STR s_musica, 72, 120
        AT 144, 120
        lda mvol
        jsr char
        STR s_efeitos, 72, 136
        AT 144, 136
        lda svol
        jsr char
        STR s_sair, 72, 152
        ldy #88
        jmp cursor

final_screen:
        STR s_camp, 88, 64
        STR s_final, 96, 88
        jsr champ_place         ; uses t0: before AT
        pha
        AT 144, 88
        lda #12
        jsr char
        pla
        jsr char
        STR s_start, 108, 184
        rts

hud:    lda state
        cmp #3
        bne @h1
        jmp menu_screen
@h1:    cmp #5
        bne @h2
        jmp final_screen
@h2:    lda showfps
        and #1
        beq @nofps
        AT 216, 24
        lda fps
        sta $4204
        sep #$20
        lda #10
        sta $4206
        rep #$20
        .repeat 8
        nop
        .endrepeat
        lda $4216
        sta bt
        lda $4214
        jsr char
        lda bt
        jsr char
@nofps: AT 8, 8
        CH 11
        lda prog
        xba
        and #$00FF
        asl a
        sta t2
        lda prog
        and #$0080
        beq @e
        inc t2
@e:     lda t2
        bne @n0
        lda #1
@n0:    cmp laps
        bcc @n1
        lda laps
@n1:    jsr number2
        CH 10
        lda laps
        jsr number2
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
        ldx mph
        beq @kh
        sta t2                  ; mph = km/h * 5 / 8
        asl a
        asl a
        adc t2
        lsr a
        lsr a
        lsr a
@kh:    sta $4204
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
        ldy #s_kmh
        lda mph
        beq @un
        ldy #s_mph
@un:    jsr print
        lda state
        cmp #4
        bne @np
        jmp pause_screen
@np:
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
@st:    lda air                 ; height of the jump: air * (32 - air) / 8
        beq @gnd
        sep #$20
        sta $4202
        lda #32
        sec
        sbc air
        sta $4203
        nop
        nop
        nop
        rep #$20
        lda $4216
        lsr a
        lsr a
        lsr a
        sta t2
        lda t1
        sec
        sbc t2
        sta t1
@gnd:   lda #$3000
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
@end:   jmp scenery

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
        lda rf,x
        cmp #130
        bcc @r
        lda #2
        sta row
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
        .byte $31, $00, $0C, $00, $01, $00, $00
        .word $FFFF, $0000
        .word 0, 0, irq, irq, irq, nmi, 0, irq
        .word 0, 0, irq, 0, irq, irq, reset, irq
