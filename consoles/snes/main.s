; BAJA CHALLENGE - Super Nintendo (65816, Mode 7). Assemble with ca65.
.p816
.smart -

.macpack longbranch
HORIZON   = 80
LINES     = 144
LAPS      = 3
SECTIONS  = 24            ; track sections per lap, 16384 progress units each
RIVALS    = 3

ST_TITLE  = 0
ST_COUNT  = 2
ST_RACE   = 4
ST_PAUSE  = 6
ST_FINISH = 8
ST_SPLASH = 10           ; start screen, after the jump table of the original states
SPIN      = 80            ; logic steps spinning after a crash

B_B = $8000
B_Y = $4000
B_SELECT = $2000
B_START = $1000
B_LEFT = $0200
B_RIGHT = $0100
B_A = $0080
B_OK = $8080              ; A or B
B_R = $0010
B_UP = $0800
B_DOWN = $0400

; one HDMA buffer: M7A is constant (ROM), M7Y and HOFS are rebuilt every frame
TABSIZE = 3 + 1 + 254 + 1 + 34 + 1

.macro A8
  sep #$20
  .a8
.endmacro
.macro A16
  rep #$20
  .a16
.endmacro
.macro STAI addr, value      ; 8-bit register write (A must be 8-bit)
  lda #value
  sta addr
.endmacro

.zeropage
nmiflag:  .res 2
frame:    .res 2
pad:      .res 2
prev:     .res 2
hit:      .res 2
state:    .res 2
track:    .res 2
timer:    .res 2
ppos:     .res 4          ; player progress (32-bit)
speed:    .res 2
px_:      .res 2          ; lateral position in 1/16 map units (signed)
camz:     .res 2          ; forward position in the plane, 1/16 units
curve:    .res 2          ; signed, smoothed
sect:     .res 2          ; sections completed since the start
boost:    .res 2
boosting: .res 2
frames:   .res 2
secs:     .res 2
mins:     .res 2
ftime:    .res 6          ; finish time: frames, secs, mins
place:    .res 2
rpos:     .res 4*RIVALS
rx_:      .res 2*RIVALS
buf:      .res 2          ; HDMA buffer being built: 0 or TABSIZE
shown:    .res 2
m7x:      .res 2
oamx:     .res 2
beepn:    .res 2
spcn:     .res 2
tmp:      .res 2
tmp2:     .res 2
tmp3:     .res 2
tmp4:     .res 2
ptr:      .res 3
sx:       .res 2
sy:       .res 2
attr:     .res 2
lastskid: .res 2
ready:    .res 2
car_:     .res 2
air:      .res 2
airlen:   .res 2
frac:     .res 2
offroad:  .res 2
msong:    .res 2          ; music playing: 0..3, $FFFF = silent
mptr:     .res 4          ; next music byte (24-bit ROM address)
mring:    .res 2          ; write offset inside the audio ring buffer
mtick:    .res 2          ; last tick counter seen from the sound CPU
msaved:   .res 2          ; song to continue after a pause
lastnmi:  .res 2          ; video frame counter at the previous loop
steps:    .res 2          ; logic steps still to run
ctile:    .res 2          ; car number of the sprite being drawn
rspd:     .res 4*RIVALS
rtop_:    .res 4*RIVALS
rattr_:   .res 2*RIVALS
spin:     .res 2
safe:     .res 2
spindir:  .res 2          ; 0 = to the right, 1 = to the left
rspin:    .res 2*RIVALS
rsafe:    .res 2*RIVALS
optst:    .res 2          ; 1 = stereo
optsfx:   .res 2          ; 0..10
optmus:   .res 2
prow:     .res 2          ; row of the pause menu
optmph:   .res 2          ; 1 = mph, 0 = km/h (pause menu)
sfxpan:   .res 2          ; side of the next effect: 0 centre, 1 left, 2 right
obpos:    .res 2          ; obstacle search: start position, distance, lateral
obmov:    .res 2
obx:      .res 2
obtab:    .res 2
oby:      .res 2
shownp:   .res 2
before:   .res 4
splash:   .res 2          ; start screen step counter
camview:  .res 2          ; 0 behind, 1 closer, 2 inside, 3 track only (SELECT cycles)
spwant:   .res 2          ; spinning frame wanted / in video memory
sphave:   .res 2

.bss
oam:      .res 544
tab_y:    .res TABSIZE*2
tab_h:    .res TABSIZE*2

.segment "CODE"
reset:
  sei
  clc
  xce
  rep #$38
  .a16
  .i16
  ldx #$1FFF
  txs
  lda #$0000
  tcd
  A8
  lda #0
  pha
  plb
  STAI $2100, $8F
  stz $4200
  stz $420B
  stz $420C
  ldx #$2101            ; clear PPU registers
@clr:
  stz a:$0000,x
  stz a:$0000,x
  inx
  cpx #$2134
  jne @clr
  stz $2133
  A16
  ldx #$1DFE            ; clear RAM below the stack
@ram:
  stz a:$0000,x
  dex
  dex
  jpl @ram
  ; FastROM: run from the fast mirror (bank $80) to leave time for the music stream
  .byte $5C             ; jml to the next line in bank $80
  .faraddr $800000 + .loword(@fast)
@fast:
  A8
  STAI $420D, $01
  A16
  jsr spc_boot
  lda #$FFFF            ; no music loaded yet
  sta msong
  sta msaved
  sta spwant
  sta sphave
  lda #1
  sta optst
  lda #8
  sta optsfx
  sta optmus
  jsr apply_volumes
  jsr load_video
  jsr title_init
  lda #ST_SPLASH
  sta state
  jsr build_frame
  lda buf
  sta shown
  A8
  STAI $4200, $81       ; NMI + joypad auto read
  A16

main:
  lda nmiflag
@wait:
  wai
  cmp nmiflag
  jeq @wait
  lda pad
  sta prev
@joy:
  A8
  lda $4212
  and #1
  A16
  jne @joy
  lda $4218
  sta pad
  eor prev
  and pad
  sta hit
  ; Streaming the music takes part of each frame, so a picture may need two video
  ; frames. The game logic then runs once per video frame passed, keeping the
  ; same speed in every case.
  lda nmiflag
  sec
  sbc lastnmi
  cmp #4
  jcc @steps
  lda #1                ; after a long load: just one step
@steps:
  sta steps
  lda nmiflag
  sta lastnmi
@step:
  inc frame
  jsr update
  stz hit               ; a button press counts only once
  jsr sound
  dec steps
  jne @step
  jsr build_frame
  lda buf               ; hand the finished buffer to the NMI
  sta shown
  eor #TABSIZE
  sta buf
  lda #1
  sta ready
  bra main

; ------------------------------------------------------------------ interrupt
nmi:
  rep #$30
  .a16
  .i16
  pha
  phx
  phy
  phb
  phd
  lda #$0000
  tcd
  A8
  pha
  plb
  lda $4210
  A16
  lda ready
  jeq @skip
  stz ready
  A8
  stz $420C
  ; sprites
  stz $2102
  stz $2103
  STAI $4300, $00
  STAI $4301, $04
  ldx #oam
  stx $4302
  stz $4304
  ldx #544
  stx $4305
  STAI $420B, $01
  ; next frame of the spinning car
  A16
  lda spwant
  cmp sphave
  jeq @nospin
  sta sphave
  dec a
  xba                    ; frame * 512
  asl
  clc
  adc #.loword(spin_data)
  tax
  lda #$4000+$AC*16
  ldy #4
@row:
  sta $2116
  pha
  A8
  STAI $2115, $80
  STAI $4300, $01
  STAI $4301, $18
  stx $4302
  stz $4304
  stz $4305
  STAI $4306, $00
  STAI $4305, 128
  STAI $420B, $01
  A16
  txa
  clc
  adc #128
  tax
  pla
  clc
  adc #256
  dey
  jne @row
