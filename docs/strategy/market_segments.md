# Which customers are worth the most? Ten segments, scored

24 November 2026.

The scoring takes the view of an economist (who pays and why), a marketing strategist (positioning,
channels, beachhead) and a forward-deployed engineer (what deployment really takes).

**Sources of the numbers:**

- **Counts from our data** (`reproduced`, Prozorro lot-bid tables, 2023 to 2025): queries
  `01c8a110-0104-382e-001b-805b02040152`, `…36ab…6a56`, `…33df…f1d2`, `…3536…1166` and
  `01c8a111-0104-382e-001b-805b02040156`.
- **Outside counts** (`reported`): Ukrainian banks, [NBU](https://bank.gov.ua/admin_uploads/article/Banking_Sector_Review_2026-02_eng.pdf)
  and [AUB](https://aub.org.ua/en/aub-analytical-center-banks-are-increasing-lending-to-the-economy-and-reducing-investments-in-nbu-certificate-of-deposits/);
  audit institutions, [INTOSAI](https://intosai.org/about-us/members.html).
- **Everything else** marked "estimate" is judgment, not a measured figure.

## Customer counts

| Segment | Who | How many |
|---|---|---|
| A. Foreign firms entering reconstruction, and their lenders and insurers | Contractors, investors, development-finance and export-credit agencies vetting Ukrainian partners | hundreds (estimate) |
| B. Funders of Ukraine | EU, World Bank, EBRD, EIB, bilateral donors | 10-20 major funders (estimate) |
| C. Rejected low bidders | Firms whose cheapest bid lost | **16,734** firms in 2023-25 (1,984 lost by ₴1M+); 66,849 lots; median contract ₴405,350 |
| D. Overseers of large buyers | Ministries, regional administrations, state companies, defense procurement agencies | **296** buyers awarded ₴1bn+ in 2023-25; **2,098** awarded ₴100M+ |
| E. Bidders | Market intelligence | **22,290** firms bid on 10+ tenders in 2023-25 (**7,385** on 50+); 66,156 bidders in all |
| F. Ukrainian oversight bodies | State auditor, competition authority, anti-corruption bodies, Accounting Chamber | about 6 national bodies |
| G. Development-bank integrity units | World Bank, IDB, ADB, AfDB, EBRD, EIB | 6-8 (estimate) |
| H. Foreign audit institutions and competition authorities | Other countries | **195** audit institutions (INTOSAI), plus competition authorities |
| I. Ukrainian banks and insurers | Tender guarantees, supplier checks | **58-60** banks |
| J. Journalists and NGOs | Investigations | dozens (estimate) |

## Scores (1 low to 5 high)

**Threat** is the risk of being beaten: higher is worse. **Pay** is willingness and ability to pay.
**Speed** is how fast the first revenue could come.

| Segment | Customers | Room to beat what they use | Threat | Pay | Speed | **Value rank** |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| A. Foreign firms, lenders, insurers | 3 | 4 | 3 | 5 | 3 | **1** |
| B. Funders of Ukraine | 2 | 4 | 3 | 4 | 2 | **2** |
| C. Rejected low bidders | 4 | 4 | 3 | 3 | 4 | **3** |
| D. Overseers of large buyers | 3 | 4 | 3 | 2 | 2 | **4** |
| E. Bidders | 5 | 3 | 5 | 2 | 4 | **5** |
| F. Ukrainian oversight bodies | 1 | 4 | 4 | 2 | 1 | **6** (strategic) |
| G. Development-bank integrity units | 1 | 3 | 4 | 4 | 1 | **7** |
| I. Ukrainian banks and insurers | 2 | 2 | 5 | 4 | 3 | **8** |
| H. Foreign audit and competition bodies | 4 | 3 | 4 | 3 | 1 | **9** (long term) |
| J. Journalists and NGOs | 2 | 3 | 4 | 1 | 5 | **10** (channel, free) |

**Value rank** is the economist's expected value over two to three years: customers × what each
pays × the chance of winning them, less the cost of winning them. It is judgment, not a forecast.

## Why each segment scores as it does

**A. Foreign firms, lenders and insurers.**

- **Need:** they must vet Ukrainian partners and subcontractors under anti-bribery laws, so they
  pay for compliance and pay quickly.
- **Where they get it now:** generic due-diligence tools cover ownership and sanctions.
- **Our edge:** a firm's behavior in public tenders, measured against outcomes. Which rivals it is
  linked to, its AMCU and state-auditor history, rejections, and whether it reopened under a new
  code after a sanction.
- **Threat:** YouControl in English, global due-diligence consultancies, commercial entity
  databases. Several could be channels rather than rivals.

**B. Funders of Ukraine.**

- **Need:** large fiduciary budgets and audit obligations, for example the EU's €50bn Ukraine
  Facility and its audit board.
- **Our edge:** the indicator scorecard shows exactly what funders lack, namely which flags work.
- **Threat:** in-house integrity teams, consultancies acting as monitoring agents, and the EU's own
  tools for EU funds.
- **Speed:** slow, because they buy through consultancy procurement.

**C. Rejected low bidders.**

- **Size:** 16,734 firms lost while bidding lowest in three years.
- **Why they pay:** a firm that was wrongly rejected loses a whole contract. When the state
  auditor checked such cases, it found the rejection unlawful in 6.4% of concluded audits (1 in 16),
  against 0.07% otherwise (corrected 24 Nov 2026; see docs/CORRECTIONS.md).
- **The catch:** complaint windows are short, so this needs a same-day alert with an evidence
  pack.
- **Threat:** Clarity Project markets help with unlawful disqualifications, and procurement lawyers
  do this work.
- **Strategic value:** the natural self-serve way into the bidder market.

**D. Overseers of large buyers.**

- **Size:** 296 buyers awarded ₴1bn+ in 2023-25.
- **Our edge:** buyer-favoritism and officer-favoritism checks and a rejection-review queue. Free
  analytics do not offer these.
- **The catch:** public budgets in wartime mean low ability to pay, so the realistic route is
  donor-funded.

**E. Bidders (market intelligence).**

- **Size:** the largest count (22,290 regular bidders).
- **Threat:** the fiercest competition (YouControl, Clarity, tender sites, free BI Prozorro), and
  Ukrainian price levels keep revenue per customer low.
- **Room to stand out:** narrow. Win probability and price-to-win, from the winner model (AUC
  0.84), would be unusual; search and alerts are commodities.
- **Do not sell the collusion screen here:** it would teach cartels what gets flagged.

**F. Ukrainian oversight bodies.**

- **Our edge:** the most distinctive assets are for them. The indicator scorecard, the restored
  violation codes and the validated tender X-ray.
- **The catch:** there are few of them, they buy slowly, and they compete with the state's own
  risk system.
- **Worth:** credibility rather than revenue. Fund it through donors.

**G. Development-bank integrity units.** Few customers with good budgets, but ProACT and in-house
analytics already exist. A partnership, not a sale.

**H. Foreign audit and competition bodies.**

- **Size:** many.
- **The catch:** the method travels but bid-level data mostly does not. In the UK and US losing bids
  are not public, and each country is a separate data and validation project.
- **Worth:** a later option, entered through a funder or a regulator partner.

**I. Ukrainian banks and insurers.** They can pay, but YouControl and Opendatabot are entrenched in
supplier checks. Only tender-guarantee risk scoring is a niche, and a small one.

**J. Journalists and NGOs.**

- **Value:** no money, but they are the best source of public case studies and credibility.
- **Offer:** a free tier.

## What it would take to win a meaningful share

Targets are judgment for the first 18 months.

| Segment | What to build or change | How to reach them | Meaningful share |
|---|---|---|---|
| A | A one-company "procurement integrity profile" in English and Ukrainian, with sourced evidence and careful wording; API; priced per report and by subscription | Business chambers in Ukraine, law firms, due-diligence firms as resellers, development-finance agencies' client teams | 20-50 paying firms |
| B | Portfolio monitoring of a funder's own tenders and a quarterly indicator scorecard; security and data-protection documentation | Pilot through an existing monitoring agent or a funder's integrity unit; use the scorecard brief as the opener | 2-3 funder contracts |
| C | Same-day alerts to rejected lowest bidders, an evidence pack, a lawyer partner; hourly data, not nightly | Self-serve sign-up, procurement-law firms, bidder associations | 300-500 paying firms |
| D | Internal-control dashboards per buyer group: favoritism, officer checks, rejection queue; on-premises or government-cloud option; training | Donor-funded deployments with ministries, regional administrations, state companies | 5-10 deployments |
| E | Win probability and price-to-win, tender alerts, low self-serve price | Self-serve, content marketing | 1,000+ subscribers, only if it can stand out |
| F | Run the scorecard on the auditor's own data; restore violation codes; a memorandum of understanding | Through a funder's program | 1-2 bodies using it |

### What every segment needs first

1. **Infrastructure we control.** Our own warehouse or database, so the product no longer runs on
   Matt's account.
2. **Hosting that can reach Ukrainian government sites.** A server or partner in Ukraine or the EU:
   data.gov.ua and mof.gov.ua refuse this machine, which blocks the AMCU and company-register
   refreshes.
3. **Current, stable data.** The catch-up finishes, refreshes run reliably, and data freshness is
   shown in the product.
4. **The legal basics.** A company, data-licensing confirmation, a personal-data assessment,
   defamation-safe wording, and the agreement with Matt.
5. **One named paying customer and one public case study,** before any investor conversation.

## Recommendation

**Start with A and B together.** Funders pay for the evidence and give credibility; foreign firms
pay for reports and give recurring revenue. Both value exactly what is distinctive: flags measured
against what regulators actually did.

**Build C next.** It is a self-serve wedge with thousands of potential customers.

**Defer the rest:**

- **E** only once win probability sets it apart;
- **F** through funders;
- **G and H** after a second country;
- **I** not at all;
- **J** as a free channel.
