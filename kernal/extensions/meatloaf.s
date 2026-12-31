; =============================================================================
; meatloaf.s - Meatloaf DOS wedge commands (KERNAL-039), assembled with -D WEDGE -D MLEXT
; (make meatloaf-config). New code. See docs/MEATLOAF_COMMANDS.md.
;
; Aliases typed after "@". Each one is rewritten into a plain DOS command and sent through the
; normal wedge command path (channel 15, status printed unless "00, OK"):
;   @MOUNT <x>  or  @MOUNT:<x>   ->  CD:<x>     mount an image / enter a path or URL
;   @UMOUNT                      ->  CD:..      leave the image
;   @INFO                        ->  UI         firmware version (status 73)
;   @TIME                        ->  T-RA       read the clock
;   @IP @FAST @FB                ->  not in the firmware: message, no bus traffic
; A word matches only whole (it ends at the end of the line, a space or ':'). Everything else,
; "@CD:..", "@S:X", "@MOUNTX" ..., goes to the drive unchanged. Only public jump-table entries
; and wedge helpers are used. Code and table share the fixed free runs of UTILS and KEYS, so
; MLEXT cannot be combined with them.
; =============================================================================

        .segment "ML_A"
ml_dispatch:
        ldx #0              ; X = index in the table
ml_next:
        ldy wedge_pos
        lda ml_tab,x
        beq ml_none         ; end of the table
ml_cmp:
        lda ml_tab,x
        beq ml_end
        lda wedge_buf,y
        and #$7f            ; shifted letters too
        cmp ml_tab,x
        bne ml_skip
        inx
        iny
        bne ml_cmp
ml_end:
        lda wedge_buf,y     ; the word must end here
        beq ml_h
        cmp #' '
        beq ml_h
        cmp #':'
        bne ml_skip
ml_h:
        jmp ml_hit
ml_skip:
        lda #2              ; past the name and the replacement, both end with 0
        sta wedge_tmp
ml_sk:
        lda ml_tab,x
        beq ml_sk2
        inx
        bne ml_sk
ml_sk2:
        inx
        dec wedge_tmp
        bne ml_sk
        beq ml_next
ml_none:
        jmp wedge_cmd       ; not ours: a DOS command for the drive

        .segment "ML_B"
ml_hit:
        sty wedge_tmp2      ; the argument starts here
        ldy #0
        inx
        lda ml_tab,x
        bne ml_sup
        jmp ml_unsup
ml_sup:
ml_cp:
        sta wedge_buf,y     ; the replacement replaces the line, its 0 included
        beq ml_cd
        inx
        iny
        lda ml_tab,x
        bne ml_cp
        beq ml_cp
ml_cd:
        jmp ml_arg

        .segment "ML_C"
ml_arg:
        lda wedge_buf-1,y
        cmp #':'
        bne ml_g1           ; a replacement ending in ':' takes the argument
        ldx wedge_tmp2
        lda wedge_buf,x
        cmp #':'
        beq ml_sep
        cmp #' '
        bne ml_g2
ml_sep:
        inx
ml_g2:
        jmp ml_ap
ml_g1:
        jmp ml_go

        .segment "ML_E"
ml_ap:
        lda wedge_buf,x
        sta wedge_buf,y
        beq ml_go
        inx
        iny
        bne ml_ap
ml_go:
        lda #0
        sta wedge_pos
        jmp wedge_cmd

        .segment "ML_D"
ml_unsup:
        ldx #0
ml_u1:
        lda ml_msg,x
        beq ml_rts
        jsr wedge_chrout
        inx
        bne ml_u1
ml_rts:
        rts

ml_msg:
        .byte "NOT SUPPORTED", 13, 0

        .segment "ML_T"
; name, 0, replacement, 0; an empty replacement is "not supported"
ml_tab:
        .byte "MOUNT", 0, "CD:", 0
        .byte "UMOUNT", 0, "CD:..", 0
        .byte "INFO", 0, "UI", 0
        .byte "TIME", 0, "T-RA", 0
        .byte "IP", 0, 0
        .byte "FAST", 0, 0
        .byte "FB", 0, 0
        .byte 0
