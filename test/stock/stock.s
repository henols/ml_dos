; Stock KERNAL regression programs.
;
; One PRG, many scenarios. The harness (test/stock_suite.py) patches the parameter block,
; injects the PRG into x64sc and runs it. Every scenario calls KERNAL jump table entries and
; records A, X, Y, P and the I/O status byte ($90) after each call in a log at LOGBASE
; (6 bytes per record: tag, A, X, Y, P, ST). A breakpoint on `done` makes the monitor dump
; the log and data areas to files. Nothing here depends on the KERNAL under test being
; stock, so the same programs run against any KERNAL image.

        .include "common.inc"
        .export done

        .segment "LOADADDR"
        .word   $0801

        .segment "STUB"
        ; 10 SYS 2560 ($0A00)
        .word   @next
        .word   10
        .byte   $9E, "2560", 0
@next:  .word   0

        .segment "PARAMS"
p_id:   .byte   0
p_mode: .byte   0
p_dev:  .byte   8
p_n1len: .byte  0
p_n1:   .res    24
p_n2len: .byte  0
p_n2:   .res    24
p_addr: .word   $2000
p_size: .word   0

        .segment "BSS"
r_a:    .res    1
r_x:    .res    1
r_y:    .res    1
r_p:    .res    1
logoff: .res    1
cnt:    .res    2
tmp:    .res    1
lfn:    .res    1
cl:     .res    1
ci:     .res    1

; ---------------------------------------------------------------------------------------
; Macros

; Record A, X, Y, P and ST under `tag`; registers and flags are preserved.
        .macro  LOG tag
        php
        sta     r_a
        stx     r_x
        sty     r_y
        pla
        sta     r_p
        lda     #tag
        jsr     logrec
        lda     r_p
        pha
        lda     r_a
        ldx     r_x
        ldy     r_y
        plp
        .endmacro

        .macro  NAMEC addr, len
        lda     #len
        ldx     #<addr
        ldy     #>addr
        jsr     SETNAM
        .endmacro

        .macro  LFS lf, dev, sa
        lda     #lf
        ldx     #dev
        ldy     #sa
        jsr     SETLFS
        .endmacro

        .macro  LFSD lf, sa
        lda     #lf
        ldx     p_dev
        ldy     #sa
        jsr     SETLFS
        .endmacro

; ---------------------------------------------------------------------------------------
        .segment "CODE"

main:   lda     #0
        jsr     SETMSG          ; no KERNAL messages on the screen
        ; clear log and text area
        lda     #<LOGBASE
        sta     $FB
        lda     #>LOGBASE
        sta     $FC
        ldx     #4
        ldy     #0
        tya
@clr:   sta     ($FB),y
        iny
        bne     @clr
        inc     $FC
        dex
        bne     @clr
        sta     logoff
        ; poison the data area so a LOAD that did nothing cannot pass
        lda     #<DATALO
        sta     $FB
        lda     #>DATALO
        sta     $FC
        ldx     #DATAPAGES
        ldy     #0
@poi:   lda     #POISON
        sta     ($FB),y
        iny
        bne     @poi
        inc     $FC
        dex
        bne     @poi
        lda     #<TEXTBASE
        sta     $FD
        lda     #>TEXTBASE
        sta     $FE
        ; dispatch
        lda     p_id
        asl
        tax
        lda     table,x
        sta     $FB
        lda     table+1,x
        sta     $FC
        jmp     ($00FB)

table:  .word   sc_fileops, sc_dir, sc_openclose, sc_cmd
        .word   sc_nodev, sc_nofile, sc_multi, sc_warm

done:   jmp     done            ; the harness breakpoint is here

logrec: ldy     logoff
        sta     LOGBASE+1,y
        iny
        lda     r_a
        sta     LOGBASE+1,y
        iny
        lda     r_x
        sta     LOGBASE+1,y
        iny
        lda     r_y
        sta     LOGBASE+1,y
        iny
        lda     r_p
        sta     LOGBASE+1,y
        iny
        lda     STATUS
        sta     LOGBASE+1,y
        iny
        sty     logoff
        inc     LOGBASE
        rts

; Read a line from the current input channel into the text area ($0D terminated, $00 after).
rdline: jsr     CHRIN
        pha
        ldy     #0
        sta     ($FD),y
        inc     $FD
        bne     @a
        inc     $FE
@a:     pla
        cmp     #$0D
        beq     @end
        jsr     READST
        beq     rdline
@end:   lda     #0
        ldy     #0
        sta     ($FD),y
        rts

setname1:
        lda     p_n1len
        ldx     #<p_n1
        ldy     #>p_n1
        jmp     SETNAM

setname2:
        lda     p_n2len
        ldx     #<p_n2
        ldy     #>p_n2
        jmp     SETNAM

