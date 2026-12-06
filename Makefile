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
# IEC_DRIVES=1541 limits the test to drives whose ROMs are available (CI uses only C64/1541 ROMs).
# IEC_STOCK=<file> gives the stock 901227-03 KERNAL (default: VICE data folder, then build/baseline).
IEC_DRIVES ?=
IEC_STOCK ?=
iec-test:
	$(if $(filter kernal.bin,$(KERNAL)),$(MAKE) all)
	python3 test/iec_test.py --kernal $(KERNAL) --expect-fast "$(IEC_EXPECT_FAST)" \
		$(if $(IEC_DRIVES),--drives $(IEC_DRIVES)) $(if $(IEC_STOCK),--stock $(IEC_STOCK))

.PHONY: all clean tools-check dolffydos vice-smoke baseline venv iec-test