@nospin:
  A8
  ; Mode 7 centre X
  lda m7x
  sta $211F
  lda m7x+1
  sta $211F
  ; HDMA pointers
  A16
  lda shown
  clc
  adc #tab_y
  sta $4322
  lda shown
  clc
  adc #tab_h
  sta $4332
  lda track
  asl
  tax
  lda f:sky_ptrs,x
  sta $4352
  A8
  STAI $420C, $3E
  STAI $2100, $0F
  A16
@skip:
  inc nmiflag
  pld
  plb
  ply
  plx
  pla
irq:
  rti

; ------------------------------------------------------------------ video setup
load_video:
  .a16
  A8
  STAI $2115, $80
  stz $2116
  stz $2117
  STAI $4300, $01        ; Mode 7 plane (bank 1)
  STAI $4301, $18
  ldx #.loword(mode7_data)
  stx $4302
  STAI $4304, $01
  ldx #$8000
  stx $4305
  STAI $420B, $01
  ldx #$4000             ; sprite tiles
  stx $2116
  ldx #obj_tiles
  stx $4302
  stz $4304
  ldx #5120
  stx $4305
  STAI $420B, $01
  STAI $2121, 128        ; sprite palettes
  STAI $4300, $00
  STAI $4301, $22
  ldx #obj_pal
  stx $4302
  ldx #256
  stx $4305
  STAI $420B, $01
  STAI $2101, $02        ; sprites 8x8 / 16x16 at $4000
  STAI $2105, $07        ; Mode 7
  STAI $211A, $C0        ; outside the plane: tile 0
  STAI $212C, $10
  ; Mode 7 matrix: B = C = D = 0
  ldx #$211C
@m:
  stz a:$0000,x
  stz a:$0000,x
  inx
  cpx #$211F
  jne @m
  stz $2120
  stz $2120
  stz $210E
  stz $210E
  ; HDMA channels 1..5
  STAI $4310, $02
  STAI $4311, $1B        ; M7A
  ldx #m7a_table
  stx $4312
  stz $4314
  STAI $4320, $02
  STAI $4321, $20        ; M7Y
  stz $4324
  STAI $4330, $02
  STAI $4331, $0D        ; horizontal offset
  stz $4334
  STAI $4340, $00
  STAI $4341, $2C        ; layers: sprites only in the sky
  ldx #tm_table
  stx $4342
  stz $4344
  STAI $4350, $03
  STAI $4351, $21        ; sky gradient
  stz $4354
  A16
  rts

load_theme:               ; colours 1..8 of the current track (forced blank / vblank)
  .a16
  lda track
  asl
  tax
  lda f:theme_ptrs,x
  sta ptr
  A8
  stz ptr+2
  STAI $2121, 1
  ldy #0
@c:
  lda [ptr],y
  sta $2122
  iny
  cpy #16
  jne @c
  A16
  lda track              ; colours of trees and rocks (sprite palette 0, 7..10)
  asl
  asl
  asl
  tax
  A8
  STAI $2121, 135
  ldy #8
@pc:
  lda f:propcol0,x
  sta $2122
  inx
  dey
  jne @pc
  STAI $2115, $80
  A16
  lda track              ; tiles: 1536 bytes per track
  xba
  sta tmp
  asl
  asl
  clc
  adc tmp
  clc
  adc tmp                ; track * 256 * 6
  clc
  adc #.loword(prop_data)
  tax
  lda #$4000+$A0*16
  ldy #4
@row:
  sta $2116
  pha
  A8
  STAI $4300, $01
  STAI $4301, $18
  stx $4302
  stz $4304
  STAI $4305, $80
  STAI $4306, $01        ; 384 bytes
  STAI $420B, $01
  A16
  txa
  clc
  adc #384
  tax
  pla
  clc
  adc #256
  dey
  jne @row
  rts

; ------------------------------------------------------------------ sound
spc_boot:
  .a16
  A8
@w1:
  ldx $2140
  cpx #$BBAA
  jne @w1
  ldx #$0200
  stx $2142
  STAI $2141, $01
  STAI $2140, $CC
@w2:
  cmp $2140
  jne @w2
  ldx #0
@send:
  lda f:spc_image,x
  sta $2141
  txa
  sta $2140
@ack:
  cmp $2140
  jne @ack
  inx
  cpx #SPC_LEN
  jne @send
  ldx #$0200
  stx $2142
  stz $2141
  txa
  lda #<SPC_LEN
  inc a
  sta $2140
@w3:
  cmp $2140
  jne @w3
  A16
  ldx #0
@init:
  lda f:dsp_init,x
  cmp #$FFFF
  jeq @done
  phx
  jsr dsp
  plx
  inx
  inx
  bra @init
@done:
  rts

dsp:                      ; A = value<<8 | register
  .a16
  sta $2140
  A8
  lda spcn
  inc a
  and #$7F
  sta spcn
  ora #$80              ; bit 7: DSP write
  sta $2142
  ldx #2000
@w:
  cmp $2142
  jeq @ok
  dex
  jne @w
@ok:
  A16
  rts

; sends the next 3 bytes of the current song to the ring buffer in audio RAM
send_music:
  .a16
  lda [mptr]
  ldx mring
  cpx #4086             ; header of the last block of the ring: mark end + loop
  jne @plain
  ora #$0003
@plain:
  sta $2140
  ldy #2
  A8
  lda [mptr],y
  sta $2143
  lda spcn
  inc a
  and #$7F
  sta spcn
  sta $2142
  ldx #2000
@w:
  cmp $2142
  jeq @ok
  dex
  jne @w
@ok:
  A16
  lda mring
  clc
  adc #3
  cmp #4095
  jcc @r
  lda #0
@r:
  sta mring
  ; advance in ROM: next bank after 32766 bytes, back to the start after the song
  lda msong
  asl
  tax
  lda mptr
  clc
  adc #3
  sta mptr
  A8
  lda mptr+2
  cmp f:song_lastbank,x
  A16
  jne @inside
  lda mptr
  cmp f:song_end,x
  jcc @done
  jmp rewind
@inside:
  lda mptr
  cmp #$FFFE
  jcc @done
  lda #$8000
  sta mptr
  A8
  inc mptr+2
  A16
@done:
  rts

rewind:                   ; point at the first byte of song msong
  .a16
  lda msong
  asl
  tax
  lda #$8000
  sta mptr
  lda f:song_bank,x
  sta mptr+2
  rts

; set pitch: A = pitch, X = voice register base
set_pitch:
  .a16
  sta tmp4
  stx tmp3
  and #$00FF
  xba
  ora tmp3
  ora #$0002
  jsr dsp
  lda tmp4
  and #$FF00
  ora tmp3
  ora #$0003
  jmp dsp

sound:
  .a16
  ; voice 0: engine recording, pitch from the table of the chosen car
  lda state
  cmp #ST_TITLE
  jeq @quiet
  cmp #ST_SPLASH
  jeq @quiet
  cmp #ST_PAUSE
  jeq @quiet
  lda car_              ; index = car * 128 + (speed / 8) * 2
  xba
  lsr
  sta tmp
  lda speed
  lsr
  lsr
  and #$00FE
  clc
  adc tmp
  tax
  lda f:engine_tab,x
  ldx #$0000
  jsr set_pitch
  lda #$26
  jsr sfxvol
  xba
  and #$FF00
  pha
  jsr dsp                ; register 0: left
  pla
  ora #$0001
  jsr dsp
  bra @music
@quiet:
  lda #$0000
  jsr dsp
  lda #$0001
  jsr dsp
@music:
  jsr music
  lda beepn
  jeq @r
  dec beepn
  jne @r
  lda #$085C             ; key off voice 3
  jsr dsp
@r:
  rts

; Streamed music (voice 1): song 0 on the title screen, 1..3 during the race.
music:
  .a16
