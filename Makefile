all:
	ca65 -g basic/basic.s
	ca65 -g kernal/kernal.s
	ld65 -C rom.cfg -o rom.bin basic/basic.o kernal/kernal.o -Ln rom.txt -m rom.map
	# if it's the unchanged 901226-01 image, use old checksum algorithm
	sh -c "if [ $$(crc32 basic.bin) = cfdebff8 ]; then \
		python3 checksum.py --old basic.bin 0xa0 0x1f52; \
	else \
		python3 checksum.py --new basic.bin 0xa0 0x1f52; \
	fi"
	python3 checksum.py --new kernal.bin 0xe0 0x4ac

clean:
	rm -f basic/basic.o kernal/kernal.o basic.bin kernal.bin rom.bin
	rm -rf $(addprefix build/,$(CONFIGS))
	rm -rf build/jiffy

# Build configurations (KERNAL-015): output in build/<CONFIG>/. See docs/BUILD_CONFIGS.md.
CONFIGS := STOCK JIFFY MEATLOAF DEBUG
CONFIG ?= STOCK
config:
	python3 tools/build_config.py $(CONFIG)

configs:
	@for c in $(CONFIGS); do python3 tools/build_config.py $$c --quiet || exit 1; done

config-test:
	python3 test/test_build_config.py -v

# NOTAPE configuration (issue #24): KERNAL without the cassette code. Output in build/jiffy/ only;
# the STOCK files in the repository root are never touched.
jiffy-config: all
	mkdir -p build/jiffy
	python3 tools/gen-stock-syms.py rom.txt kernal.bin build/jiffy/stock_syms.inc
	ca65 -g -D NOTAPE basic/basic.s -o build/jiffy/basic.o
	ca65 -g -D NOTAPE -D JIFFY_DETECT -D JIFFY_ACPTR -D JIFFY_LOAD kernal/kernal.s -o build/jiffy/kernal.o
	ca65 -g -I kernal/jiffy -I build/jiffy kernal/jiffy/jiffy_detect.s -o build/jiffy/jiffy_detect.o
	ca65 -g -I kernal/jiffy -I build/jiffy kernal/jiffy/jiffy_recv.s -o build/jiffy/jiffy_recv.o
	ca65 -g -I kernal/jiffy -I build/jiffy kernal/jiffy/jiffy_error.s -o build/jiffy/jiffy_error.o
	ca65 -g -I kernal/jiffy -I build/jiffy kernal/jiffy/jiffy_load.s -o build/jiffy/jiffy_load.o
	cd build/jiffy && ld65 -C ../../rom-jiffy.cfg -o rom.bin -m rom.map -Ln rom.lbl basic.o kernal.o jiffy_detect.o jiffy_recv.o jiffy_error.o jiffy_load.o
	cd build/jiffy && if [ "$$(crc32 basic.bin)" = cfdebff8 ]; then \
		python3 ../../checksum.py --old basic.bin 0xa0 0x1f52; \
	else \
		python3 ../../checksum.py --new basic.bin 0xa0 0x1f52; \
	fi
	python3 tools/notape-balance.py build/jiffy/kernal.bin kernal.bin
	test `wc -c < build/jiffy/kernal.bin` -eq 8192

# NOTAPE + fast IEC send (KERNAL-021, JIFFY_SEND): splices kernal/jiffy/jiffy_send.s into isour. Output in
# build/jiffy-send/ only. See docs/IEC_SEND.md.
jiffy-send-config: all
	mkdir -p build/jiffy-send
	ca65 -g -D NOTAPE -D JIFFY_SEND basic/basic.s -o build/jiffy-send/basic.o
	python3 tools/gen-stock-syms.py rom.txt kernal.bin build/jiffy-send/stock_syms.inc
	ca65 -g -D NOTAPE -D JIFFY_DETECT -D JIFFY_ACPTR -D JIFFY_SEND kernal/kernal.s -o build/jiffy-send/kernal.o
	ca65 -g -D JIFFY_DETECT_LISTEN -I kernal/jiffy -I build/jiffy-send kernal/jiffy/jiffy_detect.s -o build/jiffy-send/jiffy_detect.o
	ca65 -g -I kernal/jiffy -I build/jiffy-send kernal/jiffy/jiffy_recv.s -o build/jiffy-send/jiffy_recv.o
	ca65 -g -I kernal/jiffy -I build/jiffy-send kernal/jiffy/jiffy_error.s -o build/jiffy-send/jiffy_error.o
	cd build/jiffy-send && ld65 -C ../../rom-jiffy.cfg -o rom.bin -m rom.map -Ln rom.lbl basic.o kernal.o jiffy_detect.o jiffy_recv.o jiffy_error.o
	cd build/jiffy-send && if [ "$$(crc32 basic.bin)" = cfdebff8 ]; then \
		python3 ../../checksum.py --old basic.bin 0xa0 0x1f52; \
	else \
		python3 ../../checksum.py --new basic.bin 0xa0 0x1f52; \
	fi
	python3 tools/notape-balance.py build/jiffy-send/kernal.bin kernal.bin
	test `wc -c < build/jiffy-send/kernal.bin` -eq 8192
	python3 tools/rom_budget.py --cfg rom-jiffy.cfg --map build/jiffy-send/rom.map --bin build/jiffy-send/kernal.bin --labels build/jiffy-send/rom.lbl --check

