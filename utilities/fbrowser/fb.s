; KERNAL-041: file browser, a stand-alone PRG for any ml_dos KERNAL and any IEC device (Meatloaf focus).
;
; Uses only the public KERNAL jump table ($FF80-$FFFF) and BASIC entry points A474. Takes 0 bytes of KERNAL ROM.
; See docs/FILE_BROWSER.md.
;
; Layout: PRG at $0801 (BASIC stub, SYS 2061), code from $080D, variables at $3C00, entry store $4000-$9FFF,
; pointer tables $C000 (low) and $C400 (high), load trampoline in the cassette buffer at $033C.

        .setcpu "6502"

CHROUT  = $FFD2
CHRIN   = $FFCF
GETIN   = $FFE4
STOP    = $FFE1
SETLFS  = $FFBA
SETNAM  = $FFBD
OPEN    = $FFC0
CLOSE   = $FFC3
CHKIN   = $FFC6
CLRCHN  = $FFCC
CLALL   = $FFE7
PLOT    = $FFF0
LOAD    = $FFD5

STATUS  = $90
KBLEN   = $C6
KBUF    = $0277
CURSOR  = $CC
DEVNUM  = $BA

ptr     = $FB
ptr2    = $FD

MAXENT  = 1000
LISTROWS = 21
LINEMAX = 40
NAMEMAX = 28
TRAMP   = $033C
TRFLAG  = $036C
TRLEN   = $036E
TRDEV   = $036F
TRNAME  = $0370
STORE   = $4000
STOREEND = $A000
PTRLO   = $C000
PTRHI   = $C400

        .segment "LOADADDR"
        .word $0801

        .segment "STUB"
        .word @next
        .word 10
        .byte $9E, "2061", 0
@next:  .word 0

        .segment "CODE"
start:
        tsx
        stx savesp
        lda #$8E
        jsr CHROUT
        lda #$93
        jsr CHROUT
        lda #0
        sta omode
        sta flen
        sta fbuf
        sta hdr
        lda DEVNUM
        cmp #4
        bcc @d8
        cmp #31
        bcc @dok
@d8:    lda #8
@dok:   sta dev
        jsr refresh

mainloop:
        jsr GETIN
        cmp #0
        beq mainloop
        ldx #0
@find:  cmp keytab,x
        beq @hit
        inx
        cpx #NKEYS
        bne @find
        beq mainloop
@hit:   lda cur
        sta old
        lda cur+1
        sta old+1
        lda hlo,x
        sta ptr2
        lda hhi,x
        sta ptr2+1
        jmp (ptr2)

; ---- keys -------------------------------------------------------------------
quit:
        lda #$93
        jsr CHROUT
        jsr CLALL
        ldx savesp
        txs
        rts

k_up:
        lda cur
        ora cur+1
        beq mainloop
        lda cur
        bne @a
        dec cur+1
@a:     dec cur
        jmp fixview

k_down:
        lda cur
        clc
        adc #1
        tax
        lda cur+1
        adc #0
        cmp cnt+1
        bcc @ok
        bne @no
        cpx cnt
        bcs @no
@ok:    sta cur+1
        stx cur
        jmp fixview
@no:    jmp mainloop

k_pgdn:
        lda cnt
        ora cnt+1
        beq @no
        lda cur
        clc
        adc #LISTROWS
        sta cur
        bcc @c
        inc cur+1
@c:     lda cur+1
        cmp cnt+1
        bcc @fix
        bne @clamp
        lda cur
        cmp cnt
        bcc @fix
@clamp: lda cnt
        sec
        sbc #1
        sta cur
        lda cnt+1
        sbc #0
        sta cur+1
@fix:   jmp fixview
@no:    jmp mainloop

k_pgup:
        lda cur
        sec
        sbc #LISTROWS
        tax
        lda cur+1
        sbc #0
        bcc @zero
        sta cur+1
        stx cur
        jmp fixview
@zero:  lda #0
        sta cur
        sta cur+1
        jmp fixview

k_home:
        lda #0
        sta cur
        sta cur+1
        jmp fixview

k_refresh:
        jsr refresh
        jmp mainloop

; keep the cursor row on screen; redraw the two touched rows, or the whole list when it scrolled
fixview:
        lda cnt
        ora cnt+1
        beq @back
        lda cur+1
        cmp top+1
        bcc @settop
        bne @chk2
        lda cur
        cmp top
        bcc @settop
