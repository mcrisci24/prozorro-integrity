# F8. Literature review and research contribution

24 November 2026. Every cited paper was confirmed in a paper database in this session (links below) or earlier in
this project (marked "earlier"). Nothing is cited from memory alone. "We found no" means only that a limited
search found none. It is not a claim of novelty.

## 1. Corruption-risk prediction in procurement

- **Gallego, Rivero and Martínez** train machine-learning models on more than two million Colombian contracts. They
  predict which contracts will lead to corruption investigations, breaches of contract or inefficiency, and discuss
  the trade-offs for agencies.
  - Source: [Preventing rather than punishing: An early warning model of malfeasance in public procurement](https://consensus.app/papers/details/w:c39aa6ea-970c-4dda-8e76-61b5a9ac93d6/?utm_source=claude_code), *International Journal of Forecasting*, 2020.
  - Closest framing to ours: forecasting an enforcement-type outcome from administrative procurement data.
  - Unlike ours, its unit is the contract, not the company, with no horizons, so it does not reconstruct when
    outcomes became observable.
- **Fazekas and Kocsis** build composite corruption-risk indicators from 2.8 million contracts in 28 countries.
  - Source: *British Journal of Political Science*, 2020 (earlier).
  - Indicators of this kind are what our scorecard tested against audit findings (C23).

## 2. Bid-rigging screening

- **Statistical screens on the bid distribution plus machine learning** classify Swiss construction tenders as
  collusive or not, correctly for more than 80% out of sample.
  - Source: Huber and Imhof, [Machine learning with screens for detecting bid-rigging cartels](https://consensus.app/papers/details/w:9f701660-6d67-4c89-9b4e-3efb1946ea62/?utm_source=claude_code), *International Journal of Industrial Organization*, 2019.
- **Coalition-based screens** reach 90% correct classification in Swiss, Japanese and Italian data.
  - Source: Imhof et al., [Detecting bid-rigging coalitions in different countries and auction formats](https://consensus.app/papers/details/w:9da69d43-3f1d-4569-ae45-030eac76fa71/?utm_source=claude_code), *International Review of Law and Economics*, 2021.
- **Eleven algorithms** compared on collusion data from five countries.
  - Source: García Rodríguez et al., [Collusion detection in public procurement auctions with machine learning algorithms](https://consensus.app/papers/details/w:702730e4-33a6-431e-898d-eecf31c9c129/?utm_source=claude_code), *Automation in Construction*, 2021.
- **What these share:** they classify tenders or bidder groups against **known cartel cases** (labeled periods).
- **Where we differ:** we forecast **future regulator findings against individual companies**, and our labels
  are the regulator's own register, observed only as it publishes.
- **Agreement on content:** our earlier finding that bid-shape screens are weak in Ukraine's reverse auctions
  while ties between bidders carry the signal (C14, C17) differs in setting from this work, not in method.

## 3. Predicting regulator actions against firms (the closest analog)

- **Securities-enforcement releases.** SEC enforcement releases (AAERs) are used as labels to predict
  misstatement. The resulting probability score is the F-score.
  - Source: Dechow et al., [Predicting Material Accounting Misstatements](https://consensus.app/papers/details/w:e354953a-04b9-4e8c-8887-156c93a754e4/?utm_source=claude_code), *Contemporary Accounting Research*, 2011.
- **Text adds signal.** Topics in annual-report text add significant out-of-sample signal to such models.
  - Source: Brown et al., [What Are You Saying? Using topic to Detect Financial Misreporting](https://consensus.app/papers/details/w:0e1d7219-6e09-4b0e-932f-c092f3d26830/?utm_source=claude_code), *Journal of Accounting Research*, 2016.
- **The same label problem as ours.** The outcome is an enforcement action, so models learn detection and
  misconduct together. Our target (AMCU liability findings) has the same limitation.

## 4. Selective enforcement and selective labels

- **Outcomes observed only where an authority chose to act.** Evaluation is then biased, because the observed cases
  are not a random sample. Lakkaraju et al. propose contraction-based evaluation that exploits heterogeneity across
  decision-makers.
  - Source: Lakkaraju et al., [The Selective Labels Problem](https://consensus.app/papers/details/w:49c3626c-0319-41b2-b156-95ddb54e9faf/?utm_source=claude_code), *KDD*, 2017.
- **Bounding the bias.** Rambachan et al. bound how far outcomes can differ between selected and unselected units.
  - Source: Rambachan et al., [Robust Design and Evaluation of Predictive Algorithms under Unobserved Confounding](https://consensus.app/papers/details/w:6bad7bd7-c920-4719-b5ec-72e2d4d766a5/?utm_source=claude_code), *Review of Economics and Statistics*, 2026.
- **Selective labels combined with distribution shift.**
  - Source: Ulichney et al., [Beyond the Training Distribution](https://consensus.app/papers/details/w:4438747a-8db7-45a0-80b6-a6aa8c8d8b5b/?utm_source=claude_code), arXiv, 2026 (preprint).
- **For us:** AMCU's ten territorial offices differ in enforcement intensity, which is the heterogeneity
  contraction needs. Applying it would require office-level case-opening data that we do not have (`unavailable`).

## 5. Calibration drift and recalibration

- **Prediction models lose calibration as settings change.** Davis et al. find that changing outcome rates call
  for intercept correction, and shifted predictor-outcome relations call for refitting. They also find simple
  updates often match complex ones.
  - Sources: Davis et al., [A nonparametric updating method to correct clinical prediction model drift](https://consensus.app/papers/details/w:f5c9ef85-aaba-4c55-8cbd-fd71cf15316f/?utm_source=claude_code), *JAMIA*, 2019; [Detection of calibration drift in clinical prediction models to inform model updating](https://consensus.app/papers/details/w:2d7f2ccf-00a8-43a4-aed7-f680fbc47b50/?utm_source=claude_code), *Journal of Biomedical Informatics*, 2020.
- **Our case is the changing-outcome-rate kind, made harder** by the fact that the future rate (AMCU's output) must
  itself be forecast. An intercept fitted on the most recent period corrects the past period, not the next one (F7).

## 6. What this work contributes (stated without novelty claims)

1. **A point-in-time reconstruction of an enforcement register from its weekly publication history** (265
   snapshots):
   - publication lag (median 4 days);
   - outcome maturation (99% within 30 days of month end);
   - retrospective additions, removals and appeal-status changes.
   - It showed that an apparent 200-day reporting delay was a parsing artifact.
2. **A controlled decomposition of leakage sources** in a firm-level enforcement forecast (future-informed
   sampling, publication timing), each switched separately (E0-E3).
3. **Separating what is forecastable from what is not.** The evidence (F7):
   - Company-level relative risk ranks well out of time (AUC 0.70-0.78), beyond firm size.
   - The absolute probability is dominated by aggregate enforcement intensity. That intensity shifts by factors
     of two to six between quarters and years, and history-based forecasts of it miss by about a factor of two.
4. **A prospective validation protocol** for an enforcement forecast, frozen before evaluation (F6).

**Possible outlets for a methods paper.** These are suggestions, not targets:
- *International Journal of Forecasting* (where Gallego et al. appeared);
- a competition-law and economics journal.

The paper's main result is the negative one: firm-level ranking transfers, but absolute probabilities do not, without
a forecast of the regulator's own activity.