KEYMAP_DIR ?= kernal/extensions/keymap

wedge-config: all
	mkdir -p build/wedge
	ca65 -g -D NOTAPE -D JIFFY_SEND basic/basic.s -o build/wedge/basic.o
	python3 tools/gen-stock-syms.py rom.txt kernal.bin build/wedge/stock_syms.inc
	ca65 -g -D NOTAPE -D JIFFY_DETECT -D JIFFY_ACPTR -D JIFFY_SEND -D WEDGE kernal/kernal.s -o build/wedge/kernal.o
	ca65 -g -D JIFFY_DETECT_LISTEN -I kernal/jiffy -I build/wedge kernal/jiffy/jiffy_detect.s -o build/wedge/jiffy_detect.o
	ca65 -g -I kernal/jiffy -I build/wedge kernal/jiffy/jiffy_recv.s -o build/wedge/jiffy_recv.o
	ca65 -g -I kernal/jiffy -I build/wedge kernal/jiffy/jiffy_error.s -o build/wedge/jiffy_error.o
	cd build/wedge && ld65 -C ../../rom-jiffy.cfg -o rom.bin -m rom.map -Ln rom.lbl basic.o kernal.o jiffy_detect.o jiffy_recv.o jiffy_error.o
	cd build/wedge && if [ "$$(crc32 basic.bin)" = cfdebff8 ]; then \
		python3 ../../checksum.py --old basic.bin 0xa0 0x1f52; \
	else \
		python3 ../../checksum.py --new basic.bin 0xa0 0x1f52; \
	fi
	python3 tools/notape-balance.py build/wedge/kernal.bin kernal.bin
	test `wc -c < build/wedge/kernal.bin` -eq 8192
	python3 tools/rom_budget.py --cfg rom-jiffy.cfg --map build/wedge/rom.map --bin build/wedge/kernal.bin --labels build/wedge/rom.lbl --vector-override 16=wedge_basin --check
	python3 tools/wedge-check.py build/wedge/rom.lbl

defdev-config: all
	mkdir -p build/defdev
	ca65 -g -D NOTAPE -D JIFFY_SEND basic/basic.s -o build/defdev/basic.o
	python3 tools/gen-stock-syms.py rom.txt kernal.bin build/defdev/stock_syms.inc
	ca65 -g -D NOTAPE -D JIFFY_DETECT -D JIFFY_ACPTR -D JIFFY_SEND -D WEDGE -D DEFDEV kernal/kernal.s -o build/defdev/kernal.o
	ca65 -g -D JIFFY_DETECT_LISTEN -I kernal/jiffy -I build/defdev kernal/jiffy/jiffy_detect.s -o build/defdev/jiffy_detect.o
	ca65 -g -I kernal/jiffy -I build/defdev kernal/jiffy/jiffy_recv.s -o build/defdev/jiffy_recv.o
	ca65 -g -I kernal/jiffy -I build/defdev kernal/jiffy/jiffy_error.s -o build/defdev/jiffy_error.o
	cd build/defdev && ld65 -C ../../rom-jiffy.cfg -o rom.bin -m rom.map -Ln rom.lbl basic.o kernal.o jiffy_detect.o jiffy_recv.o jiffy_error.o
	cd build/defdev && if [ "$$(crc32 basic.bin)" = cfdebff8 ]; then \
		python3 ../../checksum.py --old basic.bin 0xa0 0x1f52; \
	else \
		python3 ../../checksum.py --new basic.bin 0xa0 0x1f52; \
	fi
	python3 tools/notape-balance.py build/defdev/kernal.bin kernal.bin
	test `wc -c < build/defdev/kernal.bin` -eq 8192
	python3 tools/rom_budget.py --cfg rom-jiffy.cfg --map build/defdev/rom.map --bin build/defdev/kernal.bin --labels build/defdev/rom.lbl --vector-override 16=wedge_basin --vector-override 28=defdev_load --vector-override 30=defdev_save --check
	python3 tools/wedge-check.py build/defdev/rom.lbl