; Send a command (A = length, X/Y = address) to the command channel (logical file 15).
sendcmd:
        sta     cl
        stx     $FB
        sty     $FC
        ldx     #15
        jsr     CHKOUT
        lda     #0
        sta     ci
@l:     lda     ci
        cmp     cl
        beq     @e
        tay
        lda     ($FB),y
        jsr     CHROUT
        inc     ci
        bne     @l
@e:     lda     #$0D
        jsr     CHROUT
        jmp     CLRCHN

; Read the command channel reply into the text area.
rdstat: ldx     #15
        jsr     CHKIN
        jsr     rdline
        jmp     CLRCHN

; ---------------------------------------------------------------------------------------
; 0: file operations on the file named by the parameter block.
;    mode 0: LOAD with the file's own address, SAVE a copy, VERIFY, VERIFY after corruption
;    mode 1: LOAD to the address in the parameter block (secondary address 0)
;    mode 2: sequential read of the file into memory, then sequential write of it

sc_fileops:
        lda     p_mode
        bne     @m1
        jmp     fo_abs
@m1:    cmp     #1
        bne     @m2
        jmp     fo_reloc
@m2:    jmp     fo_seq

fo_abs: jsr     setname1
        LFSD    1, 1
        lda     #0
        ldx     #0
        ldy     #0
        jsr     LOAD
        LOG     $10
        ; SAVE the loaded area under the second name
        jsr     setname2
        LFSD    1, 1
        lda     p_addr
        sta     $FB
        lda     p_addr+1
        sta     $FC
        lda     p_addr
        clc
        adc     p_size
        tax
        lda     p_addr+1
        adc     p_size+1
        tay
        lda     #$FB
        jsr     SAVE
        LOG     $11
        ; VERIFY the saved file against memory
        jsr     setname2
        LFSD    1, 1
        lda     #1
        ldx     #0
        ldy     #0
        jsr     LOAD
        LOG     $12
        ; corrupt the first byte and VERIFY again
        lda     p_size
        ora     p_size+1
        beq     @skip
        lda     p_addr
        sta     $FB
        lda     p_addr+1
        sta     $FC
        ldy     #0
        lda     ($FB),y
        eor     #$FF
        sta     ($FB),y
        jsr     setname2
        LFSD    1, 1
        lda     #1
        ldx     #0
        ldy     #0
        jsr     LOAD
        LOG     $13
@skip:  jmp     done

fo_reloc:
        jsr     setname1
        LFSD    1, 0
        lda     #0
        ldx     p_addr
        ldy     p_addr+1
        jsr     LOAD
        LOG     $20
        jmp     done

fo_seq: jsr     setname1
        LFSD    2, 2
        jsr     OPEN
        LOG     $30
        ldx     #2
        jsr     CHKIN
        LOG     $31
        lda     p_addr
        sta     $FB
        lda     p_addr+1
        sta     $FC
        lda     #0
        sta     cnt
        sta     cnt+1
@rd:    jsr     CHRIN
        ldy     #0
        sta     ($FB),y
        inc     $FB
        bne     @a
        inc     $FC
@a:     inc     cnt
        bne     @b
        inc     cnt+1
@b:     lda     cnt+1
        cmp     #$90            ; give up after 36 KB
        bcs     @end
        jsr     READST
        beq     @rd
@end:   lda     cnt
        ldx     cnt+1
        LOG     $32
        jsr     CLRCHN
        lda     #2
        jsr     CLOSE
        LOG     $33
        ; sequential write of p_size bytes from the data area
        jsr     setname2
        LFSD    3, 3
        jsr     OPEN
        LOG     $34
        ldx     #3
        jsr     CHKOUT
        LOG     $35
        lda     p_addr
        sta     $FB
        lda     p_addr+1
        sta     $FC
        lda     p_size
        sta     cnt
        lda     p_size+1
        sta     cnt+1
@wr:    lda     cnt
        ora     cnt+1
        beq     @wd
        ldy     #0
        lda     ($FB),y
        jsr     CHROUT
        inc     $FB
        bne     @c
        inc     $FC
@c:     lda     cnt
        bne     @d
        dec     cnt+1
@d:     dec     cnt
        jmp     @wr
@wd:    LOG     $36
        jsr     CLRCHN
        lda     #3
        jsr     CLOSE
        LOG     $37
        jmp     done

; ---------------------------------------------------------------------------------------
; 1: directory load (LOAD "$",8 to $1000)

sc_dir: NAMEC   s_dollar, 1
        LFS     1, 8, 0
        lda     #0
        ldx     #<DATALO
        ldy     #>DATALO
        jsr     LOAD
        LOG     $40
        jmp     done

s_dollar: .byte "$"

; ---------------------------------------------------------------------------------------
; 2: OPEN / CLOSE behaviour and logical file errors

