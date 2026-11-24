-- The three-way join, as SQL views in PROZORRO.DEV.
--
-- These sit on top of the MC_ tables that load_to_dev.py uploads. Because they are
-- views, nothing here is a copy: change a rule (say the name cap) by editing the view,
-- and every query that uses it picks the change up immediately.
--
-- The same logic also exists in Python under analysis/, which is the local fallback.
-- If the two ever disagree, that is a bug in one of them; check_dev_views.py compares
-- them.


-- 1. How many distinct firms each owner name appears on, nationally.
--    A name on hundreds of firms is a common name, not one person.
--
--    This deliberately counts the name EXACTLY as the register writes it (party_norm),
--    across every owner row, because that is how the hand-reviewed 188 pairs were built
--    (pipeline/gold/cobid_pairs_review.py). An alternative that strips role words and
--    drops corporate owners first gives 192 pairs, 178 of them the same. The 188 is the
--    set every write-up quotes, so this view reproduces it rather than redefining it.
CREATE OR REPLACE VIEW DEV.MC_V_OWNER_NAME_FREQ AS
SELECT party_norm, COUNT(DISTINCT TRIM(edrpou)) AS n_firms
FROM DEV.MC_EDR_OWNERS_V20260929
WHERE LENGTH(party_norm) > 2
GROUP BY party_norm;


-- 2. Each firm's owners, keeping only names rare enough to identify a person.
--    The cap of 10 firms per name is the single most important parameter in the project.
--    It already cost one withdrawn claim (C2) when it was looser.
CREATE OR REPLACE VIEW DEV.MC_V_FIRM_OWNERS_CAPPED AS
SELECT DISTINCT TRIM(o.edrpou) AS edrpou, o.party_norm AS person
FROM DEV.MC_EDR_OWNERS_V20260929 o
JOIN DEV.MC_V_OWNER_NAME_FREQ f ON f.party_norm = o.party_norm
WHERE f.n_firms <= 10;


-- 3. Every firm AMCU has ruled against for bid rigging, with how often and when.
--    Two kinds of code are valid: 8 digits is a company (EDRPOU), 10 digits is a sole
--    trader (ФОП, RNOKPP). Sole traders are 2,018 of the 6,929 register rows and they
--    bid in Prozorro under that same code, so dropping them understates the base rate.
--    (An earlier version of this view kept 8 digits only and got 0.82% instead of
--    1.21%.) The handful of 6, 9 and 11 digit codes are typos and match no bidder.
-- The register's newest load. refresh_amcu.py creates MC_AMCU_DECISIONS_V<snapshot date> weekly
-- and repoints this view; the first is the 29 Oct build.
CREATE VIEW IF NOT EXISTS DEV.MC_V_AMCU_DECISIONS_LATEST AS SELECT * FROM DEV.MC_AMCU_DECISIONS_V20261029;

CREATE OR REPLACE VIEW DEV.MC_V_AMCU_FIRMS AS
SELECT TRIM(code)                           AS edrpou,
       COUNT(DISTINCT decision_number)       AS n_decisions,
       MIN(TRY_TO_DATE(decision_date))       AS first_decision,
       MAX(TRY_TO_DATE(decision_date))       AS last_decision
FROM DEV.MC_V_AMCU_DECISIONS_LATEST
WHERE REGEXP_LIKE(TRIM(code), '^([0-9]{8}|[0-9]{10})$')
GROUP BY TRIM(code);


-- 4. One row per co-bidding pair with everything we know about it.
--    The spine is MC_COBID_RINGS: 150,994 pairs that met on the same lot 3+ times,
--    Dec 2019 to Dec 2022. Everything else is LEFT joined so no pair is lost.
CREATE OR REPLACE VIEW DEV.MC_V_PAIR_FEATURES AS
WITH shared AS (
    SELECT r.firm_a, r.firm_b,
           COUNT(DISTINCT oa.person) AS n_shared_owners,
           LISTAGG(DISTINCT oa.person, ' | ') AS shared_owner_names
    FROM DEV.MC_COBID_RINGS_V20261029 r
    JOIN DEV.MC_V_FIRM_OWNERS_CAPPED oa ON oa.edrpou = r.firm_a
    JOIN DEV.MC_V_FIRM_OWNERS_CAPPED ob ON ob.edrpou = r.firm_b
                                       AND ob.person = oa.person
    GROUP BY r.firm_a, r.firm_b
)
SELECT r.firm_a, r.firm_b,
       r.n_shared_lots,
       r.first_together,
       t.n_tenders,                       -- distinct tenders behind those lots
       t.max_lots_one_tender,
       c.wins_a, c.wins_b, c.wins_other,
       c.share_just_two,                  -- only these two firms bid on the lot
       c.asymmetry,                       -- 1 = one firm takes every win
       c.med_amount_ratio,                -- price gap, the cover-bidding signature
       c.mean_bidders,
       b.median_gap_s,                    -- seconds between their two submissions
       b.share_within_10m,
       COALESCE(s.n_shared_owners, 0)     AS n_shared_owners,
       s.shared_owner_names,
       (aa.edrpou IS NOT NULL)            AS a_sanctioned,
       (ab.edrpou IS NOT NULL)            AS b_sanctioned,
       (aa.edrpou IS NOT NULL AND ab.edrpou IS NOT NULL) AS both_sanctioned
FROM DEV.MC_COBID_RINGS_V20261029 r
LEFT JOIN DEV.MC_TENDER_SPREAD_V20261029 t ON t.firm_a = r.firm_a AND t.firm_b = r.firm_b
LEFT JOIN DEV.MC_COVER_BIDDING_V20261029 c ON c.firm_a = r.firm_a AND c.firm_b = r.firm_b
LEFT JOIN DEV.MC_BID_TIMING_V20261029    b ON b.firm_a = r.firm_a AND b.firm_b = r.firm_b
LEFT JOIN shared s                       ON s.firm_a = r.firm_a AND s.firm_b = r.firm_b
LEFT JOIN DEV.MC_V_AMCU_FIRMS aa ON aa.edrpou = r.firm_a
LEFT JOIN DEV.MC_V_AMCU_FIRMS ab ON ab.edrpou = r.firm_b;


-- 5. The headline set: recurring co-bidders that share a rare registered owner.
CREATE OR REPLACE VIEW DEV.MC_V_STRICT_PAIRS AS
SELECT *
FROM DEV.MC_V_PAIR_FEATURES
WHERE n_shared_owners > 0;


-- 6. The headline numbers in one row, so anyone can check them with one query.
CREATE OR REPLACE VIEW DEV.MC_V_HEADLINE AS
SELECT COUNT(*)                                             AS pairs,
       COUNT_IF(n_shared_owners > 0)                        AS strict_pairs,
       AVG(IFF(both_sanctioned, 1, 0))                      AS base_both_rate,
       AVG(IFF(n_shared_owners > 0, IFF(both_sanctioned, 1, 0), NULL))
                                                            AS strict_both_rate,
       AVG(IFF(n_shared_owners > 0, IFF(both_sanctioned, 1, 0), NULL))
         / NULLIF(AVG(IFF(both_sanctioned, 1, 0)), 0)       AS lift
FROM DEV.MC_V_PAIR_FEATURES;
