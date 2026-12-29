; =============================================================================
; defdev.s - default device for LOAD/SAVE/VERIFY (KERNAL-037), assembled with -D WEDGE -D DEFDEV
; (make defdev-config). New code. See docs/DEFAULT_DEVICE.md.
;
; BASIC's LOAD/SAVE/VERIFY pass device 1 (the keyboard/tape slot) to SETLFS when the program gives
; no ",device". With a default device set in wedge_dev ($0313, written by the wedge's "@<n>" or POKE),
; the LOAD and SAVE vectors (iload $0330, isave $0332) replace that 1 by the default and then run the
; stock routines. Every other device number (0, 2..30), so any explicit ",8", ",9" or printer
; number, passes through unchanged. $0313 = 0 (the reset state, or "@0") keeps the stock behaviour.
; The rewritten device number stays in fa ($BA) after the call.
; =============================================================================

        .segment "DEFDEV"
defdev_load:
        jsr defdev_fix
        jmp nload
defdev_save:
        jsr defdev_fix
        jmp nsave
defdev_fix:
        pha                 ; A carries the LOAD/VERIFY flag
        lda fa
        cmp #1              ; device 1: none given by the program
        bne defdev_done
        lda wedge_dev       ; no default set: stock behaviour
        beq defdev_done
        sta fa
defdev_done:
        pla
        rts
