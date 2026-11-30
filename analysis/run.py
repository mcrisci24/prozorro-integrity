# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""One entry point for every analysis in this project.

    py -3.12 analysis/run.py                       list everything
    py -3.12 analysis/run.py --group studies/3_dasu_findings    list one folder
    py -3.12 analysis/run.py --warehouse           list the ones that hit Snowflake
    py -3.12 analysis/run.py base_rates            run one, by any unambiguous prefix
    py -3.12 analysis/run.py 11_topics --seed 7    anything after the name is passed on
    py -3.12 analysis/run.py --check               check inputs exist, run nothing

Scripts are plain Python and can be run directly as well. This exists so you do not have
to remember where any of them live, and so `--check` can tell you what a script needs
before it spends twenty minutes finding out.
"""
from __future__ import annotations

import argparse
import ast
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lib.paths import AMCU, DASU, EDR, GOLD, SILVER, describe  # noqa: E402

# pipeline/<layer> moves data between layers; studies/<n_study> holds one folder per
# study, numbered like the write-ups (C1, C2, ...); reports/ builds the documents.
# Listed in that order, because that is the order you would run them in.
PIPELINE_LAYERS = ["bronze", "silver", "gold", "warehouse"]   # warehouse = PROZORRO.DEV builds
STUDIES = sorted(d.name for d in (HERE / "studies").iterdir() if d.is_dir() and not d.name.startswith("__"))
GROUPS = [f"pipeline/{x}" for x in PIPELINE_LAYERS] + [f"studies/{x}" for x in STUDIES] + ["reports"]

# Scripts that open a Snowflake connection. Everything else is local and offline.
WAREHOUSE = {
    "cover_bidding", "firm_entry_and_rings", "foreign_bidders", "exact_screen_query",
    "firm_econ_query", "gap_query", "dataset_id_check", "snowflake_preflight",
    "build_lot_bids", "buyer_favouritism", "buyer_spread", "subcontract_links",
    "exclusion_window", "check_dev_views", "load_to_dev", "build_bid_contacts",
    "sole_traders", "parse_fop_register", "build_tender_officers", "refresh_live",
    "officer_favouritism", "court_names", "sanction_effect",
    "critical_industries", "triage_thresholds", "review_score", "successor_firms",
    "surprise_awards", "revenue_collapse", "closing_claims", "build_bid_dataset", "build_bid_dataset_v2", "fit_validate", "cancelled_coverage", "value_at_stake", "refresh_amcu", "official_indicators", "validation_audit",
}
# Scripts that call an external model API.
NETWORK = {"03_classify", "fetch_amcu", "fetch_edr", "fetch_nazk", "fetch_court"}


def summary(p: Path) -> str:
    """First sentence of the module docstring."""
    try:
        doc = ast.get_docstring(ast.parse(p.read_text(encoding="utf-8"))) or ""
    except Exception:
        return "(unreadable)"
    first = doc.strip().split("\n")[0].strip()
    return first if first else "(no docstring)"


def catalogue():
    out = []
    for g in GROUPS:
        d = HERE / g
        if not d.exists():
            continue
        for f in sorted(d.glob("*.py")):
            stem = f.stem
            tag = ("warehouse" if stem in WAREHOUSE else
                   "network" if stem in NETWORK else "local")
            out.append((g, stem, tag, f, summary(f)))
    return out


BUILD_ALL = ["build_network_data", "build_pairs_data", "build_visuals",
             "build_methods_tree", "build_brief_docx", "build_results_docx",
             "build_roman_one_pager_docx",
             "build_dashboard_script_docx", "build_methods_docx", "build_strategy_docx",
             "build_professor_questions_docx", "build_summary_docx", "build_buyer_steering_deck",
             "build_index"]


def main() -> None:
    # descriptions contain Cyrillic; a Windows console or pipe would crash on cp1252
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("name", nargs="?", help="script name or unambiguous prefix")
    ap.add_argument("--group", choices=GROUPS)
    ap.add_argument("--warehouse", action="store_true", help="list warehouse scripts only")
    ap.add_argument("--check", action="store_true", help="report data directories")
    ap.add_argument("-h", "--help", action="store_true")
    a, rest = ap.parse_known_args()

    if a.help:
        print(__doc__)
        return

    cat = catalogue()

    # --check is run.py's own flag only when no script was named. With a script it
    # belongs to that script, which is why build_rmd --check was being swallowed.
    if a.check and a.name:
        rest = ["--check", *rest]
        a.check = False

    if a.check:
        print(describe())
        print()
        missing = [n for n, p in (
            ("silver/edr_owners.csv", SILVER / "edr_owners.csv"),
            ("silver/edr_entities.csv", SILVER / "edr_entities.csv"),
            ("silver/amcu_decisions_court.csv", SILVER / "amcu_decisions_court.csv"),
            ("silver/target_redacted.csv", SILVER / "target_redacted.csv"),
            ("silver/train_redacted.csv", SILVER / "train_redacted.csv"),
            ("gold/cobid_rings.csv", GOLD / "cobid_rings.csv"),
            ("gold/cover_bidding_pairs.csv", GOLD / "cover_bidding_pairs.csv"),
            ("gold/firm_econ_single_lot.csv", GOLD / "firm_econ_single_lot.csv"),
        ) if not p.exists()]
        if not missing:
            print("all key inputs present")
            return
        # Do not just list what is absent; say what creates it. On a fresh clone
        # most of these are the big registers that cannot go in git, and the whole
        # question the reader has is "so what do I run".
        print("key inputs missing:")
        from lib.paths import HOW_TO_GET
        for m in missing:
            name = m.split("/")[-1]
            print(f"    {m}")
            hint = HOW_TO_GET.get(name)
            if hint:
                print(f"       -> {hint}")
        print()
        print("Or just run the whole thing:  py -3.12 analysis/pipeline.py")
        return

    if not a.name:
        groups = [a.group] if a.group else GROUPS
        shown = [c for c in cat if c[0] in groups
                 and (not a.warehouse or c[2] == "warehouse")]
        print(f"{len(shown)} scripts. Run one with: py -3.12 analysis/run.py <name>\n")
        last = None
        for g, stem, tag, _, doc in shown:
            if g != last:
                print(f"\n{g.upper()}")
                last = g
            mark = {"warehouse": " [SF]", "network": " [net]", "local": ""}[tag]
            print(f"  {stem:<30}{mark:<7}{doc[:76]}")
        print("\n  [SF] needs Snowflake, [net] calls an external API, "
              "everything else is local.")
        return

    if a.name == "build_all":
        for name in BUILD_ALL:
            hit = [c for c in cat if c[1] == name]
            if not hit:
                print(f"  skip {name}: not found"); continue
            print(f"\n--- {name}")
            rc = subprocess.call([sys.executable, str(hit[0][3])])
            if rc:
                print(f"  {name} exited {rc}; continuing")
        print("\nall deliverables rebuilt into deliverables/")
        return

    hits = [c for c in cat if c[1] == a.name] or \
           [c for c in cat if c[1].startswith(a.name)] or \
           [c for c in cat if a.name in c[1]]
    if not hits:
        print(f"no script matching {a.name!r}. Run without arguments to list them.")
        sys.exit(1)
    if len(hits) > 1:
        print(f"{a.name!r} is ambiguous:")
        for g, stem, _, _, doc in hits:
            print(f"   {g}/{stem:<30}{doc[:64]}")
        sys.exit(1)

    g, stem, tag, path, doc = hits[0]
    print(f"running {g}/{stem}" + (f"  [{tag}]" if tag != "local" else ""))
    print(f"  {doc}\n")
    sys.exit(subprocess.call([sys.executable, str(path), *rest]))


if __name__ == "__main__":
    main()
