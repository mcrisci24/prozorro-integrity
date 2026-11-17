import pandas as pd
from chc import connect, q, dump_log
from sqlparts import rel_cte, LB
OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
PAIRS = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
BASE = f"""WITH {rel_cte()},
bids AS (SELECT TID, LOT_ID, EVENT_DATE, BUYER_ID, EDRPOU, WINNER, N_BIDDERS,
                IFF(COUNT(AMOUNT) OVER (PARTITION BY TID, LOT_ID) = N_BIDDERS, 1, 0) AS fully_priced
         FROM {LB} WHERE N_BIDDERS >= 2 AND WINNER IS NOT NULL AND BUYER_ID IS NOT NULL
         QUALIFY MAX(IFF(EDRPOU = WINNER, 1, 0)) OVER (PARTITION BY TID, LOT_ID) = 1),
lots AS (SELECT TID, LOT_ID, ANY_VALUE(BUYER_ID) buyer, ANY_VALUE(WINNER) winner, MAX(fully_priced) fp,
                IFF(MIN(EVENT_DATE) < '2022-02-24', 'prewar', 'war') period FROM bids GROUP BY 1, 2),
losers AS (SELECT TID, LOT_ID, WINNER, EDRPOU AS loser FROM bids WHERE EDRPOU <> WINNER),
keys AS (SELECT DISTINCT EDRPOU, ROLE, REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM, ' КЕРІВНИК$', ''), '[^А-ЯІЇЄҐA-Z]', '') AS pkey FROM {OWN}),
kf AS (SELECT pkey, COUNT(DISTINCT EDRPOU) nf FROM keys GROUP BY 1),
ok AS (SELECT k.* FROM keys k JOIN kf USING (pkey) WHERE kf.nf <= 10 AND LENGTH(pkey) >= 12),
okd AS (SELECT DISTINCT EDRPOU, pkey, IFF(ROLE = 'signer', 'signer', 'owner') AS r FROM ok),
plink AS (SELECT l.TID, l.LOT_ID,
                 MAX(1) AS any_person,
                 MAX(IFF(kw.r = 'owner' AND kl.r = 'owner', 1, 0)) AS owner_owner,
                 MAX(IFF(kw.r = 'signer' AND kl.r = 'signer', 1, 0)) AS signer_signer
          FROM losers l JOIN okd kw ON kw.EDRPOU = l.WINNER JOIN okd kl ON kl.EDRPOU = l.loser AND kl.pkey = kw.pkey
          GROUP BY 1, 2),
c AS (SELECT TID, EDRPOU, PHONE9, LOWER(TRIM(EMAIL)) AS email,
             NULLIF(REGEXP_REPLACE(UPPER(COALESCE(STREET, '') || '|' || COALESCE(LOCALITY, '')), '[^А-ЯІЇЄҐA-Z0-9|]', ''), '|') AS addr
      FROM {CON}),
pf AS (SELECT PHONE9 v, COUNT(DISTINCT EDRPOU) nf FROM c WHERE PHONE9 IS NOT NULL GROUP BY 1),
ef AS (SELECT email v, COUNT(DISTINCT EDRPOU) nf FROM c WHERE email IS NOT NULL AND email LIKE '%@%' GROUP BY 1),
af AS (SELECT addr v, COUNT(DISTINCT EDRPOU) nf FROM c WHERE addr IS NOT NULL AND LENGTH(addr) >= 8 GROUP BY 1),
cw AS (SELECT c.TID, c.EDRPOU, IFF(pf.nf <= 5, c.PHONE9, NULL) phone, IFF(ef.nf <= 5, c.email, NULL) email, IFF(af.nf <= 5, c.addr, NULL) addr
       FROM c LEFT JOIN pf ON pf.v = c.PHONE9 LEFT JOIN ef ON ef.v = c.email LEFT JOIN af ON af.v = c.addr),
clink AS (SELECT l.TID, l.LOT_ID,
                 MAX(IFF(a.phone = b.phone OR a.email = b.email, 1, 0)) AS phone_email,
                 MAX(IFF(a.addr = b.addr, 1, 0)) AS address
          FROM losers l JOIN cw a ON a.TID = l.TID AND a.EDRPOU = l.WINNER JOIN cw b ON b.TID = l.TID AND b.EDRPOU = l.loser
          GROUP BY 1, 2),
slink AS (SELECT DISTINCT l.TID, l.LOT_ID FROM losers l JOIN {PAIRS} p
          ON (p.FIRM_A = l.WINNER AND p.FIRM_B = l.loser) OR (p.FIRM_B = l.WINNER AND p.FIRM_A = l.loser)),
f AS (SELECT lots.*, COALESCE(plink.any_person, 0) any_person, COALESCE(plink.owner_owner, 0) owner_owner,
             COALESCE(plink.signer_signer, 0) signer_signer, COALESCE(clink.phone_email, 0) phone_email,
             COALESCE(clink.address, 0) address, IFF(slink.TID IS NOT NULL, 1, 0) strict_pair
      FROM lots LEFT JOIN plink USING (TID, LOT_ID) LEFT JOIN clink USING (TID, LOT_ID) LEFT JOIN slink USING (TID, LOT_ID))"""
AGG = """COUNT(*) lots, SUM(any_person) any_person, SUM(owner_owner) owner_owner, SUM(signer_signer) signer_signer,
         SUM(phone_email) phone_email, SUM(address) address, SUM(strict_pair) strict_pair,
         COUNT_IF(any_person + phone_email + address + strict_pair > 0) any_link"""
conn, cur = connect()
try:
    q(cur, "owner key sanity", f"""SELECT COUNT(*) rows_, COUNT_IF(REGEXP_LIKE(PARTY_NORM, '.*[а-яіїєґ].*')) has_lower,
        ANY_VALUE(PARTY_NORM) ex FROM {OWN}""")
    nat = q(cur, "A3 national link rates", BASE + f"""
      SELECT period, fp, {AGG} FROM f GROUP BY ROLLUP(period, fp) ORDER BY 1, 2""", show=False)
    grp = q(cur, "A3 link rates by favoured status", BASE + f""",
      defs AS (SELECT DISTINCT d FROM rel WHERE d IN ('P5_all', 'P5_all_strict', 'P5_half', 'ours_2x')),
      x AS (SELECT defs.d, f.*, CASE WHEN r.fav = 1 THEN 'fav' WHEN r.fav = 0 THEN 'ord_tested' ELSE 'untested' END AS grp
            FROM f CROSS JOIN defs LEFT JOIN rel r ON r.d = defs.d AND r.buyer = f.buyer AND r.supplier = f.winner)
      SELECT d, grp, {AGG} FROM x GROUP BY 1, 2 ORDER BY 1, 2""", show=False)
finally:
    dump_log(); conn.close()
cols = ["lots", "any_person", "owner_owner", "signer_signer", "phone_email", "address", "strict_pair", "any_link"]
nat[cols] = nat[cols].apply(pd.to_numeric); grp[cols] = grp[cols].apply(pd.to_numeric)
nat.to_csv("a3_nat.csv", index=False); grp.to_csv("a3_grp.csv", index=False)
def show(df, keys):
    out = df[keys + ["lots"]].copy()
    for c in cols[1:]:
        out[c] = (df[c] / df["lots"] * 100).round(4).astype(str) + "% (" + df[c].astype(int).astype(str) + ")"
    print(out.to_string(index=False))
print("\n=== national: share of competitive lots where winner and a losing rival are linked (rarity caps applied)")
show(nat, ["period", "fp"])
print("\n=== by favoured status of the winner's buyer-supplier relationship")
show(grp, ["d", "grp"])