@playing:
  ldx #0
  cmp #ST_TITLE
  jeq @want
  cmp #ST_SPLASH
  jeq @want
  ldx track
  inx
@want:
  cpx msong
  jeq @feed
  ; (re)start: silence, reset the ring, fill about 0.4 s and key the voice on
  stx msong
  lda #$025C
  jsr dsp
  lda #$0080
  jsr dsp
  stz mring
  stz mtick
  lda msong
  cmp msaved
  jeq @resume           ; back from pause: go on from the same place
  jsr rewind
@resume:
  lda #$FFFF
  sta msaved
  lda #720
@fill:
  pha
  jsr send_music
  pla
  dec a
  jne @fill
  lda #$005C
  jsr dsp
  lda #$024C
  jmp dsp
@feed:                  ; 90 bytes (30 transfers) for every tick of the sound CPU
  A8
  lda $2141
  cmp mtick
  A16
  jeq @done
  A8
  inc mtick
  A16
  lda #30
@send:
  pha
  jsr send_music
  pla
  dec a
  jne @send
  bra @feed
@done:
  rts

; A = base volume -> A = base * effects level / 8
sfxvol:
  .a16
  A8
  sta $4202
  lda optsfx
  sta $4203
  A16
  nop
  nop
  nop
  lda $4216
  lsr
  lsr
  lsr
  rts

; sets left/right (registers X and X+1) from the volume in A, using sfxpan
panned:
  .a16
  stx tmp3
  sta tmp4
  xba
  and #$FF00
  ora tmp3
  pha                    ; left word
  lda tmp4
  xba
  and #$FF00
  ora tmp3
  inc a
  pha                    ; right word
  lda optst
  jeq @send
  lda sfxpan
  cmp #1
  jne @pr
  lda 1,s                ; sound on the left: weaker right side
  jsr @weak
  sta 1,s
  bra @send
@pr:
  cmp #2
  jne @send
  lda 3,s
  jsr @weak
  sta 3,s
@send:
  pla
  jsr dsp
  pla
  jsr dsp
  stz sfxpan
  rts
@weak:                   ; quarter of the volume byte, register kept
  pha
  and #$FF00
  lsr
  lsr
  and #$FF00
  sta tmp4
  pla
  and #$00FF
  ora tmp4
  rts

apply_volumes:
  .a16
  A8
  lda #$50
  sta $4202
  lda optmus
  sta $4203
  A16
  nop
  nop
  nop
  lda $4216
  lsr
  lsr
  lsr
  xba
  and #$FF00
  pha
  ora #$0010
  jsr dsp
  pla
  ora #$0011
  jmp dsp

thud:                     ; bumbo / batida: ruido grave na voz 4
  .a16
  lda #$40
  jsr sfxvol
  ldx #$0040
  jsr panned
  lda #$2C6C
  jsr dsp
  lda #$104C
  jmp dsp

beep:                     ; A = pitch
  .a16
  pha
  lda #$30
  jsr sfxvol
  ldx #$0030
  jsr panned
  pla
  ldx #$0030
  jsr set_pitch
  lda #$005C
  jsr dsp
  lda #$084C
  jsr dsp
  lda #10
  sta beepn
  rts

; ------------------------------------------------------------------ obstacles
; tmp = low, tmp2 = high word of a progress value -> A = position in the lap / 16
lappos:
  .a16
  lda tmp2
@m:
  cmp #6                 ; one lap is $60000
  jcc @ok
  sbc #6
  bra @m
@ok:
  xba
  asl
  asl
  asl
  asl
  and #$F000
  sta tmp2
  lda tmp
  lsr
  lsr
  lsr
  lsr
  ora tmp2
  rts

obstable:                ; obtab = table of the current track
  .a16
  lda track
  asl
  tax
  lda f:obst_ptrs,x
  sta obtab
  rts

; Looks for a tree or rock crossed from obpos over obmov units at lateral obx.
; Carry set when found; Y = its entry, ptr -> table.
crossed:
  .a16
  jsr obstable
  lda obtab
  sta ptr
  A8
  stz ptr+2
  A16
  lda [ptr]
  sta tmp3               ; bytes of entries
  inc ptr
  inc ptr
  ldy #0
@e:
  lda [ptr],y
  sec
  sbc obpos
  jeq @next
  jcc @next
  dec a
  cmp obmov
  jcs @next
  iny
  iny
  lda obx
  sec
  sbc [ptr],y
  jpl @abs
  eor #$FFFF
  inc a
@abs:
  sta tmp4
  iny
  iny
  lda [ptr],y
  jeq @tree
  lda #400
  bra @reach
@tree:
  lda #300
@reach:
  dey
  dey
  dey
  dey
  cmp tmp4
  jcc @next
  sec
  rts
@next:
  tya
  clc
  adc #6
  tay
  cmp tmp3
  jcc @e
  clc
  rts

; after crossed: A = lateral position that clears the object, on the side of obx
beside:
  .a16
  iny
  iny
  iny
  iny
  lda [ptr],y
  jeq @tree
  lda #410
  bra @r
@tree:
  lda #310
@r:
  sta tmp4
  dey
  dey
  lda obx
  sec
  sbc [ptr],y
  jmi @left
  lda [ptr],y
  clc
  adc tmp4
  rts
@left:
  lda [ptr],y
  sec
  sbc tmp4
  rts

; did the player run into something while moving from `before`?
player_hit:
  .a16
  lda spin
  ora safe
  ora air
  jne @r
  lda before
  sta tmp
  lda before+2
  sta tmp2
  jsr lappos
  sta obpos
  lda ppos               ; distance moved, in 1/16 units
  sec
  sbc before
  lsr
  lsr
  lsr
  lsr
  inc a
  sta obmov
  lda px_
  sta obx
  jsr crossed
  jcc @r
  jsr beside
  sta px_
  sec
  sbc [ptr],y            ; Y is back on the x field
  jmi @left
  stz spindir
  lda #1                 ; car ends on the right: the object is on the left
  bra @snd
@left:
  lda #1
  sta spindir
  lda #2
@snd:
  sta sfxpan
  lda #SPIN
  sta spin
  stz speed
  stz frac
  jmp thud
@r:
  rts

; ------------------------------------------------------------------ pause menu
st_pause:
  .a16
  lda hit
  and #B_UP
  jeq @down
  lda prow
  dec a
  jpl @row
  lda #5
  bra @row
@down:
  lda hit
  and #B_DOWN
  jeq @adjust
  lda prow
  inc a
  cmp #6
  jcc @row
  lda #0
@row:
  sta prow
  lda #900
  jmp beep
@adjust:
  lda prow
  cmp #1
  jne @vol
  lda hit
  and #B_LEFT|B_RIGHT|B_OK
  jeq @keys
  lda optst
  eor #1
  sta optst
  lda hit                ; play the beep on the side of the arrow
  and #B_LEFT
  jeq @pr
  lda #1
  sta sfxpan
  bra @changed
@pr:
  lda #2
  sta sfxpan
  bra @changed
@vol:
  cmp #2
  jne @mus
  ldx #optsfx
  bra @level
@mus:
  cmp #4                 ; speed unit
  jne @mus2
  lda hit
  and #B_LEFT|B_RIGHT|B_OK
  jeq @keys
  lda optmph
  eor #1
  sta optmph
  bra @changed
@mus2:
  cmp #3
  jne @keys
  ldx #optmus
@level:
  lda hit
  and #B_RIGHT
  jeq @less
  lda z:0,x
  cmp #10
  jcs @keys
  inc a
  sta z:0,x
  bra @changed
@less:
  lda hit
  and #B_LEFT
  jeq @keys
  lda z:0,x
  jeq @keys
  dec a
  sta z:0,x
@changed:
  jsr apply_volumes
  lda #1500
  jmp beep