@chk2:  lda top
        clc
        adc #LISTROWS-1
        sta t2
        lda top+1
        adc #0
        sta t2+1
        lda t2+1
        cmp cur+1
        bcc @settop2
        bne @rows
        lda t2
        cmp cur
        bcc @settop2
@rows:  lda old
        sta ri
        lda old+1
        sta ri+1
        jsr drawrow
        lda cur
        sta ri
        lda cur+1
        sta ri+1
        jsr drawrow
@back:  jmp mainloop
@settop:
        lda cur
        sta top
        lda cur+1
        sta top+1
        jmp @full
@settop2:
        lda cur
        sec
        sbc #LISTROWS-1
        sta top
        lda cur+1
        sbc #0
        sta top+1
@full:  jsr drawall
        jmp mainloop

; ---- device and filter prompts ----------------------------------------------
k_dev:
        jsr msgbegin
        lda #<s_devq
        ldx #>s_devq
        jsr prints
        lda #2
        sta imax
        jsr getline
        bcs @cancel
        lda ilen
        beq @cancel
        lda ibuf
        sec
        sbc #'0'
        cmp #10
        bcs @bad
        ldx ilen
        cpx #2
        bcc @chk
        asl
        sta t
        asl
        asl
        clc
        adc t
        sta t
        lda ibuf+1
        sec
        sbc #'0'
        cmp #10
        bcs @bad
        clc
        adc t
@chk:   cmp #4
        bcc @bad
        cmp #31
        bcs @bad
        ldx dev
        stx odev
        sta dev
        jsr refresh
        lda errp+1
        beq @done
        lda errp
        pha
        lda errp+1
        pha
        lda odev
        sta dev
        jsr refresh
        pla
        tax
        pla
        jsr msg
@done:  jmp mainloop
@bad:   lda #<s_baddev
        ldx #>s_baddev
        jsr msg
        jmp mainloop
@cancel:
        jsr showcount
        jmp mainloop

k_filter:
        jsr msgbegin
        lda #<s_fltq
        ldx #>s_fltq
        jsr prints
        lda #16
        sta imax
        jsr getline
        bcs @cancel
        ldx #0
@cp:    lda ibuf,x
        sta fbuf,x
        beq @cd
        inx
        bne @cp
@cd:    stx flen
        jsr refresh
        jmp mainloop
@cancel:
        jsr showcount
        jmp mainloop

; read a line of at most imax characters into ibuf; carry set on RUN/STOP
getline:
        lda #0
        sta ilen
        sta CURSOR
@k:     jsr GETIN
        cmp #0
        beq @k
        cmp #13
        beq @ok
        cmp #3
        beq @cancel
        cmp #$14
        bne @ch
        ldx ilen
        beq @k
        dec ilen
        lda #$14
        jsr CHROUT
        jmp @k
@ch:    ldx ilen
        cpx imax
        bcs @k
        cmp #$20
        bcc @k
        cmp #$60
        bcs @k
        sta ibuf,x
        inc ilen
        jsr CHROUT
        jmp @k
@ok:    ldx ilen
        lda #0
        sta ibuf,x
        jsr @off
        clc
        rts
@cancel:
        jsr @off
        sec
        rts
@off:   lda #1
        sta CURSOR
        lda $CF             ; blink phase: undo a reverse cursor left on screen
        beq @x
        lda #0
        sta $CF
        lda #$20
        ldy $D3
        sta ($D1),y
@x:     rts

; ---- navigation -------------------------------------------------------------
k_sel:
        lda cnt
        ora cnt+1
        bne @go
        jmp mainloop
@go:    jsr loadsel
        lda etype
        and #$3F
        cmp #4
        beq @dir
        cmp #0
        bne @other
        lda etype
        bmi @splat
        jmp runprg
@splat: lda #<s_splat
        ldx #>s_splat
        jsr msg
        jmp mainloop
@other: pha
        jsr msgbegin
        lda #<s_cant
        ldx #>s_cant
        jsr prints
        pla
        sta t
        asl
        clc
        adc t
        tax
        lda #3
        sta t
@t:     lda tnames,x
        jsr out
        inx
        dec t
        bne @t
        lda #<s_file
        ldx #>s_file
        jsr prints
        jsr padline
        jmp mainloop
@dir:   lda #<s_cd
        ldx #>s_cd
        jsr mkcmd
        jsr cdgo
        jmp mainloop

