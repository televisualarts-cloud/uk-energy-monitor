#!/usr/bin/env python3
"""check_builds.py — every build tag inside one file must agree.

Build 261219.1  (version = YYMMDD.N in UT; bump on every change to this file)
Copyright (c) 2026 Andy Smith, G7IZU. Same licence as grid_server.py (PolyForm Strict 1.0.0).

Standard library only. No API keys. Run it from the project folder:

    python check_builds.py            # check, print a table, exit 1 on a mismatch
    python check_builds.py --quiet    # print only problems

Why this exists. A build tag used to live in two places in the same file: the
"Build YYMMDD.N" header comment, and a copy the dashboard footer actually showed —
`SERVER_BUILD` in grid_server.py, a hard-coded "HTML build ..." string in the footer
markup of grid_dashboard.html. Only the header was being bumped, so for six builds
the dashboard reported 261124.2 / 261123.1 while the files were at 261207.2 /
261216.1: a version nobody was running. Both now read their own header comment, and
this checks that no file ever grows a second, disagreeing copy again.

The rule is deliberately blunt, so it cannot produce a false alarm: within a single
file, every YYMMDD.N build tag must be the same string. A file with one tag passes
trivially; a file with none is reported as having none and does not fail.

It does NOT compare one file against another. The files are versioned independently
by design, so grid_server.py and grid_dashboard.html holding different tags is
correct, not a fault.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# What counts as DECLARING a build, as opposed to mentioning one.
#
# The first rule here was "every YYMMDD.N in a file must match", which is blunt enough
# never to miss the bug — and it immediately flagged gas_probe.py, where a comment reads
# "(06:00 here until build 261111.1: ...)". That is a historical reference in prose, not a
# second copy, and a checker that cries wolf gets switched off. So only two things count:
#
#   HEADER   the "Build YYMMDD.N" line in the file's own header comment: the one place to bump
#   COPY     something that DECLARES the build rather than mentioning it —
#              - an assignment to a *BUILD* name:  SERVER_BUILD = "YYMMDD.N"
#              - in an HTML file, a build tag in markup OUTSIDE any <!-- comment -->,
#                i.e. a string the page actually renders
#
# Prose anywhere else is ignored. Both halves of the real bug are caught: grid_server.py's
# SERVER_BUILD assignment, and grid_dashboard.html's hard-coded footer string.
HEADER_LINES = 40
HEADER = re.compile(r"build\b\W{0,6}(\d{6}\.\d+)", re.I)
# No leading \b: in SERVER_BUILD the underscore is a word character, so \bbuild\b would
# never match the constant at all.
ASSIGN = re.compile(r"\w*BUILD\w*\s*[:=]\s*[\"'](\d{6}\.\d+)[\"']", re.I)
RENDERED = re.compile(r"build\b\W{0,6}(\d{6}\.\d+)", re.I)
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)


def _blank_comments(text):
    """HTML comments replaced by spaces, so what is left is what the page renders and
    every line number still lines up with the original file."""
    return HTML_COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


# Files that carry a build tag. Missing ones are skipped without complaint, so this
# runs in a partial install (the modules are optional — see the README).
FILES = [
    "grid_server.py", "grid_dashboard.html", "grid_wall.html", "powercuts_page.html",
    "forecast_view.html", "rain_probe.py", "owm_onecall.py", "gas_probe.py",
    "gas_storage.py", "powercuts.py", "metar.py", "windcuts.py", "balancing.py",
    "wall.py", "osm_sites.py", "dno_data.py", "etys.py", "reservoirs.py",
    "build_network.py", "check_builds.py",
]


def tags_in(path: Path):
    """(header tag or None, [(line, tag, kind)] of declared copies, error or None)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return None, None, f"could not read: {e}"
    lines = text.splitlines()

    header = None
    for line in lines[:HEADER_LINES]:
        m = HEADER.search(line)
        if m:
            header = m.group(1)
            break

    copies = []
    for n, line in enumerate(lines, 1):
        for m in ASSIGN.finditer(line):
            copies.append((n, m.group(1), "assignment"))
    if path.suffix.lower() in (".html", ".htm"):
        for n, line in enumerate(_blank_comments(text).splitlines(), 1):
            for m in RENDERED.finditer(line):
                copies.append((n, m.group(1), "rendered"))
    return header, copies, None


def main(argv):
    quiet = "--quiet" in argv or "-q" in argv
    root = Path(__file__).resolve().parent
    rows, problems, checked = [], [], 0

    for name in FILES:
        p = root / name
        if not p.exists():
            continue
        checked += 1
        header, copies, err = tags_in(p)
        if err:
            problems.append(f"{name}: {err}")
            continue
        ref = header or (copies[0][1] if copies else None)
        off = [(n, t, k) for n, t, k in copies if t != ref]
        if off:
            where = ", ".join(f"line {n} ({k}): {t}" for n, t, k in off)
            problems.append(f"{name}: header says {ref}, but \u2014 {where}")
            rows.append((name, "MISMATCH", "/".join(sorted({ref or "?"} | {t for _, t, _ in off}))))
        elif ref:
            rows.append((name, "ok", ref))
        else:
            rows.append((name, "none", "\u2014"))

    if not quiet:
        w = max((len(r[0]) for r in rows), default=10)
        for name, state, tag in rows:
            print(f"{name:<{w}}  {state:<8}  {tag}")
        print(f"\n{checked} file{'' if checked == 1 else 's'} checked.")

    if problems:
        print("\nBUILD TAG MISMATCH:" if not quiet else "BUILD TAG MISMATCH:")
        for pr in problems:
            print("  " + pr)
        print("\nA file's header comment is the one place to bump. Anything that DECLARES the"
              "\nbuild — an assignment, or a string the page renders — must read it from there"
              "\nrather than keep a copy in step by hand. Prose that mentions an older build is"
              "\nfine and is ignored.")
        return 1

    if not quiet:
        print("All build tags agree within their own file.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
