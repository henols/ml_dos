; =============================================================================
; jiffy_detect.s - JiffyDOS in-band drive detection probe (KERNAL-016)
;
; ORIGIN: kernal.asm L3891-3946 @66fa51d (references/dolffydos, MIT, Adam Wallner)
; ROM:    not linked into the ROM image yet (0 free bytes, JIFFYROM is zero size);
;         assembled by `make jiffy-port` at the upstream DolffyDOS addresses for comparison.
; =============================================================================
        .include "jiffy_cal.inc"
        .include "jiffy_vars.inc"
        .include "stock_syms.inc"

        .export JD_LOOPCHK, JD_CAP, JD_RELEASE

        .segment "JIFFY_DETECT"

; -----------------------------------------------------------------------------
; JD_LOOPCHK - spliced in at the end of the stock bit loop (stock $ED8E: dec count / bne isr01)
; CONTRACT
;   Entry:    jmp from isour bit loop after the bit was clocked out; X = caller's X (SA/reloc
;             flag for LOAD), I flag set (isour did sei), A free.
;   Reads:    COUNT, D2PRA bit 3 (ATN out), PRTY (command byte captured by JD_CAP).
;   Writes:   COUNT (decremented, as the replaced stock `dec count`).
;   Exit:     JD_CONT   -> isr01 (next bit);  JD_TOACK -> isour_ack (post-byte ACK).
;   Clobbers: A (X and Y preserved, see JD_DOPROBE).
;   Timing:   only the last-bit iteration of a TALK/LISTEN command byte adds time (the probe).
; -----------------------------------------------------------------------------
; JD_LOOPCHK - JiffyDOS in-band detection probe (spliced from $ed8e)
; Fires only when about to clock the LAST (8th) command bit ($a5==1) with ATN
; asserted. At that instant bit 7's edge ($ed84-$ed8b) left the bus in {DATA OUT
; released, CLK OUT held} - the open-roms JiffyDOS probe precondition. We watch
; DATA IN: a JiffyDOS drive pulls it low within ~400us; a stock drive stays
; passive (its byte-ack comes only after bit 8), so the window discriminates the
; two. On a hit set $9e bit7 and wait for the drive to release DATA before
; clocking the last bit (else the loop-top $ed6e bcc mis-reads it as EOI).
; Touches $dd00 (read), $9e, $9b; X is saved+restored (the stock LOAD relies on it
; to carry the SA/reloc flag across TALK). Never writes $dc0c/$dd01/$dd03.
JD_LOOPCHK:
        dec COUNT            ; (moved from $ed8e) bit counter 8..0
        beq JD_TOACK         ; ==0: all 8 bits sent -> post-byte ACK
        lda COUNT
        cmp #$01             ; about to clock the LAST bit?
        bne JD_CONT          ; no -> ordinary loop iteration
        lda D2PRA
        and #$08             ; ATN OUT (bit3) asserted? -> command byte
        beq JD_CONT          ; released -> CIOUT data byte, do not probe
        lda PRTY             ; captured command byte (from JD_CAP at $ed5f)
        and #$60
        cmp #$40             ; TALK ($40, bit6 set/bit5 clear) -> fast LOAD detect
        beq JD_DOPROBE
        .ifdef JIFFY_DETECT_LISTEN
        cmp #$20             ; LISTEN ($20, bit5 set/bit6 clear) -> fast SAVE detect
        bne JD_CONT          ; secondary/other -> no probe
        .else
        ; Without the fast send path (JIFFY_DETECT_LISTEN, set with the send path) a LISTEN probe hit makes a JiffyDOS drive
        ; expect fast-sent bytes, so the standard-speed filename stalls LOAD/SAVE (issue #36).
        jmp JD_CONT
        .endif

; -----------------------------------------------------------------------------
; JD_DOPROBE / JD_PW / JD_HIT / JD_HR / JD_PEXIT - the probe window (fall-through, not callable)
; CONTRACT
;   Entry:    from JD_LOOPCHK with a TALK or LISTEN command byte, last bit still to clock.
;   Reads:    D2PRA bit 7 (DATA in).
;   Writes:   JFLAG bit 7 (cleared, then set on a hit).
;   Exit:     JD_CONT; X restored via the stack. A, flags clobbered.
;   Timing:   at most 2 * JD_WINDOW polls (JD_PW, JD_HR).
; -----------------------------------------------------------------------------
JD_DOPROBE:
        txa
        pha                  ; preserve X: stock LOAD holds the SA/reloc flag here across
                             ; TALK/TKSA ($f4bf ldx $b9 .. $f4e5 txa); we use X as the
                             ; probe window counter, so save+restore it on the probe path
        lda JFLAG
        and #$7f             ; fresh-evaluate the jiffy flag for THIS talk
        sta JFLAG
        ldx #JD_WINDOW
JD_PW:
        lda D2PRA
        and #$80             ; DATA IN (bit7)
        beq JD_HIT           ; pulled low -> JiffyDOS drive answered
        dex
        bne JD_PW
        jmp JD_PEXIT         ; window expired -> stock drive (flag left clear)
JD_HIT:
        lda JFLAG
        ora #$80             ; set jiffy-capable flag (bit7)
        sta JFLAG
        ldx #JD_WINDOW       ; wait for the drive to release DATA again
JD_HR:
        lda D2PRA
        and #$80
        bne JD_PEXIT         ; released -> safe to clock the last bit
        dex
        bne JD_HR
JD_PEXIT:
        pla
        tax                  ; restore the SA/reloc flag for the stock LOAD relocate decision
JD_CONT:
        jmp isr01            ; back to loop top (clock next/last bit)
JD_TOACK:
        jmp isour_ack        ; into the post-byte device-ACK handshake

; -----------------------------------------------------------------------------
; JD_CAP - spliced in at stock $ED5F (jsr clklo)
; CONTRACT
;   Entry:    jmp/jsr replacing `jsr clklo`, A = byte being clocked out (also in BSOUR).
;   Writes:   PRTY (copy of the byte, consumed by JD_LOOPCHK).
;   Exit:     tail-jumps clklo, which returns to the splice's caller.
;   Clobbers: A.
; -----------------------------------------------------------------------------
JD_CAP:
        lda BSOUR            ; command/data byte currently being clocked out
        sta PRTY             ; stash it for the TALK gate above
        jmp clklo            ; perform the original CLK-assert, rts to $ed62

; -----------------------------------------------------------------------------
; JD_RELEASE - spliced in at stock `dlabye` (jsr scatn), KERNAL-018. No upstream counterpart.
; CONTRACT
;   Entry:    jsr in place of `jsr scatn`; reached from UNTALK, UNLISTEN and every bus error
;             (nodev / frmerr / csberr), i.e. whenever the addressed device is let go.
;   Writes:   JFLAG bit 7 cleared: no capability survives the device that was probed.
;   Exit:     tail-jumps scatn (release ATN), which returns to the splice's caller.
;   Clobbers: A (X and Y preserved). The flags are rewritten by scatn.
; PORT: a separate segment so the upstream comparison of JIFFY_DETECT stays byte-exact.
; -----------------------------------------------------------------------------
        .segment "JIFFY_STUB"
JD_RELEASE:
        lda JFLAG
        and #$7f
        sta JFLAG
        jmp scatn
