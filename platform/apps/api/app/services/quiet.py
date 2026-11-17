"""3 Quiet markets: staged competition nobody complains about (console tab 3)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.core.privacy import Viewer, person
from app.data import gold
from app.data.sources import AMCU_F, COVER, ENT, PAIRS, is_person_code
from app.i18n import translate as tr
from app.services.overview import contact_pairs_values
from app.warehouse.snowflake import wh

ZONE_X, ZONE_Y = .6, .8


def quiet(min_shared: int, viewer: Viewer) -> dict:
    mn = int(min_shared)
    qm = wh().cached(f"""SELECT c.firm_a, ea.name AS name_a, c.firm_b, eb.name AS name_b, c.n_shared, c.share_just_two,
                        c.asymmetry, c.wins_a, c.wins_b, (sp.firm_a IS NOT NULL) AS shared_owner,
                        (fa.edrpou IS NOT NULL AND fb.edrpou IS NOT NULL) AS both_amcu
                 FROM {COVER} c
                 LEFT JOIN {ENT} ea ON ea.edrpou = c.firm_a LEFT JOIN {ENT} eb ON eb.edrpou = c.firm_b
                 LEFT JOIN {PAIRS} sp ON (sp.firm_a = c.firm_a AND sp.firm_b = c.firm_b) OR (sp.firm_a = c.firm_b AND sp.firm_b = c.firm_a)
                 LEFT JOIN {AMCU_F} fa ON fa.edrpou = c.firm_a LEFT JOIN {AMCU_F} fb ON fb.edrpou = c.firm_b
                 WHERE c.n_shared >= %(mn)s ORDER BY c.n_shared DESC LIMIT 6000""", {"mn": mn}, tag="quiet_all")
    lk = gold.sole_trader_links()
    lset = set(zip(lk["ea"], lk["eb"])) | set(zip(lk["eb"], lk["ea"]))
    qm["shared_contact"] = [(x, y) in lset for x, y in zip(qm["firm_a"], qm["firm_b"])]
    for col in ("share_just_two", "asymmetry", "n_shared"):
        qm[col] = pd.to_numeric(qm[col])
    qm["shared_owner"] = qm["shared_owner"].astype(bool)
    qm["both_amcu"] = qm["both_amcu"].astype(bool)
    bg = qm[~qm["shared_owner"] & ~qm["shared_contact"]]
    # density of the untied pairs on a fixed 0-1 grid (the console drew this as a filled contour)
    bins = 30
    H, _, _ = np.histogram2d(bg["share_just_two"].clip(0, 1), bg["asymmetry"].clip(0, 1), bins=bins, range=[[0, 1], [0, 1]])

    tied = wh().cached(f"""WITH k0 AS (SELECT column1 AS a, column2 AS b FROM VALUES {contact_pairs_values()}),
                   k AS (SELECT a, b, 'contact' AS why FROM k0 UNION SELECT b, a, 'contact' FROM k0
                         UNION SELECT firm_a, firm_b, 'owner' FROM {PAIRS} UNION SELECT firm_b, firm_a, 'owner' FROM {PAIRS})
                   SELECT c.firm_a, ea.name AS name_a, c.firm_b, eb.name AS name_b, c.n_shared, c.share_just_two,
                          c.asymmetry, MAX(IFF(k.why = 'owner', 1, 0)) AS owner,
                          MAX(IFF(fa.edrpou IS NOT NULL AND fb.edrpou IS NOT NULL, 1, 0)) AS both_amcu
                   FROM {COVER} c JOIN k ON k.a = c.firm_a AND k.b = c.firm_b
                   LEFT JOIN {ENT} ea ON ea.edrpou = c.firm_a LEFT JOIN {ENT} eb ON eb.edrpou = c.firm_b
                   LEFT JOIN {AMCU_F} fa ON fa.edrpou = c.firm_a LEFT JOIN {AMCU_F} fb ON fb.edrpou = c.firm_b
                   WHERE c.n_shared >= %(mn)s GROUP BY 1, 2, 3, 4, 5, 6, 7""", {"mn": mn}, tag="quiet_tied")
    for col in ("share_just_two", "asymmetry", "n_shared", "owner", "both_amcu"):
        tied[col] = pd.to_numeric(tied[col])
    if viewer.en and len(tied):
        tied["name_a"] = tr.names(tied["name_a"], True)
        tied["name_b"] = tr.names(tied["name_b"], True)
    for col, code in (("name_a", "firm_a"), ("name_b", "firm_b")):
        tied[col] = [person(n, viewer) if is_person_code(c) else n for n, c in zip(tied[col], tied[code])]
    zone = tied[(tied["share_just_two"] >= ZONE_X) & (tied["asymmetry"] >= ZONE_Y)].sort_values(["owner", "n_shared"],
                                                                                                ascending=False)
    zone = zone.assign(tier=np.where(zone["n_shared"] >= 10, "investigate first", "investigate"))
    inzone_all = qm[(qm["share_just_two"] >= ZONE_X) & (qm["asymmetry"] >= ZONE_Y)]
    return {
        "min_shared": mn,
        "density": {"bins": bins, "counts": H.astype(int).tolist(), "n": int(len(bg))},
        "points": tied.to_dict("records"),
        "zone": zone.to_dict("records"),
        "kpis": {"tied_in_zone": int(len(zone)),
                 "tied_in_zone_both_amcu": float(zone["both_amcu"].mean()) if len(zone) else None,
                 "other_in_zone_both_amcu": float(inzone_all["both_amcu"].mean()) if len(inzone_all) else None,
                 "pairs_screened": int(len(qm))},
        "zone_box": {"x0": ZONE_X, "y0": ZONE_Y},
    }
