#!/usr/bin/env python3
"""Build and verify the release bundle (KERNAL-043).

  tools/release.py [--out DIR] [--id ID] [--require-jiffy] [--allow-dirty]    build the bundle
  tools/release.py --check [DIR] [--allow-dirty]                              verify an existing bundle

The bundle (default build/release/<id>/) holds text artifacts (ROM maps, symbols, checksums, release notes),
a provenance file, diff-only patches against the user's stock ROMs and the MIT utilities. It never holds a ROM
image. See docs/RELEASE_LICENSING.md and docs/RELEASE.md.

--require-jiffy refuses to build unless build/ci/report.json (tools/release_tests.py) shows a passed gate in
release mode, for this commit, with the JiffyDOS serial tests passed for PAL and NTSC.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import make_patch  # noqa: E402

CORE = ["STOCK", "JIFFY", "MEATLOAF", "DEBUG"]
# Variant builds: bundle name -> Makefile target. build/<name>/ is the output directory.
# test/test_release.py checks that every `*-config` target of the Makefile is here.
VARIANTS = {
    "jiffy": "jiffy-config",
    "jiffy-send": "jiffy-send-config",
    "wedge": "wedge-config",
    "defdev": "defdev-config",
    "util": "util-config",
    "keys": "keys-config",
}
TEXT_FILES = ["rom.map", "rom.txt", "rom.lbl", "features.txt", "config.txt"]
ROM_FILES = ["kernal.bin", "basic.bin"]
UTILITIES = {"fbrowser": ["fb.prg", "fb.map"]}
# Files of the bundle that may be binary. Everything else must be text.
BINARY_OK = re.compile(r"^(configs|variants)/[^/]+/(kernal|basic)\.patch$|^utilities/fbrowser/fb\.prg$")
NO_SUMS = ("SHA256SUMS",)
CHUNK = 32  # a run of this many bytes of a stock ROM inside a non-patch binary is a leaked ROM


class ReleaseError(Exception):
    pass


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    with open(path, "rb") as f:
        return f.read()


def text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode())


def git(*args, root=ROOT):
    r = subprocess.run(["git"] + list(args), cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    if r.returncode:
        raise ReleaseError("git %s failed: %s" % (" ".join(args), r.stderr.strip()))
    return r.stdout.strip()


def configs():
    """(bundle path, build dir, make target) for every published configuration."""
    out = [("configs/" + c, "build/" + c, None) for c in CORE]
    out += [("variants/" + n, "build/" + n, t) for n, t in VARIANTS.items()]
    return out


def stock_hashes(root=ROOT):
    """{'basic.bin': sha, 'kernal.bin': sha} from baseline/stock.sha256."""
    h = {}
    for line in text(os.path.join(root, "baseline", "stock.sha256")).splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+(\S+)$", line.strip())
        if m:
            h[m.group(2)] = m.group(1)
    return h


def denylist(root=ROOT, env=None):
    """SHA-256 of every ROM that must never be in a bundle: stock ROMs, VICE ROMs, the JiffyDOS drive ROM."""
    env = os.environ if env is None else env
    deny = set(stock_hashes(root).values())
    dirs = env.get("VICE_DATA_DIR", "/opt/vice/share/vice /usr/share/vice /usr/local/share/vice").split()
    for d in dirs:
        for sub in ("C64", "DRIVES"):
            p = os.path.join(d, sub)
            if os.path.isdir(p):
                for n in os.listdir(p):
                    if n.endswith(".bin"):
                        deny.add(sha256(read(os.path.join(p, n))))
    jd = env.get("JIFFY_DRIVE_ROM")
    if jd and os.path.isfile(jd):
        deny.add(sha256(read(jd)))
    return deny


def rom_chunks(roms):
    chunks = set()
    for rom in roms:
        for i in range(len(rom) - CHUNK + 1):
            chunks.add(rom[i:i + CHUNK])
    return chunks


def list_files(out):
    found = []
    for d, _, fs in os.walk(out):
        for f in fs:
            found.append(os.path.relpath(os.path.join(d, f), out).replace(os.sep, "/"))
    return sorted(found)


def guard_bundle(out, deny, stock_roms=()):
    """Problems that stop a release: ROM images, unexpected binaries, files not in SHA256SUMS."""
    problems = []
    chunks = rom_chunks(stock_roms)
    files = list_files(out)
    for rel in files:
        data = read(os.path.join(out, rel))
        if sha256(data) in deny:
            problems.append("%s: is a ROM image (hash on the denylist)" % rel)
        binary = b"\0" in data or not _is_text(data)
        if binary and not BINARY_OK.match(rel):
            problems.append("%s: binary file that is not an allowed patch or utility" % rel)
        elif binary and chunks and not rel.endswith(".patch"):
            if any(data[i:i + CHUNK] in chunks for i in range(len(data) - CHUNK + 1)):
                problems.append("%s: contains %d bytes of a stock ROM" % (rel, CHUNK))
    sums = os.path.join(out, "SHA256SUMS")
    if os.path.isfile(sums):
        listed = {}
        for line in text(sums).splitlines():
            h, _, name = line.partition("  ")
            listed[name] = h
        actual = {f for f in files if f not in NO_SUMS}
        for f in sorted(actual - set(listed)):
            problems.append("%s: not listed in SHA256SUMS" % f)
        for f in sorted(set(listed) - actual):
            problems.append("%s: listed in SHA256SUMS but missing" % f)
        for f in sorted(actual & set(listed)):
            if sha256(read(os.path.join(out, f))) != listed[f]:
                problems.append("%s: does not match SHA256SUMS" % f)
    else:
        problems.append("SHA256SUMS is missing")
    return problems


def _is_text(data):
    try:
        data.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


# ---------------------------------------------------------------- build

def run_make(*targets):
    r = subprocess.run(["make"] + list(targets), cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True)
    if r.returncode:
        raise ReleaseError("make %s failed:\n%s" % (" ".join(targets), "\n".join(r.stdout.splitlines()[-25:])))


def snapshot():
    snap = {}
    for bundle, bdir, _ in configs():
        d = os.path.join(ROOT, bdir)
        for n in ROM_FILES + TEXT_FILES:
            p = os.path.join(d, n)
            if os.path.isfile(p):
                snap["%s/%s" % (bundle, n)] = sha256(read(p))
    for util, names in UTILITIES.items():
        for n in names:
            p = os.path.join(ROOT, "build", util, n)
            if os.path.isfile(p):
                snap["utilities/%s/%s" % (util, n)] = sha256(read(p))
    return snap


def build_all():
    for _, bdir, _ in configs():
        shutil.rmtree(os.path.join(ROOT, bdir), ignore_errors=True)
    for util in UTILITIES:
        shutil.rmtree(os.path.join(ROOT, "build", util), ignore_errors=True)
    run_make("all")
    run_make("configs")
    for target in VARIANTS.values():
        run_make(target)
    for util in UTILITIES:
        run_make(util)
    return snapshot()


def build_twice():
    first = build_all()
    second = build_all()
    diff = sorted(k for k in set(first) | set(second) if first.get(k) != second.get(k))
    if diff:
        raise ReleaseError("build is not deterministic: %s" % ", ".join(diff))
    return second


# ---------------------------------------------------------------- bundle

def collect(out, build_root, stock):
    """Copy text artifacts and utilities, make patches. stock = {'kernal.bin': bytes, 'basic.bin': bytes}.
    Returns {bundle config: {'kernal.bin': (sha, crc), ...}} for ROM-HASHES.txt, and patch sizes."""
    hashes, patch_sizes = {}, {}
    for bundle, bdir, _ in configs():
        d = os.path.join(build_root, bdir)
        if not os.path.isdir(d):
            raise ReleaseError("%s was not built" % bdir)
        for n in TEXT_FILES:
            if os.path.isfile(os.path.join(d, n)):
                write(os.path.join(out, bundle, n), read(os.path.join(d, n)))
        hashes[bundle] = {}
        for n in ROM_FILES:
            data = read(os.path.join(d, n))
            if len(data) != 8192:
                raise ReleaseError("%s/%s is %d bytes, not 8192" % (bdir, n, len(data)))
            hashes[bundle][n] = (sha256(data), "%08x" % (zlib.crc32(data) & 0xFFFFFFFF))
            patch = make_patch.create(stock[n], data)
            name = n.replace(".bin", ".patch")
            write(os.path.join(out, bundle, name), patch)
            patch_sizes["%s/%s" % (bundle, name)] = len(patch)
            if make_patch.apply(stock[n], patch) != data:
                raise ReleaseError("patch %s/%s does not rebuild the image" % (bundle, name))
    for util, names in UTILITIES.items():
        for n in names:
            p = os.path.join(build_root, "build", util, n)
            if not os.path.isfile(p):
                raise ReleaseError("build/%s/%s was not built" % (util, n))
            write(os.path.join(out, "utilities", util, n), read(p))
    return hashes, patch_sizes


def rom_hashes_text(hashes, commit):
    lines = ["# SHA-256 and CRC32 of each full ROM image for commit %s." % commit,
             "# Hashes only. The images are not published: apply the patches to your own stock ROMs.",
             "# Format: sha256  crc32  size  config/file", ""]
    for bundle in sorted(hashes):
        for n in ROM_FILES:
            s, c = hashes[bundle][n]
            lines.append("%s  %s  8192  %s/%s" % (s, c, bundle, n))
    return "\n".join(lines) + "\n"


def hardware_status(root=ROOT):
    """(tested, total) rows of the result table in docs/HARDWARE_COMPAT.md that have a real result."""
    p = os.path.join(root, "docs", "HARDWARE_COMPAT.md")
    if not os.path.isfile(p):
        raise ReleaseError("docs/HARDWARE_COMPAT.md is missing")
    total = tested = 0
    for line in text(p).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and re.match(r"^HW-\d+$", cells[0]):
            total += 1
            if cells[3] in ("PASS", "FAIL"):
                tested += 1
    if not total:
        raise ReleaseError("docs/HARDWARE_COMPAT.md has no HW-nn rows")
    return tested, total


def known_issues(root=ROOT):
    p = os.path.join(root, "docs", "COMPAT_MATRIX.md")
    doc = text(p)
    m = re.search(r"^## Findings\n(.*?)(?=^## |\Z)", doc, re.S | re.M)
    if not m:
        raise ReleaseError("docs/COMPAT_MATRIX.md has no 'Findings' section")
    return m.group(1).strip()


def test_summary(report):
    if report is None:
        return ["No test report (build/ci/report.json). **The release tests were not run for this bundle.**"]
    lines = ["Gate: **%s** (%s)." % (report["verdict"], "release mode, JiffyDOS tests required"
                                     if report["require_jiffy"] else "standard mode, JiffyDOS tests not required"),
             "", "| Check | Status | Required |", "|---|---|---|"]
    for r in report["checks"]:
        lines.append("| %s | %s | %s |" % (r["name"], r["status"], "yes" if r["mandatory"] else "no"))
    return lines


def config_table(build_root):
    rows = ["| Configuration | Features | Free ROM bytes |", "|---|---|---|"]
    for bundle, bdir, _ in configs():
        p = os.path.join(build_root, bdir, "features.txt")
        txt = text(p) if os.path.isfile(p) else ""
        feat = re.search(r"\(features: ([^)]*)\)", txt)
        free = re.search(r"Free \(of 8192\):\s+(\d+)", txt)
        rows.append("| %s | %s | %s |" % (bundle, feat.group(1) if feat else "see config.txt",
                                          free.group(1) if free else "n/a"))
    return rows


def release_notes(rid, prov, report, build_root, root=ROOT):
    tested, total = hardware_status(root)
    hw = ("**No hardware verification**: 0 of %d hardware checks were run. Results are emulator only." % total
          if tested == 0 else "Hardware checks with a result: %d of %d." % (tested, total))
    lines = ["# Release %s" % rid, "",
             "Commit: `%s`%s" % (prov["commit"], " (**dirty working tree: not a release**)" if prov["dirty"] else ""),
             "Tag or description: `%s`" % prov["describe"], "",
             "## What is in this bundle", "",
             "- `SHA256SUMS`, `PROVENANCE.json`: every file and the commit it came from.",
             "- `ROM-HASHES.txt`: SHA-256 and CRC32 of each full ROM image.",
             "- `configs/*`, `variants/*`: ROM maps and symbols, feature and budget reports, and `kernal.patch` and "
             "`basic.patch`.",
             "- `utilities/fbrowser/`: stand-alone file browser program (MIT).", "",
             "No ROM image is published. Apply a patch to your own stock ROM (901227-03 KERNAL, 901226-01 BASIC):",
             "", "    python3 tools/make_patch.py apply 901227-03.bin configs/JIFFY/kernal.patch kernal.bin", "",
             "See `docs/RELEASE_LICENSING.md` for the reason.", "",
             "## Configurations", ""] + config_table(build_root) + ["",
             "## Tests", ""] + test_summary(report) + ["",
             "## Hardware compatibility", "", hw, "",
             "Details and the result table: `docs/HARDWARE_COMPAT.md`.", "",
             "## Known issues", "", known_issues(root), ""]
    return "\n".join(lines)


def tool_versions():
    try:
        subprocess.run(["sh", os.path.join(ROOT, "tools", "check-tools.sh")], cwd=ROOT,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass
    p = os.path.join(ROOT, "build", "tool-versions.txt")
    return text(p).splitlines() if os.path.isfile(p) else []


def submodules():
    try:
        return git("submodule", "status").splitlines()
    except ReleaseError:
        return []


def ci_run(env=None):
    env = os.environ if env is None else env
    if not env.get("GITHUB_RUN_ID"):
        return None
    return {"url": "%s/%s/actions/runs/%s" % (env.get("GITHUB_SERVER_URL", "https://github.com"),
                                               env.get("GITHUB_REPOSITORY", ""), env["GITHUB_RUN_ID"]),
            "ref": env.get("GITHUB_REF", ""), "sha": env.get("GITHUB_SHA", "")}


def load_report(root=ROOT):
    p = os.path.join(root, "build", "ci", "report.json")
    return json.loads(text(p)) if os.path.isfile(p) else None


def check_gate(report, commit, root=ROOT):
    """Reasons the gate does not allow a release (empty list = allowed)."""
    if report is None:
        return ["build/ci/report.json is missing: run `make release-tests`"]
    why = []
    if not report.get("require_jiffy"):
        why.append("the report was not made with the JiffyDOS tests required")
    if report.get("verdict") != "PASSED":
        why.append("the gate verdict is %s" % report.get("verdict"))
    checks = {r["name"]: r for r in report.get("checks", [])}
    for r in report.get("checks", []):
        if r["mandatory"] and r["status"] != "PASS":
            why.append("%s is %s" % (r["name"], r["status"]))
    import release_tests
    for name, _ in release_tests.load():
        if name not in checks:
            why.append("mandatory test %s is not in the report (partial run?)" % name)
    for n in ("jiffy-serial-pal", "jiffy-serial-ntsc"):
        if n not in checks or checks[n]["status"] != "PASS":
            why.append("%s did not pass" % n)
    cp = os.path.join(root, "build", "ci", "commit.txt")
    tested = text(cp).strip() if os.path.isfile(cp) else None
    if tested != commit:
        why.append("the tests ran on commit %s, not %s" % (tested or "unknown", commit))
    return why


def provenance(out, rid, commit, describe, dirty, patch_sizes, report):
    files = {f: sha256(read(os.path.join(out, f))) for f in list_files(out) if f not in NO_SUMS}
    return {"id": rid, "commit": commit, "describe": describe, "dirty": dirty,
            "commit_time": git("show", "-s", "--format=%cI", commit),
            "tests_gate": report["verdict"] if report else "not run",
            "tools": tool_versions(), "submodules": submodules(), "ci_run": ci_run(),
            "patch_bytes": patch_sizes, "files": files}


def write_sums(out):
    lines = ["%s  %s" % (sha256(read(os.path.join(out, f))), f) for f in list_files(out) if f not in NO_SUMS]
    write(os.path.join(out, "SHA256SUMS"), "\n".join(lines) + "\n")


def safe_id(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-") or "unknown"


def make_release(args):
    commit = git("rev-parse", "HEAD")
    describe = git("describe", "--tags", "--always")
    dirty = bool(git("status", "--porcelain"))
    if dirty and not args.allow_dirty:
        raise ReleaseError("the working tree has changes; commit them or use --allow-dirty for a local run")
    report = load_report()
    if args.require_jiffy:
        why = check_gate(report, commit)
        if why:
            raise ReleaseError("release gate not satisfied:\n  - " + "\n  - ".join(why))
    rid = safe_id(args.id or describe + ("-dirty" if dirty else ""))
    out = os.path.abspath(args.out or os.path.join(ROOT, "build", "release", rid))
    snap = build_twice()
    stock = {}
    for n, h in stock_hashes().items():
        data = read(os.path.join(ROOT, "build", "STOCK", n))
        if sha256(data) != h:
            raise ReleaseError("build/STOCK/%s does not match baseline/stock.sha256" % n)
        stock[n] = data
    shutil.rmtree(out, ignore_errors=True)
    hashes, patch_sizes = collect(out, ROOT, stock)
    write(os.path.join(out, "ROM-HASHES.txt"), rom_hashes_text(hashes, commit))
    prov = provenance(out, rid, commit, describe, dirty, patch_sizes, report)
    write(os.path.join(out, "RELEASE_NOTES.md"), release_notes(rid, prov, report, ROOT))
    prov["files"] = {f: sha256(read(os.path.join(out, f))) for f in list_files(out) if f not in NO_SUMS}
    write(os.path.join(out, "PROVENANCE.json"), json.dumps(prov, indent=2, sort_keys=True) + "\n")
    write_sums(out)
    problems = guard_bundle(out, denylist(), stock.values())
    if problems:
        shutil.rmtree(out, ignore_errors=True)
        raise ReleaseError("bundle refused, removed:\n  - " + "\n  - ".join(problems))
    if not args.out:
        write(os.path.join(ROOT, "build", "release", "LATEST"), rid + "\n")
    print("release: %s (%d files) in %s" % (rid, len(list_files(out)), os.path.relpath(out, ROOT)))
    return 0


def check_release(args):
    out = args.dir
    if not out:
        latest = os.path.join(ROOT, "build", "release", "LATEST")
        if not os.path.isfile(latest):
            raise ReleaseError("no bundle: run `make release` or pass a directory")
        out = os.path.join(ROOT, "build", "release", text(latest).strip())
    out = os.path.abspath(out)
    if not os.path.isdir(out):
        raise ReleaseError("%s is not a directory" % out)
    problems = guard_bundle(out, denylist(), [read(os.path.join(ROOT, "build", "STOCK", n)) for n in ROM_FILES
                                              if os.path.isfile(os.path.join(ROOT, "build", "STOCK", n))])
    pp = os.path.join(out, "PROVENANCE.json")
    if not os.path.isfile(pp):
        problems.append("PROVENANCE.json is missing")
    else:
        prov = json.loads(text(pp))
        for f, h in prov["files"].items():
            p = os.path.join(out, f)
            if not os.path.isfile(p) or sha256(read(p)) != h:
                problems.append("%s: does not match PROVENANCE.json" % f)
        if prov["dirty"] and not args.allow_dirty:
            problems.append("the bundle was built from a dirty tree")
        try:
            if prov["commit"] != git("rev-parse", "HEAD"):
                problems.append("bundle commit %s is not the checked-out HEAD" % prov["commit"][:12])
        except ReleaseError:
            pass
    if problems:
        print("release-check: FAILED\n  - " + "\n  - ".join(problems), file=sys.stderr)
        return 1
    print("release-check: OK (%s)" % os.path.relpath(out, ROOT))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir", nargs="?", help="with --check: bundle directory (default: the latest)")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--id")
    ap.add_argument("--require-jiffy", action="store_true")
    ap.add_argument("--allow-dirty", action="store_true")
    args = ap.parse_args(argv)
    try:
        return check_release(args) if args.check else make_release(args)
    except ReleaseError as e:
        print("release: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