@keys:
  lda hit
  and #B_START
  jne @resume
  lda hit
  and #B_SELECT
  jne @quit
  lda hit
  and #B_OK
  jeq @r
  lda prow
  jeq @resume
  cmp #5
  jeq @quit
@r:
  rts
@resume:
  lda #ST_RACE
  sta state
  rts
@quit:
  jmp title_init

; ------------------------------------------------------------------ game
title_init:
  .a16
  stz spin
  stz safe
  stz state
  stz speed
  stz px_
  stz curve
  stz boosting
  stz air
  A8
  STAI $2100, $8F
  stz $420C
  A16
  jsr load_theme
  rts

start_race:
  .a16
  stz ppos
  stz ppos+2
  stz speed
  stz px_
  stz curve
  stz sect
  stz frames
  stz secs
  stz mins
  stz boosting
  stz air
  stz frac
  stz offroad
  stz spin
  stz safe
  stz rspin
  stz rspin+2
  stz rspin+4
  stz rsafe
  stz rsafe+2
  stz rsafe+4
  lda car_              ; rivals = the other three cars
  asl
  asl
  sta tmp
  asl
  clc
  adc tmp
  tax                   ; car * 12
  lda f:rtop_tab+0,x
  sta rtop_+0
  lda f:rattr_tab+0,x
  sta rattr_+0
  stz rspd+0
  lda f:rtop_tab+4,x
  sta rtop_+4
  lda f:rattr_tab+4,x
  sta rattr_+2
  stz rspd+4
  lda f:rtop_tab+8,x
  sta rtop_+8
  lda f:rattr_tab+8,x
  sta rattr_+4
  stz rspd+8
  lda #100*4
  sta boost
  lda #RIVALS+1
  sta place
  ldx #0
  ldy #0
@r:
  lda f:rstart,x
  sta rpos,x
  stz rpos+2,x
  lda f:rlane,x
  phx
  tyx
  sta rx_,x
  plx
  inx
  inx
  inx
  inx
  iny
  iny
  cpy #RIVALS*2
  jne @r
  lda #180
  sta timer
  lda #ST_COUNT
  sta state
  lda #700
  jmp beep

update:
  .a16
  ldx state
  jmp (states,x)
states:
  .word st_title, st_count, st_race, st_pause, st_finish, st_splash

; start screen: cars spinning on the road, START or B goes to the car selection
st_splash:
  .a16
  lda camz
  clc
  adc #96
  sta camz
  inc splash
  lda splash            ; the next car every 256 steps
  xba
  and #3
  sta car_
  lda hit
  and #B_START|B_B
  jeq @r
  stz car_
  stz state             ; ST_TITLE
@r:
  rts

; SELECT: next camera view
next_view:
  .a16
  lda camview
  inc a
  and #3
  sta camview
  rts

st_title:
  lda camz
  clc
  adc #96
  sta camz
  lda hit
  and #B_RIGHT
  jeq @left
  lda track
  inc a
  cmp #3
  jcc @set
  lda #0
  bra @set
@left:
  lda hit
  and #B_LEFT
  jeq @go
  lda track
  dec a
  jpl @set
  lda #2
@set:
  sta track
  A8
  STAI $2100, $8F
  stz $420C
  A16
  jsr load_theme
  lda #900
  jmp beep
@go:
  lda hit
  and #B_UP
  jeq @dn
  lda car_
  dec a
  and #3
  sta car_
  lda #900
  jmp beep
@dn:
  lda hit
  and #B_DOWN
  jeq @st
  lda car_
  inc a
  and #3
  sta car_
  lda #900
  jmp beep
@st:
  lda hit
  and #B_START|B_B
  jeq @r
  jmp start_race
@r:
  rts

st_count:
  lda hit
  and #B_SELECT
  jeq @nosel
  jsr next_view
@nosel:
  dec timer
  jeq @go
  lda timer
  cmp #120
  jeq @tick
  cmp #60
  jeq @tick
  rts
@tick:
  lda #700
  jmp beep
@go:
  lda #ST_RACE
  sta state
  lda #1800
  jmp beep

st_race:
  lda hit
  and #B_SELECT
  jeq @nosel
  jsr next_view
@nosel:
  lda hit
  and #B_START
  jeq @run
  lda #ST_PAUSE
  sta state
  stz prow
  rts
@run:
  inc frames
  lda frames
  cmp #60
  jcc @drive
  stz frames
  inc secs
  lda secs
  cmp #60
  jcc @drive
  stz secs
  inc mins
@drive:
  lda spin
  jeq @free
  dec spin
  jne @held
  lda #90
  sta safe
@held:
  stz speed
  stz offroad
  bra @moved
@free:
  lda safe
  jeq @ctl
  dec safe
@ctl:
  jsr steer
  jsr throttle
@moved:
  lda ppos
  sta before
  lda ppos+2
  sta before+2
  jsr advance
  jsr player_hit
  jsr rivals
  lda sect
  cmp #SECTIONS*LAPS
  jcc @r
  lda frames
  sta ftime
  lda secs
  sta ftime+2
  lda mins
  sta ftime+4
  lda #ST_FINISH
  sta state
  stz timer
  stz boosting
  lda #1800
  jmp beep
@r:
  rts

st_finish:
  stz air
  stz spin
  inc timer
  lda speed             ; coast to a gentle cruise
  cmp #121
  jcc @cr
  sec
  sbc #3
  sta speed
@cr:
  lda px_
  cmp #$8000
  ror
  cmp #$8000
  ror
  cmp #$8000
  ror
  cmp #$8000
  ror
  eor #$FFFF
  inc a
  clc
  adc px_
  sta px_
  jsr advance
  jsr rivals_move
  lda timer
  cmp #60
  jcc @r
  lda hit
  and #B_START
  jeq @r
  jmp title_init
@r:
  rts

steer:
  .a16
  lda air
  jeq @ground
  rts                   ; no control while airborne
@ground:
  lda car_
  asl
  tax
  lda f:c_steer,x
  sta tmp
  lda pad
  and #B_A|B_R          ; handbrake: turns more
  jeq @nh
  lda tmp
  clc
  adc #20
  sta tmp
@nh:
  lda pad
  and #B_Y
  jeq @nb
  lda tmp
  clc
  adc #6
  sta tmp
@nb:
  lda speed
  jeq @drift
  lda pad
  and #B_LEFT
  jeq @right
  lda px_
  sec
  sbc tmp
  sta px_
@right:
  lda pad
  and #B_RIGHT
  jeq @drift
  lda px_
  clc
  adc tmp
  sta px_
@drift:                  ; centrifugal force: curve * speed / 512
  lda curve
  jpl @pos
  eor #$FFFF
  inc a
@pos:
  A8
  sta $4202
  A16
  lda speed
  lsr
  lsr
  A8
  sta $4203
  A16
  nop
  nop
  nop
  lda $4216
  lsr
  lsr
  lsr
  lsr
  lsr
  lsr
  lsr
  A8                    ; slides according to grip: x * slide / 128
  sta $4202
  A16
  lda car_
  asl
  tax
  lda f:c_slide,x
  A8
  sta $4203
  A16
  nop
  nop
  nop
  lda $4216
  asl
  xba
  and #$00FF
  pha                    ; push of the bend, limited below the steering:
  lda speed              ; most = steer * (speed/2)^2 / 256 / 128
  lsr
  cmp #255
  jcc @f
  lda #255
@f:
  A8
  sta $4202
  sta $4203
  A16
  nop
  nop
  nop
  lda $4217              ; high byte of the square
  and #$00FF
  A8
  sta $4202
  lda tmp
  sta $4203
  A16
  nop
  nop
  nop
  lda $4216
  asl
  xba
  and #$00FF
  sta tmp2
  lda pad
  and #B_Y
  jeq @nobrake
  lda tmp2               ; braking: little push
  lsr
  lsr
  sta tmp2
  bra @cap
