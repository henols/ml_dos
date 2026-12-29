# Reference repositories

Read-only git submodules, pinned by the gitlink SHA recorded in this repository.
Never copy code from them into `kernal/` without checking the license first.

| Directory | Source | Pinned revision | License | Role |
|---|---|---|---|---|
| `dolffydos` | https://github.com/wallneradam/dolffydos | `66fa51d` | MIT | JiffyDOS-compatible fast IEC |
| `open-roms` | https://github.com/MEGA65/open-roms | `ad178db` | GPL-3.0 | Open KERNAL reference |
| `meatloaf` | https://github.com/idolpx/meatloaf | `1afd1c3` | GPL-3.0 | Target peripheral |
| `sd2iec` | https://github.com/c1570/sd2iec (unofficial mirror of https://www.sd2iec.de) | `51a6f8d` | GPL-2.0 only | IEC device reference |
| `cbmbus_doc` | https://github.com/mist64/cbmbus_doc | `cb021f3` | see repo | CBM bus documentation |
| `IECDevice` | https://github.com/dhansel/IECDevice | `903b96e` | GPL-3.0 | IEC device library |

Clone with `git clone --recursive`, or run `git submodule update --init --recursive`.
Update a pin deliberately: `git -C references/<name> checkout <rev>`, then commit the gitlink and update this table.

## Analysis documents

- [Meatloaf protocol analysis](../docs/MEATLOAF_PROTOCOL.md) and [hardware test plan](../docs/MEATLOAF_TEST_PLAN.md) (pinned `meatloaf` @ `1afd1c3`); [Meatloaf command map](../docs/MEATLOAF.md).
