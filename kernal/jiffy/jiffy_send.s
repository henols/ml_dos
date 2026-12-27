; =============================================================================
; jiffy_send.s - JiffyDOS fast send: JS_PREP, JS_TX, JS_BANKSET, JS_GATE, slot tables (KERNAL-016)
;
; ORIGIN: kernal.asm L2251-2271 (JS_PREP), L2980-3018 (JS_TX), L4046-4079 (JS_GATE, tables),
;         L4173-4180 (JS_BANKSET) @66fa51d (references/dolffydos, MIT, Adam Wallner)
; =============================================================================
        .include "jiffy_cal.inc"
        .include "jiffy_vars.inc"
        .ifndef JIFFY_SEND
        .include "stock_syms.inc"   ; standalone (port comparison) build; in the ROM build the labels are real
        .endif

        .export JS_PREP, JS_TX, JS_BANKSET, JS_GATE, JS_STOCK, JS_SLOW, JS_T3, JS_T4
        .export JS_MK_T0, JS_MK_SL1, JS_MK_SL2, JS_MK_SL3, JS_MK_SL4, JS_MK_EOI, JS_MK_RP, JS_RG, JS_RG_END   ; timing markers (tools/jiffy_timing.py)

; -----------------------------------------------------------------------------
; JS_PREP
; CONTRACT
;   Entry:    BSOUR = byte to send; JSEDGE valid (JS_BANKSET already ran).
;   Writes:   JS_S1, JS_S2, JS_S3, JS_S4 (slot values, VIC bank merged in).
;   Exit:     rts. Y = low nibble of BSOUR (clobbered), A clobbered, X preserved.
;   Timing:   off the critical path (runs before the park).
; -----------------------------------------------------------------------------
        .segment "JIFFY_PREP"
JS_PREP:
        lda BSOUR
        and #$0f
        tay                  ; Y = low nibble = JS_T3/JS_T4 index (slots 3,4)
        lda BSOUR
        and #$30
        ora JSEDGE
        sta JS_S1            ; slot1: CLK=bit4, DATA=bit5, bank preserved
        lda BSOUR
        lsr
        lsr
        and #$30
        ora JSEDGE
        sta JS_S2            ; slot2: CLK=bit6, DATA=bit7, bank preserved
        lda JS_T3,y
        and #$30
        ora JSEDGE
        sta JS_S3            ; slot3: CLK=bit3, DATA=bit1, bank preserved
        lda JS_T4,y
        and #$30
        ora JSEDGE
        sta JS_S4            ; slot4: CLK=bit2, DATA=bit0, bank preserved
        rts

; -----------------------------------------------------------------------------
; JS_TX - cycle-critical send core
; CONTRACT
;   Entry:    BSOUR = byte to send, R2D2 bit 7 = EOI (last byte), I flag set, listener is a
;             JiffyDOS drive with the bus parked per JS_BANKSET semantics (ATN released).
;   Reads:    BSOUR, R2D2, D2PRA (DATA in), VIC_RASTER, VIC_CTRL1.
;   Writes:   D2PRA (park, edge, four slots, optional EOI marker, re-park); JSEDGE, JSPARK,
;             JS_S1..JS_S4.
;   Exit:     rts, CLK asserted / DATA released (re-parked), IRQs enabled (cli). A, Y clobbered, X preserved.
;   Timing:   from the sync edge the four $DD00 writes land at +11/+24/+35/+48 cycles; the
;             sequence from `sta D2PRA` (edge) to slot4 must stay contiguous.
; -----------------------------------------------------------------------------
        .segment "JIFFY_TX"
; JS_TX - the send core. Byte to send is in $95; preserves nothing (caller saves).
; Slot values are precomputed with the current VIC bank bits merged in, so every $DD00
; write preserves GEOS/bitmap VIC banking.
JS_TX:
        jsr JS_BANKSET       ; capture VIC bank -> JV/JSEDGE/JSPARK (preserved by every park)
        jsr JS_PREP          ; precompute all four slot values off the timing path
        lda JSPARK
        sta D2PRA            ; park: CLK-out asserted, DATA-out released, VIC bank preserved
JS_WAIT:
        lda D2PRA
        and #$80             ; DATA-in: drive asserts (=0) while busy writing a sector
        beq JS_WAIT          ; spin while busy; steady state = released -> fall through
        sec                  ; raster guard (screen ON): keep the burst off VIC badlines
JS_RG:
        lda VIC_RASTER
        sbc VIC_CTRL1
        and #$07
        cmp #$07
        bcs JS_RG
JS_RG_END:
        lda JSEDGE