util-config: all
	mkdir -p build/util
	ca65 -g -D NOTAPE -D JIFFY_SEND basic/basic.s -o build/util/basic.o
	python3 tools/gen-stock-syms.py rom.txt kernal.bin build/util/stock_syms.inc
	ca65 -g -D NOTAPE -D JIFFY_DETECT -D JIFFY_ACPTR -D JIFFY_SEND -D WEDGE -D DEFDEV -D UTILS kernal/kernal.s -o build/util/kernal.o
	ca65 -g -D JIFFY_DETECT_LISTEN -I kernal/jiffy -I build/util kernal/jiffy/jiffy_detect.s -o build/util/jiffy_detect.o
	ca65 -g -I kernal/jiffy -I build/util kernal/jiffy/jiffy_recv.s -o build/util/jiffy_recv.o
	ca65 -g -I kernal/jiffy -I build/util kernal/jiffy/jiffy_error.s -o build/util/jiffy_error.o
	cd build/util && ld65 -C ../../rom-jiffy.cfg -o rom.bin -m rom.map -Ln rom.lbl basic.o kernal.o jiffy_detect.o jiffy_recv.o jiffy_error.o
	cd build/util && if [ "$$(crc32 basic.bin)" = cfdebff8 ]; then \
		python3 ../../checksum.py --old basic.bin 0xa0 0x1f52; \
	else \
		python3 ../../checksum.py --new basic.bin 0xa0 0x1f52; \
	fi
	python3 tools/notape-balance.py build/util/kernal.bin kernal.bin
	test `wc -c < build/util/kernal.bin` -eq 8192
	python3 tools/rom_budget.py --cfg rom-jiffy.cfg --map build/util/rom.map --bin build/util/kernal.bin --labels build/util/rom.lbl --vector-override 16=wedge_basin --vector-override 28=defdev_load --vector-override 30=defdev_save --check
	python3 tools/wedge-check.py build/util/rom.lbl

meatloaf-config: all
	mkdir -p build/meatloaf
	ca65 -g -D NOTAPE -D JIFFY_SEND basic/basic.s -o build/meatloaf/basic.o
	python3 tools/gen-stock-syms.py rom.txt kernal.bin build/meatloaf/stock_syms.inc
	ca65 -g -D NOTAPE -D JIFFY_DETECT -D JIFFY_ACPTR -D JIFFY_SEND -D WEDGE -D DEFDEV -D MLEXT kernal/kernal.s -o build/meatloaf/kernal.o
	ca65 -g -D JIFFY_DETECT_LISTEN -I kernal/jiffy -I build/meatloaf kernal/jiffy/jiffy_detect.s -o build/meatloaf/jiffy_detect.o
	ca65 -g -I kernal/jiffy -I build/meatloaf kernal/jiffy/jiffy_recv.s -o build/meatloaf/jiffy_recv.o
	ca65 -g -I kernal/jiffy -I build/meatloaf kernal/jiffy/jiffy_error.s -o build/meatloaf/jiffy_error.o
	cd build/meatloaf && ld65 -C ../../rom-jiffy.cfg -o rom.bin -m rom.map -Ln rom.lbl basic.o kernal.o jiffy_detect.o jiffy_recv.o jiffy_error.o
	cd build/meatloaf && if [ "$$(crc32 basic.bin)" = cfdebff8 ]; then \
		python3 ../../checksum.py --old basic.bin 0xa0 0x1f52; \
	else \
		python3 ../../checksum.py --new basic.bin 0xa0 0x1f52; \
	fi
	python3 tools/notape-balance.py build/meatloaf/kernal.bin kernal.bin
	test `wc -c < build/meatloaf/kernal.bin` -eq 8192
	python3 tools/rom_budget.py --cfg rom-jiffy.cfg --map build/meatloaf/rom.map --bin build/meatloaf/kernal.bin --labels build/meatloaf/rom.lbl --vector-override 16=wedge_basin --vector-override 28=defdev_load --vector-override 30=defdev_save --check
	python3 tools/wedge-check.py build/meatloaf/rom.lbl

