"""Independent re-derivation of Oliivka (04348409) link counts.
Pull Oliivka's bids (small), its bidders' EDR person keys with national company counts, and their
bid addresses/phones/emails with national bidder counts; do the linkage in Python (not the colleague's SQL)."""
import json, collections, re
from scipy.stats import beta
from s_common import connect, q, QLOG
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"; OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"; CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
BUY = "04348409"
KEY = "REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','')"


def ci(k, n):
    lo = 0.0 if k == 0 else beta.ppf(0.025, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(0.975, k + 1, n - k)
    return f"{k}/{n} = {100*k/n:.2f}% (CI {100*lo:.2f}-{100*hi:.2f}%)"


conn, cur = connect()
try:
    roles = q(cur, "owner ROLE distribution", f"SELECT ROLE, COUNT(*) N, COUNT(DISTINCT EDRPOU) CO, COUNT_IF(PARTY_NORM LIKE '% КЕРІВНИК') HEAD_TAG FROM {OWN} GROUP BY 1 ORDER BY 2 DESC")
    print("roles:", [(r["ROLE"], r["N"], r["CO"], r["HEAD_TAG"]) for r in roles])
    bids = q(cur, "oliivka bids", f"""SELECT TID, COALESCE(LOT_ID,'~') LOT, EDRPOU, WINNER, METHOD, EVENT_DATE, N_BIDDERS, AWARD_AMOUNT, BUYER_NAME
                                      FROM {B} WHERE BUYER_ID = '{BUY}'""")
    print("buyer names:", collections.Counter(b["BUYER_NAME"] for b in bids).most_common(3))
    own = q(cur, "owner keys of oliivka bidders + national company count", f"""
      WITH keys AS (SELECT DISTINCT EDRPOU, ROLE, PARTY_NORM, {KEY} K FROM {OWN} WHERE PARTY_NORM IS NOT NULL),
      kc AS (SELECT K, COUNT(DISTINCT EDRPOU) NCO FROM keys WHERE K <> '' GROUP BY K)
      SELECT k.EDRPOU, k.ROLE, IFF(k.PARTY_NORM LIKE '% КЕРІВНИК', 1, 0) HEAD, k.K, kc.NCO
      FROM keys k JOIN kc ON kc.K = k.K
      WHERE k.EDRPOU IN (SELECT DISTINCT EDRPOU FROM {B} WHERE BUYER_ID = '{BUY}' AND EDRPOU IS NOT NULL)""")
    con = q(cur, "contact keys of oliivka bidders (any tender) + national bidder count", f"""
      WITH c AS (
        SELECT DISTINCT TID, EDRPOU, 'addr' T, REGEXP_REPLACE(UPPER(COALESCE(LOCALITY,'')||'|'||STREET),'[^А-ЯІЇЄҐA-Z0-9|]','') V FROM {CON} WHERE NULLIF(TRIM(STREET),'') IS NOT NULL
        UNION SELECT DISTINCT TID, EDRPOU, 'phone', PHONE9 FROM {CON} WHERE NULLIF(TRIM(PHONE9),'') IS NOT NULL
        UNION SELECT DISTINCT TID, EDRPOU, 'email', LOWER(TRIM(EMAIL)) FROM {CON} WHERE NULLIF(TRIM(EMAIL),'') IS NOT NULL),
      nb AS (SELECT T, V, COUNT(DISTINCT EDRPOU) NBID FROM c GROUP BY 1,2),
      ob AS (SELECT DISTINCT EDRPOU FROM {B} WHERE BUYER_ID = '{BUY}' AND EDRPOU IS NOT NULL),
      ot AS (SELECT DISTINCT TID FROM {B} WHERE BUYER_ID = '{BUY}'),
      oc AS (SELECT c.EDRPOU, c.T, c.V, nb.NBID, MAX(IFF(ot.TID IS NOT NULL, 1, 0)) AT_OLIIVKA, COUNT(DISTINCT c.TID) NT
             FROM c JOIN nb ON nb.T = c.T AND nb.V = c.V
             LEFT JOIN ot ON ot.TID = c.TID
             WHERE c.EDRPOU IN (SELECT EDRPOU FROM ob) GROUP BY 1,2,3,4)
      SELECT * FROM oc WHERE (T, V) IN (SELECT T, V FROM oc GROUP BY 1,2 HAVING COUNT(DISTINCT EDRPOU) >= 2)""")
    cov = q(cur, "oliivka bidder contact coverage", f"""
      SELECT COUNT(DISTINCT EDRPOU) BIDDERS, COUNT_IF(NULLIF(TRIM(STREET),'') IS NOT NULL) WITH_STREET, COUNT(*) ROWS_
      FROM {CON} WHERE TID IN (SELECT DISTINCT TID FROM {B} WHERE BUYER_ID = '{BUY}')""")
    print("contact coverage at oliivka tenders:", cov)
finally:
    print("QLOG", QLOG)
    conn.close()

# ---------- local linkage ----------
lots = collections.defaultdict(lambda: {"b": set(), "w": set(), "m": set(), "amt": None, "d": None})
for r in bids:
    L = lots[(r["TID"], r["LOT"])]
    if r["EDRPOU"]:
        L["b"].add(r["EDRPOU"])
    if r["WINNER"]:
        L["w"].add(r["WINNER"])
    L["m"].add(r["METHOD"])
    L["amt"] = r["AWARD_AMOUNT"] or L["amt"]
    if r["EVENT_DATE"] is not None:
        L["d"] = r["EVENT_DATE"] if L["d"] is None else min(L["d"], r["EVENT_DATE"])
print("lots total", len(lots), "bids", len(bids), "bids with EDRPOU", sum(1 for r in bids if r["EDRPOU"]))
print("WINNER looks like a code:", collections.Counter(bool(re.fullmatch(r"\d{8,10}", str(r["WINNER"]))) for r in bids if r["WINNER"]))
print("bidder code length mix:", collections.Counter(len(str(r["EDRPOU"])) for r in bids if r["EDRPOU"]))
keys = {n: collections.defaultdict(set) for n in ("key_any", "key_cap", "fs_any", "fs_cap", "head_any", "head_cap")}
for r in own:
    cap = r["NCO"] <= 10 and len(r["K"]) >= 12
    keys["key_any"][r["EDRPOU"]].add(r["K"])
    if cap:
        keys["key_cap"][r["EDRPOU"]].add(r["K"])
    if r["ROLE"] in ("founder", "signer"):
        keys["fs_any"][r["EDRPOU"]].add(r["K"])
        if cap:
            keys["fs_cap"][r["EDRPOU"]].add(r["K"])
    if r["HEAD"] == 1:
        keys["head_any"][r["EDRPOU"]].add(r["K"])
        if cap:
            keys["head_cap"][r["EDRPOU"]].add(r["K"])
cont = {n: collections.defaultdict(set) for n in ("addr_any_tender", "addr_any_tender_cap", "phone_email_any_tender", "phone_email_any_tender_cap")}
for r in con:
    if r["T"] == "addr":
        cont["addr_any_tender"][r["EDRPOU"]].add(r["V"])
        if r["NBID"] <= 5:
            cont["addr_any_tender_cap"][r["EDRPOU"]].add(r["V"])
    else:
        cont["phone_email_any_tender"][r["EDRPOU"]].add((r["T"], r["V"]))
        if r["NBID"] <= 5:
            cont["phone_email_any_tender_cap"][r["EDRPOU"]].add((r["T"], r["V"]))
RULES = {**keys, **cont}
awarded = {k: v for k, v in lots.items() if len(v["w"]) == 1 and next(iter(v["w"])) in v["b"]}
res = {}
for ver, cond in [("eq2", lambda n: n == 2), ("ge2", lambda n: n >= 2)]:
    sel = {k: v for k, v in awarded.items() if cond(len(v["b"]))}
    allv = {k: v for k, v in lots.items() if cond(len(v["b"]))}
    print(f"\n{ver}: lots with bidders={len(allv)}, awarded(1 winner among bidders)={len(sel)}, tenders={len({k[0] for k in sel})}")
    print("  methods of awarded:", dict(collections.Counter(next(iter(v['m'])) for v in sel.values())))
    print("  years:", dict(sorted(collections.Counter(str(v['d'])[:4] for v in sel.values()).items())))
    pairs = [(k, next(iter(v["w"])), l) for k, v in sel.items() for l in v["b"] if l != next(iter(v["w"]))]
    for name, d in RULES.items():
        lp = [p for p in pairs if d.get(p[1], set()) & d.get(p[2], set())]
        ll = {p[0] for p in lp}
        res[f"{ver}_{name}"] = (len(ll), len(sel), len(lp), len(pairs))
        print(f"  {name:28s} lots {ci(len(ll), len(sel))} | pairs {len(lp)}/{len(pairs)} | firm pairs {len({(p[1], p[2]) for p in lp})}")
        if ver == "ge2" and name in ("key_any", "head_any", "addr_any_tender", "phone_email_any_tender_cap"):
            for k in sorted(ll):
                v = sel[k]
                w = next(iter(v["w"]))
                linked = [p[2] for p in lp if p[0] == k]
                print(f"     {k[0][:8]} lot {k[1][:8]} {str(v['d'])[:10]} nb={len(v['b'])} m={next(iter(v['m']))} amt={v['amt']} W={w} L={linked} shared={[sorted(d[w] & d[l])[:3] for l in linked]}")
json.dump(res, open("s1_out.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
