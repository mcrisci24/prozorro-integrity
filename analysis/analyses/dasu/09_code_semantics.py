# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""What do the violation codes actually mean, and is any of it corruption?

The professor asked two questions that turn out to be the same question. Take three codes
and read what they actually mean. And: are these criminal corruption findings, or
administrative paperwork failures that happen to sit under a field whose keys begin with
the word "corruption"?

The answer matters more than anything else in the project, because every sentence written
about this data inherits it.

The authoritative source is the Prozorro standards repository, file
`monitorings/monitoring_violation_type.json`, which carries an official English and
Ukrainian title for each of the 21 keys. It is the dictionary the DASU cabinet UI writes
against and the audit API validates against. Saved locally at
`data/reference/monitoring_violation_type.json`.

Reading it, the `corruption` prefix is a naming convention in an API schema. It is not a
legal characterisation, and it is not DASU's word for what it found. Every one of the 21
titles describes a breach of the procurement law. None describes bribery, kickbacks,
embezzlement or any criminal offence. This script sets the official title beside each code
so the point cannot be argued with, classifies each by what kind of failure it is, and
quantifies how much of the corpus sits in each class.

Separately, the AMCU register is a different animal and must not be pooled with this one.
An AMCU bid-rigging decision is a finding of anti-competitive concerted actions under
competition law: substantive conduct between firms, adjudicated, appealable to a court.
A DASU violationType is an auditor's finding that a contracting authority broke a
procurement rule. Both are administrative rather than criminal, but only one of them is
about collusion.

Read-only, local.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import json
from pathlib import Path

import pandas as pd

HERE = DASU
REF = REF / "monitoring_violation_type.json"

# What kind of failure each code describes, read off the official title rather than the
# key. Three classes:
#   paperwork  - a document is missing, late, wrongly formatted or wrongly classified.
#                No decision about who wins is involved.
#   gatekeeping - the authority applied, or failed to apply, a rule that determines who
#                stays in the competition or who wins it. This is where favouritism would
#                show up, though the finding itself does not allege it.
#   access     - the authority avoided or misused the competitive procedure itself, so the
#                question is not who won but whether there was a contest at all.
CLASS = {
    "corruptionDescription": "paperwork",
    "documentsForm": "paperwork",
    "corruptionPublicDisclosure": "paperwork",
    "deadlineForThePublicationDocumentation": "paperwork",
    "corruptionUntimely": "paperwork",
    "corruptionFailureDocuments": "paperwork",
    "inaccuratePersonalData": "paperwork",
    "corruptionBiddingDocuments": "gatekeeping",
    "corruptionAwarded": "gatekeeping",
    "rejectionOfBidsNotByLaw": "gatekeeping",
    "corruptionConsideration": "gatekeeping",
    "corruptionBidSecurity": "gatekeeping",
    "corruptionContracting": "gatekeeping",
    "corruptionChanges": "gatekeeping",
    "notComplyDecisionACU": "gatekeeping",
    "corruptionCancelled": "access",
    "corruptionProcurementMethodType": "access",
    "useProceduresNotByLaw": "access",
    "contractsWithoutProcurement": "access",
    "servicesWithoutProcurementProcedure": "access",
    "other": "unclassifiable",
}

# Does the official title name any criminal act? Checked by reading all 21.
CRIMINAL = set()


def main() -> None:
    ref = json.loads(REF.read_text(encoding="utf-8"))
    codes = pd.read_csv(HERE / "codes.csv")
    counts = dict(zip(codes["code"], codes["n"]))
    total = sum(counts.values())

    rows = []
    for k, v in ref.items():
        rows.append({"code": k, "title_en": v["title_en"], "class": CLASS.get(k, "?"),
                     "n_assignments": int(counts.get(k, 0)),
                     "share": counts.get(k, 0) / total})
    d = pd.DataFrame(rows).sort_values("n_assignments", ascending=False)
    d.to_csv(HERE / "code_semantics.csv", index=False, encoding="utf-8-sig")

    print(f"official dictionary: {len(ref)} codes. Observed assignments: {total:,}\n")
    print(f"{'code':<38}{'class':<15}{'n':>8}{'share':>8}")
    for _, r in d.iterrows():
        print(f"{r['code']:<38}{r['class']:<15}{r['n_assignments']:>8,}{r['share']:>7.1%}")

    print("\n" + "=" * 78)
    print("THE THREE THE PROFESSOR ASKED FOR, read from the official English title")
    print("=" * 78)
    for k in ("corruptionAwarded", "corruptionBiddingDocuments", "corruptionDescription"):
        print(f"\n  {k}   [{CLASS[k]}]   {counts.get(k, 0):,} assignments")
        print(f"    official EN: {ref[k]['title_en']}")
        print(f"    official UK: {ref[k]['title_uk']}")
    print("\n  Note on corruptionAwarded: the official English reads 'Rejection of bids that")
    print("  are subject to rejection', which is a mistranslation of the Ukrainian. The")
    print("  Ukrainian says NE vidkhylennya, the FAILURE to reject bids that should have")
    print("  been rejected. Anyone reading only the English title gets it backwards.")

    print("\n" + "=" * 78)
    print("IS THIS CORRUPTION?")
    print("=" * 78)
    print(f"  codes whose official title names a criminal act : {len(CRIMINAL)} of {len(ref)}")
    g = d.groupby("class")["n_assignments"].sum().sort_values(ascending=False)
    print(f"\n  {'class of failure':<18}{'assignments':>13}{'share':>8}")
    for k, v in g.items():
        print(f"  {k:<18}{v:>13,}{v / total:>7.1%}")
    nonother = total - counts.get("other", 0)
    g2 = d[d["code"] != "other"].groupby("class")["n_assignments"].sum()
    print(f"\n  excluding 'other' ({counts.get('other', 0):,} assignments, "
          f"{counts.get('other', 0) / total:.1%} of the total):")
    for k, v in g2.sort_values(ascending=False).items():
        print(f"    {k:<16}{v:>13,}{v / nonother:>7.1%}")

    print("\n  The `corruption` prefix is a key-naming convention in the Prozorro API")
    print("  schema. It is not a legal characterisation and it is not DASU's word for")
    print("  what it found. A DASU violationType is an auditor's finding that a")
    print("  contracting authority broke a rule in the procurement law. It is an")
    print("  administrative finding, it attaches to the BUYER and not to the supplier,")
    print("  and none of the 21 titles alleges bribery, kickback or embezzlement.")
    print("\n  The AMCU register is a different instrument and must not be pooled with")
    print("  this one. An AMCU decision finds anti-competitive concerted actions between")
    print("  FIRMS under competition law: substantive conduct, adjudicated, appealable.")
    print("  That is the register to use for anything described as collusion.")
    print("\nwrote code_semantics.csv")


if __name__ == "__main__":
    main()
