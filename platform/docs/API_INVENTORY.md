# API inventory: the console, section by section

Every section of `analysis/dashboard/app.py`, the endpoint that now serves it, and what it reads.
All endpoints need a session cookie or `X-API-Key`; interactive docs at `/docs` when the API runs.
Warehouse objects are in `PROZORRO.DEV` unless noted (`LB` = `MC_V_LOT_BIDS_LIVE_UNMASKED`).

| # | Console tab | Endpoint(s) | Warehouse | Gold / silver files |
|---|---|---|---|---|
| 0 | Overview (hero, map, regions, price vs familiarity, industries) | `GET /api/v1/overview` | LB, `MC_V_STRICT_PAIRS` | sole_trader_links, officer_follow_cases, buyer_favouritism_cells, critical_industries |
| 1 | Linked bidders | `GET /api/v1/linked-bidders?days&industry` | LB, `MC_BID_CONTACTS_LIVE`, `MC_V_EDR_OWNERS_LATEST`, `MC_V_AMCU_FIRMS` | |
| 2 | AMCU check, sanctions, successors | `GET /api/v1/amcu/check?codes`, `/amcu/sanction-effect`, `/amcu/successors?q` | LB, `MC_AMCU_DECISIONS_V20261029`, owners, contacts, pairs, `MC_EDR_ENTITIES_V20260929` | sanction_effect_cells, successor_comparison, successor_firms |
| 3 | Quiet markets | `GET /api/v1/quiet-markets?min_shared` | `MC_COVER_BIDDING_V20261029`, entities, pairs, AMCU firms | sole_trader_links |
| 4 | DASU codes | `GET /api/v1/dasu/coding-series`, `POST /dasu/suggest`, `GET /dasu/backlog`, `POST /dasu/batch`, `GET /dasu/batch/{id}`, `GET /dasu/batch/{id}/download` | | silver/train_redacted, silver/target_redacted |
| 5 | Registers (+ referral log) | `GET /api/v1/registers/lookup?q`; referrals in `/workspace/referrals` | entities, owners, AMCU, LB, `MC_TENDER_OFFICERS_LIVE` | successor_firms, review_score, court_named_convictions |
| 6 | Favouritism (+ buyer's side) | `GET /api/v1/favouritism?level&q`, `/favouritism/buyer-side`, buyer profile via `/buyer/{code}` | LB, entities, `PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS` | officer_favoured, buyer_supplier_favouritism |
| 7 | Subcontracting | `GET /api/v1/subcontracting` | LB, entities | |
| 8 | Review priority | `GET /api/v1/review-priority?min_ties&q&limit` | | review_score |
| 9 | Model performance | `GET /api/v1/models`, `/models/{key}` | | model_cards, model_thresholds, model_curves, dasu_code_metrics |
| 10 | Tender X-ray (queue + one tender) | `GET /api/v1/xray/queue?days&industry`, `/xray/{tid}`, `/xray/{tid}/report?fmt&lang` | LB, AMCU, owners, contacts, pairs, officers, `PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS`, GOLD tenders | sole_trader_links, successor_firms, review_score, buyer_supplier_favouritism, officer_favoured |

## New in the platform

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/search?q` | tender id, EDRPOU/RNOKPP, company or buyer name, person (with permission) |
| `GET /api/v1/company/{code}` | company investigation: registers, priority, AMCU, favouritism, recent tenders |
| `GET /api/v1/buyer/{code}` | buyer investigation: buyer's side, suppliers, favoured suppliers, officers, tenders |
| `GET /api/v1/pair/{a}/{b}` | bidder-pair investigation: co-bidding, ties, prices on shared lots |
| `/api/v1/auth/*` | signup, login, logout, me, switch-org |
| `/api/v1/workspace/*` | team and roles, watchlists, saved investigations, alerts (+ run), usage, history, API keys, referrals |
| `GET /api/v1/health`, `/ready`, `/meta` | liveness, readiness (warehouse + gold), data anchor and freshness |
| `POST /api/v1/admin/cache/clear` | admin: drop cached warehouse results |

## Contract rules

* Responses are JSON; NaN/inf become `null`; dates are ISO strings.
* Errors: `401` sign-in, `403` role or plan, `402` plan limit on a resource, `404`, `422` bad input,
  `429` daily usage limit, `502` warehouse query failed, `503` warehouse or gold file unavailable
  (with a `remedy`).
* `?en=true` returns data values in English (people transliterated, organisations from the
  translation cache); it never changes numbers.
* TypeScript types can be generated from the live schema: `npm run gen:api` in `apps/web`.
