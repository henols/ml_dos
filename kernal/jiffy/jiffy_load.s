; =============================================================================
; jiffy_load.s - JiffyDOS fast LOAD body loop: JT_GATE (KERNAL-016)
;
; ORIGIN: kernal.asm L2215-2250 @66fa51d (references/dolffydos, MIT, Adam Wallner)
; =============================================================================
        .include "jiffy_cal.inc"
        .include "jiffy_vars.inc"
        .include "stock_syms.inc"

        .import JD_BANKSET, JT_RX
        .export JT_GATE, JT_GSTK

; -----------------------------------------------------------------------------
; JT_GATE - fast LOAD body (entered instead of the stock body at ld40)
; CONTRACT
;   Entry:    LOAD body entry (stock `jmp ld40` equivalent); EAL/EAH = load pointer, STATUS
;             clear, device TALKing with SA set up.
;   Reads:    JFLAG bit 7, VERCK, JT_TERM.
;   Writes:   memory at (EAL),0 ascending, EAL/EAH, STATUS bit 6 on EOI, JV/JC/JEDGE/JPARK.
;   Exit:     not jiffy or VERIFY -> JT_GSTK (stock ld40). Jiffy LOAD -> ld_done
;             (stock `jsr untlk / jsr clsei` path) with IRQs re-enabled (cli).
;   Clobbers: A, X, Y.
; -----------------------------------------------------------------------------
        .segment "JIFFY_LOAD"
; JT_GATE / JTIGHT body loop - JiffyDOS fast LOAD data-body receiver ($f005).
; Entered from $EECA (LOAD body entry) instead of jmp $f4f3. For a jiffy LOAD it
; runs the whole data body through the shared tight core JT_RX (one clean sync
; point per byte), storing inline and re-arming immediately so the drive never
; free-runs a resume byte. Non-jiffy or VERIFY fall back to the stock body.
; Contract from JT_RX: A = byte, JT_TERM ($0334) = terminal P (V=CLK-in b6, N=DATA-in b7).
; EOI = CLK-in high & DATA-in low.
JT_GATE:
        lda JFLAG
        bpl JT_GSTK          ; bit7 clear -> not jiffy -> stock serial/parallel body
        lda VERCK
        bne JT_GSTK          ; VERIFY -> stock body (compare path)
        sei
        ldy #$00             ; Y=0 store index (kept 0 throughout)
        jsr JD_BANKSET       ; DDRA out + capture VIC bank + park (DATA asserted, bank preserved)
JT_BL:
        jsr JT_RX            ; receive one byte (cycle-critical core)
        sta (EAL),y          ; store byte to load pointer
        inc EAL
        bne JT_NC
        inc EAH
JT_NC:
        bit JT_TERM          ; V=CLK-in, N=DATA-in (sampled right after read3)
        bvc JT_BL            ; CLK-in low = more data -> next byte
        bmi JT_BL            ; DATA-in high = more data -> next byte
        lda STATUS
        ora #$40             ; CLK-in high & DATA-in low = EOI -> STATUS bit6
        sta STATUS
        cli
        jmp ld_done          ; stock LOAD done path (UNTLK / wrap-up)
JT_GSTK:
        jmp ld40             ; original stock LOAD body (ST-clear + serial/parallel)
