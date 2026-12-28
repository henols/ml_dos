; Public KERNAL API conformance program (KERNAL-025).
;
; Calls the jump table with known register and carry input and logs what comes back: A, X, Y,
; P, the stack pointer change over the call (must be 0) and the I/O status byte ($90).
; Self-checks (EXPECT) log their own records and count failures in `fails`. It also hooks the
; RAM vectors $0314-$0333 and counts how often each is entered, and drives the IRQ, NMI and
; BRK paths. The harness (test/api_suite.py) runs it, dumps the log and compares it with the
; record made from the stock 901227-03 ROM. Nothing here depends on the KERNAL being stock.

        .include "../stock/common.inc"
        .export done

; jump table entries not in common.inc
CINT    = $FF81
IOINIT  = $FF84
RESTOR  = $FF8A
VECTOR  = $FF8D
SECOND  = $FF93
TKSA    = $FF96
MEMTOP  = $FF99
MEMBOT  = $FF9C
SCNKEY  = $FF9F
SETTMO  = $FFA2
ACPTR   = $FFA5
CIOUT   = $FFA8
UNTLK   = $FFAB
UNLSN   = $FFAE
LISTEN  = $FFB1
TALK    = $FFB4
SETTIM  = $FFDB
RDTIM   = $FFDE
STOP    = $FFE1
GETIN   = $FFE4
UDTIM   = $FFEA
SCREEN  = $FFED
PLOT    = $FFF0
IOBASE  = $FFF3

LOGP    = $FB           ; log write pointer
SAVEP   = $FD           ; SAVE start address pointer
APILOG  = $5000
MAXREC  = 250
VERIFY  = LOAD          ; LOAD with A=1

        .segment "LOADADDR"
        .word   $0801

        .segment "STUB"
        .word   @next
        .word   10
        .byte   $9E, "2560", 0
@next:  .word   0

        .segment "BSS"
r_a:    .res    1
r_x:    .res    1
r_y:    .res    1
r_p:    .res    1
r_tag:  .res    1
r_aux:  .res    1
sp0:    .res    1
sp1:    .res    1
fails:  .res    1
tmp:    .res    1
tmp2:   .res    1
sa:     .res    1
sx:     .res    1
sy:     .res    1
hcnt:   .res    16
h_a:    .res    16
h_x:    .res    16
h_y:    .res    16
h_p:    .res    16
orig:   .res    32
vbuf:   .res    32
guard:  .res    2

; ---------------------------------------------------------------------------------------
; Macros

; Call a KERNAL entry with A, X, Y as loaded by the caller and carry cy (1 set, 0 clear, -1
; as left); log the result under `tag`.
        .macro  CALLK tag, addr, cy
        sta     r_a
        stx     r_x
        sty     r_y
        lda     #tag
        sta     r_tag
        tsx
        stx     sp0
        ldy     r_y
        ldx     r_x
        lda     r_a
        .if cy = 1
        sec
        .elseif cy = 0
        clc
        .endif
        jsr     addr
        php
        sta     r_a
        stx     r_x
        sty     r_y
        pla
        sta     r_p
        tsx
        stx     sp1
        jsr     logcall
        .endmacro

; Log a check: A must equal `val`.
        .macro  EXPECTA id, val
        ldx     #val
        ldy     #id
        jsr     expect_
        .endmacro

        .macro  EXPECT id, addr, val
        lda     addr
        EXPECTA id, val
        .endmacro

        .macro  LDAXY va, vx, vy
        lda     #va
        ldx     #vx
        ldy     #vy
        .endmacro

        .macro  SETN name, len
        lda     #len
        ldx     #<name
        ldy     #>name
        .endmacro

        .segment "CODE"

; ---------------------------------------------------------------------------------------
start:
        cld
        lda     #<(APILOG + 1)
        sta     LOGP
        lda     #>(APILOG + 1)
        sta     LOGP + 1
        lda     #0
        sta     APILOG
        sta     fails
        sta     r_aux
        ldx     #31
