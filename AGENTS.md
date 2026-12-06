# Agent rules

TODO: the 18 coding-agent rules from spec section 10 were not available when this repository was
initialized (KERNAL-001). Add them here verbatim, and keep them in sync with `docs/IMPLEMENTATION.md`.

Known constraints until then:

1. The ROM must stay exactly 8,192 bytes.
2. The STOCK configuration must stay binary-identical to 901227-03.
3. Do not edit original Commodore sources in `basic/` and `kernal/*.s` outside agreed config guards.
4. Put new code in `kernal/jiffy/` or `kernal/extensions/`.
5. `references/` is read-only. Check licenses before reusing code (see `NOTICE`).

6. CI must never upload proprietary ROMs (JiffyDOS, VICE ROMs) or ROM images: artifacts come only from `make ci-guard`.
7. A missing optional JiffyDOS ROM is reported SKIPPED, never PASS; release validation requires the JiffyDOS tests.

Build: `make`. Conventions: `docs/CONVENTIONS.md`.
