# Independent code review of the bid engine, 2026-11-30

Three independent skeptics (leakage, protocol compliance, engine correctness) reviewed the dataset SQL, the validation script and the shared engine without warehouse access; a fourth agent tried to refute every finding. 34 findings, 26 confirmed. Full findings, evidence and verdicts: `docs/bid/reviews/2026-11-30_code_review.json`. Fixes and their commits: see `docs/bid/CORRECTIONS.md`.

| id | confirmed | severity | finding | where |
|---|---|---|---|---|
| engine-1 | yes | major | Range and unstable states still return and display the single-price optimum | `platform/apps/api/app/services/bid.py:109` |
| engine-4 | yes | major | Expected profit subtracts a cost of unspecified VAT basis from a bid on the tender's VAT basis | `analysis/lib/bidintel/engine.py:103` |
| leakage-1 | yes | major | The stage-F price input is the post-auction price, which is set after the deadline and partly by rivals | `analysis/lib/bidintel/features.py:27` |
| leakage-2 | yes | major | From May 2026 the sample has no award-less lots, because the feed never stores cancelled tenders | `analysis/studies/14_bid_intelligence/build_bid_dataset_v2.py:64` |
| protocol-1 | yes | major | Stage F ships a refit whose product state comes from another model's gates; its own fresh-window gates are discarded | `analysis/studies/14_bid_intelligence/fit_validate.py:556` |
| protocol-16 | yes | major | The freshness gate is missing from the API path | `platform/apps/api/app/services/bid.py:95` |
| protocol-3 | yes | major | Three ablations keep the family they claim to remove (firm history through the familiarity prior; market ratio through lr_rel) | `analysis/lib/bidintel/features.py:84` |
| engine-10 | yes | minor | Competition scenarios do nothing when buyer and market bidder counts are missing | `analysis/lib/bidintel/engine.py:57` |
| engine-6 | yes | minor | Live history counts lots that have no decision in the snapshot as decided non-wins | `analysis/lib/bidintel/history.py:29` |
| engine-8 | yes | minor | Sensitivity table ignores the user's minimum margin and minimum win chance | `analysis/lib/bidintel/engine.py:142` |
| engine-9 | yes | minor | Optimum clamped at the 50% grid floor is reported as an 'ok' optimum and passes the stability gate | `analysis/lib/bidintel/engine.py:27` |
| leakage-3 | yes | minor | Lots without an active award become available at their earliest award decision, so later decisions leak | `analysis/studies/14_bid_intelligence/build_bid_dataset_v2.py:103` |
| leakage-4 | yes | minor | Fixed-lag availability can precede the decision: the 30-day fallback and the lag30/60/90 variants | `analysis/studies/14_bid_intelligence/build_bid_dataset_v2.py:126` |
| leakage-5 | yes | minor | Serving computes the month, market year and recency as of today, while training uses the deadline | `analysis/lib/bidintel/history.py:69` |
| protocol-11 | yes | minor | The pricing-policy sample is cut by deadline, dropping late-November and December holdout lots | `analysis/studies/14_bid_intelligence/fit_validate.py:360` |
| protocol-12 | yes | minor | The economic-value comparison is omitted for stage I | `analysis/studies/14_bid_intelligence/fit_validate.py:511` |
| protocol-13 | yes | minor | Nothing enforces 'holdout computed once': every rerun gets a new id and repoints current.json | `analysis/studies/14_bid_intelligence/fit_validate.py:637` |
| protocol-14 | yes | minor | Preservation gaps: the holdout summary in index.jsonl is always empty; the parquet lacks the stage, auxiliary outcomes and calibrated development scores; development-fold models are not saved | `analysis/studies/14_bid_intelligence/bid_eval.py:221` |
| protocol-15 | yes | minor | lag_check reuses the actual-date run's calibrators, although its docstring says it refits the calibration | `analysis/studies/14_bid_intelligence/fit_validate.py:604` |
| protocol-17 | yes | minor | Lot-bootstrap intervals cover only AUC, pred/obs, log loss, Brier and AUC minus M1 | `analysis/studies/14_bid_intelligence/fit_validate.py:282` |
| protocol-2 | yes | minor | Brier skill against the training base rate divides by ref*(1-ref) instead of the base-rate forecast's Brier on the scored rows | `analysis/studies/14_bid_intelligence/bid_eval.py:55` |
| protocol-5 | yes | minor | M4's second factor and the auxiliary targets differ from B1, with no dated revision | `analysis/lib/bidintel/model.py:95` |
| protocol-6 | yes | minor | The M2/M3 firm family is narrower than frozen: no CPV-division rejections, no region wins or rejections | `analysis/lib/bidintel/features.py:74` |
| protocol-7 | yes | minor | B0c and the market family use the CPV-division-by-procedure median, not the CPV-division median B1 names | `analysis/studies/14_bid_intelligence/build_bid_dataset_v2.py:192` |
| protocol-8 | yes | minor | Cross-fitted calibration scores fold A with a calibrator fitted on the later fold B | `analysis/studies/14_bid_intelligence/fit_validate.py:462` |
| protocol-9 | yes | minor | The calibration gate silently skips procedure slices with fewer than 200 bids | `analysis/studies/14_bid_intelligence/bid_eval.py:141` |
| engine-11 | no | none | policies() cuts the holdout sample with head(), dropping the end of the year | `analysis/studies/14_bid_intelligence/fit_validate.py:360` |
| engine-12 | no | none | Budget band at exact powers of ten may differ between Python and Snowflake | `analysis/studies/14_bid_intelligence/fit_validate.py:322` |
| engine-2 | no | none | The shipped final-stage model and calibrator are not the pair the gates certified | `analysis/studies/14_bid_intelligence/fit_validate.py:556` |
| engine-3 | no | none | expected_rivals is a per-lot mean used as the number of rivals a bid faces (B0b, M4, rivals KPI) | `analysis/lib/bidintel/features.py:107` |
| engine-5 | no | none | The API skips the freshness gate; the dashboard measures table build time, not data recency | `platform/apps/api/app/services/bid.py:97` |
| engine-7 | no | none | Live features are dated at 'now'; training features are dated at the bid deadline | `analysis/lib/bidintel/history.py:76` |
| protocol-10 | no | none | The calibration intercept is the joint-fit intercept, not calibration-in-the-large, so the ±0.2 gate is confounded with the slope | `analysis/studies/14_bid_intelligence/bid_eval.py:40` |
| protocol-4 | no | none | M4's Poisson rate is lot-level mean bidders minus one, far below the rivals a bid actually faces | `analysis/lib/bidintel/features.py:107` |