@sv:    lda     $0314,x
        sta     orig,x
        dex
        bpl     @sv

        ; ---- 1. calls that only touch RAM -------------------------------------------------
        LDAXY   3, 8, 5
        CALLK   $01, SETLFS, -1
        EXPECT  $02, $B8, 3
        EXPECT  $03, $BA, 8
        EXPECT  $04, $B9, 5
        SETN    name_seqa, 8
        CALLK   $05, SETNAM, -1
        EXPECT  $06, $B7, 8
        LDAXY   $C0, 0, 0
        CALLK   $07, SETMSG, -1
        EXPECT  $08, $9D, $C0
        lda     #$40
        sta     $90
        LDAXY   0, 0, 0
        CALLK   $09, READST, -1         ; device 8: returns $90
        lda     #$80
        sta     $A2 + 0                 ; (jiffy low byte; rewritten below)
        LDAXY   $85, 0, 0
        CALLK   $0A, SETTMO, -1

        ; memory bounds, screen, cursor, io base
        LDAXY   0, 0, 0
        CALLK   $10, MEMTOP, 1
        stx     tmp
        sty     tmp2
        LDAXY   0, 0, 0
        CALLK   $11, MEMBOT, 1
        ldx     tmp
        ldy     tmp2
        lda     #0
        CALLK   $12, MEMTOP, 0          ; set to the value just read: no change
        LDAXY   0, 0, 0
        CALLK   $13, MEMTOP, 1
        LDAXY   0, 0, 0
        CALLK   $14, SCREEN, -1
        LDAXY   0, 0, 0
        CALLK   $15, IOBASE, -1
        LDAXY   0, 10, 20
        CALLK   $16, PLOT, 0            ; carry clear: set row X, column Y
        LDAXY   0, 0, 0
        CALLK   $17, PLOT, 1            ; carry set: read
        EXPECT  $18, $D6, 10
        EXPECT  $19, $D3, 20
        LDAXY   0, 0, 0
        CALLK   $1A, PLOT, 0

        ; jiffy clock (SETTIM/RDTIM end with CLI: stop the CIA1 timer IRQ so no tick intervenes)
        sei
        lda     #$7F
        sta     $DC0D
        lda     $DC0D
        LDAXY   1, 2, 3
        CALLK   $20, SETTIM, -1
        LDAXY   0, 0, 0
        CALLK   $21, RDTIM, -1
        EXPECT  $22, $A0, 3
        EXPECT  $23, $A1, 2
        EXPECT  $24, $A2, 1
        LDAXY   0, 0, 0
        CALLK   $25, UDTIM, -1
        EXPECT  $26, $A2, 2
        lda     #$81
        sta     $DC0D
        cli

        ; keyboard queue, STOP
        lda     #0
        sta     $C6
        LDAXY   0, 0, 0
        CALLK   $30, GETIN, -1          ; empty queue: A = 0
        lda     #'X'
        sta     $0277
        lda     #1
        sta     $C6
        LDAXY   0, 0, 0
        CALLK   $31, GETIN, -1          ; A = 'X'
        EXPECT  $32, $C6, 0
        LDAXY   0, 0, 0
        CALLK   $33, STOP, -1           ; no STOP key: Z clear
        LDAXY   0, 0, 0
        CALLK   $34, SCNKEY, -1

        ; ---- 2. VECTOR and RESTOR ---------------------------------------------------------
        sei
        ldx     #<vbuf
        ldy     #>vbuf
        lda     #0
        CALLK   $40, VECTOR, 1          ; read $0314-$0333 into vbuf
        cli
        ldx     #31
        lda     #0
        sta     tmp
@vc:    lda     vbuf,x
        cmp     orig,x
        beq     @vo
        inc     tmp
@vo:    dex
        bpl     @vc
        lda     tmp
        EXPECTA $41, 0
        ; build the hook table in vbuf and write it with VECTOR (carry clear)
        ldx     #0
@hb:    lda     hooktab,x
        sta     vbuf,x
        inx
        cpx     #32
        bne     @hb
        lda     #<brkhook
        sta     vbuf + 2
        lda     #>brkhook
        sta     vbuf + 3
        sei
        ldx     #<vbuf
        ldy     #>vbuf
        lda     #0
        CALLK   $42, VECTOR, 0
        cli
        EXPECT  $43, $031B, >hook3      ; OPEN vector now points to our hook
        EXPECT  $44, $031A, <hook3

        ; ---- 3. IRQ through the RAM vector ------------------------------------------------
        lda     #0
        ldx     #79                     ; hcnt, h_a, h_x, h_y, h_p: 5 x 16 bytes
