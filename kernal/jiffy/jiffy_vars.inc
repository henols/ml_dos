.ifndef JIFFY_VARS_INC_DONE
JIFFY_VARS_INC_DONE = 1
; =============================================================================
; jiffy_vars.inc - RAM, zero-page and I/O symbols used by the ported JiffyDOS routines
; (KERNAL-016). See docs/JIFFY_EXTRACTION.md section 2.2/2.3 and docs/MEMORY_MAP.md.
;
; ORIGIN: scratch symbols from references/dolffydos jd_cal.inc @66fa51d (MIT, Adam Wallner).
; =============================================================================

; --- scratch RAM $0334-$033E (free page in the stock KERNAL; docs/MEMORY_MAP.md) ---
JT_TERM = $0334  ; scratch: terminal P (b6=CLK-in, b7=DATA-in) handed JT_RX -> caller
JS_S2  = $0335   ; scratch: slot2 value precomputed before the burst (avoids lsr drift)
JV     = $0336   ; captured VIC bank = $DD00 & $03 (shared by recv + send)
JC     = $0337   ; receive decode correction = $03 ^ JV (XOR'd into each decoded byte)
JPARK  = $0338   ; receive park/ACK value  = $e4 | JV (DATA asserted, bank preserved)
JEDGE  = $0339   ; receive sync-edge value = $c4 | JV (DATA released, bank preserved)
JSEDGE = $033a   ; send sync-edge / EOI / slot-OR base = $04 | JV (both lines released base)
JSPARK = $033b   ; send park/re-park value = $14 | JV (CLK asserted, bank preserved)
JRX    = JSEDGE  ; receive: caller's X (LOAD ,1/relocate flag) saved across JT_RX's X-clobbering
                 ; stability loop. Deliberate alias of the send-only JSEDGE ($033a):
                 ; send + receive never run together (JIFFY_EXTRACTION section 2.2).
JS_S1  = $033c   ; scratch: slot1 value precomputed before the burst
JS_S3  = $033d   ; scratch: slot3 value precomputed before the burst
JS_S4  = $033e   ; scratch: slot4 value precomputed before the burst

; --- KERNAL zero page (names from kernal/declare.s) ---
; PORT: upstream used the raw numbers ($90, $93, ...). Named here; the values are < $100, so
;       ca65 picks zero-page encodings exactly as ACME did.
STATUS = $90     ; ST; EOI sets bit 6
VERCK  = $93     ; LOAD/VERIFY flag; non-zero (VERIFY) forces the stock LOAD body
BSOUR  = $95     ; byte being sent (source of JS_PREP)
PRTY   = $9b     ; stock: tape parity. Jiffy: captured command byte (JD_CAP -> JD_LOOPCHK)
JFLAG  = $9e     ; stock: T1 (tape). Jiffy: bit 7 = "active device is a JiffyDOS drive".
                 ; PORT: every access to the flag goes through this one symbol so that the
                 ; $9E -> $0334-$033B relocation (docs/MEMORY_MAP.md "$9E decision") only
                 ; changes this line.
R2D2   = $a3     ; serial EOI flag for the byte being sent (bit 7)
COUNT  = $a5     ; serial bit counter (8..0)
EAL    = $ae     ; LOAD store pointer, low
EAH    = $af     ; LOAD store pointer, high

; --- hardware ---
D2PRA  = $dd00   ; CIA2 port A: b0-1 VIC bank, b3 ATN out, b4 CLK out, b5 DATA out, b6 CLK in, b7 DATA in
D2DDRA = $dd02   ; CIA2 DDRA ($3F = bits 0-5 outputs)
VIC_RASTER = $d012
VIC_CTRL1  = $d011
.endif
