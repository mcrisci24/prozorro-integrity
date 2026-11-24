# F1. Sanction forecasting: what already exists, what is missing, and whether it is feasible

24 November 2026. Every statement below was checked in code or data in this session (`inspected` or
`reproduced`), not taken from a write-up.

## Verdict

**The project had no company-level sanction forecasting system.** It had retrospective risk indicators and
one forward-in-time association test. Nothing produced a probability for a horizon, was validated on
rolling prediction dates, was checked for calibration, or was served for one company in the product.

## What exists (inspected)

| Component | File | What it really does | Forecast? |
|---|---|---|---|
| Pair and firm ranking model (C12) | `analysis/studies/6_models/pair_risk_model.py` | One prediction date: bidding Dec 2019 to Dec 2022, label = first AMCU decision 2023-2026. Ranks pairs and firms (positive-unlabeled framing). Firm AUC 0.752; size and activity alone 0.758 (`data/gold/pair_risk_model.txt`, `reported` there, read here). LightGBM stopped at 2 rounds. | A forward association test on a single split. No horizons, no calibration, no rolling dates, not served. |
| Size-matched test | `6_models/size_matched_test.py` | Compares behavior within size-matched sets to separate conduct from exposure. | Diagnostic. |
| Review-priority score | `8_sanctions_and_triage/review_score.py` | Share of ties present (contact, owner, quiet pair); one forward test from 1 Jan 2023: AUC 0.590 vs size alone 0.634. | A ranking, weaker than size. |
| Sanction effect, successor firms | `8_sanctions_and_triage/sanction_effect.py`, `successor_firms.py` | What happens after a sanction. | Retrospective. |
| Model cards in the product | `platform/apps/api/app/services/models.py`, `models-view.tsx` | Shows stored metrics (`model_cards.csv`), including an "AMCU forecast comparison" of AUCs. | Reports numbers; predicts nothing. |
| Company page | `platform/apps/web/src/app/(app)/company/[code]`, `entity-views.tsx`, `GET /api/v1/company/{code}` | Retrospective evidence for one company. | No forecast. |

## What is reused

- **Dated warehouse tables**, all read-only: bids `MC_V_LOT_BIDS_UNMASKED`, AMCU decisions
  `MC_AMCU_DECISIONS_V20261029`, contacts `MC_BID_CONTACTS_V20261106`, officers
  `MC_TENDER_OFFICERS_V20261107`, registry `MC_EDR_ENTITIES_V20260929` (through the LATEST view), DASU
  monitorings.
- **Signal definitions:** the service-contact screen (more than five firms on one phone or e-mail) from
  C17 and the review score, recomputed as of each prediction date; strength against par from the
  favoritism test; cheapest-bid-lost.
- **Lessons from C12 and C20:** size predicts sanctions about as well as behavior, seven learners land
  within 0.01 of each other, and the label, not the algorithm, is the limit. So the size-only model is
  the benchmark to beat, and deep learning is not justified.
- **Product:** the gold-file loader (`app/data/gold.py`), roles and personal-data controls
  (`app/deps.py`, `app/core/privacy.py`), the company page, and the API client.

## What was missing (built in this work)

1. A point-in-time company panel with outcome dates, follow-up and censoring
   (`analysis/studies/12_sanction_forecast/panel.py`).
2. Survival models with horizon probabilities that rise with the horizon (`survival.py`).
3. Rolling out-of-time validation, a final untouched test, calibration and clustered uncertainty
   (`fit_models.py`).
4. Leakage and unit tests (`analysis/tests/test_sanction_forecast.py`).
5. Serving and a company search page, **only if the model passes the gate** (F3).

## Data feasibility (`reproduced`, queries in the panel and feasibility logs)

| Fact | Value | Consequence |
|---|---|---|
| Bid history | 5,407,083 lot-bid rows, 31 Dec 2019 to 17 Apr 2026 | First prediction date with 12 months of history: 1 Jan 2021; 24-month windows from 1 Jan 2022 |
| AMCU decisions | 6,929 rows, 4,859 company codes, 24 Apr 2018 to 24 Sep 2026; 76 undated (excluded) | Outcomes observable to the end of August 2026 (`ADMIN_END`) |
| Decisions a year (companies) | 2021: 384, 2022: 152, 2023: 560, 2024: 980, 2025: 1,148, 2026 to Sep: 800 | Enforcement intensity swings by a factor of seven: absolute probabilities will need recalibration |
| Gap in the decision data | Jan 2026: 2 decisions, Feb 2026: 4; neighboring months 62-234 | Outcome windows covering early 2026 are deflated: label availability, flagged in every result |
| Eligible companies (a bid in the past 12 months) | 32,061 to 68,747 per quarterly date | Enough companies at every date |
| Companies named by AMCU within 12 months, per date | 73 (Jan 2022) to 519 (Oct 2024) | Enough events for regularized models; few for deep models |
| Registry | registration date and current status only; owners as a 2026 snapshot | Company age is usable; **ownership change and ownership network over time are `unavailable`** |
| DASU conclusions | `datePublished` on every conclusion | Prior audit findings can be dated as of each prediction date |
| Publication and conduct dates of AMCU decisions | not in the data | Event = decision date; a 30-day publication lag is assumed for features |

**Compute.** The panel query ran in 28 seconds on the X-Small warehouse (query
`01c8a1b2-0104-36ab-001b-805b02036b72`); local fitting takes minutes. Cost: well under 0.1 credit. No new
infrastructure is needed.

## What the forecast can and cannot mean

- **It predicts enforcement, not conduct.** AMCU acts on complaints, referrals and its own screening, with
  capacity that changed sharply with the war. A high probability means "companies like this one, as seen
  in public records on that date, were often named by AMCU soon after". It is not a probability of guilt,
  of corruption, or of collusion.
- **No outcome is a clean record.** A company AMCU never named may have colluded undetected. Rows
  without enough follow-up are censored, never treated as negatives.
- **Exposure confounds behavior.** Busier companies have more chances to be noticed. The size-only model
  is therefore the benchmark every richer model must beat.
- **Redacted defense spending is not in the bids**, so defense-heavy suppliers are partly invisible
  (project rule 3).
