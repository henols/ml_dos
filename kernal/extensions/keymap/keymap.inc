; =============================================================================
; keymap/keymap.inc - function key mapping (KERNAL-036). Edit it, or copy it to a directory and build with
; make keys-config KEYMAP_DIR=<dir>.
;
; One line per key, in the order F1 F2 F3 F4 F5 F6 F7 F8 (F2/F4/F6/F8 are SHIFT+F1/F3/F5/F7).
;   fkey "text"      the text is typed at the prompt
;   fkey "text", 1   the text is typed and followed by RETURN
;   fkey {"A", 34, "B"}  braces allow commas (34 is the quote character)
;   fkey ""          unmapped: the key keeps its stock behaviour
; Text: uppercase ASCII only (it is stored as PETSCII). At most KEYS_MAX (10) bytes with the RETURN
; (the size of the keyboard queue), and all eight entries together at most 59 bytes plus the 8 length
; bytes (the free ROM at $F72F); the build fails on overflow.
; =============================================================================
        fkey "@$", 1            ; F1  directory
        fkey "@", 1             ; F2  drive status
        fkey {"LOAD", 34, "*", 34, ",8"}, 1 ; F3  load first file (10 bytes: the longest entry)
        fkey "@I", 1            ; F4  initialise the drive
        fkey "RUN", 1           ; F5
        fkey "LIST", 1          ; F6
        fkey ""                 ; F7
        fkey ""                 ; F8
