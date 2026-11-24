# Correction history

Every published figure that was later found wrong, what replaced it, and where the old version is kept.
Old documents are archived, never overwritten. Newest first.

## 24 November 2026: independent validation audit

Source of the corrected figures: `docs/audit/P11_validation_audit_findings.md` (parts 1 and 2),
`analysis/studies/11_validation_audit/validation_audit.py`, `data/gold/validation_audit.json`. All on the dated
tables (bids of 5 Nov 2026), so they are reproducible.

| # | Claim | Was | Now | Why | Where it was |
|---|---|---|---|---|---|
| 1 | Cheapest bid lost: unlawful rejection | 11.1% of audited tenders, against 0.1% ("one in nine") | **6.4% of concluded audits** (295 of 4,604), against 0.07% (3 of 4,518): one in sixteen | Denominator was audits that found any violation | pitch, video script, X-ray tile and queue figure (dashboard and platform), C22, C23, market segments |
| 2 | Its risk ratio | 114 | **96.5** [Katz 31.0-300.7; buyer-clustered 34.9-304.2] | Live tables plus the wrong denominator | C22, C23 |
| 3 | Money | ₴140-674M a year of overpayment ($3-15M); ₴37-176M "put right at the auditor's rate (26%)" | Price gap in never-audited flagged tenders ₴4.71bn a year; share confirmed where audited 10.8% (3.1-20.8%); **scenario ₴97-510M a year**; avoidable and recovered amounts not measured | Wrong denominator (about 2x); extrapolation presented as an estimate; 26% is remediation, mostly unrecorded, not recovery | pitch, video script, C22 |
| 4 | Linked bidders as a predictor | both firms sanctioned 20.4% vs 1.1% | **forward: 9.8% vs 3.3% (3.0x; decision-clustered 2.4-3.6)**. 20.4% vs 1.1% stays as a descriptive, cross-sectional figure | Cross-sectional figure used for a predictive claim | X-ray tile, pitch, video script |
| 5 | Buyer's favored supplier | "should have been rejected" 54.6% vs 37.7% | out of time 27.7% vs 18.1%; buyer-clustered interval of the ratio 0.96-2.10: **not robust** | In-sample flags scored on their own wins | X-ray tile, pitch table |
| 6 | Officer's favored supplier | 54.5% vs 41.7% | out of time 50% vs 25% on **28 audits**: too few to rely on | Same | X-ray tile, pitch table |
| 7 | State-auditor tile | a concluded audit with no violation showed "watch", like an audit in progress | own state: "concluded, no violation found", with "covers only the stages examined; not a clearance" | Row-level audit of status, flag and codes (0 disagreements) | dashboard and platform X-ray |
| 8 | Scorecard brief | rates "of coded audits", undefined | defined as shares of audits that found a violation; cheapest-bid-lost 6.4% of all concluded audits added | Undefined denominator | scorecard brief |

**Not changed, and why.** The overview and linked-bidders pages still show 20.4% vs 1.1% as a description of
past pairs; it is labeled with the forward figure wherever a prediction is implied. Older research write-ups and
deliverables (results docx, results brief, buyer-steering deck) are kept as published; this file supersedes
their figures above.

**Video script (Claude Doc):** corrected in place on 24 Nov 2026 (16 edits, revision 29 to 45); earlier revisions stay in the doc's history.

**Archived versions:** `deliverables/archive/2026-11-24_before_correction/` (pitch, scorecard brief). The pitch was
rebuilt in place on 24 Nov (`py -3.12 analysis/reports/build_pitch_docx.py`).

## 24 November 2026: forecast phase II

- **2022 publication delay (F5):** first reported as a median of 204 days; it was our parser, which skipped 37 of 265
  register files. The true median is 6 days. F5 is corrected in place, with a note.
- **Validation protocol (F6), amendment 1:** the evaluation population changed from the weighted sample to the full
  population after fold A was seen, because the sample's estimates of the event rate were low on every date. This is a
  change to measurement only; both results are kept.

## 24 November 2026: sanction forecast, defects found during development

Kept for the record (`docs/forecast/F3_model_report.md`):

- **Run 1:** follow-up measured in days / 30.44 put rows followed exactly to a training cutoff two days short of
  the interval end; they were dropped and the remaining rows were all events. Fixed with calendar months.
  Report kept as `data/gold/forecast/model_report_run1_defective.json`.
- **Run 2:** features whose history grew with the calendar (24-month windows, growth, months since first bid,
  all-history contacts and audit counts) told the models the period, a hidden calendar-time feature. Linear models
  fell from 12-month AUC 0.74 to 0.68 once removed, so run 2's figures were inflated. Kept as
  `model_report_run2_calendar_leak.json`.

## Earlier corrections

- **C21:** the winner model as a surprise-award detector failed (AUC 0.467 as first specified); replaced by the
  cheapest-bid-lost rule.
- **P10:** cartelnet's data were not newer than ours: its bids end 17 April 2026; 21 September 2026 is the latest
  AMCU decision date.
- **NBU rate:** ₴41 per dollar from memory, replaced by ₴45.20 (bank.gov.ua, 19 November 2026).
