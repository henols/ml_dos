; =============================================================================
; wedge.s - DOS wedge (KERNAL-034), assembled only with -D WEDGE (make wedge-config).
;
; New code (no Commodore/DolffyDOS counterpart). See docs/DOS_WEDGE.md.
;
; Hook: the CHRIN vector ibasin ($0324) points at wedge_basin instead of nbasin. BASIC reads a
; direct-mode line through inlin -> inchr -> CHRIN. When the line starts with '@' the whole line
; is read here, executed, and a bare CR is returned, so BASIC sees an empty line: nothing is
; tokenised and no program memory is touched. BASIC (no ROM byte of it changed) is not told.
;
;   @            status of the command channel      @$[spec]  directory (not loaded)
;   @<n>         default device n (4..30)           @<cmd>    DOS command to channel 15
;   @HELP        list the commands
;
; Only the public jump-table entries are used (LISTEN, SECOND, CIOUT, UNLSN, TALK, TKSA, ACPTR,
; UNTLK), so the JiffyDOS fast paths and the IEC state block work unchanged.
; Errors are raised through BASIC's own error routine (?DEVICE NOT PRESENT, ?ILLEGAL DEVICE
; NUMBER), which also returns to direct mode with the program untouched.
; RAM: $0200.. input buffer (BASIC rewrites it after we return), $FB-$FE frekzp, $0313 default
; device (0 = 8).
; =============================================================================

wedge_listen = $FFB1
wedge_second = $FF93
wedge_ciout  = $FFA8
wedge_unlsn  = $FFAE
wedge_talk   = $FFB4
wedge_tksa   = $FF96
wedge_acptr  = $FFA5
wedge_untlk  = $FFAB
wedge_chrout = $FFD2
wedge_stop   = $FFE1
wedge_linprt = $BDCD    ; BASIC: print unsigned integer, A = high, X = low
wedge_error  = $A437    ; BASIC: error number in X
wedge_ret    = $A485    ; return address - 1 of "jsr inlin" in nmain (basic/code1.s)
wedge_dev    = $0313    ; default device, 0 = 8
wedge_buf    = $0200
wedge_pos    = $FB      ; start of the argument in the buffer
wedge_tmp    = $FC
wedge_tmp2   = $FD
wedge_cnt    = $FE

; ---- CHRIN hook and dispatcher ----------------------------------------------
        .segment "WEDGE_A"
wedge_basin:
        lda dfltn           ; not the keyboard
        ora crsw            ; or a line already being delivered
        bne wedge_pass
        stx wedge_tmp       ; inlin keeps its buffer index in X
        tsx                 ; return address of the caller of inlin = nmain: direct mode
        lda $0105,x         ; (INPUT, GET and others have another caller here)
        cmp #<wedge_ret
        bne wedge_px
        lda $0106,x
        cmp #>wedge_ret
        bne wedge_px
.ifdef KEYS
        jsr wedge_keys      ; F1..F8 shortcut (KERNAL-036); restores X and continues into nbasin
.else
        ldx wedge_tmp
        jsr nbasin
.endif
        cmp #'@'
        beq wedge_run
        clc
        rts
wedge_px:
        ldx wedge_tmp
wedge_pass:
        jmp nbasin

wedge_run:
        txa                 ; CHRIN keeps X and Y
        pha
        tya
        pha
        lda #0
        sta wedge_cnt
wedge_rd:
        jsr nbasin
        cmp #13
        beq wedge_eol
        ldx wedge_cnt
        cpx #80
        bcs wedge_rd
        sta wedge_buf,x
        inc wedge_cnt
        bne wedge_rd
wedge_eol:
        ldx wedge_cnt
        lda #0
        sta wedge_buf,x
        jsr wedge_exec
        pla
        tay
        pla
        tax
        lda #13
        clc
        rts

wedge_exec:
        ldy #0
wedge_sp:
        lda wedge_buf,y
        cmp #' '
        bne wedge_d1
        iny
        bne wedge_sp
wedge_d1:
        sty wedge_pos
        cmp #0
        beq wedge_jcmd      ; an empty command: LISTEN finds out whether the device is there
        cmp #'$'
        beq wedge_jdir
        cmp #'0'
        bcc wedge_jcmd
        cmp #':'
        bcc wedge_jset
        and #$7f            ; no 1541 command starts with H: @HELP
        cmp #'H'
        bne wedge_jcmd
        ldx #0
wedge_h2:
        lda wedge_txt,x
        beq wedge_rts
        jsr wedge_chrout
        inx
        bne wedge_h2
wedge_rts:
        rts

wedge_jset:
        jmp wedge_setdev
wedge_jdir:
        jmp wedge_dir
wedge_jcmd:
.ifdef UTILS
        jmp util_dispatch   ; "@!name" launches a utility, anything else is a DOS command
.elseif .defined(MLEXT)
        jmp ml_dispatch     ; "@MOUNT" and friends (KERNAL-039), anything else is a DOS command
