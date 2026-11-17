"""Who are the EDR-linked rivals behind the two biggest A3 favoured relationships? Read-only, capped."""
import os
from common import connect, q, LOG

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
PAIRS = "('04343470','40470243'),('04412656','38688758')"
SQL = f"""
WITH fp (buyer_id, edrpou) AS (SELECT * FROM VALUES {PAIRS}),
won AS (SELECT DISTINCT l.tid, l.lot_id, fp.buyer_id, fp.edrpou AS fav
        FROM {LB} l JOIN fp ON fp.buyer_id = l.buyer_id AND fp.edrpou = l.winner WHERE l.n_bidders >= 2),
riv AS (SELECT w.buyer_id, w.fav, r.edrpou AS rival, ANY_VALUE(r.bidder_name) AS rival_name, COUNT(*) AS lots,
               MIN(r.event_date)::DATE AS first_lot, MAX(r.event_date)::DATE AS last_lot
        FROM won w JOIN {LB} r ON r.tid = w.tid AND r.lot_id = w.lot_id AND r.edrpou <> w.fav GROUP BY 1, 2, 3),
own AS (SELECT DISTINCT edrpou, role, party_norm,
               REGEXP_REPLACE(REGEXP_REPLACE(party_norm, ' КЕРІВНИК$', ''), '[^А-ЯІЇЄҐA-Z]', '') AS k FROM {OWN}),
ok AS (SELECT k FROM own WHERE LENGTH(k) >= 12 GROUP BY 1 HAVING COUNT(DISTINCT edrpou) BETWEEN 2 AND 10)
SELECT riv.buyer_id, riv.fav, riv.rival, riv.rival_name, riv.lots, riv.first_lot, riv.last_lot,
       a.role AS fav_role, b.role AS rival_role, a.party_norm AS shared_person
FROM riv JOIN own a ON a.edrpou = riv.fav JOIN own b ON b.edrpou = riv.rival AND b.k = a.k
WHERE a.k IN (SELECT k FROM ok)
ORDER BY riv.buyer_id, riv.lots DESC
LIMIT 50"""
conn, cur = connect()
try:
    d = q(cur, "names_top_a3", SQL, cap=50)
    print(d.to_string(index=False))
finally:
    conn.close()
    print(LOG)
