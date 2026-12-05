# Stock ROM baseline

`stock.sha256` holds the SHA-256 of the unmodified build: `basic.bin` (Commodore 901226-01)
and `kernal.bin` (901227-03), 8,192 bytes each.

Provenance: the hashes come from the unmodified c64rom sources (see `docs/UPSTREAM.md`) built with
cc65 2.18. `tools/baseline.py` also checks the published CRC32 of each ROM (`f833d117` for
901226-01, `dbe3e7c7` for 901227-03), so the SHA-256 values cannot be regenerated from a wrong build
without the check failing.

Run `make baseline`. Output goes to `build/baseline/`: `basic.lst`, `kernal.lst`, `rom.map`,
`rom.sym` (VICE label file), `hashes.txt`, `memory-map.txt`, `boot.txt` and the ROM images.
Only the binaries are compared; listings and maps can differ between tool versions.
