# Source attribution

Register of third-party material. Licence text and notices: [../NOTICE](../NOTICE). Port details:
[JIFFY_PROVENANCE.md](JIFFY_PROVENANCE.md), [UPSTREAM.md](UPSTREAM.md).

## Register

| Material | Source | Revision | Licence | Used in |
|---|---|---|---|---|
| BASIC and KERNAL sources | mist64/c64rom (Commodore) | `5af165d7` | No licence; unchanged upstream | `basic/`, `kernal/*.s` |
| JiffyDOS-compatible routines | wallneradam/dolffydos | `66fa51d7` | MIT | `kernal/jiffy/` (ported ACME to ca65) |
| Test harness | dolffydos `test/` | `66fa51d7` | MIT | `test/harness/`, `test/LICENSE.dolffydos` |
| Reference only: open-roms | open-roms | `ad178db` | GPL-3.0 | `references/`, not in ROM |
| Reference only: Meatloaf firmware | meatloaf | `1afd1c35` | GPL-3.0 | `references/`, protocol analysis only |
| Reference only: sd2iec | sd2iec | `51a6f8d` | GPL-2.0 | `references/`, not in ROM |
| Reference only: IECDevice | IECDevice | `903b96e` | GPL-3.0 | `references/`, not in ROM |
| Reference only: bus documentation | cbmbus_doc | `cb021f3` | see repository | `references/` |

## Rules

1. `references/` is read-only. Do not copy code from it into `kernal/` without a licence check.
2. GPL material is analysed and described, never copied into ROM sources.
3. Every ported routine records its source file and lines ([JIFFY_PROVENANCE.md](JIFFY_PROVENANCE.md)).
4. Proprietary ROMs (JiffyDOS, VICE) are never committed or uploaded.
5. Add a row here and to `NOTICE` before merging new third-party material.