@nobrake:
  lda pad
  and #B_B
  jne @cap
  lda tmp2               ; coasting: three quarters
  lsr
  lsr
  eor #$FFFF
  sec
  adc tmp2
  sta tmp2
@cap:
  pla
  cmp tmp2
  jcc @under
  lda tmp2
@under:
  ldx speed
  jne @moving
  lda #0
@moving:
  ldx curve
  jmi @add
  eor #$FFFF
  inc a
@add:
  clc
  adc px_
  sta px_
  ; walls at +/-150 units (2400)
  jmi @neg
  cmp #2400
  jcc @r
  lda #2400
  bra @wall
@neg:
  cmp #.loword(-2400)
  jcs @r
  lda #.loword(-2400)
@wall:
  sta px_
@r:
  rts

throttle:
  .a16
  lda air
  jeq @ground
  dec air
  jne @r
  lda speed             ; landing
  lsr
  lsr
  lsr
  lsr
  eor #$FFFF
  inc a
  clc
  adc speed
  sta speed
  jmp thud
@r:
  rts
@ground:
  stz offroad
  lda car_
  asl
  tax
  lda f:c_top,x
  sta tmp2
  lda px_
  jpl @abs
  eor #$FFFF
  inc a
@abs:
  cmp #1536
  jcc @on
  inc offroad
  lda f:c_off,x
  sta tmp2              ; off track: 72%
@on:
  lda pad
  and #B_Y
  jne @brake
  lda pad
  and #B_B
  jeq @coast
  lda frac
  clc
  adc f:c_acc,x
  sta frac
@acc:
  lda frac
  cmp #16
  jcc @limit
  sbc #16
  sta frac
  lda speed
  cmp tmp2
  jcs @acc
  inc speed
  bra @acc
@brake:
  lda speed
  sec
  sbc #5
  sta speed
  bra @limit
@coast:
  dec speed
@limit:
  lda pad
  and #B_A|B_R
  jeq @lim
  dec speed
  dec speed
@lim:
  lda speed
  jpl @pos
  stz speed
  rts
@pos:
  cmp tmp2
  jcc @done
  jeq @done
  sec
  sbc #3
  sta speed
@done:
  lda speed
  jpl @ok
  stz speed
@ok:
  rts

advance:                  ; move forward and follow the track curve
  .a16
  lda camz
  sec
  sbc speed
  sta camz
  lda ppos
  clc
  adc speed
  sta ppos
  lda ppos+2
  adc #0
  sta ppos+2
  lda ppos              ; sections = ppos >> 14
  asl
  lda ppos+2
  rol
  sta tmp
  lda ppos
  asl
  asl
  lda tmp
  rol
  cmp sect
  jeq @curve
  sta sect
@jm:
  cmp #SECTIONS
  jcc @jt
  sec
  sbc #SECTIONS
  bra @jm
@jt:
  sta tmp
  lda track
  asl
  tax
  lda f:jump_ptrs,x
  sta ptr
  A8
  stz ptr+2
  ldy tmp
  lda [ptr],y
  A16
  and #$00FF
  jeq @nojump
  lda speed
  cmp #110
  jcc @nojump
  lsr
  lsr
  lsr
  sta air
  sta airlen
@nojump:
  lda #SECTIONS
  sta tmp
  lda sect
@mod:
  cmp tmp
  jcc @m
  sec
  sbc tmp
  bra @mod
@m:
  cmp #0
  jne @curve
  lda sect
  cmp #SECTIONS*LAPS
  jcs @curve
  lda #400
  sta boost
  lda #1500
  jsr beep
@curve:
  lda sect
@mod2:
  cmp #SECTIONS
  jcc @m2
  sec
  sbc #SECTIONS
  bra @mod2
@m2:
  sta tmp
  lda track
  asl
  tax
  lda f:curve_ptrs,x
  sta ptr
  A8
  stz ptr+2
  ldy tmp
  lda [ptr],y
  A16
  and #$00FF
  cmp #$0080
  jcc @s
  ora #$FF00
@s:
  sec
  sbc curve
  jeq @r
  jmi @down
  inc curve
  rts
@down:
  dec curve
@r:
  rts

rivals_move:
  .a16
  ldx #0
  stz oby
@r:
  ldy oby
  lda a:rspin,y
  jeq @free
  dec a
  sta a:rspin,y
  jne @held
  lda #90
  sta a:rsafe,y
@held:
  stz rspd,x
  jmp @next
@free:
  lda a:rsafe,y
  jeq @acc
  dec a
  sta a:rsafe,y
@acc:
  lda rspd,x
  cmp rtop_,x
  jcs @go
  inc rspd,x
  lda frame
  and #1
  jeq @go
  inc rspd,x
@go:
  lda rpos,x             ; where it is now
  sta tmp
  lda rpos+2,x
  sta tmp2
  phx
  jsr lappos
  sta obpos
  ; steer around whatever is ahead
  ldy oby
  tyx
  lda f:rlane,x
  sta obx
  lda #375
  sta obmov
  jsr crossed
  lda obx
  jcc @aim
  jsr dodgeside          ; keep to the far side of the object
@aim:
  sta tmp
  ldx oby
  lda tmp
  sec
  sbc rx_,x
  jeq @there
  jmi @goleft
  cmp #24
  jcc @add
  lda #24
  bra @add
@goleft:
  cmp #.loword(-24)
  jcs @add
  lda #.loword(-24)
@add:
  clc
  adc rx_,x
  sta rx_,x
@there:
  lda rx_,x
  sta obx
  plx
  lda rspd,x
  lsr
  lsr
  lsr
  lsr
  inc a
  sta obmov
  lda rpos,x
  clc
  adc rspd,x
  sta rpos,x
  lda rpos+2,x
  adc #0
  sta rpos+2,x
  ldy oby
  lda a:rsafe,y
  jne @next
  phx
  jsr crossed
  jcc @miss
  jsr beside
  ldx oby
  sta rx_,x
  lda #SPIN
  sta rspin,x
  plx
  stz rspd,x
  bra @next
@miss:
  plx
@next:
  inc oby
  inc oby
  inx
  inx
  inx
  inx
  cpx #RIVALS*4
  jne @r
  rts

; after crossed: pass on the side nearer to the middle of the road
dodgeside:
  .a16
  iny
  iny
  lda [ptr],y
  jmi @neg
  sec
  sbc #560
  rts
@neg:
  clc
  adc #560
  rts

rivals:
  .a16
  jsr rivals_move
  lda #1
  sta place
  ldx #0
  ldy #0
@r:
  lda rpos,x
  sec
  sbc ppos
  sta tmp
  lda rpos+2,x
  sbc ppos+2
  sta tmp4
  jmi @behind
  inc place
@behind:
  ; collision when the distance is within +/-512 and the cars overlap sideways
  lda tmp
  clc
  adc #512
  sta tmp2
  lda tmp4
  adc #0                ; carry from the low word
  jne @next
  lda tmp2
  cmp #1024
  jcs @next
  lda air
  ora spin
  ora a:rspin,y
  jne @next
  phx
  tyx
  lda px_
  sec
  sbc rx_,x
  plx
  sta tmp3
  clc
  adc #576
  cmp #1152
  jcs @next
  lda tmp               ; only slow down when running into the car ahead
  jmi @next
  cmp #512
  jcs @next
  lda tmp3
  jmi @pushl
  lda px_
  clc
  adc #96
  bra @push
@pushl:
  lda px_
  sec
  sbc #96
@push:
  sta px_
  lda speed
  cmp #180
  jcc @next
  sec
  sbc #50
  sta speed
  phx
  phy
  jsr thud
  ply
  plx
@next:
  inx
  inx
  inx
  inx
  iny
  iny
  cpy #RIVALS*2
  jne @r
  rts

