.feature labels_without_colons, pc_assignment
.include "config.inc"

.include "declare.s"
.include "editor.1.s"
.include "editor.2.s"
.include "editor.3.s"
.include "serial4.0.s"
.include "rs232trans.s"
.include "rs232rcvr.s"
.include "rs232inout.s"
.include "messages.s"
.include "channelio.s"
.include "openchannel.s"
.include "close.s"
.include "clall.s"
.include "open.s"
.include "load.s"
.include "save.s"
.include "time.s"
.include "errorhandler.s"
.ifdef NOTAPE
.include "extensions/notape.s"
.else
.include "tapefile.s"
.include "tapecontrol.s"
.include "read.s"
.include "write.s"
.endif
.include "init.s"
.include "rs232nmi.s"
.include "irqfile.s"
.include "patches.s"
.include "vectors.s"

.ifdef JIFFY_IEC_STATE
.include "jiffy/iecstate.s"
.endif

.ifdef WEDGE
.include "extensions/wedge.s"
.endif

.ifdef DEFDEV
.include "extensions/defdev.s"
.endif

.ifdef UTILS
.include "extensions/utils.s"
.endif

.ifdef MLEXT
.ifndef WEDGE
.error "MLEXT needs WEDGE (make meatloaf-config)"
.endif
.ifdef UTILS
.error "MLEXT and UTILS share the free ROM runs $F72F/$F76C"
.endif
.ifdef KEYS
.error "MLEXT and KEYS share the free ROM runs $F72F/$F76C"
.endif
.include "extensions/meatloaf.s"
.endif

.ifdef KEYS
.ifndef WEDGE
.error "KEYS needs WEDGE (make keys-config)"
.endif
.include "extensions/keys.s"
.endif

.ifdef JIFFY_SEND
.include "jiffy/jiffy_send.s"
.include "jiffy/jiffy_sendgate.s"
.endif
