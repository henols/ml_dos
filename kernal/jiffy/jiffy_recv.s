; =============================================================================
; jiffy_recv.s - JiffyDOS fast receive: JD_BANKSET, JDISP, JR_ONE, JR_MORE, JT_RX (KERNAL-016)
;
; ORIGIN: kernal.asm L4158-4172 (JD_BANKSET), L4285-4365 (JDISP..JT_RX) @66fa51d
;         (references/dolffydos, MIT, Adam Wallner)
; =============================================================================
        .include "jiffy_cal.inc"
        .include "jiffy_vars.inc"
        .include "stock_syms.inc"

        .export JD_BANKSET, JDISP, JR_ONE, JR_MORE, JT_RX, JD_ACPSTOCK
        .export JT_WC, JT_RG
        .export JR_WAIT
        .import JE_RECOVER

; -----------------------------------------------------------------------------
; JD_BANKSET - receive setup, once per transfer
; CONTRACT
;   Entry:    none (callers: JT_GATE, JR_ONE).
;   Reads:    D2PRA bits 0-1 (VIC bank).
;   Writes:   D2DDRA = $3F; JV, JC, JEDGE, JPARK; D2PRA = JPARK (DATA asserted, bank kept).
;   Exit:     rts. A clobbered.
; -----------------------------------------------------------------------------
        .segment "JIFFY_JDBANK"
JD_BANKSET:                  ; receive: DDRA out + capture bank + park (DATA asserted)
        lda #$3f
        sta D2DDRA           ; DDRA: ATN/CLK/DATA-out outputs
        lda D2PRA
        and #$03
        sta JV               ; capture caller's VIC bank (bits 0-1) BEFORE we touch the bus
        eor #$03
        sta JC               ; decode correction = $03 ^ JV
        lda JV
        ora #$c4
        sta JEDGE            ; $c4|JV : sync edge (DATA released)
        ora #$20
        sta JPARK            ; $e4|JV : park / ACK (DATA asserted) = JEDGE | $20
        sta D2PRA            ; initial park: assert DATA, VIC bank preserved
        rts

; -----------------------------------------------------------------------------
; JDISP / JR_ONE / JR_MORE / JT_RX
; JDISP CONTRACT
;   Entry:    jmp from stock acptr after `sei / lda #0 / sta count` (splice at $EE18).
;   Reads:    JFLAG bit 7.
;   Exit:     JFLAG bit 7 set -> JR_ONE; else JD_ACPSTOCK (the stock acptr body).
; JR_ONE CONTRACT
;   Entry:    from JDISP; X = caller's X (LOAD relocate flag, preserved).
;   Writes:   STATUS bit 6 on EOI; JV/JC/JEDGE/JPARK (JD_BANKSET); JRX.
;   Exit:     rts with A = byte, carry clear, IRQs enabled (cli), as stock acptr.
; JT_RX CONTRACT
;   Entry:    DDRA set, DATA asserted (JD_BANKSET ran), I flag set.
;   Reads:    D2PRA x5, JEDGE, JPARK, JC, VIC_RASTER, VIC_CTRL1.
;   Writes:   D2PRA (edge release, ACK); JT_TERM (terminal bus state).
;   Exit:     rts, A = byte, JT_TERM = P after the terminal sample (V = CLK in, N = DATA in).
;             X clobbered (stability loop variant), Y preserved.
;   Timing:   edge -> read0..read3 -> terminal -> ACK is contiguous, no jsr/branch in it.
; -----------------------------------------------------------------------------
        .segment "JIFFY_RECV"
; Timing markers: zero-byte labels read by tools/jiffy_timing.py (budgets in tools/jiffy-timing.txt).
        .export JT_MK_T0, JT_MK_RD0, JT_MK_RD1, JT_MK_RD2, JT_MK_RD3, JT_MK_TERM, JT_MK_ACK
; JiffyDOS fast RECEIVE - shared tight core (JT_RX) + ACPTR single-byte wrapper.
;
; JT_RX receives ONE byte with the cycle-critical edge->4 reads->terminal->ack
; sequence kept contiguous (no jsr/branch inside the read window). Read offsets
; target the real-drive cadence (~+4/+14/+25/+36 after the DATA-release edge); the
; terminal bus state is sampled right after read3 and the DATA ack is re-asserted
; immediately, so the drive re-parks before it can free-run the next byte. Decode
; is inline, clean-room: seed A=K=$07 (CIA2 bank/RS232 low bits), eor in each read,
; eor #$07 cancels K between lsr/lsr shifts - no decode table, no RAM scratch.
; Returns: A = byte; JT_TERM = terminal P (V=CLK-in b6, N=DATA-in b7). Callers:
; JT_BL (LOAD body, $f005) and JR_ONE (ACPTR single byte, e.g. the load address);
; the caller must have DDRA set and DATA asserted before jsr JT_RX.
JDISP:                          ; ACPTR fork ($ee18 jmp JDISP)
        lda JFLAG
        bmi JR_ONE           ; bit7 set -> JiffyDOS device -> fast single-byte receive
; PORT: upstream `jmp $f841` (DolphinDOS parallel/serial ACPTR fork, not imported) became a
;       same-size jump to JD_ACPSTOCK, which runs the stock acptr body.
        jmp JD_ACPSTOCK      ; else stock acptr