sc_openclose:
        NAMEC   s_seqa, 4
        LFS     2, 8, 2
        jsr     OPEN
        LOG     $50
        NAMEC   s_seqa, 4       ; same logical file again: FILE OPEN
        LFS     2, 8, 2
        jsr     OPEN
        LOG     $51
        ldx     #2
        jsr     CHKIN
        LOG     $52
        jsr     CHRIN
        LOG     $53
        jsr     CLRCHN
        ldx     #9              ; not open
        jsr     CHKIN
        LOG     $54
        ldx     #9
        jsr     CHKOUT
        LOG     $55
        ldx     #2              ; opened for reading
        jsr     CHKOUT
        LOG     $56
        jsr     CLRCHN
        lda     #2
        jsr     CLOSE
        LOG     $57
        lda     #9              ; closing a file that is not open
        jsr     CLOSE
        LOG     $58
        lda     #0              ; OPEN without a file name
        ldx     #0
        ldy     #0
        jsr     SETNAM
        LFS     4, 8, 2
        jsr     OPEN
        LOG     $59
        NAMEC   s_seqa, 4
        LFS     5, 8, 3
        jsr     OPEN
        jsr     CLALL
        LOG     $5A
        ldx     #5              ; closed by CLALL
        jsr     CHKIN
        LOG     $5B
        ; open the directory as a file and read the first bytes
        NAMEC   s_dollar, 1
        LFS     6, 8, 0
        jsr     OPEN
        LOG     $5C
        ldx     #6
        jsr     CHKIN
        ldy     #0
@rd:    sty     tmp
        jsr     CHRIN
        ldy     tmp
        sta     TEXTBASE,y
        iny
        cpy     #32
        bne     @rd
        LOG     $5D
        jsr     CLRCHN
        lda     #6
        jsr     CLOSE
        LOG     $5E
        jmp     done

; file names are PETSCII (shifted letters), as c1541 writes them
s_seqa: .byte   $D3, $C5, $D1, $C1

; ---------------------------------------------------------------------------------------
; 3: command channel

sc_cmd: lda     #0
        ldx     #0
        ldy     #0
        jsr     SETNAM
        LFS     15, 8, 15
        jsr     OPEN
        LOG     $60
        jsr     rdstat          ; reply after drive reset
        lda     #1
        ldx     #<s_i
        ldy     #>s_i
        jsr     sendcmd         ; I: initialize
        jsr     rdstat
        lda     #12
        ldx     #<s_scr
        ldy     #>s_scr
        jsr     sendcmd         ; S:NOSUCHFILE
        jsr     rdstat
        lda     #1
        ldx     #<s_q
        ldy     #>s_q
        jsr     sendcmd         ; unknown command
        jsr     rdstat
        lda     #2
        ldx     #<s_ui
        ldy     #>s_ui
        jsr     sendcmd         ; UI: DOS reset message
        jsr     rdstat
        ; open a missing file on channel 2 and read the error channel
        NAMEC   s_nosuch, 6
        LFS     2, 8, 2
        jsr     OPEN
        LOG     $61
        jsr     rdstat
        LOG     $62
        jsr     CLALL
        jmp     done

s_i:    .byte   "I"
s_scr:  .byte   "S:NOSUCHFILE"
s_q:    .byte   "Q"
s_ui:   .byte   "UI"
s_nosuch: .byte "NOSUCH"

; ---------------------------------------------------------------------------------------
; 4: device not present (device 9 and 4 are not on the bus, 30 is a legal absent device)

sc_nodev:
        NAMEC   s_nosuch, 6
        LFS     1, 9, 0
        lda     #0
        ldx     #<DATALO
        ldy     #>DATALO
        jsr     LOAD
        LOG     $70
        NAMEC   s_nosuch, 6
        LFS     1, 9, 0
        lda     #1
        ldx     #<DATALO
        ldy     #>DATALO
        jsr     LOAD            ; VERIFY
        LOG     $71
        NAMEC   s_nosuch, 6
        LFS     1, 9, 1
        lda     #<DATALO
        sta     $FB
        lda     #>DATALO
        sta     $FC
        lda     #$FB
        ldx     #<(DATALO+16)
        ldy     #>(DATALO+16)
        jsr     SAVE
        LOG     $72
        NAMEC   s_nosuch, 6
        LFS     2, 9, 2
        jsr     OPEN
        LOG     $73
        lda     #2
        jsr     CLOSE
        LOG     $74
        jsr     CLALL
        lda     #0
        ldx     #0
        ldy     #0
        jsr     SETNAM
        LFS     1, 9, 15
        jsr     OPEN
        LOG     $75
        jsr     CLALL
        NAMEC   s_nosuch, 6
        LFS     1, 4, 7
        jsr     OPEN
        LOG     $76
        jsr     CLALL
        NAMEC   s_nosuch, 6
        LFS     1, 30, 0
        lda     #0
        ldx     #<DATALO
        ldy     #>DATALO
        jsr     LOAD
        LOG     $77
        jmp     done