@zc:    sta     hcnt,x
        dex
        bpl     @zc
        lda     $A2
        sta     tmp
        lda     #0
        sta     guard
        sta     guard + 1
@wi:    lda     $A2
        sec
        sbc     tmp
        cmp     #6
        bcs     @wd
        inc     guard
        bne     @wi
        inc     guard + 1
        lda     guard + 1
        cmp     #$40
        bne     @wi
@wd:    sei
        lda     $A2
        sec
        sbc     tmp
        sta     tmp2                    ; jiffies elapsed
        lda     hcnt + 0
        sec
        sbc     tmp2                    ; IRQ hook entries - jiffies: 0 or 1
        cmp     #2
        bcc     @iok
        lda     #$FF
        bne     @ifail
@iok:   lda     #0
@ifail: EXPECTA $50, 0
        lda     tmp2
        cmp     #6
        lda     #0
        rol     a                       ; 1 if elapsed >= 6
        EXPECTA $51, 1
        cli

        lda     #0
        sta     $C6
        LDAXY   0, 0, 0
        CALLK   $67, GETIN, -1          ; through the hooked vector

        ; ---- 4. disk file I/O through all hooked vectors -----------------------------------
        LDAXY   2, 8, 2
        CALLK   $60, SETLFS, -1
        SETN    name_seqa, 8
        CALLK   $61, SETNAM, -1
        lda     #0
        CALLK   $62, OPEN, -1
        ldx     #2
        lda     #0
        CALLK   $63, CHKIN, -1
        ldx     #0
@rd:    stx     tmp
        jsr     CHRIN
        sta     r_a
        stx     r_x
        sty     r_y
        php
        pla
        sta     r_p
        lda     tmp
        clc
        adc     #$70                    ; tags $70-$77
        sta     r_tag
        lda     $90
        sta     r_aux
        tsx
        stx     sp0
        stx     sp1
        jsr     logcall
        ldx     tmp
        inx
        cpx     #8
        bne     @rd
        lda     #0
        CALLK   $64, READST, -1
        lda     #0
        CALLK   $65, CLRCHN, -1
        lda     #2
        CALLK   $66, CLOSE, -1

        ; SAVE, LOAD relocated, VERIFY ok, VERIFY after a change
        LDAXY   1, 8, 1
        CALLK   $80, SETLFS, -1
        SETN    name_out, 3
        CALLK   $81, SETNAM, -1
        lda     #$01
        sta     SAVEP
        lda     #$08
        sta     SAVEP + 1
        lda     #SAVEP
        ldx     #$10
        ldy     #$08
        CALLK   $82, SAVE, -1
        LDAXY   1, 8, 0
        CALLK   $83, SETLFS, -1
        SETN    name_out, 3
        CALLK   $84, SETNAM, -1
        LDAXY   0, 0, $40
        CALLK   $85, LOAD, -1           ; X/Y = $300F
        EXPECT  $86, $4000, $0B
        LDAXY   1, 8, 0
        CALLK   $87, SETLFS, -1
        SETN    name_out, 3
        CALLK   $88, SETNAM, -1
        LDAXY   1, 0, $40
        CALLK   $89, VERIFY, -1         ; equal: ST = 0
        lda     $4003
        eor     #$01
        sta     $4003
        LDAXY   1, 8, 0
        CALLK   $8A, SETLFS, -1
        SETN    name_out, 3
        CALLK   $8B, SETNAM, -1
        LDAXY   1, 0, $40
        CALLK   $8C, VERIFY, -1         ; differs: ST bit 4

        ; command channel by OPEN/CHKOUT/CHKIN
        LDAXY   15, 8, 15
        CALLK   $90, SETLFS, -1
        LDAXY   0, 0, 0
        CALLK   $91, SETNAM, -1
        lda     #0
        CALLK   $92, OPEN, -1
        ldx     #15
        CALLK   $93, CHKOUT, -1
        lda     #'I'
        CALLK   $94, CHROUT, -1
        lda     #$0D
        CALLK   $95, CHROUT, -1
        lda     #0
        CALLK   $96, CLRCHN, -1
        ldx     #15
        CALLK   $97, CHKIN, -1
        ldx     #0