k_parent:
        lda #0
        sta nbuf
        lda #<s_cdup
        ldx #>s_cdup
        jsr mkcmd
        jsr docmd
        bcs @nodev
        jsr isok
        bcc @good
        lda #0
        sta nbuf
        lda #<s_cdup2
        ldx #>s_cdup2
        jsr mkcmd
        jsr cdgo
        jmp mainloop
@good:  jsr refresh
        jmp mainloop
@nodev: lda #<s_nodev
        ldx #>s_nodev
        jsr msg
        jmp mainloop

; run the prepared change-directory command and refresh, or show why it failed
cdgo:
        jsr docmd
        bcs @nodev
        jsr isok
        bcc @good
        lda sbuf
        cmp #'3'
        bne @show
        lda sbuf+1
        cmp #'1'
        beq @nomount
        cmp #'0'
        beq @nomount
@show:  lda #<sbuf
        ldx #>sbuf
        jmp msg
@nomount:
        lda #<s_nomount
        ldx #>s_nomount
        jmp msg
@good:  jmp refresh
@nodev: lda #<s_nodev
        ldx #>s_nodev
        jmp msg

; selected entry: ri = cur, copy name to nbuf (zero terminated), etype and nl set
loadsel:
        lda cur
        sta ri
        lda cur+1
        sta ri+1
        jsr getent
        ldy #0
        lda (ptr),y
        sta etype
        ldy #3
        lda (ptr),y
        sta nl
        ldx #0
        ldy #4
@c:     cpx nl
        bcs @d
        lda (ptr),y
        sta nbuf,x
        iny
        inx
        bne @c
@d:     lda #0
        sta nbuf,x
        rts

; prefix string (A/X) + nbuf -> cbuf, clen
mkcmd:
        sta ptr2
        stx ptr2+1
        ldy #0
@p:     lda (ptr2),y
        beq @n
        sta cbuf,y
        iny
        bne @p
@n:     ldx #0
@q:     lda nbuf,x
        sta cbuf,y
        beq @e
        iny
        inx
        bne @q
@e:     sty clen
        rts

; send cbuf (clen) on the command channel and read the reply into sbuf; carry set if the device is absent
docmd:
        lda clen
        ldx #<cbuf
        ldy #>cbuf
        jsr SETNAM
        lda #15
        ldx dev
        ldy #15
        jsr SETLFS
        jsr OPEN
        bcs @bad
        ldx #15
        jsr CHKIN
        bcs @bad
        ldy #0
        sty slen
@r:     jsr CHRIN
        cmp #13
        beq @e
        ldy slen
        cpy #38
        bcs @s
        sta sbuf,y
        inc slen
@s:     lda STATUS
        beq @r
@e:     ldy slen
        lda #0
        sta sbuf,y
        jsr CLRCHN
        lda #15
        jsr CLOSE
        clc
        rts
@bad:   jsr CLRCHN
        lda #15
        jsr CLOSE
        sec
        rts

; carry clear when sbuf holds 00 (OK) or 73 (DOS version)
isok:
        lda sbuf
        cmp #'0'
        bne @n
        lda sbuf+1
        cmp #'0'
        beq @ok
@n:     lda sbuf
        cmp #'7'
        bne @bad
        lda sbuf+1
        cmp #'3'
        beq @ok
@bad:   sec
        rts
@ok:    clc
        rts

; ---- load and run -----------------------------------------------------------
runprg:
        lda #<s_check
        ldx #>s_check
        jsr msg
        lda nl
        ldx #<nbuf
        ldy #>nbuf
        jsr SETNAM
        lda #3
        ldx dev
        ldy #3
        jsr SETLFS
        jsr OPEN
        bcs @nodev
        ldx #3
        jsr CHKIN
        bcs @bad
        jsr CHRIN
        sta laddr
        lda STATUS
        bne @bad
        jsr CHRIN
        sta laddr+1
        lda STATUS
        and #$BF
        bne @bad
        jsr @close
        jmp launch
@bad:   jsr @close
        lda #0
        sta clen
        jsr docmd
        bcs @nodev
        jsr isok
        bcc @unread
        lda #<sbuf
        ldx #>sbuf
        jsr msg
        jmp mainloop
@unread:
        lda #<s_badfile
        ldx #>s_badfile
        jsr msg
        jmp mainloop
@nodev: jsr @close
        lda #<s_nodev
        ldx #>s_nodev
        jsr msg
        jmp mainloop