keys-config: all
	mkdir -p build/keys
	ca65 -g -D NOTAPE -D JIFFY_SEND basic/basic.s -o build/keys/basic.o
	python3 tools/gen-stock-syms.py rom.txt kernal.bin build/keys/stock_syms.inc
	ca65 -g -D NOTAPE -D JIFFY_DETECT -D JIFFY_ACPTR -D JIFFY_SEND -D WEDGE -D KEYS -I $(KEYMAP_DIR) kernal/kernal.s -o build/keys/kernal.o
	ca65 -g -D JIFFY_DETECT_LISTEN -I kernal/jiffy -I build/keys kernal/jiffy/jiffy_detect.s -o build/keys/jiffy_detect.o
	ca65 -g -I kernal/jiffy -I build/keys kernal/jiffy/jiffy_recv.s -o build/keys/jiffy_recv.o
	ca65 -g -I kernal/jiffy -I build/keys kernal/jiffy/jiffy_error.s -o build/keys/jiffy_error.o
	cd build/keys && ld65 -C ../../rom-jiffy.cfg -o rom.bin -m rom.map -Ln rom.lbl basic.o kernal.o jiffy_detect.o jiffy_recv.o jiffy_error.o
	cd build/keys && if [ "$$(crc32 basic.bin)" = cfdebff8 ]; then \
		python3 ../../checksum.py --old basic.bin 0xa0 0x1f52; \
	else \
		python3 ../../checksum.py --new basic.bin 0xa0 0x1f52; \
	fi
	python3 tools/notape-balance.py build/keys/kernal.bin kernal.bin
	test `wc -c < build/keys/kernal.bin` -eq 8192
	python3 tools/rom_budget.py --cfg rom-jiffy.cfg --map build/keys/rom.map --bin build/keys/kernal.bin --labels build/keys/rom.lbl --vector-override 16=wedge_basin --check
	python3 tools/wedge-check.py build/keys/rom.lbl

jiffy-send-test: jiffy-send-config
	python3 test/test_jiffy_send.py
	python3 test/test_jiffy_send_vice.py

# SAVE through the fast send path (KERNAL-023). See docs/IEC_SEND.md.
jiffy-save-test: jiffy-send-config
	python3 test/test_jiffy_save_vice.py

# Recovery after a failed fast transfer (KERNAL-024). See docs/ERROR_RECOVERY.md.
jiffy-error-test: jiffy-config jiffy-send-config
	python3 test/test_jiffy_recv.py
	python3 test/test_jiffy_send.py
	python3 test/test_jiffy_fault_vice.py

# ROM space budget: occupancy report plus overflow, gap and entry point checks (KERNAL-014).
# See docs/ROM_BUDGET.md. ROM_BUDGET_ARGS=--analyze adds unused/duplicate findings.
ROM_BUDGET_ARGS ?=
rom-budget: all
	mkdir -p build
	python3 tools/rom_budget.py --check $(ROM_BUDGET_ARGS) | tee build/rom-budget.txt

# ROM savings per configuration vs docs/rom-baseline.json (KERNAL-033). See docs/ROM_OPTIMIZATION.md.
rom-savings: all jiffy-config jiffy-send-config wedge-config defdev-config util-config keys-config meatloaf-config
	python3 test/test_rom_savings.py
	python3 tools/rom_savings.py --compare

budget-test:
	python3 test/test_rom_budget.py -v

removal-eval: all jiffy-config
	mkdir -p build
	python3 tools/removal_eval.py --check | tee build/removal-eval.txt

removal-test: all jiffy-config
	python3 test/test_removal_docs.py -v

notape-test: all jiffy-config
	python3 test/test_notape.py -v
	python3 test/test_notape_vice.py -v
	python3 test/test_jiffy_detect.py
	python3 test/test_jiffy_detect_vice.py -v
	python3 tools/rom_budget.py --cfg rom-jiffy.cfg --map build/jiffy/rom.map --bin build/jiffy/kernal.bin --labels build/jiffy/rom.lbl --check
	python3 tools/check-layout.py --kernal build/jiffy/kernal.bin --basic build/jiffy/basic.bin --cfg rom-jiffy.cfg