@st:    stx     tmp
        jsr     CHRIN
        sta     r_a
        stx     r_x
        sty     r_y
        php
        pla
        sta     r_p
        lda     tmp
        clc
        adc     #$A0                    ; tags $A0-$A3
        sta     r_tag
        lda     $90
        sta     r_aux
        tsx
        stx     sp0
        stx     sp1
        jsr     logcall
        ldx     tmp
        inx
        cpx     #4
        bne     @st
        lda     #0
        CALLK   $9A, CLRCHN, -1
        lda     #0
        CALLK   $9B, CLALL, -1
        EXPECT  $9C, $98, 0             ; no open files

        ; hook counters: every hooked vector was entered on the way
        lda     #0
        sta     tmp
@hk:    ldx     tmp
        lda     hcnt,x
        sta     r_a
        lda     h_a,x
        sta     r_x
        lda     h_x,x
        sta     r_y
        lda     h_p,x
        sta     r_p
        txa
        clc
        adc     #$B0
        sta     r_tag
        lda     #0
        sta     r_aux
        lda     r_tag
        tsx
        stx     sp0
        stx     sp1
        jsr     logcall
        inc     tmp
        lda     tmp
        cmp     #16
        bne     @hk
        ; slots that must have been entered: OPEN..CLALL ($3-$C), LOAD, SAVE ($E, $F)
        lda     #0
        sta     tmp2
        ldx     #3
@cn:    lda     hcnt,x
        bne     @cy
        inc     tmp2
@cy:    inx
        cpx     #13
        bne     @cn
        lda     hcnt + 14
        bne     @cl
        inc     tmp2
@cl:    lda     hcnt + 15
        bne     @cs
        inc     tmp2
@cs:    lda     tmp2
        EXPECTA $A8, 0                  ; count of hooked vectors never entered

        ; ---- 5. bare IEC calls --------------------------------------------------------------
        LDAXY   8, 0, 0
        CALLK   $C0, LISTEN, -1
        LDAXY   $6F, 0, 0
        CALLK   $C1, SECOND, -1
        LDAXY   'I', 0, 0
        CALLK   $C2, CIOUT, -1
        LDAXY   $0D, 0, 0
        CALLK   $C3, CIOUT, -1
        CALLK   $C4, UNLSN, -1
        LDAXY   8, 0, 0
        CALLK   $C5, TALK, -1
        LDAXY   $6F, 0, 0
        CALLK   $C6, TKSA, -1
        CALLK   $C7, ACPTR, -1
        CALLK   $C8, ACPTR, -1
        CALLK   $C9, ACPTR, -1
        CALLK   $CA, UNTLK, -1
        LDAXY   9, 0, 0                 ; no such device
        CALLK   $CB, LISTEN, -1
        LDAXY   $6F, 0, 0
        CALLK   $CC, SECOND, -1
        CALLK   $CD, UNLSN, -1
        lda     #0
        sta     $90

        ; ---- 6. NMI and BRK through their RAM vectors ---------------------------------------
        lda     #>nmiret
        pha
        lda     #<nmiret
        pha
        php
        lda     #$11
        ldx     #$22
        ldy     #$33
        jmp     ($FFFA)                 ; as the processor takes an NMI
nmiret: sta     sa
        stx     sx
        sty     sy
        lda     hcnt + 2
        EXPECTA $D0, 1
        lda     sa
        EXPECTA $D1, $11
        lda     sx
        EXPECTA $D2, $22
        lda     sy
        EXPECTA $D3, $33

        lda     #$44
        ldx     #$55
        ldy     #$66
        brk
        nop                             ; BRK pushes PC+2
        sta     sa
        stx     sx
        sty     sy
        lda     hcnt + 1
        EXPECTA $D5, 1
        lda     sa
        EXPECTA $D6, $44
        lda     sx
        EXPECTA $D7, $55
        lda     sy
        EXPECTA $D8, $66

        ; ---- 7. restore the default vectors ---------------------------------------------------
        sei
        LDAXY   0, 0, 0
        CALLK   $E0, RESTOR, -1
        cli
        ldx     #31
        lda     #0
        sta     tmp
@rc:    lda     $0314,x
        cmp     orig,x
        beq     @ro
        inc     tmp