; ------------------------------------------------------------------ drawing
; sprite: sx, sy, A = tile, attr; X flag in tmp4 selects 16x16
sprite:
  .a16
  ldx oamx
  cpx #512
  jcs @r
  sta tmp3
  A8
  lda sx
  sta oam,x
  lda sy
  sta oam+1,x
  lda tmp3
  sta oam+2,x
  lda attr
  sta oam+3,x
  A16
  lda tmp4
  jeq @next
  txa                   ; high table: 2 bits per sprite, set the size bit
  lsr
  lsr
  pha
  and #3
  tay
  pla
  lsr
  lsr
  sta tmp3              ; byte index
  tyx
  A8
  lda f:sizebits,x
  ldx tmp3
  ora oam+512,x
  sta oam+512,x
  A16
@next:
  lda oamx
  clc
  adc #4
  sta oamx
@r:
  rts

; print zero-terminated string: X = address, sx, sy, attr
print:
  .a16
  stx ptr
  A8
  stz ptr+2
  A16
  stz tmp4
  ldy #0
@c:
  lda [ptr],y
  and #$00FF
  jeq @r
  sec
  sbc #32
  jeq @sp
  phy
  jsr sprite
  ply
@sp:
  lda sx
  clc
  adc #7
  sta sx
  iny
  bra @c
@r:
  rts

.macro TEXT str, x_, y_, pal_
  jsr text_inline        ; 8 bytes of inline data follow: string, x, y, attribute
  .word str, x_, y_, ($30 | (pal_ << 1))
.endmacro

text_inline:             ; compact form of "set sx, sy, attr, X and print" (saves 10 bytes per use)
  .a16
  plx                    ; X = address of the last byte of the jsr; data starts at X+1
  lda a:3,x
  sta sx
  lda a:5,x
  sta sy
  lda a:7,x
  sta attr
  lda a:1,x
  tay
  txa
  clc
  adc #8                 ; return address: just after the data
  pha
  tyx
  jmp print

digit:                    ; A = 0..9
  .a16
  clc
  adc #16
  stz tmp4
  jsr sprite
  lda sx
  clc
  adc #7
  sta sx
  rts

num2:                     ; two digits of A (0..99)
  .a16
  sta $4204
  A8
  STAI $4206, 10
  A16
  .repeat 8
  nop
  .endrepeat
  lda $4214
  pha
  lda $4216
  sta tmp2
  pla
  jsr digit
  lda tmp2
  jmp digit

show_time:                ; X -> frames, secs, mins ; at sx, sy
  .a16
  phx
  lda a:4,x
  jsr digit
  lda #':' - 32
  stz tmp4
  jsr sprite
  lda sx
  clc
  adc #5
  sta sx
  plx
  phx
  lda a:2,x
  jsr num2
  lda #'.' - 32
  stz tmp4
  jsr sprite
  lda sx
  clc
  adc #5
  sta sx
  plx
  lda a:0,x             ; frames to hundredths: f * 5 / 3
  sta tmp
  asl
  asl
  clc
  adc tmp
  sta $4204
  A8
  STAI $4206, 3
  A16
  .repeat 8
  nop
  .endrepeat
  lda $4214
  jmp num2

hud:
  .a16
  TEXT s_lap, 8, 8, 0
  lda #50
  sta sx
  lda sect
  ldx #1
@lap:
  cmp #SECTIONS
  jcc @l
  sec
  sbc #SECTIONS
  inx
  bra @lap
@l:
  cpx #LAPS+1
  jcc @ok
  ldx #LAPS
@ok:
  txa
  jsr digit
  TEXT s_of3, 57, 8, 0
  TEXT s_pos, 8, 19, 5
  lda place
  jsr digit
  TEXT s_of4, 43, 19, 5
  lda #200
  sta sx
  lda #8
  sta sy
  lda #$30
  sta attr
  ldx #frames           ; frames, secs, mins are consecutive
  jsr show_time
  lda #200
  sta sx
  lda #208
  sta sy
  lda speed
  lsr
  ldx optmph
  beq @kmh
  pha                    ; mph = km/h * 5 / 8
  asl
  asl
  clc
  adc 1,s
  plx
  lsr
  lsr
  lsr
@kmh:
  sta $4204
  A8
  STAI $4206, 100
  A16
  .repeat 8
  nop
  .endrepeat
  lda $4216
  pha
  lda $4214
  jsr digit
  pla
  jsr num2
  jsr unit_str
  lda #224
  sta sx
  lda #208
  sta sy
  lda #$3C
  sta attr
  jsr print
  lda car_
  asl
  tax
  lda #8
  sta sx
  lda #208
  sta sy
  lda #$3A
  sta attr
  lda f:car_ptrs,x
  tax
  jsr print
  lda state
  cmp #ST_RACE
  jne @r
  lda air
  jeq @off
  TEXT s_air, 107, 90, 5
  rts
@off:
  lda offroad
  jeq @r
  TEXT s_off, 83, 90, 5
@r:
  rts

; car sprite: sx = centre, sy = bottom, tmp = screen line below the horizon, attr
car:
  .a16
  lda attr              ; the sprite palette (1..4) tells which car it is
  and #$000E
  lsr
  dec a
  sta ctile
  lda tmp
  cmp #60
  jcc @mid
  lda sx
  sec
  sbc #16
  sta sx
  lda sy
  sec
  sbc #32
  sta sy
  lda #1
  sta tmp4
  lda #$40
  jsr @big
  lda sx
  clc
  adc #16
  sta sx
  lda #1
  sta tmp4
  lda #$42
  jsr @big
  lda sy
  clc
  adc #16
  sta sy
  lda #1
  sta tmp4
  lda #$62
  jsr @big
  lda sx
  sec
  sbc #16
  sta sx
  lda #1
  sta tmp4
  lda #$60
@big:                   ; tile + 4 * car
  sta tmp3
  lda ctile
  asl
  asl
  clc
  adc tmp3
  jmp sprite
@mid:
  cmp #22
  jcc @far
  lda sx
  sec
  sbc #8
  sta sx
  lda sy
  sec
  sbc #16
  sta sy
  lda #1
  sta tmp4
  lda ctile
  asl
  clc
  adc #$80
  jmp sprite
@far:
  lda sx
  sec
  sbc #4
  sta sx
  lda sy
  sec
  sbc #8
  sta sy
  stz tmp4
  lda ctile
  clc
  adc #$88
  jmp sprite

draw_rivals:              ; nearest first would matter only on overlap; the leader is drawn last
  .a16
  ldy #0
@r:
  phy
  tya
  asl
  tax
  lda rpos,x
  sec
  sbc ppos
  sta tmp
  lda rpos+2,x
  sbc ppos+2
  jeq @ahead
  jmp @next
@ahead:
  lda tmp               ; depth in map units = 74 + diff / 16
  lsr
  lsr
  lsr
  lsr
  clc
  adc #74
  cmp #2040
  jcs @next
  lsr
  lsr
  lsr
  tax
  lda f:line_of_z,x
  and #$00FF
  sta tmp               ; n
  ply
  phy
  tyx
  lda rx_,x
  jsr screen_x
  cmp #16
  jcc @next
  cmp #240
  jcs @next
  lda tmp
  clc
  adc #HORIZON
  sta sy
  ply
  phy
  tyx
  lda rattr_,x
  sta attr
  lda rspin,x
  and #8                 ; shakes while stuck
  jeq @still
  inc sx
  inc sx
  inc sx
@still:
  jsr car
@next:
  ply
  iny
  iny
  cpy #RIVALS*2
  jeq @done
  jmp @r
@done:
  rts

; A = lateral position, tmp = screen line n -> sx (and A) = screen column
screen_x:
  .a16
  sec
  sbc px_
  sta tmp2
  jpl @abs
  eor #$FFFF
  inc a
@abs:
  lsr
  lsr
  lsr
  lsr
  cmp #255
  jcc @m
  lda #255
