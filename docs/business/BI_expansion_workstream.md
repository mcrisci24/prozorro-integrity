# Future workstream: business-intelligence expansion (YouControl-inspired)

30 November 2026. **Status: planned, not started.** The bid engine comes first (Mark, 29-30 Nov). Nothing here is
built yet. This file lists:
- what each idea can reuse;
- what data it still needs and where that data can be had;
- what would make it different;
- the order to build it in.

Source checks are tagged `checked` (an official or vendor page read in a web search on 29-30 Nov) or `unverified`.

## The seven areas

| Area | Reuse now | Data still needed |
|---|---|---|
| **Company dossiers and due diligence** | Registers tab (company, founders, tenders run as officer, AMCU, convictions); due-diligence report (tab 11); revenue panel and risk band (C24); EDR owners, directors and signers (`MC_EDR_*_V20261129`) | Company financial statements; tax-debt and VAT registers; bankruptcy and enforcement registers; court decisions at scale |
| **Corporate and individual relationships** | Shared owners (strict pairs), shared phones and emails (bid contacts), officers, convictions (NAZK), successor firms, subcontract links | Ownership history (dated register snapshots); beneficial-owner coverage check; politically exposed persons; sanctions lists |
| **Markets, competitors, opportunities** | Prozorro tenders, lots, bids and awards (live, nightly); GOLD history to April 2026; buyer concentration (Study A port); newcomer penalty | Prozorro **procurement plans** (demand before tenders are announced); Prozorro **contracts** (amendments, termination); treasury **payments** (cash actually paid) |
| **Financial health, procurement revenue** | Public-contract revenue by company and year; revenue-collapse back-test (C24) | Financial statements (assets, debt, profit); payments; tax debt; bankruptcy filings as outcome labels |
| **Monitoring** | Scheduled tasks under `\Integrity\` (Prozorro nightly, EDR weekly, AMCU weekly, forecast monthly); platform organizations | Change tables between snapshots; watchlist storage; e-mail delivery (a listed platform blocker) |
| **Enterprise API and counterparty verification** | FastAPI platform with authentication and plan limits; console regression tests | No new data. Needs API keys, rate limits, audit logs and versioning, plus **redistribution rights** for every source served |
| **Predictive intelligence** | Revenue collapse (C24); AMCU forecast with gates (study 12); bid engine (study 14, in progress) | Dated outcome labels: bankruptcy, tax-debt onset, contract termination, payments |

## Where the missing data can come from

| Data | Source and access | Licence for commercial use | Status |
|---|---|---|---|
| Company financial statements | State Tax Service open data since May 2021, about 432,000 companies, under Cabinet Resolution 835 ([KMU](https://www.kmu.gov.ua/en/news/vidkriti-dani-biznesu-ukrayincyam-stala-dostupna-finansova-zvitnist-kompanij); [Kyiv Post](https://kyivpost.com/ukraine-politics/ministry-of-digital-transformation-opens-financial-reporting-in-form-of-open-data.html)), published on data.gov.ua. Opendatabot reports statements for 412,055 companies ([Opendatabot](https://opendatabot.ua/en/analytics/financial-reporting-2025)) | Ukrainian open data may be reused commercially with attribution (Resolution 835). Check the dataset page | `checked` that it exists; the exact dataset page was not found; **download blocked from here** |
| Tax debtors, VAT and single-tax registers | State Tax Service open datasets (46 sets under Resolution 835) ([STS](https://tax.gov.ua/en/mass-media/news/557184.html)) | Open data with attribution | `checked` that they exist; blocked from here |
| Bankruptcy register, register of debtors (enforcement) | Ministry of Justice registers | Not checked | `unverified` |
| Procurement plans and contracts | Prozorro public API (`public-api.prozorro.gov.ua/api/2.5`): plans and contracts sections ([API docs](https://prozorro-api-docs.readthedocs.io/en/latest/planning/tutorial.html); [OCP](https://data.open-contracting.org/en/publication/154)) | No Prozorro-specific licence found; general open-data rules apply. Confirm the Prozorro terms | `checked` documented. **Reachable from here**: the tender feed already works |
| Treasury payments | Spending.gov.ua (E-data) API: contracts, reports, transactions, version 2.0 ([manual](https://confluence-ext.spending.gov.ua/download/attachments/360574/spending_api_manual_eng.pdf?api=v2)) | Public-funds openness law; terms to check | `checked` documented; access from here not tested (other government hosts return 403) |
| Ukrainian sanctions (NSDC register) | OpenSanctions republishes it from the NSDC API ([OpenSanctions](https://www.opensanctions.org/datasets/ua_nsdc_sanctions)) | **Business use needs a paid OpenSanctions licence** | `checked` |
| EU, UK and US sanctions lists | The official consolidated lists | Generally free; terms to check | `unverified` |
| Politically exposed persons, asset declarations | NAZK registers | Not checked | `unverified` |
| Ownership history | Our own dated EDR snapshots going forward (two exist: 29 Sep and 29 Nov 2026); older history only from a commercial provider | Provider contract | Partly in hand |
| Commercial company APIs (YouScore by YouControl, Opendatabot, Clarity) | Vendor contracts | Vendor terms; no redistribution without a contract | Pricing **not public** in our searches; needs a quote |

**The access problem.**
- From this machine, data.gov.ua, mof.gov.ua and the AMCU downloads return HTTP 403. That is why the AMCU refresh is
  failing.
- data.europa.eu says access to data.gov.ua was temporarily limited under martial law
  ([data.europa.eu](https://data.europa.eu/en/publications/country-insights/ukraine)). It gives no current rule for
  foreign addresses.
- Legitimate routes:
  1. Ask the portal operator (Ministry of Digital Transformation) about access for research and commercial reuse.
  2. Have a partner organization in Ukraine run the downloads, if the portal's terms allow.
  3. Use a licensed provider.
- Do not route around the block without confirming it is allowed.

## What would make it different (to be shown, not claimed)

- **YouControl's strength is breadth:** 7+ million company and sole-trader dossiers, people checks, an API (YouScore),
  markets (YC Markets), sanctions and public figures (YC World), bank scoring. Ours would be decision tools on top of
  procurement data:
  - win probability at a price, and bid or no bid;
  - a revenue-collapse risk band back-tested on later years;
  - links between bidders, tied to enforcement outcomes;
  - forecasts with separate deployment gates.
- **Free tools already cover descriptive competitor statistics.** BI Prozorro is free
  ([TI Ukraine](https://ti-ukraine.org/en/project/analytics-for-procurement/)) and SmartTender has a free competitor
  block. So the value has to come from decisions, not tables.
- **Not yet shown:** that our coverage or models beat YouControl's for any customer task. That needs a side-by-side test
  on the same companies.

## Order to build in (after the bid engine)

1. **Quick, with data in hand:**
   - company dossier page and API from existing tables;
   - procurement market intelligence: market size, growth, concentration and competitors by CPV, region and buyer;
   - watchlists for new awards on the nightly refresh.
2. **Moderate, new open data reachable from here:** Prozorro plans (demand before tenders) and contracts (amendments,
   terminations).
3. **Blocked by access or licences:**
   - financial statements, tax debt and bankruptcy registers (data.gov.ua access);
   - sanctions through a licensed route;
   - commercial APIs (quotes needed).
4. **Research, needs dated labels:**
   - financial-distress prediction;
   - demand forecasting from plans;
   - payment-based revenue.

Each needs a point-in-time back-test and its own gate before release.