tools-check:
	tools/check-tools.sh

dolffydos:
	tools/dolffydos.sh

# Reference baseline of the unmodified DolffyDOS Plain ROM; results in build/dolffydos-baseline/.
# Set JIFFY_DRIVE_ROM=<licensed JiffyDOS 1541 ROM> to run the jiffy-serial tests.
dolffydos-baseline:
	tools/dolffydos-baseline.sh

vice-smoke: all
	tools/vice-smoke.sh

baseline:
	tools/baseline.sh

venv:
	python3 -m venv .venv
	.venv/bin/pip install -r tools/requirements.txt

# IEC LOAD/SAVE test in headless VICE on a 1541 drive, compared
# with the stock KERNAL. Test another image with KERNAL=<file>. See test/iec_test.py.
KERNAL ?= kernal.bin
iec-test:
	$(if $(filter kernal.bin,$(KERNAL)),$(MAKE) all)
	python3 test/iec_test.py --kernal $(KERNAL)

# KERNAL-020: JIFFY kernal receive path in VICE (stock 1541; JiffyDOS drive if JIFFY_DRIVE_ROM is set,
# else SKIPPED). See test/jiffy_recv_test.py.
recv-test: jiffy-config
	python3 test/jiffy_recv_test.py --kernal build/jiffy/kernal.bin

# KERNAL-027: optional IEC protocol trace (off by default, not part of CI). Needs x64sc; exits 2
# (SKIPPED) without it. Output: build/trace/<name>.jsonl and .json. See docs/PROTOCOL_TRACE.md.
TRACE_KERNAL ?= build/jiffy/kernal.bin
# TRACE_ARGS example: --drive --disk test.d64 --keys 'load"*",8\\n' (with a JiffyDOS drive: --drive-rom <file>)
TRACE_ARGS ?=
iec-trace: jiffy-config
	mkdir -p build/trace
	python3 tools/iec_trace.py capture --kernal $(TRACE_KERNAL) $(TRACE_ARGS) -o build/trace/trace.jsonl
	python3 tools/iec_decode.py decode build/trace/trace.jsonl -o build/trace/trace.json

# KERNAL-026 compatibility matrix (data, system, protocol cells x stock/JiffyDOS drive x PAL/NTSC).
# ~25 min. COMPAT_ARGS e.g. "--only Protocol" or "--require-jiffy". Report: build/compat/report.md.
compat-test: jiffy-send-config
	python3 test/compat_matrix.py $(COMPAT_ARGS)

# KERNAL-042 documentation checks (links, sections, make targets, index).
docs-check:
	python3 test/test_docs.py -v

harness-test:
	python3 test/test_harness.py -v
	python3 test/test_jiffy_compare.py -v
	python3 test/test_layout.py -v
	python3 test/test_ci_report.py -v
	python3 test/test_ci_guard.py -v
	python3 test/test_build_config.py -v
	python3 test/test_iec_state.py
	python3 test/test_jiffy_contract.py
	python3 test/test_jiffy_timing.py
	python3 test/test_jiffy_recv.py
	python3 test/test_kernal_api.py
	python3 test/test_iec_trace.py
	python3 test/test_jiffy_load.py

# KERNAL-016: assemble the ca65 JiffyDOS port at the upstream addresses and compare it with the
# ACME build of the pinned DolffyDOS (see docs/JIFFY_PROVENANCE.md). Not part of the ROM image.
jiffy-port: all
	python3 tools/jiffy_compare.py

# KERNAL-019: measure the transfer windows in VICE on PAL and NTSC (needs x64sc).
jiffy-vice-test: all
	python3 test/test_jiffy_vice.py -v

# KERNAL-019: static cycle budgets and page-placement rules for the transfer cores.
jiffy-timing: all
	python3 tools/jiffy_timing.py

# Static ROM layout checks (no emulator). LAYOUT_ARGS=--stock also requires the stock
# hashes, jump table and vectors.
LAYOUT_ARGS ?=
layout-check: all
	python3 tools/check-layout.py $(LAYOUT_ARGS)