@close: jsr CLRCHN
        lda #3
        jmp CLOSE

; copy the trampoline to the cassette buffer, prefill the keyboard buffer and jump to it
launch:
        lda #<s_loading
        ldx #>s_loading
        jsr msg
        jsr CLALL
        ldx #TRAMPLEN-1
@c:     lda tramp,x
        sta TRAMP,x
        dex
        bpl @c
        ldx #0
@n:     cpx nl
        bcs @nd
        lda nbuf,x
        sta TRNAME,x
        inx
        bne @n
@nd:    lda nl
        sta TRLEN
        lda dev
        sta TRDEV
        lda #0
        sta KBLEN
        sta TRFLAG
        lda #1
        sta omode
        lda laddr
        cmp #1
        bne @sys
        lda laddr+1
        cmp #8
        bne @sys
        sta TRFLAG
        lda #'R'
        jsr out
        lda #'U'
        jsr out
        lda #'N'
        jsr out
        lda #13
        jsr out
        jmp @go
@sys:   lda #'S'
        jsr out
        lda #'Y'
        jsr out
        lda #'S'
        jsr out
        lda #' '
        jsr out
        lda #0
        sta pad
        lda laddr
        ldx laddr+1
        jsr printdec
@go:    lda #0
        sta omode
        lda #$93
        jsr CHROUT
        jmp TRAMP

; copied to $033C; position independent
tramp:
        lda TRLEN
        ldx #<TRNAME
        ldy #>TRNAME
        jsr SETNAM
        lda #1
        ldx TRDEV
        ldy #1
        jsr SETLFS
        lda #0
        jsr LOAD
        bcs @fail
        lda TRFLAG
        beq @r
        stx $2D
        sty $2E
@r:     jmp $A474
@fail:  jmp start
tramp_end:
TRAMPLEN = tramp_end - tramp

; ---- directory read ---------------------------------------------------------
; reset the list and read the directory of dev (filtered by fbuf); errp is set to a message on failure
readdir:
        lda #0
        sta cnt
        sta cnt+1
        sta trunc
        sta hdr
        sta errp
        sta errp+1
        sta fptr
        lda #>STORE
        sta fptr+1
        lda #'$'
        sta cbuf
        lda #1
        sta clen
        lda flen
        beq @nf
        lda #':'
        sta cbuf+1
        ldx #0
@f:     lda fbuf,x
        sta cbuf+2,x
        inx
        cpx flen
        bne @f
        lda #0
        sta cbuf+2,x
        txa
        clc
        adc #2
        sta clen
@nf:    lda clen
        ldx #<cbuf
        ldy #>cbuf
        jsr SETNAM
        lda #2
        ldx dev
        ldy #0
        jsr SETLFS
        jsr OPEN
        bcs @nodev
        ldx #2
        jsr CHKIN
        bcs @nodev
        jsr CHRIN           ; load address
        jsr CHRIN
        lda STATUS
        and #$BF
        bne @nodev
@loop:  jsr STOP
        beq @abort
        jsr CHRIN
        sta t
        jsr CHRIN
        ora t
        sta t2
        lda STATUS
        and #$BF
        bne @done
        lda t2
        beq @done
        jsr CHRIN
        sta blo
        jsr CHRIN
        sta bhi
        ldy #0
@rl:    sty llen
        jsr CHRIN
        cmp #0
        beq @eol
        ldy llen
        cpy #LINEMAX
        bcs @skip
        sta line,y
        iny
@skip:  tax
        lda STATUS
        and #$BF
        bne @done
        jmp @rl
@eol:   ldy llen
        sta line,y
        jsr parseline
        jmp @loop
@abort: lda #<s_abort
        sta errp
        lda #>s_abort
        sta errp+1
        bne @done
@nodev: lda #<s_nodev
        sta errp
        lda #>s_nodev
        sta errp+1
@done:  jsr CLRCHN
        lda #2
        jmp CLOSE

; one listing line in line[0..llen) -> header name or stored entry
parseline:
        lda #0
        sta ishdr
        ldy #0
@f:     cpy llen
        bcs @ret
        lda line,y
        cmp #$12
        bne @q
        sta ishdr
@q:     cmp #'"'
        beq @found
        iny
        bne @f
@ret:   rts
@found: iny
        sty nstart
@g:     cpy llen
        bcs @endn
        lda line,y
        cmp #'"'
        beq @endn
        iny
        bne @g