JR_ONE:
        jsr JD_BANKSET       ; DDRA out + capture VIC bank + park (DATA asserted, bank preserved)
        stx JRX              ; preserve caller's X across JT_RX if a looped stability variant uses X
        jsr JR_WAIT          ; PORT: upstream `jsr JT_RX`; JR_WAIT bounds the first-edge wait, then jmp JT_RX.
                             ; The stock LOAD carries the ,1/relocate flag in X across
        bit JT_TERM          ; the two load-address ACPTRs ($f4d5/$f4e0 -> $f4e5 txa/bne); losing it
        bvc JR_MORE          ; mis-relocates LOAD"$"/LOAD"name" (no ,1) into the file's own address.
        bmi JR_MORE          ; (A = byte survives `bit`; DATA-in high / CLK-in low = more, not EOI)
        pha                  ; EOI: set ST bit6 without losing the byte in A
        lda STATUS
        ora #$40
        sta STATUS
        pla
JR_MORE:
        cli                  ; stock acptr contract: every ACPTR returns with IRQs enabled (serial4.0.s)
        ldx JRX              ; restore caller's X (the relocate flag)
        clc
        rts
JT_RX:
JT_WC:
        bit D2PRA
        bvc JT_WC            ; spin until drive parked & ready (CLK-in high)
.if JT_USESTAB
.if JT_STAB = 1
        bit D2PRA
        bvc JT_WC            ; one confirm read filters the NTSC false-high transient
.else
        ldx #JT_STAB
JT_WC2:
        bit D2PRA
        bvc JT_WC            ; CLK dropped -> burst transient, restart
        dex
        bne JT_WC2
.endif
.endif
.if JT_BLANK
        lda VIC_CTRL1
        and #$ef
        sta VIC_CTRL1        ; BRING-UP SCAFFOLD: blank screen (debug only)
.else
        .export JT_RG, JT_RG_END
        sec                  ; raster guard (screen ON): keep the read window off VIC badlines
JT_RG:
        lda VIC_RASTER       ; current raster line
        sbc VIC_CTRL1        ; phase = (raster - YSCROLL); carry stays set across the spin
        and #$07
        cmp #$07
        bcs JT_RG            ; spin while phase==7 (a badline starts next line) -> issue edge clear of it
JT_RG_END:
.endif
        lda JEDGE            ; $c4|JV : release DATA = SYNC EDGE, VIC bank preserved (abs-load +2cyc
JT_MK_T0:
        sta D2PRA            ;          absorbed: drive locks to the edge, reads follow it)
        lda #$07             ; seed A = K (CIA2 bank/RS232 low bits)
        .repeat JT_R0
        nop                  ; edge -> read0 alignment (tunable)
        .endrepeat
JT_MK_RD0:
        eor D2PRA            ; read0: A = pair0 in b6,7
        lsr
        lsr
        .repeat JT_R1
        nop
        .endrepeat
JT_MK_RD1:
        eor D2PRA            ; read1
        lsr
        lsr
        eor #$07
        .repeat JT_R2
        nop
        .endrepeat
JT_MK_RD2:
        eor D2PRA            ; read2
        lsr
        lsr
        eor #$07
        .repeat JT_R3
        nop
        .endrepeat
JT_MK_RD3:
        eor D2PRA            ; read3 -> A = full byte
        pha
        .repeat JT_TG
        nop
        .endrepeat
        lda JPARK            ; $e4|JV : ACK value, bank preserved (abs-load +2cyc paid back by JT_TG=0
JT_MK_TERM:
        bit D2PRA            ;          so the terminal sample keeps its read3->bit timing)
JT_MK_ACK:
        sta D2PRA            ; re-assert DATA = ACK -> drive re-parks at FFB8
        php
        pla
        sta JT_TERM          ; stash terminal P (b6=CLK-in, b7=DATA-in)
        pla                  ; A = received byte
        eor JC               ; cancel the bank's constant offset in b0,b1 (JC=$03^JV; 0 on bank0)
        rts

; -----------------------------------------------------------------------------
; JD_ACPSTOCK - stock exit of JDISP (ported replacement for the DolphinDOS ACPTR fork)
; CONTRACT
;   Entry:    jmp from JDISP, state as at the splice $EE18 (sei done, COUNT = 0).
;   Exit:     does the `jsr clkhi` the splice replaced, then continues stock acptr at acp00a.
; -----------------------------------------------------------------------------
        .segment "JIFFY_STUB"
JD_ACPSTOCK:
        jsr clkhi
        jmp acp00a

; -----------------------------------------------------------------------------
; JR_WAIT - bounded wait for the drive's ready edge, then JT_RX (KERNAL-020)
; PORT: not in upstream. JT_WC waits forever with IRQs masked; stock acptr reports a read
;       timeout instead. The wait is done here, outside the timed window, so JT_RX stays
;       byte-identical to upstream.
; CONTRACT
;   Entry:    jsr from JR_ONE after JD_BANKSET and `stx JRX`; I flag set.
;   Reads:    D2PRA bit 6 (CLK in high = drive ready), JRX.
;   Writes:   JT_TERM (outer counter, overwritten by JT_RX).
;   Exit:     ready -> jmp JT_RX (returns to JR_ONE). Timeout (about 0.7 s) -> X restored,
;             return address dropped, STATUS bit 1 set and the bus released through stock
;             JE_RECOVER/csberr (cli, carry clear, dlabye's JD_RELEASE from main clears JFLAG bit 7), returning to ACPTR's caller.
;   Clobbers: A, X (X restored on timeout; JT_RX clobbers it otherwise, JR_MORE restores it).
; -----------------------------------------------------------------------------
JR_WAIT:
        ldx #$00
        stx JT_TERM
JR_WL:
        bit D2PRA
        bvs JR_WGO           ; CLK in high -> drive ready
        dex
        bne JR_WL
        dec JT_TERM
        bne JR_WL
        ldx JRX
        pla
        pla                  ; drop the return into JR_ONE
        lda #$02             ; ST = 2 read timeout
        jmp JE_RECOVER       ; KERNAL-024: common recovery, ends in csberr
JR_WGO:
        jmp JT_RX
