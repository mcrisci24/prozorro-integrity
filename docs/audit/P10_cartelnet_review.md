# P10. cartelnet.org: whose work it is built on, and whether its method holds up

**Checked:** 24 November 2026, from the site's public files (`index.html`, `lab.html`, `data.json`,
`watch_public.json`, `lab_public.json`) and the local copies of Matt's repositories
(`ukraine_archive_2026-11-12/matt/`, last synced 12 Nov). Everything here is `inspected` unless
marked.

## What the site is

"CartelNet: procurement integrity", described on the page as a "graduate deep learning capstone".

- **Prediction task:** rank every active Prozorro supplier on how likely AMCU is to sanction it
  for bid rigging within two years.
- **Models:** a transformer over each firm's last 128 bids, a relational graph network, LightGBM
  and logistic regression.
- **Extras:** a watchlist of the 600 highest-risk suppliers, a "Network lab" graph workbench with
  nine collusion patterns, and an audit simulator.
- **No author, team or institution is named anywhere** on the site or in its data files.
- **The domain** cartelnet.org was registered on 20 Nov 2026 through Cloudflare. The registrant is
  redacted, and the Internet Archive has no captures since 2025.

## Provenance: Matt's cartel-screening pipeline

The site runs on the pipeline in Matt's repo, `papers/cartel-screening`, titled "GNN v3,
Prospective Cartel Screening" and committed by Matthew R. MacFarlane, 28 Sep to 6 Oct 2026.

- **The same population counts.** The site's first origin (2018-12-31, 50,393 firms) appears in
  that paper's results tables (`results/v3.5/tables/E4_precision_at_k.csv` and others).
- **The same data description.** The site says "AMCU register, 264 weekly snapshots", as the
  paper's README does. Mark's rebuild has 265.
- **The same identity links.** Shared e-mail, phone, person and address, plus byte-identical bid
  files, compared as salted hashes. The paper's v3 README already lists all of these.
- **The same design.** Rolling origins, three-year feature windows, AMCU labels, LightGBM vs graph
  models, a cartel-cluster bootstrap and Imhof/Huber screens. All are in the paper's
  `docs/01_study_design.md`.

Mark became primary author of that paper at the 30 September meeting (PROJECT_STATE §1). His
contributions to it are the audit write-ups C1 to C4.

## Overlap with Mark's own work

