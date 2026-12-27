# IEC protocol state (KERNAL-017)

Code: `kernal/jiffy/iecstate.s`, included by `kernal/kernal.s` only when `JIFFY_IEC_STATE` is defined.
STOCK does not define it and stays binary-identical to 901227-03.

State block (`$03FC-$03FF`): `ist_dev` (device, 0 = none), `ist_flags`, `ist_pend` (pending byte), `ist_spare`.
Flags: `$01` TALK, `$02` LISTEN, `$04` JIFFY, `$08` ATN phase, `$10` data phase, `$20` pending valid,
`$40` EOI, `$80` error.

| Routine | Use | Effect |
|---|---|---|
| `iec_state_init` | cold init, RESTOR, CLALL | idle, standard, all cleared |
| `iec_state_address` | TALK/LISTEN (A=device, X=role) | overwrites whole block, ATN phase, JIFFY cleared |
| `iec_state_data` | ATN released | ATN phase off, data phase on |
| `iec_state_release` | UNTALK/UNLISTEN | idle |
| `iec_state_clear_error` | error, CLRCHN, NMI recovery | idle |
| `iec_state_set_jiffy` | probe hit | sets JIFFY only if a device is addressed |
| `iec_state_fast` | before a byte | Z set only when JIFFY and not ATN |

Rules: ATN command bytes are always standard (`iec_state_fast` is false in the ATN phase). No per-device
capability cache: addressing a device always starts with JIFFY clear, so switching devices cannot leak state, and
an unsupported device never gets a JIFFY bit and stays on standard IEC.

Status: the module is complete and host-tested. Hooking it into talk/listn/untlk/unlsn/clall needs ROM space;
the stock ROM has none (`docs/ROM_BUDGET.md`) and the JIFFY region is size 0, so wiring is left to the change
that carves that region.

## Send gate (KERNAL-021)
The fast send path currently gates on `JFLAG` bit 7 and ATN (`docs/IEC_SEND.md`); moving it to
`iec_state_fast` waits for the state module to be wired into talk/listen/untalk/unlisten.