@m:
  A8
  sta $4202
  lda tmp
  sta $4203
  A16
  nop
  nop
  nop
  lda $4216
  sta $4204
  A8
  STAI $4206, 144
  A16
  .repeat 8
  nop
  .endrepeat
  lda $4214
  ldx tmp2
  jpl @side
  eor #$FFFF
  inc a
@side:
  clc
  adc #128
  sta sx
  ldx tmp
  jsr bend_at           ; A = road shift at line n
  sta tmp3
  lda sx
  sec
  sbc tmp3
  sta sx
  rts

; trees and rocks ahead, nearest first
draw_props:
  .a16
  stz shownp
  lda ppos
  sta tmp
  lda ppos+2
  sta tmp2
  jsr lappos
  sta obpos
  jsr obstable
  ldx obtab
  lda a:0,x
  sta obmov              ; bytes of entries
  ldy #0                 ; first entry ahead
@f:
  lda obpos
  cmp a:2,x
  jcc @found
  txa
  clc
  adc #6
  tax
  tya
  clc
  adc #6
  tay
  cmp obmov
  jcc @f
  ldy #0
@found:
  sty oby
  lda obmov
  sta tmp
  lda #0
  sta before             ; entries looked at (in bytes)
@e:
  lda obtab
  clc
  adc oby
  tax
  lda a:2,x
  sec
  sbc obpos
  jcs @ahead
  clc
  adc #24576
@ahead:
  cmp #1875
  jcs @done
  clc
  adc #74
  lsr
  lsr
  lsr
  tax
  lda f:line_of_z,x
  and #$00FF
  sta tmp
  lda obtab
  clc
  adc oby
  tax
  lda a:6,x
  sta obx                ; kind
  lda a:4,x
  jsr screen_x
  cmp #16
  jcc @next
  cmp #240
  jcs @next
  lda tmp
  clc
  adc #HORIZON
  sta sy
  lda #$30
  sta attr
  jsr prop_sprite
  inc shownp
  lda shownp
  cmp #9
  jcs @done
@next:
  lda oby
  clc
  adc #6
  cmp obmov
  jcc @w
  lda #0
@w:
  sta oby
  lda before
  clc
  adc #6
  sta before
  cmp obmov
  jcc @e
@done:
  rts

; sx = centre, sy = bottom, tmp = screen line, obx = kind
prop_sprite:
  .a16
  lda tmp
  cmp #50
  jcc @mid
  lda obx
  asl
  asl
  clc
  adc #$A0
  sta ctile
  jmp quad32
@mid:
  cmp #18
  jcc @far
  lda sx
  sec
  sbc #8
  sta sx
  lda sy
  sec
  sbc #16
  sta sy
  lda #1
  sta tmp4
  lda obx
  asl
  clc
  adc #$A8
  jmp sprite
@far:
  lda sx
  sec
  sbc #4
  sta sx
  lda sy
  sec
  sbc #8
  sta sy
  stz tmp4
  lda obx
  clc
  adc #$C8
  jmp sprite

; 32x32 picture from four 16x16 sprites starting at tile ctile
quad32:
  .a16
  lda sx
  sec
  sbc #16
  sta sx
  lda sy
  sec
  sbc #32
  sta sy
  lda attr
  and #$0040
  sta before+2           ; mirrored: columns swap
  lda #1
  sta tmp4
  lda before+2
  lsr
  lsr
  lsr
  lsr
  lsr                    ; 2 when mirrored
  clc
  adc ctile
  jsr sprite
  lda sx
  clc
  adc #16
  sta sx
  lda #1
  sta tmp4
  lda before+2
  lsr
  lsr
  lsr
  lsr
  lsr
  eor #2
  clc
  adc ctile
  jsr sprite
  lda sy
  clc
  adc #16
  sta sy
  lda #1
  sta tmp4
  lda before+2
  lsr
  lsr
  lsr
  lsr
  lsr
  eor #2
  clc
  adc ctile
  adc #32
  jsr sprite
  lda sx
  sec
  sbc #16
  sta sx
  lda #1
  sta tmp4
  lda before+2
  lsr
  lsr
  lsr
  lsr
  lsr
  clc
  adc ctile
  adc #32
  jmp sprite

; X = n (0..144); returns signed horizontal shift of the road for that line
bend_at:
  .a16
  A8
  lda f:bend_tab,x
  sta $4202
  A16
  lda curve
  jpl @p
  eor #$FFFF
  inc a
@p:
  A8
  sta $4203
  A16
  nop
  nop
  nop
  lda $4216
  lsr
  lsr
  lsr
  lsr
  lsr
  lsr
  ldx curve
  jpl @neg
  rts                   ; left bend: positive shift
@neg:
  eor #$FFFF
  inc a
  rts

build_road:
  .a16
  ; centre X of the plane = 512 + px
  lda px_
  cmp #$8000
  ror
  cmp #$8000
  ror
  cmp #$8000
  ror
  cmp #$8000
  ror
  clc
  adc #512
  sta m7x
  sec
  sbc #128
  sta sx                ; base horizontal offset
  lda camz
  lsr
  lsr
  lsr
  lsr
  sta sy                ; forward position
  ldx buf
  A8
  lda #HORIZON
  sta tab_y,x
  sta tab_h,x
  lda #$FF              ; 127 individual lines
  sta tab_y+3,x
  sta tab_h+3,x
  lda #$91              ; 17 more
  sta tab_y+258,x
  sta tab_h+258,x
  stz tab_y+293,x
  stz tab_h+293,x
  A16
  stz tab_y+1,x
  stz tab_h+1,x
  txa
  clc
  adc #4
  sta tmp               ; write offset
  ldy #0                ; line index 0..143 (n = index + 1)
@line:
  cpy #127
  jne @go
  inc tmp               ; skip the second header byte
@go:
  tyx
  inx
  jsr bend_at
  clc
  adc sx
  and #$1FFF
  ldx tmp
  sta tab_h,x
  tya
  asl
  tax
  lda sy
  sec
  sbc f:depth_tab,x
  and #$03FF
  ldx tmp
  sta tab_y,x
  inc tmp
  inc tmp
  iny
  cpy #LINES
  jne @line
  rts

build_frame:
  .a16
  ; park all sprites below the screen
  ldx #0
@clr:
  lda #$F000
  sta oam,x
  stz oam+2,x
  inx
  inx
  inx
  inx
  cpx #512
  jne @clr
  ldx #0
@hi:
  stz oam+512,x
  inx
  inx
  cpx #32
  jne @hi
  stz oamx
  jsr build_road
  lda state
  cmp #ST_SPLASH
  jne @notsplash
  TEXT s_title, 79, 12, 5
  lda splash
  and #32
  jeq @spl2
  TEXT s_press, 86, 108, 5
@spl2:
  TEXT s_copy, 86, 212, 6
  jsr player_car
  rts
@notsplash:
  lda state
  jne @race
  TEXT s_title, 79, 12, 5
  TEXT s_sub, 72, 24, 0
  lda track
  asl
  tax
  lda f:name_x,x
  sta sx
  lda #42
  sta sy
  lda #$30
  sta attr
  lda f:name_ptrs,x
  tax
  jsr print
  lda car_
  asl
  tax
  lda #110
  sta sx
  lda #54
  sta sy
  lda #$3A
  sta attr
  lda f:car_ptrs,x
  tax
  jsr print
  lda frame
  and #32
  jeq @help
  TEXT s_press, 86, 108, 5
@help:
  TEXT s_arrows, 58, 188, 0
  TEXT s_help1, 62, 200, 6
  TEXT s_help2, 58, 212, 0
  jsr player_car
  rts
@race:
  lda state
  cmp #ST_PAUSE
  jne @hud
  jsr draw_pause
  jmp @cars