| On the site | Mark's version | Same code, data or numbers? |
|---|---|---|
| "Shared officers": same registered head, founder or beneficiary in the state register, firms bid against each other | C2/C5 shared-owner screen from the EDR register (Mark brought EDR into the project; the paper's v3 README lists no EDR links) | No. The site drops people linked to more than 8 firms (Mark: 25). Its roles include "head", which Mark's parse does not produce (his are founder / signer / beneficiary). It uses the EDR snapshot of 27 Sep; Mark's download is dated 28 Sep, probably the same public release |
| "Linked to sanctioned firms" / "Who's next?" | C19 review priority: ties to sanctioned firms (11 Nov) | Same idea; different definition and numbers |
| Named watchlist; per-firm page with patterns, rivals, win rate; sole traders and officers as stable pseudonyms; "a lead, not a finding" | The research console (7 Nov) and the Integrity Console platform (17 Nov, local only): case files, X-ray, pseudonyms by plan and role, "a reason to look closer, not proof" | Same concept and similar wording; no shared text or code found |
| Prozorro data | Mark's live tables stop at 17 Apr 2026 | **Same end date.** The site's newest bid, on both the watchlist and the lab network, is 17 Apr 2026. Its "data to 21 Sep 2026" is the newest AMCU decision. Matt's pipeline reads `PROZORRO.BRONZE`, the same warehouse copy (loaded 23 Apr) that Mark's dated builds come from. (Corrected 24 Nov: the first version of this row said the site had newer bids. That was `contradicted` by the site's own data.) |

What would not be found:

- any of Mark's code;
- his DEV tables (`MC_*`) referenced in Matt's repos as of 12 Nov;
- his numbers (20.4% vs 1.1%, 188 pairs, 8.4x, 13.2% vs 3.4%);
- his text.

The Oct 22 and Nov 5 meeting transcripts do not mention a capstone, CartelNet or the dashboard.

**Where the site matches Mark's audit of the paper (C4, FINDINGS_SUMMARY, 7 Oct):**

- It makes no DASU-validation claim. Finding 1: the DASU check measures monitoring, not violations.
- It has no `M7_cs` model. Finding 3: `M7_cs` was `M3_graphfeat` under another name.
- It says firm size explains much of the ranking. Finding 15: the score tracks market breadth.

Whether these changes came from Mark's audit or from the referee report it answered is
`unavailable`.

**Conclusion: `unavailable` whether anything was taken.** The engine is Matt's own pipeline. The
product layer (named watchlist, per-firm patterns, owner links from the state register, links to
sanctioned firms, pseudonyms) overlaps in concept with what Mark built and showed. It is
implemented independently, with different rules. Public evidence cannot show who built the site
or whether Mark's work influenced it. The concrete issue is credit: the site presents the paper's
design as a capstone and names no authors, including the paper's primary author.

## Method review

**The temporal design is sound in outline.**

The data is a panel: one row per firm per origin, with features from the three years before the
origin and the label "sanctioned by AMCU in the next two years". It is not a time series in the
forecasting sense. For a future-event label, though, splitting by time is the right choice: a
random split would leak later information and put one cartel on both sides. The splits:

| Origin | Role | Labels to |
|---|---|---|
| 2018-12-31, 2019-12-31, 2020-12-31 | train | 2020-12-31 to 2022-12-31 |
| 2021-12-31 | final fit only | 2023-12-31 |
| 2022-12-31 | validation | 2024-12-31 |
| (2023-12-31 skipped, so no training label overlaps the test window) | | |
| 2024-12-31 | test | 2026-09-21 |

Test results: LightGBM PR-AUC 0.089 against a base rate of 2.2% (4.0x), ROC AUC 0.759, 30% of the
top 100 later sanctioned.

**Weaknesses, by weight:**

1. **The "locked test" was not unseen.** The site says the questions were "fixed in a locked
   protocol before the test year was scored" and the extensions were "pre-registered". Matt's own
   `DEVIATIONS.md` says "no pre-registration and no design freeze". The paper's two test windows
   already ran to **2026-09-21** (sanctions 2023 to Sep 2026 and 2024 to Sep 2026; study design
   §5). So the 2025-26 sanctions the capstone calls its locked test had been looked at through
   every version of the features, the identity links and the model ladder. The capstone's own
   models may be new, but the features were tuned against those outcomes.
2. **The label is enforcement, not collusion.** Yearly base rates swing more than 3x, from 0.67%
   (2020 origin) to 2.23% (test), with AMCU's activity. The site's own SHAP chart puts won value
   and mean lot value first, and the site says size explains much of the ranking. Mark's C12 and
   C20 found the same for the AMCU forecast.
3. **The test window is shorter.** It covers 21 months against 24 for every other origin.
   Sanctions after 21 Sep 2026 count as negatives.
4. **The label lags the conduct.** AMCU decisions in 2025-26 usually concern tenders already inside
   the 2022-24 feature window, often in cases already under investigation. "Who's next" partly
   finds co-defendants of firms already sanctioned; the site admits this in its Network lab notes.
   So "before the regulator does" is not established: AMCU's case-opening dates are not in the
   data.
5. **Training rows overlap.** The three-year windows overlap across yearly origins, so the same
   firm-years appear several times. The cartel-cluster bootstrap handles that for the intervals.

## Addendum, 24 Nov: the Paper's own abstract overstates its data dates

The abstract of *Catching Cartels Before the Regulator Does* (Matt's repo, `papers/cartel-screening/paper`)
says it uses "every competitive tender run on Ukraine's Prozorro platform between 2016 and September
2026". The pipeline reads `PROZORRO.BRONZE`, loaded 23 April 2026. The bids end on 17 April 2026, and
September 2026 is the newest AMCU decision. `contradicted`.

Fix before submission: state the bid window and the label window separately. The draft agreement,
§3.4(a), makes this a shared rule.
