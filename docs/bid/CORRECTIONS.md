# Corrections log (bid engine)

- 2026-11-30: B1 revised to B1 v2 (`B1_validation_protocol_v2.md`) before any holdout was computed, after the
  independent code review (`B2a_code_review.md`). Dataset rebuilt as V20261130B (availability, undecided lots, firm
  features); the V20261130 tables are kept unchanged as a record. The v2 sample file was replaced by the V20261130B
  sample (the old one can be regenerated from MC_BIDV2_PIT_ACTUAL_V20261130 with the same lot hash).
- 2026-12-01: B1 v3 (`B1_validation_protocol_v3.md`) written as a PLANNED revision before any v3 scoring: equivalence-style calibration gate judged prospectively (deadlines after the freeze to 2027-01-31, decision 2027-04-01), development comparison of frozen / recalibrated / refit models on data through October, separate release criteria for probabilities and price recommendations. B1 v2 and its results stay unchanged; no model promoted.