@endn:  sty nend
        tya
        sec
        sbc nstart
        sta nlen
        lda ishdr
        beq @entry
        ldx #0
        ldy nstart
@h:     cpx nlen
        bcs @hd
        cpx #32
        bcs @hd
        lda line,y
        sta hdr,x
        inx
        iny
        bne @h
@hd:    lda #0
        sta hdr,x
        rts
@entry: ldy nend
        cpy llen
        bcs @sp
        iny
@sp:    cpy llen
        bcs @st
        lda line,y
        cmp #' '
        bne @st
        iny
        bne @sp
@st:    ldx #0
        stx nflags
        lda line,y
        cmp #'*'
        bne @ty
        ldx #$80
        stx nflags
        iny
        lda line,y
@ty:    and #$5F
        ldx #0
@tl:    cmp tchar,x
        beq @got
        inx
        cpx #6
        bne @tl
@got:   stx ntype
@lk:    cpy llen
        bcs @lkd
        lda line,y
        cmp #'<'
        bne @ln
        lda nflags
        ora #$40
        sta nflags
@ln:    iny
        bne @lk
@lkd:   lda ntype
        cmp #4
        beq @store
        lda nlen
        cmp #5
        bcc @store
        clc
        lda nstart
        adc nlen
        sec
        sbc #4
        tay
        lda line,y
        cmp #'.'
        bne @store
        iny
        sty eoff
        ldx #0
@ent:   ldy eoff
        lda #3
        sta ecnt
@cmp:   lda line,y
        and #$5F
        sta et
        lda imgext,x
        and #$5F
        cmp et
        bne @next
        iny
        inx
        dec ecnt
        bne @cmp
        lda #4
        sta ntype
        jmp @store
@next:  txa
        clc
        adc ecnt
        tax
        cpx #30
        bcs @store
        jmp @ent
@store: lda cnt+1
        cmp #>MAXENT
        bcc @room
        bne @full1
        lda cnt
        cmp #<MAXENT
        bcc @room
@full1: jmp @full
@room:  clc
        lda fptr
        adc nlen
        sta ptr
        lda fptr+1
        adc #0
        sta ptr+1
        lda ptr
        clc
        adc #4
        sta ptr
        bcc @h2
        inc ptr+1
@h2:    lda ptr+1
        cmp #>STOREEND
        bcc @h3
        jmp @full
@h3:
        lda cnt
        sta ptr2
        lda cnt+1
        clc
        adc #>PTRLO
        sta ptr2+1
        ldy #0
        lda fptr
        sta (ptr2),y
        lda ptr2+1
        clc
        adc #>(PTRHI-PTRLO)
        sta ptr2+1
        lda fptr+1
        sta (ptr2),y
        lda fptr
        sta ptr
        lda fptr+1
        sta ptr+1
        lda nflags
        ora ntype
        sta (ptr),y
        iny
        lda blo
        sta (ptr),y
        iny
        lda bhi
        sta (ptr),y
        iny
        lda nlen
        sta (ptr),y
        iny
        ldx nstart
@c:     cpx nend
        bcs @cd
        lda line,x
        sta (ptr),y
        iny
        inx
        bne @c
@cd:    tya
        clc
        adc fptr
        sta fptr
        bcc @i
        inc fptr+1
@i:     inc cnt
        bne @r
        inc cnt+1
@r:     rts
@full:  lda #1
        sta trunc
        rts

; ptr = address of entry ri
getent:
        lda ri
        sta ptr2
        lda ri+1
        clc
        adc #>PTRLO
        sta ptr2+1
        ldy #0
        lda (ptr2),y
        sta ptr
        lda ptr2+1
        clc
        adc #>(PTRHI-PTRLO)
        sta ptr2+1
        lda (ptr2),y
        sta ptr+1
        rts

; ---- screen -----------------------------------------------------------------
refresh:
        lda #<s_read
        ldx #>s_read
        jsr msg
        jsr readdir
        lda #0
        sta cur
        sta cur+1
        sta top
        sta top+1
        jsr drawall
        lda errp+1
        bne @e
        jmp showcount
@e:     lda errp
        ldx errp+1
        jmp msg

showcount:
        jsr msgbegin
        lda #0
        sta pad
        lda cnt
        ldx cnt+1
        jsr printdec
        lda #<s_files
        ldx #>s_files
        jsr prints
        lda trunc
        beq @p
        lda #<s_trunc
        ldx #>s_trunc
        jsr prints