.else
        jmp wedge_cmd
.endif

wedge_txt:
        .byte "@ STATUS", 13, "@$ DIRECTORY", 13, "@N DEVICE", 13, "@CMD DOS CMD", 13, 0

; ---- command, status ---------------------------------------------------------
        .segment "WEDGE_C"
wedge_cmd:
        lda #$6f
        jsr wedge_open
        jsr wedge_send
        jsr wedge_unlsn
wedge_status:
        jsr wedge_getdev
        jsr wedge_talk
        lda #$6f
        jsr wedge_tksa
        lda #0
        sta wedge_cnt
wedge_s1:
        jsr wedge_acptr
        ldx wedge_cnt
        sta wedge_buf,x
        inc wedge_cnt
        cmp #13
        beq wedge_s2
        cpx #40
        bcc wedge_s1
        lda #13
        sta wedge_buf+1,x
wedge_s2:
        jsr wedge_untlk
        ldy wedge_pos       ; a bare "@" always shows the status, a command only when it is not "00, OK"
        lda wedge_buf,y
        beq wedge_s3
        lda wedge_buf
        cmp #'0'
        bne wedge_s3
        lda wedge_buf+1
        cmp #'0'
        beq wedge_rts2
wedge_s3:
        ldx #0
wedge_s4:
        lda wedge_buf,x
        jsr wedge_chrout
        inx
        cmp #13
        bne wedge_s4
wedge_rts2:
        rts

; ---- directory ---------------------------------------------------------------
        .segment "WEDGE_B"
wedge_dir:
        lda #$f0            ; channel 0, open
        jsr wedge_open
        jsr wedge_send
        jsr wedge_unlsn
        jsr wedge_getdev
        jsr wedge_talk
        lda #$60
        jsr wedge_tksa
        jsr wedge_acptr     ; load address
        jsr wedge_acptr
wedge_l1:
        jsr wedge_stop
        beq wedge_xb
        jsr wedge_acptr     ; link
        sta wedge_tmp
        jsr wedge_acptr
        ora wedge_tmp
        sta wedge_tmp
        lda status
        and #$bf            ; bus error or timeout (not EOI): stop, still close the channel
        bne wedge_xb
        lda wedge_tmp
        beq wedge_xb
        jsr wedge_acptr     ; blocks
        tax
        jsr wedge_acptr
        jsr wedge_linprt
        lda #' '
        jsr wedge_chrout
wedge_l2:
        jsr wedge_acptr
        beq wedge_cr
        jsr wedge_chrout
        lda status
        and #$bf            ; anything but EOF: give up
        beq wedge_l2
wedge_xb:
        jmp wedge_x
        .segment "WEDGE_C"
wedge_x:
        jsr wedge_untlk
        lda #$e0            ; channel 0, close
        jsr wedge_open
        jmp wedge_unlsn
        .segment "WEDGE_B"
wedge_cr:
        lda #13
        jsr wedge_chrout
        jmp wedge_l1

wedge_setdev:
        ldy wedge_pos
        lda wedge_buf,y
        sec
        sbc #'0'
        sta wedge_tmp
        lda wedge_buf+1,y
        sec
        sbc #'0'
        cmp #10
        bcs wedge_sd1
        pha
        lda wedge_tmp
        asl
        sta wedge_tmp2
        asl
        asl
        adc wedge_tmp2
        sta wedge_tmp
        pla
        adc wedge_tmp
        sta wedge_tmp
wedge_sd1:
        lda wedge_tmp
.ifdef DEFDEV
        beq wedge_sd2       ; @0: no default device (stock LOAD/SAVE behaviour)
.endif
        cmp #4
        bcc wedge_bad
        cmp #31
        bcs wedge_bad
wedge_sd2:
        sta wedge_dev
        rts
wedge_bad:
        ldx #9              ; ?ILLEGAL DEVICE NUMBER
        jmp wedge_error

; ---- shared helpers ----------------------------------------------------------
        .segment "WEDGE_E"
; send the argument (from wedge_pos up to the 0 byte) to the open listener
wedge_send:
        ldy wedge_pos
wedge_se1:
        lda wedge_buf,y
        beq wedge_se2
        sty wedge_tmp
        jsr wedge_ciout
        ldy wedge_tmp
        iny
        bne wedge_se1
wedge_se2:
        rts

wedge_getdev:
        ldx #0
        stx status
        lda wedge_dev
        bne wedge_gd1
        lda #8
wedge_gd1:
        rts

; LISTEN the default device with secondary address A, ?DEVICE NOT PRESENT when nobody answers
wedge_open:
        pha
        jsr wedge_getdev
        jsr wedge_listen
        pla
        jsr wedge_second
        bit status
        bpl wedge_gd1
wedge_nodev:
        ldx #5              ; ?DEVICE NOT PRESENT
        jmp wedge_error
