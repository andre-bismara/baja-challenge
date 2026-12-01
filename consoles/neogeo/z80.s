; BAJA CHALLENGE - Neo Geo sound program. The 68000 does the sequencing and sends YM2610
; register writes as four commands: $1h $2l (register), $3h $4l (value, port A)
; or $5l (value, port B).
reghi:  equ $f800
reg:    equ $f801
valhi:  equ $f802
idle:   equ $f810

        org $0000
        di
        jp start
        ds $0038 - $
        ei
        reti
        ds $0066 - $
; non maskable interrupt: one command from the 68000
        push af
        push bc
        in a,($00)
        cp 1                    ; the system program wants the sound ROM swapped
        jp z,leave
        cp 3                    ; reset
        jp z,$0000
        ld b,a
        and $0f
        ld c,a
        ld a,b
        and $f0
        cp $10
        jr z,c1
        cp $20
        jr z,c2
        cp $30
        jr z,c3
        cp $40
        jr z,c4
        cp $50
        jr z,c5
done:   pop bc
        pop af
        retn
c1:     ld a,c
        rlca
        rlca
        rlca
        rlca
        ld (reghi),a
        jr done
c2:     ld a,(reghi)
        or c
        ld (reg),a
        jr done
c3:     ld a,c
        rlca
        rlca
        rlca
        rlca
        ld (valhi),a
        jr done
c4:     ld a,(reg)
        out ($04),a
        call wait
        ld a,(valhi)
        or c
        out ($05),a
        call wait
        jr done
c5:     ld a,(reg)
        out ($06),a
        call wait
        ld a,(valhi)
        or c
        out ($07),a
        call wait
        jr done
wait:   ld b,6
w1:     djnz w1
        ret
leave:  out ($18),a             ; no more interrupts, wait in RAM
        ld a,$c3
        ld (idle),a
        ld hl,idle
        ld (idle+1),hl
        ld a,1
        out ($0c),a
        jp idle
start:  im 1
        ld sp,$fffc
        out ($18),a
        ld a,0
        out ($0c),a
        out ($08),a             ; commands on
spin:   jr spin