@p:     jmp padline

drawall:
        jsr drawhdr
        lda top
        sta ri
        lda top+1
        sta ri+1
        lda #0
        sta rowc
@l:     lda ri+1
        cmp cnt+1
        bcc @row
        bne @blank
        lda ri
        cmp cnt
        bcs @blank
@row:   jsr drawrow
        jmp @n
@blank: lda rowc
        clc
        adc #2
        tax
        ldy #0
        clc
        jsr PLOT
        lda #0
        sta ocnt
        jsr padline
@n:     inc ri
        bne @m
        inc ri+1
@m:     inc rowc
        lda rowc
        cmp #LISTROWS
        bne @l
        ldx #23
        ldy #0
        clc
        jsr PLOT
        lda #0
        sta ocnt
        lda #<s_help
        ldx #>s_help
        jsr prints
        jmp padline

drawhdr:
        ldx #0
        ldy #0
        clc
        jsr PLOT
        lda #0
        sta ocnt
        sta pad
        lda #<s_dev
        ldx #>s_dev
        jsr prints
        lda dev
        ldx #0
        jsr printdec
        lda #<s_sp2
        ldx #>s_sp2
        jsr prints
        lda #<hdr
        ldx #>hdr
        jsr prints
        jsr padline
        ldx #1
        ldy #0
        clc
        jsr PLOT
        lda #0
        sta ocnt
        lda flen
        beq @nf
        lda #<s_flt
        ldx #>s_flt
        jsr prints
        lda #<fbuf
        ldx #>fbuf
        jsr prints
@nf:    jmp padline

; draw list entry ri on its row (highlighted when it is the cursor entry)
drawrow:
        lda ri
        sec
        sbc top
        clc
        adc #2
        tax
        ldy #0
        clc
        jsr PLOT
        lda ri
        cmp cur
        bne @n
        lda ri+1
        cmp cur+1
        bne @n
        lda #$12
        jsr CHROUT
@n:     lda #0
        sta ocnt
        jsr getent
        ldy #1
        lda (ptr),y
        pha
        iny
        lda (ptr),y
        tax
        pla
        pha
        lda #1
        sta pad
        pla
        jsr printdec
        lda #' '
        jsr out
        ldy #0
        lda (ptr),y
        and #$3F
        sta t
        asl
        clc
        adc t
        tax
        lda #3
        sta t
@t:     lda tnames,x
        jsr out
        inx
        dec t
        bne @t
        ldy #0
        lda (ptr),y
        bpl @nsp
        lda #'*'
        bne @fl
@nsp:   and #$40
        beq @bl
        lda #'<'
        bne @fl
@bl:    lda #' '
@fl:    jsr out
        lda #' '
        jsr out
        ldy #3
        lda (ptr),y
        cmp #NAMEMAX+1
        bcc @nl
        lda #NAMEMAX
@nl:    sta nl2
        lda #0
        sta pidx
@nm:    lda pidx
        cmp nl2
        bcs @pad
        clc
        adc #4
        tay
        lda (ptr),y
        cmp #$20
        bcc @q
        cmp #$80
        bcc @ok
        cmp #$A0
        bcs @ok
@q:     lda #'?'
@ok:    jsr out
        inc pidx
        bne @nm
@pad:   jsr padline
        lda #$92
        jmp CHROUT

msgbegin:
        ldx #24
        ldy #0
        clc
        jsr PLOT
        lda #0
        sta ocnt
        rts

msg:
        pha
        txa
        pha
        jsr msgbegin
        pla
        tax
        pla
        jsr prints
        jmp padline

; print the zero-terminated string at ptr2 (A/X on entry for prints), up to column 39
prints:
        sta ptr2
        stx ptr2+1
        ldy #0
        sty pidx
@l:     lda ocnt
        cmp #39
        bcs @d
        ldy pidx
        lda (ptr2),y
        beq @d
        jsr out
        inc pidx
        bne @l
@d:     rts

padline:
        lda ocnt
        cmp #39
        bcs @d
        lda #' '
        jsr out
        jmp padline
@d:      rts

; character out: screen, or the keyboard buffer when omode is set
out:
        stx outx
        ldx omode
        bne @buf
        inc ocnt
        ldx outx
        jmp CHROUT
@buf:   ldx KBLEN
        sta KBUF,x
        inc KBLEN
        ldx outx
        rts