# CI gate: STEPS="build=0 stock-test=1"; JIFFY_DIR=build/dolffydos-baseline adds the JiffyDOS
# results (SKIPPED without a ROM); CI_ARGS=--require-jiffy is release validation.
STEPS ?=
JIFFY_DIR ?=
CI_ARGS ?=
ci-gate:
	python3 tools/ci-report.py $(foreach s,$(STEPS),--step $(s)) $(if $(JIFFY_DIR),--jiffy-dir $(JIFFY_DIR)) $(CI_ARGS)

# Collect only text reports into build/ci-artifacts and refuse any ROM image (see tools/ci-guard.sh).
ci-guard:
	sh tools/ci-guard.sh

regress: all
	python3 test/regress.py

# Stock regression suite: machine-language test programs in VICE (x64sc, 1541 true drive).
# kernal.bin must reproduce the behaviour recorded from the stock 901227-03 ROM in
# test/stock/expected.json. STOCK_ARGS=--quick skips the 8 KB and 32 KB files. See
# docs/STOCK_QUIRKS.md.
STOCK_ARGS ?=
stock-test:
	$(if $(filter kernal.bin,$(KERNAL)),$(MAKE) all)
	python3 test/fixtures.py --check
	python3 test/stock_suite.py --kernal $(KERNAL) $(STOCK_ARGS)


# KERNAL-025: public API. Static checks of the jump table, hardware vectors and RAM vector
# defaults of every shipped image, then the register/flag/stack record of each jump table call
# in VICE against the stock 901227-03 baseline. See docs/KERNAL_API.md.
API_ALLOW ?=
api-test: all jiffy-config jiffy-send-config
	python3 test/test_kernal_api.py -v
	python3 test/api_suite.py --kernal kernal.bin $(if $(API_ALLOW),--allow $(API_ALLOW))
	python3 test/api_suite.py --kernal build/jiffy/kernal.bin $(if $(API_ALLOW),--allow $(API_ALLOW))
	python3 test/api_suite.py --kernal build/jiffy-send/kernal.bin $(if $(API_ALLOW),--allow $(API_ALLOW))

.PHONY: meatloaf-config meatloaf-test docs-check rom-savings keys-config keys-test util-config util-test fbrowser fbrowser-test defdev-config defdev-test wedge-config wedge-test jiffy-error-test api-test config configs config-test jiffy-port jiffy-timing jiffy-vice-test jiffy-config notape-test rom-budget budget-test removal-eval removal-test all clean tools-check dolffydos dolffydos-baseline vice-smoke baseline venv iec-test recv-test iec-trace harness-test compat-test regress stock-test layout-check ci-gate ci-guard memmap-check
memmap-check: all
	python3 tools/check-memory-map.py docs/MEMORY_MAP.md rom.txt

util-test: util-config
	python3 test/test_util_vice.py

meatloaf-test: meatloaf-config
	python3 test/test_meatloaf_vice.py

wedge-test: wedge-config
	python3 test/test_wedge_vice.py

keys-test: keys-config
	python3 test/test_keys_vice.py

defdev-test: defdev-config
	python3 test/test_defdev_vice.py

# KERNAL-041: stand-alone file browser PRG (no ROM change). See docs/FILE_BROWSER.md.
fbrowser: build/fbrowser/fb.prg

build/fbrowser/fb.prg: utilities/fbrowser/fb.s utilities/fbrowser/fb.cfg
	mkdir -p build/fbrowser
	ca65 -g utilities/fbrowser/fb.s -o build/fbrowser/fb.o
	ld65 -C utilities/fbrowser/fb.cfg -m build/fbrowser/fb.map -o $@ build/fbrowser/fb.o

fbrowser-test: fbrowser
	python3 test/test_fbrowser_vice.py

# KERNAL-043: release validation. See docs/RELEASE.md.
# release-tests: every mandatory test of tools/release_tests.txt, then the gate (build/ci/report.json).
# release: gate check, two builds (determinism), bundle in build/release/<id>/ (text, patches, utilities; no ROM image).
# REL_ARGS=--allow-dirty for a local run. release-check verifies the latest bundle. release-test: unit tests of the tools.
REL_ARGS ?=
release-tests:
	python3 tools/release_tests.py $(RELTEST_ARGS)
release:
	python3 tools/release.py --require-jiffy $(REL_ARGS)
release-check:
	python3 tools/release.py --check $(REL_ARGS)
release-test:
	python3 test/test_release_patch.py -v
	python3 test/test_release.py -v

.PHONY: release-tests release release-check release-test
