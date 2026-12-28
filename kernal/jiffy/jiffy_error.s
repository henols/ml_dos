; =============================================================================
; jiffy_error.s - common error recovery of the JIFFY paths: JE_RECOVER (KERNAL-024)
;
; New code (no DolffyDOS counterpart), so tools/jiffy_compare.py does not compare it.
; Every bounded wait of the fast paths ends here, so a failed transfer always leaves the same
; state: bus idle, standard protocol, nothing pending, an ST code that tells read from write.
; See docs/ERROR_RECOVERY.md.
; =============================================================================
        .include "jiffy_cal.inc"
        .include "jiffy_vars.inc"
        .include "stock_syms.inc"

        .export JE_RECOVER

C3P0   = $94     ; stock: bit 7 = a byte is buffered in BSOUR (CIOUT), not yet sent

; -----------------------------------------------------------------------------
; JE_RECOVER - end a failed fast transfer
; CONTRACT
;   Entry:    jmp (not jsr) from a JIFFY path, I flag set, A = ST bit to set: 1 = write timeout,
;             2 = read timeout. The caller has already dropped any return address of its own,
;             so the final rts of csberr returns to the KERNAL caller (ACPTR's or CIOUT's).
;   Writes:   C3P0 bit 7 and R2D2 cleared: the byte that failed is never sent again by itself.
;             The retry decision belongs to the application, which knows its own checkpoint.
;   Exit:     jmp csberr: ST |= A, cli, carry clear, then dlabye releases ATN, CLK and DATA, and
;             (JIFFY_DETECT) JD_RELEASE clears JFLAG bit 7. The next byte is standard speed until
;             a new TALK/LISTEN is acknowledged by a JiffyDOS drive again: there is never a
;             switch of protocol inside a byte or a transfer.
;   Clobbers: A (and X, Y as csberr does).
; -----------------------------------------------------------------------------
        .segment "JIFFY_ERR"
JE_RECOVER:
        pha
        lda C3P0
        and #$7f
        sta C3P0
        lda #$00
        sta R2D2
        pla
        jmp csberr