; print 16-bit A (low) / X (high) in decimal; pad=1 right-aligns in five columns
printdec:
        sta num
        stx num+1
        ldx #0
        stx started
@dig:   ldy #0
@sub:   lda num
        sec
        sbc dlo,x
        sta tmp
        lda num+1
        sbc dhi,x
        bcc @got
        sta num+1
        lda tmp
        sta num
        iny
        bne @sub
@got:   cpx #4
        beq @print
        tya
        bne @print
        lda started
        bne @print
        lda pad
        beq @next
        lda #' '
        bne @emit
@print: tya
        clc
        adc #'0'
        ldy #1
        sty started
@emit:  stx pdx
        jsr out
        ldx pdx
@next:  inx
        cpx #5
        bne @dig
        rts

; ---- constants --------------------------------------------------------------
        .segment "RODATA"
dlo:    .byte <10000, <1000, <100, <10, <1
dhi:    .byte >10000, >1000, >100, >10, >1
tchar:  .byte 'P', 'S', 'U', 'R', 'D', 'C'
tnames: .byte "PRGSEQUSRRELDIRCBM???"
imgext: .byte "D64D71D81D80D82T64TAPDNPG64X64"

keytab: .byte $91, $11, $85, $88, $13, $0D, $5F, $14, $44, $2F, $52, $03
NKEYS = * - keytab
hlo:    .byte <k_up, <k_down, <k_pgdn, <k_pgup, <k_home, <k_sel, <k_parent, <k_parent, <k_dev, <k_filter, <k_refresh, <quit
hhi:    .byte >k_up, >k_down, >k_pgdn, >k_pgup, >k_home, >k_sel, >k_parent, >k_parent, >k_dev, >k_filter, >k_refresh, >quit

s_dev:      .byte "DEV ", 0
s_sp2:      .byte "  ", 0
s_flt:      .byte "FILTER ", 0
s_help:     .byte "RET:OPEN <-:UP D:DEV /:FILTER R:REFR", 0
s_files:    .byte " FILES", 0
s_trunc:    .byte " (TRUNCATED, USE /)", 0
s_read:     .byte "READING...", 0
s_devq:     .byte "DEVICE (4-30)? ", 0
s_fltq:     .byte "FILTER? ", 0
s_cd:       .byte "CD:", 0
s_cdup:     .byte "CD:..", 0
s_cdup2:    .byte "CD:_", 0
s_check:    .byte "CHECKING FILE...", 0
s_loading:  .byte "LOADING...", 0
s_cant:     .byte "CANNOT RUN ", 0
s_file:     .byte " FILE", 0
s_splat:    .byte "FILE NOT CLOSED (SPLAT)", 0
s_nodev:    .byte "DEVICE NOT PRESENT", 0
s_baddev:   .byte "DEVICE MUST BE 4-30", 0
s_abort:    .byte "STOPPED", 0
s_nomount:  .byte "MOUNT NOT SUPPORTED BY DEVICE", 0
s_badfile:  .byte "EMPTY OR UNREADABLE FILE", 0

; ---- variables --------------------------------------------------------------
        .segment "BSS"
dev:    .res 1
odev:   .res 1
savesp: .res 1
cur:    .res 2
top:    .res 2
old:    .res 2
cnt:    .res 2
ri:     .res 2
fptr:   .res 2
trunc:  .res 1
ocnt:   .res 1
omode:  .res 1
pad:    .res 1
outx:   .res 1
started: .res 1
num:    .res 2
tmp:    .res 1
pdx:    .res 1
pidx:   .res 1
rowc:   .res 1
t:      .res 1
t2:     .res 2
errp:   .res 2
hdr:    .res 34
line:   .res LINEMAX+2
llen:   .res 1
ishdr:  .res 1
nstart: .res 1
nend:   .res 1
nlen:   .res 1
ntype:  .res 1
nflags: .res 1
blo:    .res 1
bhi:    .res 1
eoff:   .res 1
ecnt:   .res 1
et:     .res 1
etype:  .res 1
nl:     .res 1
nl2:    .res 1
nbuf:   .res LINEMAX+2
cbuf:   .res 48
clen:   .res 1
sbuf:   .res 42
slen:   .res 1
ibuf:   .res 20
ilen:   .res 1
imax:   .res 1
fbuf:   .res 20
flen:   .res 1
laddr:  .res 2
