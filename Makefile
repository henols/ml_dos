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

# ROM space budget: occupancy report plus overflow, gap and entry point checks (KERNAL-014).
# See docs/ROM_BUDGET.md. ROM_BUDGET_ARGS=--analyze adds unused/duplicate findings.
ROM_BUDGET_ARGS ?=
rom-budget: all
	mkdir -p build
	python3 tools/rom_budget.py --check $(ROM_BUDGET_ARGS) | tee build/rom-budget.txt

budget-test:
	python3 test/test_rom_budget.py -v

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

harness-test:
	python3 test/test_harness.py -v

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

.PHONY: rom-budget budget-test all clean tools-check dolffydos dolffydos-baseline vice-smoke baseline venv iec-test harness-test regress stock-test
