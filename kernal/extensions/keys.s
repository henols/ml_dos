; =============================================================================
; keys.s - function key shortcuts (KERNAL-036), assembled only with -D KEYS (make keys-config).
;
; New code (no Commodore/DolffyDOS counterpart). See docs/KEYBOARD_SHORTCUTS.md.
;
; Called by wedge_basin when BASIC is about to read a direct-mode line from the screen editor. It waits
; for a key; when the first key is F1..F8 ($85..$8C) and mapped, the key queue is replaced by the mapped
; text, which the screen editor then reads as if it had been typed. Anything else is left untouched.
; GET, GETIN, INPUT, machine code applications and the joystick never pass through here.
; =============================================================================

KEYS_MAX = 10                   ; the keyboard queue (keyd) holds 10 characters

.macro fkey text, cr
        .local s, e
        .byte e - s
s:
        .byte text
        .ifnblank cr
        .byte 13
        .endif
e:
        .assert e - s <= KEYS_MAX, error, "fkey: entry longer than the 10 byte keyboard queue"
.endmacro

; ---- table: per key a length byte (0 = unmapped) and the text ---------------
        .segment "KEYS_A"
keys_tab:
        .include "keymap.inc"

; ---- code -------------------------------------------------------------------
        .segment "KEYS_B"
wedge_keys:
keys_wait:
        lda ndx             ; wait for a key like the screen editor does (cursor keeps blinking)
        sta blnsw
        sta autodn
        beq keys_wait
        lda keyd
        sec
        sbc #$85            ; F1..F8 = $85..$8C
        cmp #8
        bcs keys_done
        cmp #4              ; codes $85..$88 = F1 F3 F5 F7, $89..$8C = F2 F4 F6 F8
        bcc keys_odd
        and #3
        asl
        ora #1
        bne keys_idx
keys_odd:
        asl                 ; entry number: F1=0 F2=1 F3=2 ...
keys_idx:
        tax
        ldy #0
keys_skip:
        dex                 ; step over the entries before the key
        bmi keys_found
        tya
        sec
        adc keys_tab,y
        tay
        bcc keys_skip
keys_found:
        lda keys_tab,y      ; length, 0 = unmapped
        beq keys_done
        cmp xmax            ; never more than the queue size an application set
        bcc keys_ok
        lda xmax
        beq keys_done
keys_ok:
        sta wedge_tmp2
        ldx #0
        sei
keys_cp:
        iny
        lda keys_tab,y
        sta keyd,x
        inx
        cpx wedge_tmp2
        bne keys_cp
        stx ndx
        cli
keys_done:
        ldx wedge_tmp       ; X as inlin left it
        jmp nbasin          ; returns to wedge_basin
