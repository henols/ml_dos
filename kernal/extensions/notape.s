; NOTAPE configuration (issue #24): replaces tapefile.s, tapecontrol.s, read.s and write.s.
;
; Everything outside $F72C-$FCE1 stays byte-identical to the STOCK ROM, so code outside the
; TAPE segment (open, load, save, close, channelio, init) is assembled unchanged. This file
; keeps, at their STOCK addresses (see rom-jiffy.cfg):
;   * rd300, cmpste, incsal: used by the serial (IEC) SAVE path. Verbatim copies.
;   * zzz: reports "tape buffer deallocated" (carry clear), so OPEN, LOAD, SAVE and VERIFY on
;     device 1 end in ?ILLEGAL DEVICE NUMBER through the code stock KERNAL already has.
;   * one stub for every other cassette routine that outside code can name. They cannot be
;     reached once zzz refuses the device, and return an error (carry set) if they are.
;   * wrtz, wrtn, read: targets of the cassette irq table (bsit in init.s); they leave the irq.
; TS_SUM holds the checksum balance byte, set by "make jiffy-config".

sperr=16        ; copy of read.s, status bit used by IEC LOAD verify

	.segment "TS_FAH"
fah	sec
	rts

	.segment "TS_SUM"
	.byte 0

	.segment "TS_TAPEH"
tapeh	sec
	rts

	.segment "TS_ZZZ"
zzz	clc
	rts

	.segment "TS_FAF"
faf	sec
	rts

	.segment "TS_JTP20"
jtp20	sec
	rts

	.segment "TS_CSTE1"
cste1	sec
	rts

	.segment "TS_CSTE2"
cste2	sec
	rts

	.segment "TS_RBLK"
rblk	sec
	rts

	.segment "TS_TRD"
trd	sec
	rts

	.segment "TS_WBLK"
wblk	sec
	rts

	.segment "TS_TWRT"
twrt	sec
	rts

	.segment "TS_READ"
read	jmp prend

	.segment "TS_RD300"
rd300	lda stah        ; restore starting address...
	sta sah         ;...pointers (sah & sal)
	lda stal
	sta sal
	rts

	.segment "TS_WRTN"
wrtn	jmp prend

	.segment "TS_WRTZ"
wrtz	jmp prend

	.segment "TS_CMPSTE"
cmpste	sec             ; compare start and end load/save addresses
	lda sal
	sbc eal
	lda sah
	sbc eah
	rts
incsal	inc sal         ; increment address pointer sal
	bne incr
	inc sah
incr	rts
