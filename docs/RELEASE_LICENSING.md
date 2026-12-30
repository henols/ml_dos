# Release licensing review (KERNAL-043)

Status: engineering decision, **not legal advice**. A maintainer must confirm the open point at the end.

## Facts

| Item | Licence | Source |
|---|---|---|
| Own code (`kernal/extensions/`, `tools/`, `test/`, `docs/`, `utilities/`) | MIT | `LICENSE`, `NOTICE` |
| C64 BASIC and KERNAL source (`basic/`, `kernal/*.s`) | Copyright Commodore. The upstream repository (mist64/c64rom) states no licence. | `NOTICE` |
| STOCK image | Byte-identical to ROM 901227-03 (KERNAL) and 901226-01 (BASIC) (`baseline/stock.sha256`) | `make` |
| JIFFY, MEATLOAF, DEBUG and variant images | Stock bytes plus our changes, so the image still contains Commodore bytes | `make configs` |
| JiffyDOS-compatible code (`kernal/jiffy/`) | Ported from DolffyDOS (MIT, Adam Wallner), see `docs/JIFFY_PROVENANCE.md` | `NOTICE` |
| JiffyDOS drive ROM | Proprietary. Never stored, committed or uploaded. Used by CI only from a secret and deleted afterwards. | `docs/CI.md` |
| VICE ROM files | GPL project, ROM files are Commodore or third party. Never uploaded. | `tools/ci-guard.sh` |
| GPL references (`references/`) | Read only. Not copied into ROM sources. | `NOTICE` |

## Decision (assumption A1)

No release publishes a ROM image (`kernal.bin`, `basic.bin`, `rom.bin`) or any file that contains a complete
Commodore ROM. Every image is Commodore-derived and the upstream source has no licence, so redistribution
rights are unclear. The project therefore publishes:

| Artifact | Published | Why |
|---|---|---|
| `<CONFIG>/rom.map`, `rom.lbl`, `rom.txt`, `features.txt`, `config.txt` | yes | Text. Addresses, sizes and flags only. |
| `<CONFIG>/kernal.patch`, `<CONFIG>/basic.patch` | yes | Hold only the bytes that differ from the stock ROM (`tools/make_patch.py`). Applying one needs the user's own 901227-03 or 901226-01 image, checked by SHA-256. |
| `ROM-HASHES.txt` | yes | SHA-256 and CRC32 of each full image. Hashes only, so a user can check a patched ROM. |
| `SHA256SUMS`, `PROVENANCE.json`, `RELEASE_NOTES.md` | yes | Text. Traceability. |
| `fbrowser/fb.prg`, `fbrowser/fb.map` | yes | Original MIT code. Contains no ROM bytes. |
| Full ROM images | **no** | See above. |
| JiffyDOS drive ROM, VICE ROMs | **never** | Proprietary or third party. |

A patch of the STOCK configuration is empty (identity). It is still published so a user can check the stock
hashes.

`tools/release.py` enforces this. It copies files only from an allowlist, refuses any file whose SHA-256 equals a
stock ROM, a VICE ROM or `$JIFFY_DRIVE_ROM`, and refuses any bundle file that is not listed in `SHA256SUMS`.

## Applying a patch

```
python3 tools/make_patch.py apply 901227-03.bin build/release/<id>/JIFFY/kernal.patch kernal-jiffy.bin
```

The command stops if the input is not the ROM the patch was made for.

## Open point for the maintainer

- Confirm that publishing diff-only patches is acceptable. If whole images are approved, only this file and the
  allowlist in `tools/release.py` change.
