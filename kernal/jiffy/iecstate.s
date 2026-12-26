; IEC protocol state (KERNAL-017). See docs/IEC_STATE.md.
;
; Config flag JIFFY_IEC_STATE: kernal.s includes this file only when it is defined, so the STOCK
; build is unchanged. All code is in segment JIFFY (budget: docs/ROM_BUDGET.md).
;
; The state block is 4 bytes at $03FC-$03FF (docs/MEMORY_MAP.md). It does not use $0334-$033B,
; which the JiffyDOS send/receive loops own while a byte is transferred.
;
; Capability is never cached per device: iec_state_address overwrites the whole block, and the
; JIFFY bit is set only by iec_state_set_jiffy for the device addressed right now.

ist_dev   = $03FC       ; addressed device number, 0 = none
ist_flags = $03FD       ; see IST_* bits
ist_pend  = $03FE       ; pending output byte (valid when IST_PEND is set)
ist_spare = $03FF       ; reserved, always cleared with the block

IST_TALK   = $01        ; role: device is a talker
IST_LISTEN = $02        ; role: device is a listener
IST_JIFFY  = $04        ; session was detected as JiffyDOS capable
IST_ATN    = $08        ; ATN command phase (bytes are always standard speed)
IST_DATA   = $10        ; data phase (ATN released)
IST_PEND   = $20        ; ist_pend holds an unsent byte
IST_EOI    = $40        ; EOI sent or seen for the current transfer
IST_ERR    = $80        ; error seen on the bus

	.export ist_dev, ist_flags, ist_pend, ist_spare
	.export IST_TALK, IST_LISTEN, IST_JIFFY, IST_ATN, IST_DATA, IST_PEND, IST_EOI, IST_ERR
	.export iec_state_init, iec_state_release, iec_state_clear_error
	.export iec_state_address, iec_state_data, iec_state_set_jiffy, iec_state_fast
	.export iec_state_set_pending, iec_state_take_pending, iec_state_set_eoi, iec_state_set_error

	.segment "JIFFY"

; Reset, UNTALK/UNLISTEN and error recovery: idle, standard protocol, nothing pending.
; Preserves A, X, Y are untouched except A is zeroed by the stores' source, so A is restored.
iec_state_init:
iec_state_release:
iec_state_clear_error:
	pha
	lda #0
	sta ist_dev
	sta ist_flags
	sta ist_pend
	sta ist_spare
	pla
	rts

; TALK/LISTEN: A = device number, X = role (IST_TALK or IST_LISTEN).
; Overwrites everything, so nothing from a previous device survives. Enters the ATN phase.
; Preserves A and X.
iec_state_address:
	sta ist_dev
	lda #0
	sta ist_pend
	sta ist_spare
	txa
	and #IST_TALK|IST_LISTEN
	ora #IST_ATN
	sta ist_flags
	lda ist_dev
	rts

; ATN released: leave the command phase, enter the data phase. Protocol bits are kept.
iec_state_data:
	lda ist_flags
	and #<~IST_ATN
	ora #IST_DATA
	sta ist_flags
	rts

; Probe hit for the device addressed now. Ignored when no device is addressed.
iec_state_set_jiffy:
	lda ist_flags
	and #IST_TALK|IST_LISTEN
	beq @done
	lda ist_flags
	ora #IST_JIFFY
	sta ist_flags
@done:	rts

; Z set = use the fast protocol. Fast only with the JIFFY bit set and ATN released.
iec_state_fast:
	lda ist_flags
	and #IST_JIFFY|IST_ATN
	cmp #IST_JIFFY
	rts

; A = byte to send later.
iec_state_set_pending:
	sta ist_pend
	lda ist_flags
	ora #IST_PEND
	sta ist_flags
	lda ist_pend
	rts

; Carry set and A = byte when one was pending (and clears it); carry clear otherwise.
iec_state_take_pending:
	lda ist_flags
	and #IST_PEND
	beq @none
	lda ist_flags
	and #<~IST_PEND
	sta ist_flags
	lda ist_pend
	sec
	rts
@none:	clc
	rts

iec_state_set_eoi:
	lda ist_flags
	ora #IST_EOI
	sta ist_flags
	rts

iec_state_set_error:
	lda ist_flags
	ora #IST_ERR
	sta ist_flags
	rts
