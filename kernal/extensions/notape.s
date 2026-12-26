; NOTAPE configuration (KERNAL-xxx, issue #24): replaces the cassette code
; (tapefile.s, tapecontrol.s, read.s, write.s) that is left out of the TAPE segment.
;
; Three routines inside the removed files are also used by the serial (IEC) SAVE
; path, so they stay. Each one is a verbatim copy from the stock source.
	.segment "TAPE"

sperr=16        ; copy of read.s, status bit used by IEC LOAD verify

; copy of rd300, read.s
rd300	lda stah        ; restore starting address...
	sta sah         ;...pointers (sah & sal)
	lda stal
	sta sal
	rts

; copy of cmpste, write.s: compare start and end load/save addresses
cmpste	sec
	lda sal
	sbc eal
	lda sah
	sbc eah
	rts

; copy of incsal, write.s: increment address pointer sal
incsal	inc sal
	bne incr
	inc sah
incr	rts