JS_MK_T0:
        sta D2PRA            ; SYNC EDGE: release CLK (drive edge-locks)  [T0] (bank preserved;
        bit R2D2             ; 3-cycle pad: keeps slot1 at the measured cadence
        lda JS_S1
JS_MK_SL1:
        sta D2PRA            ; slot1 (~+11): CLK=bit4, DATA=bit5, bank preserved
        .repeat JS_P2
        nop
        .endrepeat
        lda JS_S2
JS_MK_SL2:
        sta D2PRA            ; slot2 (~+23): precomputed (no lsr drift), bank preserved
        .repeat JS_P3
        nop
        .endrepeat
        lda JS_S3
JS_MK_SL3:
        sta D2PRA            ; slot3 (~+35): CLK=bit3, DATA=bit1, bank preserved
        .repeat JS_P4
        nop
        .endrepeat
        lda JS_S4
JS_MK_SL4:
        sta D2PRA            ; slot4 (~+48): CLK=bit2, DATA=bit0, bank preserved
        bit R2D2             ; EOI flag (bit7): last byte of this transmission?
        bpl JS_RP            ; not EOI -> straight to re-park
        lda JSEDGE
JS_MK_EOI:
        sta D2PRA            ; EOI marker (~+60): release both lines so the drive
        .repeat JS_PE
        nop                  ; finalizes the filename/file (else it waits for more bytes)
        .endrepeat
JS_RP:
        lda JSPARK
JS_MK_RP:
        sta D2PRA            ; re-park: CLK-out asserted (drive re-arms for next byte), bank preserved
        cli                  ; stock isour contract: CIOUT returns with IRQs enabled (sei at $ED40, cli at its end)
        rts

; -----------------------------------------------------------------------------
; JS_GATE - byte-send fork, spliced in at stock $ED41 (after isour's sei)
; CONTRACT
;   Entry:    jmp from isour, I flag set, BSOUR = byte, Y = caller's Y.
;   Reads:    JFLAG bit 7, D2PRA bit 3 (ATN out).
;   Exit:     fast path: rts with carry clear (CIOUT success), Y preserved, IRQs enabled (cli in JS_TX).
;             otherwise JS_STOCK -> JS_SLOW -> continues the stock isour at isour_go.
;   Clobbers: A (and flags).
; -----------------------------------------------------------------------------
        .segment "JIFFY_GATE"
; JS_GATE - byte-send fork (entered from $ed41 jmp). If the active listener is a
; JiffyDOS drive ($9e bit7) and we are past the ATN command phase (ATN-out released),
; fast-send the buffered byte ($95) via JS_TX; else fall through to the stock engine
; ($f96f: Dolphin parallel probe / serial). Preserves Y (JS_TX uses it as table idx);
; A is caller-saved by CIOUT, X is untouched by JS_TX. IRQs are masked (sei at $ed40)
; through the burst and re-enabled by JS_TX (cli) like the stock isour exit.
JS_GATE:
        lda JFLAG
        bpl JS_STOCK         ; not jiffy-armed -> stock send
        lda D2PRA
        and #$08             ; ATN-out asserted? (command phase) -> stock
        bne JS_STOCK
        tya
        pha                  ; preserve Y across JS_TX
        jsr JS_TX            ; fast-send $95
        pla
        tay
        clc                  ; CIOUT success
        rts
JS_STOCK:
; PORT: upstream here was `jmp $f96f` (DolphinDOS send engine, not imported). Replaced by a
;       3-byte jump to JS_SLOW so JS_GATE keeps its upstream size and offsets.
        jmp JS_SLOW

; JS_T3/JS_T4: low-nibble -> slot3/slot4 $DD00 value (CLK=bit3/DATA=bit1, CLK=bit2/DATA=bit0).
        .segment "JIFFY_TAB"
JS_T3:
        .byte $07,$07,$27,$27,$07,$07,$27,$27,$17,$17,$37,$37,$17,$17,$37,$37
JS_T4:
        .byte $07,$27,$07,$27,$17,$37,$17,$37,$07,$27,$07,$27,$17,$37,$17,$37

; -----------------------------------------------------------------------------
; JS_BANKSET - send setup
; CONTRACT
;   Entry:    none.
;   Reads:    D2PRA bits 0-1 (VIC bank).
;   Writes:   JSEDGE = $04|bank, JSPARK = $14|bank.
;   Exit:     rts. A clobbered.
; -----------------------------------------------------------------------------
        .segment "JIFFY_JSBANK"
JS_BANKSET:                  ; send: capture bank -> merged park/edge values
        lda D2PRA
        and #$03             ; A = JV (send needs only the merged values, not JV stored)
        ora #$04
        sta JSEDGE           ; $04|JV : send sync edge / EOI base (both lines released)
        ora #$10
        sta JSPARK           ; $14|JV : send park / re-park = JSEDGE | $10
        rts

; -----------------------------------------------------------------------------
; JS_SLOW - stock exit of JS_GATE (ported replacement for the DolphinDOS engine)
; CONTRACT
;   Entry:    jmp from JS_STOCK with the state isour had at $ED41 (after sei).
;   Exit:     does the stock `jsr datahi` that the splice replaced, then continues the stock
;             isour at isour_go ($ED44). Clobbers A as the stock code does.
; -----------------------------------------------------------------------------
        .segment "JIFFY_STUB"
JS_SLOW:
        jsr datahi
        jmp isour_go
