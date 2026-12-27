.ifndef JIFFY_CAL_INC_DONE
JIFFY_CAL_INC_DONE = 1
; =============================================================================
; jiffy_cal.inc - JiffyDOS fast LOAD/SAVE calibration constants (KERNAL-016)
;
; ORIGIN: references/dolffydos jd_cal.inc @66fa51d (MIT, Adam Wallner; see NOTICE and
;         docs/JIFFY_PROVENANCE.md). Values are copied unchanged: they are the measured
;         calibration of the upstream plain build and every one of them moves a cycle-critical
;         edge. Scratch RAM addresses are NOT here, they live in jiffy_vars.inc.
; PORT:   ACME "NAME = value" became ca65 "NAME = value"; ACME "!if" blocks in the routines
;         became ".if". The JD_ENABLE switch is not ported (the port always is the JD_ENABLE=1
;         variant); JT_BLANK is kept because JT_RX still has the debug branch.
; =============================================================================

; JiffyDOS fast-LOAD receiver calibration (sourced from kernal.asm when JD_ENABLE=1).
; The tight LOAD-body core JT_RX issues one DATA-release sync edge per byte and reads
; $DD00 four times; the drive edge-locks to the release and bursts 4 bit-pairs.
; Inter-read fills are in BYTES ($ea = 2 cyc each). Reads land at +16/+26/+36/+48 from the edge write (KERNAL-019: measured by
; tools/jiffy_timing.py; upstream's "+4/+14/+25/+36" used another reference point, see docs/JIFFY_TIMING.md).
JT_USESTAB = 1   ; 1 = CLK-in stability confirm (anti-jitter), 0 = single CLK check
JT_STAB = 1      ; one confirm read is enough for NTSC; higher values slow every LOAD byte
JT_R0 = 5        ; edge->read0 ~+16 (only working steady-state offset; window is razor-thin)
JT_R1 = 1        ; read0->read1 extra gap (on top of lsr lsr)
JT_R2 = 0        ; read1->read2 extra gap (on top of lsr lsr + eor#$07)
JT_R3 = 1        ; read2->read3 extra gap (centers PAL/NTSC slot4)
JT_TG = 0        ; read3->terminal sample pad (0: the 2cyc moved into the abs-load ACK `lda JPARK`)
JT_BLANK = 0     ; 0 = screen ON + raster guard (final), 1 = blank scaffold (debug)
.if (JT_BLANK <> 0) .and (.not .defined(JIFFY_DEBUG_BLANK))
        .error "JT_BLANK=1 is a bring-up scaffold; assemble with -D JIFFY_DEBUG_BLANK to use it"
.endif

; --- fast SAVE (send, JS_*) calibration ---
; The send core JS_TX issues one CLK-release sync edge per byte, then writes $DD00
; four times presenting bit-pairs (slot1=+11/slot2=+24/slot3=+35/slot4=+48 from the
; edge). Slot values are precomputed with the current VIC bank preserved; slot3/slot4/park
; are padded (BYTES of $ea, 2cyc).
JS_P2 = 2        ; slot1->slot2 pad (slot2 from scratch -> ~+23)
JS_P3 = 2        ; slot2->slot3 pad (~+35)
JS_P4 = 2        ; slot3->slot4 pad (~+47)
JS_PE = 5        ; EOI marker hold ($07 both-released) before re-park; LAST byte only
                 ; (measured: real JD inserts $07 at ~+60 on the last byte of a
                 ; transmission so the drive finalizes the filename/file; non-EOI
                 ; bytes go slot4 -> re-park directly)

; --- fast-drive detection probe (JD_*) ---
JD_WINDOW = $30  ; ~633us probe window (placeholder - calibrate in M1)
.endif
