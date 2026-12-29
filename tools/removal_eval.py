#!/usr/bin/env python3
"""KERNAL-032: evaluate the ROM cost of removing unused functionality. Read-only: no ROM byte changes.

Measures, for each removal candidate, the bytes a removal would reclaim in the STOCK ROM and the
shared dependencies that make part of it impossible to remove. Candidates:

  datasette  RS232 software UART  tape-buffer  messages  duplicates  startup

Gross bytes are what the candidate's own code and data occupy. Net bytes subtract what has to stay
(stubs, shared code, call sites) so that every public entry point keeps working. Nothing here is
counted in docs/ROM_BUDGET.md until a decision document in docs/removals/ is approved.

  tools/removal_eval.py            report
  tools/removal_eval.py --json     machine readable output
  tools/removal_eval.py --check    also fail when the inputs are inconsistent

Inputs: rom.map, rom.txt and kernal.bin of the STOCK build (run `make`); build/jiffy/rom.map of
the NOTAPE build (`make jiffy-config`) is optional and adds the figures already realised there.
Only the stdlib is used. Exit status: 0 ok, 1 a --check rule failed, 2 input missing.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rom_budget  # noqa: E402

ROOT = rom_budget.ROOT
ROM_START = rom_budget.ROM_START
TAPE_FILES = ["tapefile.s", "tapecontrol.s", "read.s", "write.s"]
RS232_FILES = ["rs232inout.s", "rs232nmi.s", "rs232rcvr.s", "rs232trans.s"]


def strip_comment(line):
    out, quoted = [], False
    for ch in line:
        if ch == '"':
            quoted = not quoted
        if ch == ";" and not quoted:
            break
        out.append(ch)
    return "".join(out)


def read_sources():
    """File name -> source text without comments, for kernal/*.s and basic/*.s."""
    src = {}
    for d in ("kernal", "basic"):
        base = os.path.join(ROOT, d)
        for name in sorted(os.listdir(base)):
            if name.endswith(".s"):
                with open(os.path.join(base, name), errors="replace") as f:
                    src[d + "/" + name] = "\n".join(strip_comment(l) for l in f.read().splitlines())
    return src


def refs(name, text):
    return len(re.findall(r"(?<![\w.])%s(?!\w)" % re.escape(name), text))


def region_labels(labels, start, end):
    return sorted((a, n) for n, a in labels.items() if start <= a < end)


def outside_refs(region, files, src):
    """Labels in a region that are referenced from sources outside the candidate's own files."""
    own = {"kernal/" + f for f in files}
    rest = {k: v for k, v in src.items() if k not in own}
    out = []
    for addr, name in region:
        users = sorted(k for k, v in rest.items() if refs(name, v))
        if users:
            out.append({"label": name, "address": addr, "used_by": users})
    return out


def jump_table(data, vectss):
    """Public entry points: jump table JMP targets, default indirect vectors (vectss) and the
    hardware vectors. address -> target. JMP ($03xx) entries are reported through vectss."""
    table = {}
    for addr in range(0xFF81, 0xFFFA, 3):
        i = addr - ROM_START
        if data[i] == 0x4C:
            table[addr] = data[i + 1] | data[i + 2] << 8
    for k in range(16):
        i = vectss - ROM_START + 2 * k
        table[vectss + 2 * k] = data[i] | data[i + 1] << 8
    for addr in (0xFFFA, 0xFFFC, 0xFFFE):
        table[addr] = data[addr - ROM_START] | data[addr - ROM_START + 1] << 8
    return table


def entry_points_in(table, ranges):
    return [{"entry": "$%04X" % a, "target": "$%04X" % t}
            for a, t in table.items() if any(s <= t < e for s, e in ranges)]


def message_table(path):
    """Messages of messages.s: label -> (bytes, text)."""
    msgs = {}
    for line in open(path, errors="replace"):
        m = re.match(r"(ms\d+)\s+\.byt\s+(.*)", line.rstrip())
        if not m:
            continue
        size = 0
        for part in re.findall(r'"[^"]*"|[$%]?\w+', strip_comment(m.group(2))):
            size += len(part) - 2 if part.startswith('"') else 1
        msgs[m.group(1)] = (size, re.sub(r'[$\w]+,?', "", m.group(2), count=0) or "")
    return msgs


def evaluate(rootdir=ROOT, jiffy_map=None):
    sizes = rom_budget.parse_map(os.path.join(rootdir, "rom.map"))
    labels = rom_budget.parse_labels(os.path.join(rootdir, "rom.txt"))
    data = open(os.path.join(rootdir, "kernal.bin"), "rb").read()
    src = read_sources()
    table = jump_table(data, labels["vectss"])
    seg = lambda n: (sizes[n][0], sizes[n][0] + sizes[n][1])  # noqa: E731
    result = {"rom_size": len(data), "jump_table_entries": len(table), "candidates": {}}

    # 1. Datasette ------------------------------------------------------------------------
    t0, t1 = seg("TAPE")
    tape_ranges = [(t0, t1)]
    remnants = []
    kp0, kp1 = seg("KPATCH")
    fp0 = labels["fpatch"]
    remnants.append({"what": "fpatch: tape file name time-out (KPATCH)", "bytes": labels["baudop"] - fp0})
    remnants.append({"what": "bsit: cassette irq vector table (INIT)", "bytes": labels["ioinit"] - labels["bsit"]})
    tape_msgs = {}
    msgs = message_table(os.path.join(ROOT, "kernal", "messages.s"))
    for name, (size, _) in msgs.items():
        users = sorted(k for k, v in src.items() if k != "kernal/messages.s" and refs(name, v))
        tape_msgs[name] = (size, users)
    tape_only = {n: s for n, (s, u) in tape_msgs.items()
                 if u and all(x.split("/")[1] in TAPE_FILES for x in u)}
    for n, s in sorted(tape_only.items()):
        remnants.append({"what": "message %s (only used by tape code)" % n, "bytes": s})
    tape_dep = outside_refs(region_labels(labels, t0, t1), TAPE_FILES, src)
    kept = None
    realised = None
    if jiffy_map and os.path.exists(jiffy_map):
        jm = rom_budget.parse_map(jiffy_map)
        kept = sum(s for n, (a, s) in jm.items() if n.startswith("TS_"))
        realised = sizes["TAPE"][1] - kept
    result["candidates"]["datasette"] = {
        "region": "$%04X-$%04X" % (t0, t1 - 1),
        "gross": t1 - t0,
        "kept_stubs": kept,
        "net": realised,
        "net_note": "measured from the NOTAPE (jiffy-config) build" if realised is not None
                    else "NOTAPE build not found: run make jiffy-config",
        "shared_dependencies": tape_dep,
        "entry_points_into_region": entry_points_in(table, tape_ranges),
        "remnants_outside_region": remnants,
        "remnant_bytes": sum(r["bytes"] for r in remnants),
        "already_implemented_in": "NOTAPE (kernal/extensions/notape.s, make jiffy-config)",
    }

    # 2. Software RS232 -------------------------------------------------------------------
    r0, r1 = seg("RS232")
    n0, n1 = seg("RS232NMI")
    sub = [(r0, r1),
           (labels["nnmi20"], labels["nmirti"]),     # rs232 transmit/receive NMI dispatch
           (labels["baudo"], n1),                    # baud table, t2nmi, flnmi, popen
           (labels["prtyp"], labels["cpatch"]),      # parity patch in KPATCH
           (labels["baudop"], kp1)]                  # PAL baud table in KPATCH
    gross = sum(e - s for s, e in sub)
    kept_nmi = (labels["nnmi20"] - n0) + (labels["baudo"] - labels["nmirti"])
    result["candidates"]["rs232"] = {
        "region": ", ".join("$%04X-$%04X" % (s, e - 1) for s, e in sub),
        "gross": gross,
        "gross_segments": {"RS232": r1 - r0, "RS232NMI (removable part)": sum(
            e - s for s, e in sub[1:3]), "KPATCH (prtyp, baudop)": sum(e - s for s, e in sub[3:])},
        "must_stay_in_RS232NMI": kept_nmi,
        "must_stay_note": "nmi, nnmi, nnmi18-19, timb, nmirti, prend: NMI vector target $FFFA, "
                          "RUN/STOP-RESTORE and the $8000 cartridge hook",
        "net": gross,
        "net_note": "before glue: opn232/cln232/gn232/bo50 and the CHANNEL/OPEN/CLOSE call sites "
                    "need stubs that return an error, estimated at 2 bytes per call site",
        "shared_dependencies": outside_refs(
            [x for s, e in sub for x in region_labels(labels, s, e)], RS232_FILES, src),
        "entry_points_into_region": entry_points_in(table, sub),
        "ram_released": "$0293-$029D RS232 control/status, $02A1 enable, ribuf/robuf pointers (ZP $F7-$FA)",
    }

    # 3. Tape buffer management -----------------------------------------------------------
    tape1 = labels["tape1"]
    pats = [bytes([op, tape1]) for op in (0xB1, 0x91)]
    hits = []
    for i in range(len(data) - 1):
        if data[i:i + 2] in pats:
            a = ROM_START + i
            hits.append(a)
    inside = [a for a in hits if t0 <= a < t1]
    outside = [a for a in hits if not t0 <= a < t1]
    init_load = labels["start1"]  # anchor only to find the buffer setup in init.s
    setup = [a for a in range(ROM_START, ROM_START + len(data) - 8)
             if data[a - ROM_START:a - ROM_START + 2] == bytes([0xA2, 0x3C])
             and data[a - ROM_START + 2:a - ROM_START + 4] == bytes([0xA0, 0x03])
             and data[a - ROM_START + 4:a - ROM_START + 8] == bytes([0x86, tape1, 0x84, tape1 + 1])]
    del init_load
    rom_bytes = 2 * len(outside) + 8 * len(setup)
    result["candidates"]["tape_buffer"] = {
        "ram_released": "$033C-$03FB (192 bytes of RAM, not ROM) and zero page $%02X-$%02X (tape1)"
                        % (tape1, tape1 + 1),
        "tbuffr": labels.get("tbuffr"),
        "pointer_uses_in_tape_segment": ["$%04X" % a for a in inside],
        "pointer_uses_outside_tape_segment": ["$%04X" % a for a in outside],
        "buffer_setup_in_init": ["$%04X" % a for a in setup],
        "gross": 2 * len(hits) + 8 * len(setup),
        "net": rom_bytes,
        "net_note": "ROM bytes that become removable beyond the Datasette candidate; RAM is not ROM bytes. "
                    "$033C-$03FB is also used by BASIC, the IEC SAVE/LOAD header and user programs, so "
                    "releasing it for programs is a compatibility decision",
        "shared_dependencies": [
            {"label": "tape1", "used_by": sorted(k for k, v in src.items()
                                                 if refs("tape1", v) and k.split("/")[1] not in TAPE_FILES)}],
    }

    # 4. Unused messages / error messages -------------------------------------------------
    rows = []
    for name, (size, users) in tape_msgs.items():
        rows.append({"message": name, "bytes": size, "used_by": users,
                     "status": "UNUSED" if not users else
                               "tape only" if name in tape_only else "shared"})
    unused_bytes = sum(r["bytes"] for r in rows if r["status"] == "UNUSED")
    tape_bytes = sum(r["bytes"] for r in rows if r["status"] == "tape only")
    pad = []
    for i, b in enumerate(data):
        pass
    for s, e, v in rom_budget_runs(data):
        pad.append({"range": "$%04X-$%04X" % (ROM_START + s, ROM_START + e - 1), "bytes": e - s, "fill": "$%02X" % v})
    m0, m1 = seg("MESSAGES")
    result["candidates"]["messages"] = {
        "region": "$%04X-$%04X" % (m0, m1 - 1),
        "gross": unused_bytes + tape_bytes,
        "unused_bytes": unused_bytes,
        "tape_only_bytes": tape_bytes,
        "net": unused_bytes,
        "net_note": "tape-only messages go away with the Datasette candidate and are not added twice; "
                    "ERROR segment texts are built from numbers, not strings",
        "messages": rows,
        "unused_padding_runs": pad,
        "padding_bytes": sum(p["bytes"] for p in pad),
    }

    # 5. Duplicate routines ---------------------------------------------------------------
    removed = tape_ranges + sub + [(m0, m1)]  # message text is data, handled by candidate 4
    dups = []
    text = rom_budget.analyze(data, labels, [], [])
    for n, a, b in re.findall(r"(\d+) bytes at \$([0-9A-F]{4}) and \$([0-9A-F]{4})", text):
        n, a, b = int(n), int(a, 16), int(b, 16)
        if any(s <= x < e for x in (a, b) for s, e in removed):
            continue
        dups.append({"bytes": n, "first": "$%04X" % a, "second": "$%04X" % b,
                     "net_saving": max(n - 7, 0), "net_saving_if_tail_rts": n - 3})
    result["candidates"]["duplicates"] = {
        "runs": dups,
        "gross": sum(d["bytes"] for d in dups),
        "net": sum(d["net_saving"] for d in dups),
        "net_note": "second copy replaced by JSR (3 bytes); first copy needs an RTS (1) and a JSR (3) unless "
                    "it already ends in one. Runs inside the Datasette/RS232 regions and in message text are excluded. "
                    "Changes STOCK bytes in code that is not otherwise touched",
    }

    # 6. Optional startup functionality ---------------------------------------------------
    a0 = labels["a0int"]
    a0_end = labels["restor"]
    start_cart = [{"what": "a0int + tbla0r: $8000 cartridge signature test", "bytes": a0_end - a0},
                  {"what": "start: jsr a0int / bne / jmp ($8000)", "bytes": 8},
                  {"what": "nnmi18: jsr a0int / bne / jmp ($8002) (NMI cartridge hook)", "bytes": 8}]
    result["candidates"]["startup"] = {
        "items": start_cart,
        "gross": sum(i["bytes"] for i in start_cart),
        "net": sum(i["bytes"] for i in start_cart) - 6,
        "net_note": "net keeps a plain jump to the cold start (6 bytes) and drops the signature table. "
                    "a0int is also called from the NMI path, so both call sites must change together",
        "shared_dependencies": [{"label": "a0int", "used_by": sorted(
            k for k, v in src.items() if refs("a0int", v))}],
        "entry_points_into_region": entry_points_in(table, [(a0, a0_end)]),
    }
    return result


def rom_budget_runs(data):
    """Runs of >= 8 identical $AA/$FF/$00 bytes (as rom_budget --analyze lists them)."""
    i = 0
    while i < len(data):
        j = i
        while j < len(data) and data[j] == data[i]:
            j += 1
        if j - i >= 8 and data[i] in (0xAA, 0xFF, 0x00):
            yield i, j, data[i]
        i = j


def format_report(res):
    c = res["candidates"]
    out = ["KERNAL-032 removal evaluation (STOCK ROM, %d bytes, %d public entry points)" % (
        res["rom_size"], res["jump_table_entries"]), "",
        "%-14s %8s %8s  %s" % ("candidate", "gross", "net", "note"), "-" * 72]
    for name, v in c.items():
        net = v["net"] if v["net"] is not None else "n/a"
        out.append("%-14s %8s %8s  %s" % (name, v["gross"], net, v.get("net_note", "")[:60]))
    d = c["datasette"]
    out += ["", "Datasette %s: %d bytes in TAPE; %s kept as stubs in NOTAPE" % (
        d["region"], d["gross"], d["kept_stubs"]),
        "  remnants outside the region: %d bytes" % d["remnant_bytes"]]
    for r in d["remnants_outside_region"]:
        out.append("    %4d  %s" % (r["bytes"], r["what"]))
    out += ["  shared dependencies (labels used outside tape sources): %d" % len(d["shared_dependencies"])]
    for x in d["shared_dependencies"]:
        out.append("    %-8s $%04X  %s" % (x["label"], x["address"], ", ".join(x["used_by"])))
    r = c["rs232"]
    out += ["", "RS232 %s" % r["region"], "  gross by segment: %s" % r["gross_segments"],
            "  must stay in RS232NMI: %d bytes" % r["must_stay_in_RS232NMI"],
            "  shared dependencies: %d" % len(r["shared_dependencies"])]
    for x in r["shared_dependencies"]:
        out.append("    %-8s $%04X  %s" % (x["label"], x["address"], ", ".join(x["used_by"])))
    t = c["tape_buffer"]
    out += ["", "Tape buffer: %s" % t["ram_released"],
            "  pointer uses inside TAPE: %d, outside: %s" % (
                len(t["pointer_uses_in_tape_segment"]), ", ".join(t["pointer_uses_outside_tape_segment"])),
            "  buffer setup in INIT: %s" % ", ".join(t["buffer_setup_in_init"])]
    m = c["messages"]
    out += ["", "Messages %s" % m["region"]]
    for x in m["messages"]:
        out.append("  %-5s %3d bytes  %-9s %s" % (x["message"], x["bytes"], x["status"], ", ".join(x["used_by"])))
    out.append("  unused padding runs: %d bytes in %d runs" % (m["padding_bytes"], len(m["unused_padding_runs"])))
    for p in m["unused_padding_runs"]:
        out.append("    %s  %d bytes of %s" % (p["range"], p["bytes"], p["fill"]))
    du = c["duplicates"]
    out += ["", "Duplicate runs outside the other candidates: %d, gross %d, net %d" % (
        len(du["runs"]), du["gross"], du["net"])]
    for x in du["runs"]:
        out.append("  %3d bytes at %s and %s (net %d)" % (x["bytes"], x["first"], x["second"], x["net_saving"]))
    s = c["startup"]
    out += ["", "Optional startup: gross %d, net %d" % (s["gross"], s["net"])]
    for x in s["items"]:
        out.append("  %3d  %s" % (x["bytes"], x["what"]))
    out += ["", "Public entry points whose target lies in a candidate region (would need a stub):"]
    for name in ("datasette", "rs232", "startup"):
        eps = c[name]["entry_points_into_region"]
        out.append("  %-10s %s" % (name, ", ".join("%s->%s" % (e["entry"], e["target"]) for e in eps) or "none"))
    return "\n".join(out)


def check(res, jiffy_map_present):
    errors = []
    if res["rom_size"] != rom_budget.ROM_SIZE:
        errors.append("kernal.bin is %d bytes, expected %d" % (res["rom_size"], rom_budget.ROM_SIZE))
    if res["jump_table_entries"] < 40:
        errors.append("jump table not found")
    for name, v in res["candidates"].items():
        if v["net"] is not None and v["net"] > v["gross"]:
            errors.append("%s: net %d exceeds gross %d" % (name, v["net"], v["gross"]))
    if not jiffy_map_present:
        errors.append("build/jiffy/rom.map missing (make jiffy-config): Datasette net bytes unmeasured")
    return errors


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", default=ROOT)
    p.add_argument("--jiffy-map", default=os.path.join(ROOT, "build", "jiffy", "rom.map"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--check", action="store_true")
    a = p.parse_args(argv)
    for n in ("rom.map", "rom.txt", "kernal.bin"):
        if not os.path.exists(os.path.join(a.root, n)):
            print("missing input: %s (run make first)" % n, file=sys.stderr)
            return 2
    res = evaluate(a.root, a.jiffy_map)
    print(json.dumps(res, indent=1, sort_keys=True) if a.json else format_report(res))
    if a.check:
        errors = check(res, os.path.exists(a.jiffy_map))
        for e in errors:
            print("FAIL:", e)
        return 1 if errors else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
