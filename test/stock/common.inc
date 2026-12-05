; Shared definitions for the stock KERNAL regression programs (test/stock/stock.s).

; KERNAL jump table
SETMSG = $FF90
READST = $FFB7
SETLFS = $FFBA
SETNAM = $FFBD
OPEN   = $FFC0
CLOSE  = $FFC3
CHKIN  = $FFC6
CHKOUT = $FFC9
CLRCHN = $FFCC
CHRIN  = $FFCF
CHROUT = $FFD2
LOAD   = $FFD5
SAVE   = $FFD8
CLALL  = $FFE7

STATUS = $90            ; KERNAL I/O status byte

; Memory map of the test program
PARAMS   = $0900        ; parameter block patched in by the harness
CODEBASE = $0A00
VARS     = $C800
LOGBASE  = $CC00        ; [0] = record count, records from LOGBASE+1
TEXTBASE = $CE00        ; text lines (error channel replies), $0D separated, $00 terminated
POISON   = $E7          ; fill value of the data area before each run
DATALO   = $2000        ; data area poisoned before each run: $2000-$AFFF
DATAPAGES = $90

; Parameter block layout (offsets are mirrored in test/stock_suite.py)
;   +0 scenario id, +1 mode, +2 device, +3 name1 length, +4..+27 name1,
;   +28 name2 length, +29..+52 name2, +53/+54 address, +55/+56 size
