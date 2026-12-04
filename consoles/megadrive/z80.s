; BAJA CHALLENGE - Z80 sound driver: plays the recorded music and the recorded engine
; on the YM2612 DAC at about 6660 Hz (one sample per Timer A overflow).
; The music is read straight from the cartridge through the 32 KB bank window;
; the engine loop (4096 samples) is kept in Z80 RAM and read at a variable speed.
; Both are stored around the middle value 64, so adding them gives 8-bit audio.

YMA:      equ 0x4000          ; YM2612 address / status
YMD:      equ 0x4001          ; YM2612 data
BANK:     equ 0x6000          ; bank register (9 writes, lowest bit first)

; variables written by the 68000
FLAGS:    equ 0x0E00          ; bit 0: music on, bit 1: engine on
STEPL:    equ 0x0E01          ; engine speed, fraction (1/256)
STEPH:    equ 0x0E02          ; engine speed, whole samples
SBANK:    equ 0x0E03          ; first bank of the song
EBANK:    equ 0x0E04          ; last bank of the song
ENDL:     equ 0x0E05          ; end address inside the last bank
ENDH:     equ 0x0E06
RESTART:  equ 0x0E07          ; 1 = start the song from the beginning
BUSY:     equ 0x0E09          ; 1 while the Z80 is between a YM2612 address and its data
CRASH:    equ 0x0E08          ; crash thud: FM pan bits (0x80 L, 0x40 R, 0xC0 both)
MUSTAB:   equ 0x0C00          ; volume tables (page aligned), written by the 68000
ENGTAB:   equ 0x0D00

          org 0
          di
          ld sp, 0x0F80
          exx                 ; engine position (second register set)
          ld hl, 0x1000
          ld c, 0
          exx
          ld a, 0x24          ; Timer A = 1016 -> 53267 / 8 = 6658 Hz
          ld e, 254
          call ym
          ld a, 0x25
          ld e, 0
          call ym
          ld a, 0x2B          ; DAC on
          ld e, 0x80
          call ym
          ld a, 0x27          ; run Timer A
          ld e, 0x15
          call ym

          ld hl, voice        ; FM channel 1: a low, noisy thud for crashes
          ld b, 30
setup:    ld a, (hl)
          inc hl
          ld e, (hl)
          inc hl
          call ym
          djnz setup

; The loop must fit in one timer period (538 Z80 cycles), so the YM2612 writes are
; done in line, with the sound calculations between them giving the chip its time.
main:     ld a, (YMA)         ; wait for the timer
          rrca
          jr nc, main
          ld a, 1
          ld (BUSY), a
          ld a, 0x2A          ; play the sample prepared last time
          ld (YMA), a
          ld a, (outv)
          ld (YMD), a
          xor a
          ld (BUSY), a

          ld a, (RESTART)
          or a
          jr z, music
          xor a
          ld (RESTART), a
          ld a, (SBANK)
          ld (curbank), a
          call setbank
          ld hl, 0x8000
          ld (mptr), hl

music:    ld b, 64            ; silence
          ld a, (FLAGS)
          bit 0, a
          jr z, engine
          ld hl, (mptr)
          ld e, (hl)
          ld d, 0x0C          ; music volume table
          ld a, (de)
          ld b, a
          inc hl
          ld a, h
          or l
          jr nz, inbank
          ld a, (curbank)     ; next bank
          inc a
          ld (curbank), a
          call setbank
          ld hl, 0x8000
inbank:   ld (mptr), hl
          ld a, (curbank)     ; end of the song?
          ld c, a
          ld a, (EBANK)
          cp c
          jr nz, engine
          ld de, (ENDL)
          or a
          sbc hl, de
          jr nz, engine
          ld a, 1             ; loop it
          ld (RESTART), a

engine:   ld a, 1
          ld (BUSY), a
          ld a, 0x27          ; clear the timer flag (keep Timer A running)
          ld (YMA), a
          nop
          nop
          ld a, 0x15
          ld (YMD), a
          xor a
          ld (BUSY), a
          ld c, 64            ; silence
          ld a, (FLAGS)
          bit 1, a
          jr z, mix
          ; engine, kept in the second register set: C = position fraction,
          ; HL = address inside the loop at 0x1000-0x1FFF
          exx
          ld de, (STEPL)      ; D = whole samples, E = fraction
          ld a, c
          add a, e
          ld c, a
          ld a, l
          adc a, d
          ld l, a
          ld a, h
          adc a, 0
          and 0x0F            ; wrap inside the 4096 byte loop
          or 0x10
          ld h, a
          ld e, (hl)
          ld d, 0x0D          ; engine volume table
          ld a, (de)
          exx
          ld c, a

mix:      ld a, b
          add a, c
          ld (outv), a
          ld a, (CRASH)
          or a
          jp z, main
          ld c, a             ; strike the thud on the requested side
          xor a
          ld (CRASH), a
          ld a, 0xB4
          ld e, c
          call ym
          ld a, 0x28
          ld e, 0x00
          call ym
          ld a, 0x28
          ld e, 0xF0
          call ym
          jp main

; register, value pairs: all operators of channel 1
voice:    db 0xB0,0x3F, 0xA4,0x0A, 0xA0,0x69
          db 0x30,0x01, 0x34,0x0F, 0x38,0x07, 0x3C,0x00
          db 0x40,0x10, 0x44,0x14, 0x48,0x18, 0x4C,0x02
          db 0x50,0x1F, 0x54,0x1F, 0x58,0x1F, 0x5C,0x1F
          db 0x60,0x0C, 0x64,0x0C, 0x68,0x0C, 0x6C,0x0E
          db 0x70,0x00, 0x74,0x00, 0x78,0x00, 0x7C,0x00
          db 0x80,0xF8, 0x84,0xF8, 0x88,0xF8, 0x8C,0xF8
          db 0x22,0x00, 0xB4,0xC0

; write register A = E to the YM2612
ym:       ld d, a
          ld a, 1
          ld (BUSY), a
ym1:      ld a, (YMA)
          rla
          jr c, ym1
          ld a, d
          ld (YMA), a
ym2:      ld a, (YMA)
          rla
          jr c, ym2
          ld a, e
          ld (YMD), a
          xor a
          ld (BUSY), a
          ret

; select ROM bank A (keeps BC)
setbank:  ld e, 9
sb1:      ld (BANK), a
          srl a
          dec e
          jr nz, sb1
          ret

outv:     db 128
curbank:  db 0
mptr:     dw 0x8000
