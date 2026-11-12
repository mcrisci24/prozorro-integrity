# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Can someone who clones the repo actually re-run this? Answer per script, from disk.

Written because "I pushed the code and some of the data" is not an answer to "can my
collaborators reproduce the result". This resolves every file a script reads, checks
whether that file is committed, and reports the first thing that would stop each script
on a fresh clone.

It parses the source rather than importing it, so nothing runs and nothing touches the
warehouse.

    py -3.12 analysis/lib/repro_check.py
    py -3.12 analysis/lib/repro_check.py --target cobid_pairs_review
"""
from __future__ import annotations

import argparse
import ast
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ANALYSIS = HERE.parent
ROOT = ANALYSIS.parent
from lib.paths import MATT  # noqa: E402  (Matt's copies live outside the project now)
REPO = MATT / "Prozorro-Research-Project"
TRACKED_PREFIX = "cartel-screening-audit/"

# Where each constant resolves to on disk, now that the data is in medallion layers.
# The per-source names are Layered objects that search gold, then silver, then that
# source's bronze folder, so a file named under AMCU may physically live in any of
# the three. This check follows the same order.
CONST_DIR = {"GOLD": "data/gold", "SILVER": "data/silver", "BRONZE": "data/bronze",
             "BRONZE_EDR": "data/bronze/edr", "BRONZE_AMCU": "data/bronze/amcu",
             "BRONZE_DASU": "data/bronze/dasu", "BRONZE_NAZK": "data/bronze/nazk",
             "BRONZE_COURT": "data/bronze/court",
             "AMCU": "data/gold", "DASU": "data/gold", "EDR": "data/gold",
             "NAZK": "data/gold", "COURT": "data/gold",
             "REF": "docs/reference", "DOCS": "docs/cartel", "DELIV": "deliverables",
             "SCRATCH": "scratch", "ROOT": "", "DATA": "data", "HERE": None}
# For the Layered constants, a file may be in any of these instead.
ALSO = ["data/gold", "data/silver", "data/bronze/edr", "data/bronze/amcu",
        "data/bronze/dasu", "data/bronze/nazk", "data/bronze/court"]


def tracked_files() -> set[str]:
    """Everything git actually has, as paths relative to cartel-screening-audit/.

    This is the whole point of the script: it asks GIT what is committed, not the
    filesystem. Checking the filesystem tells you what is on Mark's laptop, which is
    never the question. It was exactly this distinction that caught the 188-pair
    file being silently excluded by a stale .gitignore rule.
    """
    """Paths committed under cartel-screening-audit/, relative to that folder."""
    try:
        out = subprocess.run(["git", "ls-tree", "-r", "--name-only", "HEAD"],
                             cwd=REPO, capture_output=True, text=True, timeout=60)
    except Exception:
        return set()
    return {ln[len(TRACKED_PREFIX):] for ln in out.stdout.splitlines()
            if ln.startswith(TRACKED_PREFIX)}


def reads(path: Path) -> tuple[list[tuple[str, str]], bool]:
    """Which data files does this script READ, and does it need Snowflake?

    Parses the source with ast rather than importing it, so nothing executes and no
    warehouse connection is opened. Importing eighty scripts to find out what they
    read would run eighty scripts.
    """
    """(constant, filename) pairs the script reads, and whether it hits Snowflake."""
    src = path.read_text(encoding="utf-8")
    sf = "snowflake.connector" in src
    found: list[tuple[str, str]] = []

    try:
        tree = ast.parse(src)
    except SyntaxError:
        return found, sf

    # Resolve local aliases first. Plenty of scripts do `HERE = AMCU` at the top and
    # then read `HERE / "x.csv"`, and without this we would miss every one of those.
    # HERE = AMCU  style aliases
    alias: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name) \
                and isinstance(node.value, ast.Name) \
                and node.value.id in CONST_DIR:
            alias[node.targets[0].id] = node.value.id

    # CONST / "name.csv"
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            left, right = node.left, node.right
            if isinstance(left, ast.Name) and isinstance(right, ast.Constant) \
                    and isinstance(right.value, str):
                c = alias.get(left.id, left.id)
                if c in CONST_DIR:
                    found.append((c, right.value))
    return found, sf


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--target", help="check one script by name")
    a = ap.parse_args()

    tr = tracked_files()
    if not tr:
        print("could not read git tree; is Prozorro-Research-Project present?")
        return
    print(f"{len(tr)} files committed under {TRACKED_PREFIX}\n")

    scripts = sorted(ANALYSIS.rglob("*.py"))
    if a.target:
        scripts = [s for s in scripts if a.target in s.stem]

    runnable, blocked, warehouse = [], [], []
    for s in scripts:
        if s.name in {"paths.py", "repro_check.py", "run.py"}:
            continue
        deps, sf = reads(s)
        missing = []
        for const, fn in deps:
            d = CONST_DIR.get(const)
            if d is None:
                continue
            rel = f"{d}/{fn}" if d else fn
            # a Layered constant could resolve into any layer, so accept any of them
            candidates = [rel] + ([f"{x}/{fn}" for x in ALSO]
                                  if const in ("AMCU", "DASU", "EDR", "NAZK", "COURT")
                                  else [])
            found = next((c for c in candidates if c in tr), None)
            local = ROOT / (found or rel)
            if found is None:
                # a file the script writes rather than reads is not a blocker
                missing.append((rel, local.exists()))
        name = f"{s.parent.name}/{s.stem}"
        if sf:
            warehouse.append((name, missing))
        elif missing:
            blocked.append((name, missing))
        else:
            runnable.append(name)

    print("=" * 76)
    print("A. RUNS ON A FRESH CLONE, NO EXTRA DATA")
    print("=" * 76)
    for n in runnable:
        print(f"   {n}")
    print(f"   ({len(runnable)} scripts)")

    print()
    print("=" * 76)
    print("B. NEEDS SNOWFLAKE (Matt has it; Peter needs credentials)")
    print("=" * 76)
    for n, _ in warehouse:
        print(f"   {n}")
    print(f"   ({len(warehouse)} scripts)")

    print()
    print("=" * 76)
    print("C. BLOCKED: reads a file that is NOT committed")
    print("=" * 76)
    need: dict[str, list[str]] = {}
    for n, miss in blocked:
        for rel, on_disk in miss:
            need.setdefault(rel, []).append(n)
    for rel in sorted(need, key=lambda r: -len(need[r])):
        p = ROOT / rel
        sz = f"{p.stat().st_size / 1048576:.0f} MB" if p.exists() else "absent here too"
        print(f"   {rel:<42}{sz:>16}   blocks {len(need[rel])} script(s)")
        for n in sorted(need[rel])[:4]:
            print(f"        {n}")
    print(f"\n   ({len(blocked)} scripts blocked by {len(need)} missing file(s))")


if __name__ == "__main__":
    main()
