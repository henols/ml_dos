; =============================================================================
; jiffy_load.s - JiffyDOS fast LOAD body loop: JT_GATE (KERNAL-016)
;
; ORIGIN: kernal.asm L2215-2250 @66fa51d (references/dolffydos, MIT, Adam Wallner)
; =============================================================================
        .include "jiffy_cal.inc"
        .include "jiffy_vars.inc"
        .include "stock_syms.inc"

        .import JD_BANKSET, JT_RX
        .export JT_GATE, JT_GSTK, JT_LOD, JT_HDR2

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
        jsr JL_WAIT          ; bounded wait for the drive's ready edge, then JT_RX (cycle-critical core)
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

; -----------------------------------------------------------------------------
; JT_LOD - LOAD body entry from the load.s splice (KERNAL-022)
; PORT: not in upstream (DD splices at $EECA after the `jsr loding`; the stock KERNAL has no free
;       bytes there, so load.s replaces `jsr loding` with `jmp JT_LOD` in the same 3 bytes).
; CONTRACT
;   Entry:    jmp from load.s ld30; same state as the stock `jsr loding`.
;   Exit:     `jsr loding` (prints LOADING when in direct mode), then JT_GATE.
;   Clobbers: as loding and JT_GATE.
; -----------------------------------------------------------------------------
        .segment "JIFFY_STUB"
JT_LOD:
        jsr loding
        lda STATUS
        and #$40
        bne JT_STK2          ; EOI already seen in the header: no body, let the stock loop end it
        jmp JT_GATE

; -----------------------------------------------------------------------------
; JT_HDR2 - read the load address high byte; FILE NOT FOUND when no drive talked (KERNAL-022)
; PORT: not in upstream. A missing file leaves the talker idle with every bus line released. The
;       stock ACPTR times out on that (ST $42, FILE NOT FOUND). The fast receive has no timed
;       window to tell it from data: it decodes the idle bus as $FF with a "more" terminal, so a
;       missing file would read as load address $FFFF and then load $FF bytes without end.
;       A load address of $FFFF is not a usable PRG, so it is taken as "no file".
; CONTRACT
;   Entry:    jsr from load.s (replaces the second `jsr acptr`); EAL holds the low byte; X = old SA
;             (preserved).
;   Exit:     normal: rts with A = high byte (C and flags as acptr). EAL=EAH=$FF on a JiffyDOS
;             device: return address dropped, bus released with ST = $42 (csberr) and control
;             passes to ld90 (FILE NOT FOUND).
;   Clobbers: A (as acptr).
; -----------------------------------------------------------------------------
JT_HDR2:
        lda STATUS
        and #$40
        beq JH_FAST
        pla
        pla                  ; EOI on the first header byte: a one-byte file, no load address.
        lda #$00             ; Nothing follows, so end the load here (ST keeps EOI, EAH = 0)
        sta EAH              ; instead of reading an idle bus as data.
        jmp ld_done
JH_FAST:
        jsr acptr
        bit JFLAG
        bpl JH_OK            ; stock drive: acptr already timed out the stock way
        cmp #$ff
        bne JH_OK
        pha
        lda EAL
        cmp #$ff
        bne JH_POP
        pla
        pla
        pla                  ; drop the return into nload
        lda #$42             ; EOI + read timeout, as the stock ACPTR leaves for a missing file
        jsr csberr           ; release the bus, forget the JiffyDOS capability
        jmp ld90
JH_POP:
        pla
JH_OK:
        rts

; JT_STK2 - drop the fast mode so the stock loop and ACPTR run the rest (KERNAL-022)
; PORT: not in upstream. After an EOI in the header (empty file) the drive has nothing more to send;
;       the stock loop ends the load exactly as stock does, where the fast receive would decode the
;       idle bus as $FF bytes.
; Clobbers: A.
JT_STK2:
        lda JFLAG
        and #$7f
        sta JFLAG
        jmp ld40

; -----------------------------------------------------------------------------
; JL_WAIT - bounded wait for the drive's ready edge, then JT_RX (KERNAL-022)
; PORT: not in upstream. JT_RX waits forever with IRQs masked. Same bounded wait as JR_WAIT, done
;       outside the timed window so JT_RX stays byte-identical to upstream.
; CONTRACT
;   Entry:    jsr from JT_BL; I flag set; EAL/EAH = next byte to store.
;   Reads:    D2PRA bit 6 (CLK in high = drive ready).
;   Writes:   JT_TERM (outer counter, overwritten by JT_RX).
;   Exit:     ready -> jmp JT_RX (returns to JT_BL). Timeout (about 0.7 s) -> return address
;             dropped, IRQs re-enabled and control passes to the stock body (ld40) at the same
;             load pointer: it polls STOP, handles the timeout bit and retries, so a stalled
;             drive can be stopped and ld40's ACPTR reports ST as stock does.
;   Clobbers: A, X.
; -----------------------------------------------------------------------------
JL_WAIT:
        ldx #$00
        stx JT_TERM
JL_WL:
        bit D2PRA
        bvs JL_GO            ; CLK in high -> drive ready
        dex
        bne JL_WL
        dec JT_TERM
        bne JL_WL
        pla
        pla                  ; drop the return into JT_BL
        cli
        jmp ld40             ; stock body continues from EAL/EAH with STOP and timeout handling
JL_GO:
        jmp JT_RX
