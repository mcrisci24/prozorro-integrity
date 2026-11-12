# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""The whole thing, start to finish, in the order it has to happen.

There are 87 scripts in this project and most of them are side investigations. This is
the spine: the eleven steps that take you from an empty clone to the numbers in the
write-ups. Run it and go and do something else for an hour.

    py -3.12 analysis/pipeline.py              # run everything that is missing
    py -3.12 analysis/pipeline.py --plan       # show the steps, run nothing
    py -3.12 analysis/pipeline.py --local      # skip the Snowflake steps
    py -3.12 analysis/pipeline.py --force      # rebuild even if outputs exist

Each step checks whether its output already exists and skips if it does, so you can
stop it with Ctrl-C and start it again without losing work. Nothing here writes to
Snowflake; every warehouse step is a read.

WHAT THE PIPELINE ACTUALLY BUILDS

The headline result is a three-way join and no single person on this team held all
three pieces until recently:

    Snowflake  ->  who bid against whom        (Matt's warehouse, 28.7M tenders)
    EDR        ->  who owns each company       (public download, 6.2M owner records)
    AMCU       ->  who was caught bid-rigging  (rebuilt from ~300 weekly snapshots)

Put together, those give 150,994 pairs of firms that repeatedly bid against each other,
188 of which share a rare owner, and the finding that both firms in such a pair carry
an AMCU bid-rigging decision 8.4 times more often than chance.

HOW LONG IT TAKES

The three Snowflake steps dominate: roughly 30 minutes each against 105 GB of raw
tender data. The EDR download is 772 MB. Everything else is minutes. A cold run is
about two hours, most of it unattended.

WHAT YOU NEED FIRST

  * Python 3.12 and `pip install -r requirements.txt`
  * for the [SF] steps only: a ~/.snowflake/connections.toml profile named `prozorro`,
    key-pair auth, role PROZORRO_READ_DEV_ROLE. Ask Matt. Without it you can still run
    everything else, because the Snowflake outputs are committed to the repo.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lib.paths import BRONZE_AMCU, BRONZE_EDR, GOLD, ROOT, SILVER  # noqa: E402

# Each step is: what it does, which script, what file proves it finished, and whether
# it needs the warehouse. `note` is what you would tell someone watching over your
# shoulder.
STEPS = [
    dict(
        name="Download the company register",
        script="pipeline/bronze/fetch_edr.py",
        output=BRONZE_EDR / "UO.zip",
        warehouse=False,
        note="772 MB from data.gov.ua, CC-BY. This is the piece that is too big for "
             "git, which is why you download it rather than cloning it.",
    ),
    dict(
        name="Parse the register into companies",
        script="pipeline/silver/parse_edr.py",
        output=SILVER / "edr_entities.csv",
        warehouse=False,
        note="Unpacks UO.zip into one row per company.",
    ),
    dict(
        name="Parse the register into owners",
        script="pipeline/silver/parse_owners.py",
        output=SILVER / "edr_owners.csv",
        warehouse=False,
        note="6,262,548 rows of edrpou, role, person. The person is a full three-part "
             "Ukrainian name and that is the only identifier we get: no tax number, "
             "no date of birth. Everything about name collisions follows from this.",
    ),
    dict(
        name="Rebuild the AMCU bid-rigging register",
        script="pipeline/bronze/fetch_amcu.py",
        output=BRONZE_AMCU / "snapshots",
        warehouse=False,
        network=True,
        note="AMCU only publishes a rolling three-year window, so the history has to "
             "be reassembled from ~300 weekly snapshots. Needs amcu_resources.json "
             "in scratch/; the finished register is committed, so skip this unless "
             "you are refreshing it.",
    ),
    dict(
        name="Find who bids against whom",
        script="pipeline/gold/firm_entry_and_rings.py",
        output=GOLD / "cobid_rings.csv",
        warehouse=True,
        note="The first big warehouse pass, about 30 minutes. Produces 150,994 pairs "
             "of firms that appeared on the same lot three or more times between "
             "Dec 2019 and Dec 2022.",
    ),
    dict(
        name="Measure who actually wins",
        script="pipeline/gold/cover_bidding.py",
        output=GOLD / "cover_bidding_pairs.csv",
        warehouse=True,
        note="Second warehouse pass, about 30 minutes. For each pair: how the wins "
             "split, how often they were the only two bidders, the gap between their "
             "prices. This is where cover bidding would show up.",
    ),
    dict(
        name="Measure when they submit",
        script="pipeline/gold/bid_timing.py",
        output=GOLD / "bid_timing_pairs.csv",
        warehouse=True,
        note="Third warehouse pass, 1,768s last time. Two firms filing minutes apart "
             "on every shared lot is joint preparation. GOLD has a column for this "
             "and it is empty, hence rebuilding it.",
    ),
    dict(
        name="Test shared ownership against chance",
        script="studies/2_shared_owners/cobid_ownership_test.py",
        output=GOLD / "cobid_ownership_results.csv",
        warehouse=False,
        note="The 24x result. Recurring co-bidders share an owner far more often than "
             "randomly paired firms do, with two separate control groups.",
    ),
    dict(
        name="Pull out the strict pairs",
        script="pipeline/gold/cobid_pairs_review.py",
        output=GOLD / "cobid_pairs_cap10_DETAIL.csv",
        warehouse=False,
        note="The 188 pairs: recurring co-bidders sharing an owner whose name is rare "
             "enough nationally to mean something. Capped at 10 firms per name, which "
             "is the single most important parameter in this project.",
    ),
    dict(
        name="Check the names are really the same people",
        script="studies/2_shared_owners/name_collision_audit.py",
        output=GOLD / "name_collision_audit.csv",
        warehouse=False,
        note="The obvious objection: Ukrainian surnames are concentrated, so are "
             "these just coincidences? Answer is mostly no, and the 8.4x holds at "
             "8.8x when you keep only the rarest names.",
    ),
    dict(
        name="Build the documents and visuals",
        script="run.py",
        args=["build_all"],
        output=ROOT / "deliverables" / "index.html",
        warehouse=False,
        note="Everything a human reads lands in deliverables/. Open index.html.",
    ),
]

# Optional extras. Not part of the spine because the conclusions are negative, but
# they are what you run if you want to see for yourself.
EXTRAS = [
    ("studies/6_models/pair_risk_model.py", "the forecasting model: 2019-22 behaviour predicting "
                                 "2023-26 AMCU decisions"),
    ("studies/6_models/size_matched_test.py", "does behaviour still matter once firm size is "
                                   "held constant? Mostly not"),
    ("studies/6_models/model_capacity_sweep.py", "seven learners including neural nets, all "
                                      "within 0.01 of each other"),
    ("studies/4_warehouse_checks/gold_signal_audit.py", "[SF] which GOLD columns actually contain data. "
                                     "Twelve are empty"),
    ("pipeline/bronze/fetch_nazk.py", "the national corruption-offenders register"),
    ("pipeline/bronze/fetch_court.py", "court decisions, one archive per year"),
]


def exists(p: Path) -> bool:
    return p.exists() and (p.is_dir() or p.stat().st_size > 0)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--plan", action="store_true", help="list the steps, run nothing")
    ap.add_argument("--local", action="store_true", help="skip the Snowflake steps")
    ap.add_argument("--force", action="store_true", help="rerun steps already done")
    ap.add_argument("--from-step", type=int, default=1, help="start at step N")
    a = ap.parse_args()

    print(f"Prozorro pipeline, {len(STEPS)} steps\n")

    if a.plan:
        for i, s in enumerate(STEPS, 1):
            tag = " [SF]" if s["warehouse"] else " [net]" if s.get("network") else ""
            mark = "done" if exists(s["output"]) else "to do"
            print(f"{i:>3}. {s['name']}{tag}")
            print(f"     {s['note']}")
            print(f"     -> {s['output'].relative_to(ROOT)}   ({mark})\n")
        print("Also available, not part of the main run:")
        for script, why in EXTRAS:
            print(f"     {script:<34}{why}")
        return

    done = skipped = failed = 0
    t_all = time.time()

    for i, s in enumerate(STEPS, 1):
        if i < a.from_step:
            continue
        tag = " [Snowflake]" if s["warehouse"] else ""
        print("=" * 78)
        print(f"STEP {i} of {len(STEPS)}: {s['name']}{tag}")
        print("=" * 78)
        print(s["note"])

        if s["warehouse"] and a.local:
            print("\n  skipped: --local was passed. The committed output is used "
                  "instead.\n")
            skipped += 1
            continue
        if exists(s["output"]) and not a.force:
            print(f"\n  already done: {s['output'].relative_to(ROOT)} exists. "
                  f"--force to rebuild.\n")
            skipped += 1
            continue

        cmd = [sys.executable, str(HERE / s["script"]), *s.get("args", [])]
        print(f"\n  running {s['script']} ...\n")
        t0 = time.time()
        rc = subprocess.call(cmd)
        dt = time.time() - t0

        if rc != 0:
            print(f"\n  FAILED after {dt:.0f}s with exit code {rc}.")
            print("  The pipeline stops here so you do not build on a broken step.")
            print(f"  Fix it, then: py -3.12 analysis/pipeline.py --from-step {i}\n")
            failed += 1
            break
        if not exists(s["output"]):
            print(f"\n  The script finished but {s['output'].name} was not created.")
            print("  Stopping, because the next step would read a file that is not "
                  "there.\n")
            failed += 1
            break
        print(f"\n  done in {dt:.0f}s -> {s['output'].relative_to(ROOT)}\n")
        done += 1

    print("=" * 78)
    print(f"{done} step(s) run, {skipped} already done, {failed} failed, "
          f"{time.time() - t_all:.0f}s total")
    if not failed:
        print("\nEverything readable is in deliverables/. Start with index.html.")
        print("To check what a fresh clone could run:  "
              "py -3.12 analysis/lib/repro_check.py")


if __name__ == "__main__":
    main()