; ---------------------------------------------------------------------------------------
; 5: file not found

sc_nofile:
        NAMEC   s_nosuch, 6
        LFS     1, 8, 0
        lda     #0
        ldx     #<DATALO
        ldy     #>DATALO
        jsr     LOAD
        LOG     $80
        NAMEC   s_nosuch, 6
        LFS     1, 8, 1
        lda     #1
        ldx     #0
        ldy     #0
        jsr     LOAD            ; VERIFY
        LOG     $81
        ; OPEN of a missing file for reading
        NAMEC   s_nosuch, 6
        LFS     2, 8, 2
        jsr     OPEN
        LOG     $82
        ldx     #2
        jsr     CHKIN
        LOG     $83
        jsr     CHRIN
        LOG     $84
        jsr     CLRCHN
        lda     #2
        jsr     CLOSE
        LOG     $85
        lda     #0              ; LOAD without a file name
        ldx     #0
        ldy     #0
        jsr     SETNAM
        LFS     1, 8, 0
        lda     #0
        ldx     #<DATALO
        ldy     #>DATALO
        jsr     LOAD
        LOG     $86
        ; SAVE without a file name
        lda     #0
        ldx     #0
        ldy     #0
        jsr     SETNAM
        LFS     1, 8, 1
        lda     #<DATALO
        sta     $FB
        lda     #>DATALO
        sta     $FC
        lda     #$FB
        ldx     #<(DATALO+16)
        ldy     #>(DATALO+16)
        jsr     SAVE
        LOG     $87
        ; the drive's error channel after the missing file
        lda     #0
        ldx     #0
        ldy     #0
        jsr     SETNAM
        LFS     15, 8, 15
        jsr     OPEN
        jsr     rdstat
        jsr     CLALL
        jmp     done

; ---------------------------------------------------------------------------------------
; 6: several logical files open at once (2 read, 1 write, interleaved), the drive's channel
;    limit and the file table limit

sc_multi:
        lda     #0
        ldx     #0
        ldy     #0
        jsr     SETNAM
        LFS     15, 8, 15
        jsr     OPEN
        LOG     $8F
        NAMEC   s_seqa, 4
        LFS     2, 8, 2
        jsr     OPEN
        LOG     $90
        NAMEC   s_seqb, 4
        LFS     3, 8, 3
        jsr     OPEN
        LOG     $91
        NAMEC   s_multw, 9
        LFS     5, 8, 5
        jsr     OPEN
        LOG     $93
        lda     #8
        sta     cnt
@round: ldx     #2
        jsr     @copy1
        ldx     #3
        jsr     @copy1
        dec     cnt
        bne     @round
        LOG     $94
        lda     #5
        jsr     CLOSE
        lda     #3
        jsr     CLOSE
        lda     #2
        jsr     CLOSE
        LOG     $95
        ; file table limit: ten logical files on the screen device are fine, the eleventh is not
        lda     #1
        sta     lfn
@lim:   lda     #0
        ldx     #0
        ldy     #0
        jsr     SETNAM
        lda     lfn
        ldx     #3
        ldy     #0
        jsr     SETLFS
        jsr     OPEN
        lda     lfn
        cmp     #10
        bcc     @nolog
        LOG     $A0
@nolog: inc     lfn
        lda     lfn
        cmp     #12
        bne     @lim
        jsr     CLALL
        jmp     done

; copy one byte from logical file X to logical file 5
@copy1: jsr     CHKIN
        jsr     CHRIN
        sta     tmp
        jsr     CLRCHN
        ldx     #5
        jsr     CHKOUT
        lda     tmp
        jsr     CHROUT
        jmp     CLRCHN

s_seqb: .byte   $D3, $C5, $D1, $C2
s_multw: .byte  $CD, $D5, $CC, $D4, $D7, ",S,W"

; ---------------------------------------------------------------------------------------
; 7: warm start through the BRK/NMI-STOP handler (RUN/STOP + RESTORE path)

sc_warm:
        sei
        lda     #<hook
        sta     $0302           ; BASIC main loop vector: BASIC calls it once READY. is shown
        lda     #>hook
        sta     $0303
        lda     #$5A
        sta     $C7F0           ; RAM marker, must survive
        lda     #$00
        sta     $031A           ; corrupt the OPEN vector: RESTOR must repair it
        sta     $031B
        lda     #$01
        sta     $0286           ; cursor colour that CINT resets
        jmp     ($0316)         ; BRK vector = KERNAL warm start

hook:   lda     #$77
        sta     $C7F1
        jmp     done
