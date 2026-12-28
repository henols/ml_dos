; =============================================================================
; jiffy_sendgate.s - entry of the fast byte send: JS_ENTRY (KERNAL-021)
;
; New code (no DolffyDOS counterpart), so tools/jiffy_compare.py does not compare it. It sits in
; front of the ported JS_GATE and adds the one thing the upstream send path lacks: a time limit
; on "the drive is busy" (upstream JS_WAIT spins forever when DATA-in stays asserted).
; =============================================================================
        .include "jiffy_cal.inc"
        .include "jiffy_vars.inc"
        .ifndef JIFFY_SEND
        .include "stock_syms.inc"
        .endif
        .import JE_RECOVER


; -----------------------------------------------------------------------------
; JS_ENTRY - spliced in at stock $ED41 (after isour's sei) in place of `jsr datahi`
; CONTRACT
;   Entry:    jmp from isour, I flag set, BSOUR = byte, R2D2 = EOI flag, Y = caller's Y.
;   Reads:    JFLAG bit 7, D2PRA bit 3 (ATN out) and bit 7 (DATA in).
;   Writes:   JS_S1, JS_S2 (scratch; JS_PREP overwrites them before they matter).
;   Exit:     not armed, or ATN asserted (command byte): jmp JS_GATE, which sends the byte on
;             the stock engine. Armed, ATN released: waits for the drive to release DATA
;             (about 1 s at most), then jmp JS_GATE, which fast-sends. If DATA is still
;             asserted after that, jmp JE_RECOVER: ST = 1 (write timeout), lines released, IRQs
;             enabled, pending byte dropped, JFLAG bit 7 cleared (KERNAL-024).
;   Preserves X, Y. Clobbers A.
; -----------------------------------------------------------------------------
        .segment "JIFFY_ENTRY"
JS_ENTRY:
        lda JFLAG
        bmi JS_ARMED
JS_TOGATE:
        jmp JS_GATE
JS_ARMED:
        lda D2PRA
        and #$08             ; ATN-out asserted? command phase -> stock bytes
        bne JS_TOGATE
        lda #$00
        sta JS_S2            ; low counter
        lda #$ff
        sta JS_S1            ; high counter: 255 * 256 * 15 cycles ~ 1 s
JS_WT:
        lda D2PRA
        bpl JS_BUSY          ; DATA-in (bit 7) low = drive busy
        jmp JS_GATE
JS_BUSY:
        dec JS_S2
        bne JS_WT
        dec JS_S1
        bne JS_WT
        lda #$01             ; ST = 1 write timeout
        jmp JE_RECOVER       ; KERNAL-024: release the bus, drop the pending byte