@hud:
  jsr hud
  jsr cockpit
  lda state
  cmp #ST_COUNT
  jne @pause
  lda #124
  sta sx
  lda #50
  sta sy
  lda #$3A
  sta attr
  lda timer
  clc
  adc #59
  sta $4204
  A8
  STAI $4206, 60
  A16
  .repeat 8
  nop
  .endrepeat
  lda $4214
  jsr digit
  jmp @cars
@pause:
@finish:
  cmp #ST_FINISH
  jne @go
  lda place
  cmp #1
  jne @lost
  TEXT s_win, 100, 40, 5
  bra @res
@lost:
  TEXT s_finish, 100, 40, 5
@res:
  TEXT s_time, 82, 56, 0
  ldx #ftime
  jsr show_time
  jmp @cars
@go:
  lda mins
  jne @cars
  lda secs
  jne @cars
  TEXT s_go, 118, 50, 6
@cars:
  jsr player_car        ; the player is drawn in front of everyone
  jsr draw_rivals
  jmp draw_props

.macro ROW n_, str, x_, y_
  .local other, put
  lda #$30
  ldx prow
  cpx #n_
  bne other
  lda #$3A
other:
  sta attr
  lda #x_
  sta sx
  lda #y_
  sta sy
  ldx #str
  jsr print
.endmacro

draw_pause:
  .a16
  TEXT s_paused, 111, 24, 6
  ROW 0, s_cont, 96, 44
  ROW 1, s_sound, 72, 58
  lda #142
  sta sx
  ldx #s_mono
  lda optst
  jeq @m
  ldx #s_stereo
@m:
  jsr print
  ROW 2, s_sfx, 72, 72
  lda #156
  sta sx
  lda optsfx
  jsr num2
  ROW 3, s_mus, 72, 86
  lda #156
  sta sx
  lda optmus
  jsr num2
  ROW 4, s_unit, 72, 100
  lda #156
  sta sx
  jsr unit_str
  jsr print
  ROW 5, s_quit, 79, 114
  rts

unit_str:                ; X = "KMH" or "MPH" depending on the chosen unit
  .a16
  ldx #s_kmh
  lda optmph
  beq @k
  ldx #s_mph
@k:
  rts

player_car:
  .a16
  lda camview           ; inside the car and track-only views: no car in sight
  cmp #2
  jcc @show
  lda state
  jeq @show
  cmp #ST_SPLASH
  jeq @show
  rts
@show:
  lda #128
  sta sx
  lda #196
  sta sy
  lda state
  cmp #ST_SPLASH
  jne @notsplash
  lda #166
  sta sy
  lda splash            ; one angle every 16 steps, as when spinning after a crash
  lsr
  lsr
  lsr
  lsr
  and #7
  jne @angle0
  jmp @plain
@notsplash:
  lda state
  jeq @t
  lda pad
  and #B_LEFT
  jeq @r1
  dec sx
  dec sx
@r1:
  lda pad
  and #B_RIGHT
  jeq @r2
  inc sx
  inc sx
@r2:
  lda air               ; jump height: t * (T - t) / 8
  jeq @y
  A8
  sta $4202
  lda airlen
  sec
  sbc air
  sta $4203
  A16
  nop
  nop
  nop
  lda $4216
  lsr
  lsr
  lsr
  sta tmp
  lda sy
  sec
  sbc tmp
  sta sy
  bra @y
@t:
  lda #166
  sta sy
@y:
  lda camview           ; closer view: the car sits lower
  cmp #1
  jne @spun
  lda sy
  clc
  adc #10
  sta sy
@spun:
  lda state
  jeq @plain
  lda spin
  lsr
  lsr
  and #7
  jeq @plain
@angle0:
  ldx #$0000             ; mirrored?
  cmp #5
  jcc @angle
  eor #$FFFF
  clc
  adc #9                 ; 8 - phase
  ldx #$0040
@angle:
  dec a                  ; 0..3
  sta tmp
  lda car_
  asl
  asl
  clc
  adc tmp
  inc a
  sta spwant
  txa
  sta tmp
  lda car_
  asl
  clc
  adc #$32
  ora tmp
  sta attr
  lda #$AC
  sta ctile
  jmp quad32
@plain:
  lda #124
  sta tmp
  lda car_
  asl
  clc
  adc #$32
  sta attr
  jmp car

; inside the car (view 2): revs bar and a steering wheel whose marker follows the steering
cockpit:
  .a16
  lda camview
  cmp #2
  jeq @on
  rts
@on:
  TEXT s_rpm, 96, 176, 6
@w:
  TEXT s_wc, 104, 190, 5
  rts

; ------------------------------------------------------------------ data
m7a_table:
  .byte HORIZON
  .word 256
  .byte $FF
  .incbin "m7a.bin", 0, 254
  .byte $91
  .incbin "m7a.bin", 254, 34
  .byte 0
tm_table:
  .byte HORIZON, $10, 1, $11, 0
sizebits: .byte $02, $08, $20, $80
dsp_init:                 ; register in the low byte, value in the high byte
  .word $206C, $005C, $7F0C, $7F1C, $002C, $003C, $004D, $003D, $002D, $035D
  .word $0100, $0101, $0104, $0005, $7F07                 ; voice 0 engine recording
  .word $5010, $5011, $0214, $0015, $7F17, $0012, $0513  ; voice 1 music (10 kHz)
  .word $3030, $3031, $0034, $0035, $7F37                 ; voice 3 beeps
  .word $4040, $4041, $0044, $FF45, $1A46, $103D     ; voice 4: drums
  .word $0002, $0003, $0032, $0033
  .word $014C, $FFFF
rstart:   .dword 2500, 4700, 6900
rlane:    .word .loword(-768), 0, 768, 0, 0, 0
sky_ptrs:   .word sky0, sky1, sky2
theme_ptrs: .word theme0, theme1, theme2
curve_ptrs: .word curves0, curves1, curves2
jump_ptrs:  .word jumps0, jumps1, jumps2
s_title: .byte "BAJA CHALLENGE",0
s_copy: .byte "COPYRIGHT 2026",0
s_rpm: .byte "RPM",0
s_wc: .byte " (O)  ",0
s_sub: .byte "CORRIDA OFF-ROAD",0
s_arrows: .byte "SETAS: PISTA E CARRO",0
s_press: .byte "APERTE START",0
s_help1: .byte "B: GAS     Y: FREIO",0
s_help2: .byte "A OU R: FREIO DE MAO",0
s_paused: .byte "PAUSA",0
s_cont: .byte "CONTINUAR",0
s_sound: .byte "SOM:",0
s_stereo: .byte "ESTEREO",0
s_mono: .byte "MONO",0
s_sfx: .byte "EFEITOS:",0
s_mus: .byte "MUSICA:",0
s_quit: .byte "MENU PRINCIPAL",0
obst_ptrs: .word obst0, obst1, obst2
s_win: .byte "VITORIA!",0
s_finish: .byte "CHEGADA!",0
s_go: .byte "JA!",0
s_off: .byte "FORA DA PISTA",0
s_air: .byte "NO AR!",0
s_lap:    .byte "VOLTA ",0
s_of3:    .byte "/3",0
s_pos:    .byte "POS ",0
s_of4:    .byte "/4",0
s_kmh:    .byte "KMH",0
s_mph:    .byte "MPH",0
s_unit:   .byte "VELOC.:",0
s_time:   .byte "TEMPO ",0
.include "assets.inc"

.segment "BANK1"
mode7_data: .incbin "mode7.bin"

.segment "HEADER"
  .byte "BAJA CHALLENGE       "   ; 21 characters
  .byte $30, $00, $0C, $00, $01, $33, $00   ; LoROM FastROM, 32 Mbit
  .word $FFFF, $0000
.segment "VECTORS"
  .word irq, irq, irq, nmi, 0, irq          ; native
  .word 0, 0
  .word irq, 0, irq, irq, reset, irq        ; emulation