@ro:    dex
        bpl     @rc
        lda     tmp
        EXPECTA $E1, 0

        ; ---- 8. internal ROM addresses of the stock KERNAL --------------------------------------
        LDAXY   0, 0, 0
        CALLK   $E2, $E544, -1          ; clear screen
        EXPECT  $E3, $0400, $20
        LDAXY   0, 0, 0
        CALLK   $E4, $E566, -1          ; home
        EXPECT  $E5, $D6, 0
        EXPECT  $E6, $D3, 0
        LDAXY   $41, 0, 0
        CALLK   $E7, $E716, -1          ; print 'A': screen code 1
        EXPECT  $E8, $0400, 1
        LDAXY   0, 0, 0
        CALLK   $E9, $F6ED, -1          ; STOP test routine
        LDAXY   0, 0, 0
        CALLK   $EA, $FD15, -1          ; RESTOR body
        ; a complete IRQ round: the vector routine up to its RTI
        lda     #>irqret
        pha
        lda     #<irqret
        pha
        php
        lda     #$11
        ldx     #$22
        ldy     #$33
        pha
        txa
        pha
        tya
        pha
        jmp     $EA31
irqret: sta     sa
        stx     sx
        sty     sy
        lda     sa
        EXPECTA $EB, $11
        lda     sx
        EXPECTA $EC, $22
        lda     sy
        EXPECTA $ED, $33

        ; ---- 9. initialisation routines -----------------------------------------------------------
        sei
        LDAXY   0, 0, 0
        CALLK   $F0, IOINIT, -1
        cli
        EXPECT  $F1, $DC0E, $01         ; timer A of CIA 1 running
        LDAXY   0, 0, 0
        CALLK   $F2, CINT, -1
        EXPECT  $F3, $0400, $20

        lda     fails
        sta     r_a
        lda     #$FE
        sta     r_tag
        lda     #0
        sta     r_x
        sta     r_y
        sta     r_p
        sta     r_aux
        tsx
        stx     sp0
        stx     sp1
        jsr     logcall
done:   nop
        jmp     done

; ---------------------------------------------------------------------------------------
; Log one record: tag, A, X, Y, P, SP change, ST, aux (8 bytes). Uses r_*, sp0, sp1.
logcall:
        lda     APILOG
        cmp     #MAXREC
        bcc     @room
        rts
@room:  ldy     #0
        lda     r_tag
        sta     (LOGP),y
        iny
        lda     r_a
        sta     (LOGP),y
        iny
        lda     r_x
        sta     (LOGP),y
        iny
        lda     r_y
        sta     (LOGP),y
        iny
        lda     r_p
        sta     (LOGP),y
        iny
        sec
        lda     sp1
        sbc     sp0
        sta     (LOGP),y
        iny
        lda     $90
        sta     (LOGP),y
        iny
        lda     r_aux
        sta     (LOGP),y
        lda     #0
        sta     r_aux
        clc
        lda     LOGP
        adc     #8
        sta     LOGP
        bcc     @n
        inc     LOGP + 1
@n:     inc     APILOG
        rts

; A = actual, X = expected, Y = check id. Logs the pair; counts a mismatch.
expect_:
        sta     r_a
        stx     r_x
        sty     r_tag
        lda     #0
        sta     r_y
        sta     r_p
        sta     sp0
        sta     sp1
        lda     r_a
        cmp     r_x
        beq     @ok
        inc     fails
        lda     #1
        sta     r_p
@ok:    jsr     logcall
        rts

; ---------------------------------------------------------------------------------------
; RAM vector hooks: record the registers on entry, count, then continue at the original
; routine with A, X, Y and all flags as the caller left them.
        .repeat 16, I
        .ident(.sprintf("hook%d", I)):
        sta     h_a + I
        stx     h_x + I
        sty     h_y + I
        php
        pla
        sta     h_p + I
        inc     hcnt + I
        pha
        lda     h_a + I
        plp
        jmp     (orig + 2 * I)
        .endrepeat

; BRK hook: the IRQ entry has pushed A, X, Y; count and return from the interrupt.
brkhook:
        inc     hcnt + 1
        pla
        tay
        pla
        tax
        pla
        rti

hooktab:
        .repeat 16, I
        .word   .ident(.sprintf("hook%d", I))
        .endrepeat

name_seqa:      .byte   $D3, $C5, $D1, $C1, ",S,R"
name_out:       .byte   $CF, $D5, $D4
