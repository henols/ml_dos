; Build configuration flags (KERNAL-015). tools/build_config.py passes -D CONFIG_<NAME>=1.
; Every flag defaults to 0, so STOCK assembles to the unmodified 901227-03 image.
; Feature code goes behind ".if CONFIG_<NAME>" in kernal/jiffy/ and kernal/extensions/.
.ifndef CONFIG_JIFFY
CONFIG_JIFFY = 0
.endif
.ifndef CONFIG_MEATLOAF
CONFIG_MEATLOAF = 0
.endif
.ifndef CONFIG_DEBUG
CONFIG_DEBUG = 0
.endif
