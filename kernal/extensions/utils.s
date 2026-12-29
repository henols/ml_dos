; =============================================================================
; utils.s - external utility launcher (KERNAL-040), assembled with -D WEDGE -D DEFDEV -D UTILS
; (make util-config). New code. See docs/UTILITIES.md.
;
; "@!<name>" (wedge command) loads /SYSTEM/<NAME>.PRG from the wedge default device ($0313, 0 = 8)
; into $C000-$CFFF and calls it with JSR $C000. The utility returns with RTS to the BASIC prompt.
; The file's own load address is ignored (SETLFS secondary address 0), so the PRG header must be
; $00 $C0. BASIC program and variables are not touched. The ROM holds no utility code and no list
; of utilities: a utility is replaced by replacing the file on the device.
;
; name: 1..8 characters of A-Z 0-9 - _, otherwise ?SYNTAX ERROR before any bus traffic.
; LOAD error: ?DEVICE NOT PRESENT (no answer) or ?FILE NOT FOUND. A file longer than 4 KB ends at
; $D000 or above: ?OUT OF MEMORY and nothing runs.
; Only public jump-table entries and wedge helpers are used. The path is built in the cassette
; buffer ($033C), which is free in NOTAPE builds.
; =============================================================================

util_setnam = $FFBD
util_setlfs = $FFBA
util_load   = $FFD5
util_path   = $033C
util_entry  = $C000

        .segment "UTIL_A"
util_dispatch:
        ldy wedge_pos
        lda wedge_buf,y
        cmp #'!'
        beq util_go
        jmp wedge_cmd
util_go:
        ldx #8              ; X = end of the path, the name starts after "/SYSTEM/"
util_cp:
        iny
        lda wedge_buf,y
        beq util_end
        cpx #16             ; a ninth name character
        bcs util_bad
        jsr util_chk
        bcs util_bad
util_ok:
        sta util_path,x
        inx
        bne util_cp
util_end:
        cpx #8              ; empty name
        beq util_bad
        jmp util_pre
util_bad:
        ldx #11             ; ?SYNTAX ERROR
        jmp wedge_error

util_tab:
        .byte "/SYSTEM/"
        .byte "GRP."        ; ".PRG" stored backwards

        .segment "UTIL_B"
; carry set when the character in A is not allowed in a name (A-Z 0-9 - _)
util_chk:
        cmp #'-'
        beq util_cok
        cmp #'_'
        beq util_cok
        cmp #'0'
        bcc util_cbad
        cmp #':'
        bcc util_cok
        cmp #'A'
        bcc util_cbad
        cmp #'['
        rts
util_cok:
        clc
        rts
util_cbad:
        sec
        rts
util_pre:
        ldy #7              ; "/SYSTEM/" in front of the name
util_pf:
        lda util_tab,y
        sta util_path,y
        dey
        bpl util_pf
        ldy #3              ; ".PRG" after it
util_sf:
        lda util_tab+8,y
        sta util_path,x
        inx
        dey
        bpl util_sf
        txa
        ldx #<util_path
        ldy #>util_path
        jsr util_setnam
        jsr wedge_getdev
        tax
        lda #1
        ldy #0              ; secondary address 0: load to the address given below
        jsr util_setlfs
        lda #0              ; LOAD, not VERIFY
        tax                 ; $C000: low byte 0
        ldy #>util_entry
        jsr util_load
        bcs util_err
        cpy #>util_entry+$10 ; ended at $D000 or above
        bcs util_oom
        jmp util_entry      ; the utility's RTS returns to the wedge
util_err:
        ldx #4              ; ?FILE NOT FOUND
        cmp #5
        bne util_ej
        ldx #5              ; ?DEVICE NOT PRESENT
        .byte $2c
util_oom:
        ldx #16             ; ?OUT OF MEMORY
util_ej:
        jmp wedge_error
