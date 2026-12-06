all:
	ca65 -g basic/basic.s
	ca65 -g kernal/kernal.s
	ld65 -C rom.cfg -o rom.bin basic/basic.o kernal/kernal.o -Ln rom.txt
	# if it's the unchanged 901226-01 image, use old checksum algorithm
	sh -c "if [ $$(crc32 basic.bin) = cfdebff8 ]; then \
		python3 checksum.py --old basic.bin 0xa0 0x1f52; \
	else \
		python3 checksum.py --new basic.bin 0xa0 0x1f52; \
	fi"
	python3 checksum.py --new kernal.bin 0xe0 0x4ac

clean:
	rm -f basic/basic.o kernal/kernal.o basic.bin kernal.bin rom.bin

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

# IEC LOAD/SAVE test in headless VICE on CMD FD-2000, FD-4000 and 1541 drives,
# compared with the stock KERNAL. Test another image with KERNAL=<file>;
# require a speedup with IEC_EXPECT_FAST=fd2000,fd4000. See test/iec_test.py.
KERNAL ?= kernal.bin
IEC_EXPECT_FAST ?=
iec-test:
	$(if $(filter kernal.bin,$(KERNAL)),$(MAKE) all)
	python3 test/iec_test.py --kernal $(KERNAL) --expect-fast "$(IEC_EXPECT_FAST)"

harness-test:
	python3 test/test_harness.py -v
	python3 test/test_layout.py -v
	python3 test/test_ci_report.py -v
	python3 test/test_ci_guard.py -v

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

.PHONY: all clean tools-check dolffydos dolffydos-baseline vice-smoke baseline venv iec-test harness-test regress stock-test layout-check ci-gate ci-guard
