# Commercial readiness

**Verdict: not market-ready.** The product works end to end on local infrastructure and reproduces
the research console's numbers, but licensing, privacy and several platform items below must be
settled first. This is research, not legal advice; items marked *verify* need a lawyer or the data
owner's written answer.

## What is built

* Accounts, organizations, roles (owner, admin, analyst, viewer), seat limits.
* Plans as configuration (`app/config.py`): Free, Professional, Enterprise, with server-enforced
  limits on daily investigations, watched items, seats, exports, API access and personal data.
* Saved investigations with status and notes, watchlists, alert rules with change events,
  investigation history and an audit log, evidence exports (HTML/Markdown), API keys for API customers.
* **Billing is deliberately not connected.** `PIP_BILLING_ENABLED=true` refuses to start: there is no
  payment provider, no prices and no checkout. Plans only set limits.

## Data licensing

| Source | What we know | Status |
|---|---|---|
| Prozorro (OCDS API) | No data license is stated on the Open Contracting registry entry; Ukraine's open-data framework generally allows reuse, including commercial, with attribution to the source. The Prozorro software is Apache-2.0, which covers code, not data. | *verify* with Prozorro / the Ministry of Economy before selling access |
| EDR (business register: founders, directors) | Published as open data on data.gov.ua | *verify* reuse terms for personal fields |
| AMCU decisions, DASU conclusions, NAZK registers, court register | Public registers | *verify* each register's reuse terms |
| Derived research outputs (`data/gold`) | Mark Crisci's work; the repository LICENSE is proprietary | owner decision |
| Co-author figures (the buyer-side study) | Shown as "reported", not reproduced | need the co-author's permission to sell |

Attribution of every source is shown in the footer and in each export.

## Privacy (personal data)

The product shows names of natural persons: contact officers, founders and directors, convicted
persons, sole traders. Ukraine's Law No. 2297-VI "On Personal Data Protection" governs this; data
about officials' public activity is generally not restricted information, and processing for public
registers is treated separately, but the law has no general "public figure" rule. If any customer or
data subject is in the EU, the GDPR applies as well.

Controls already in place: a deployment switch (`PIP_PERSONAL_DATA_ENABLED`), plan and role gating
(Free and viewer see stable pseudonyms), phone numbers and e-mails never shown without permission,
an audit log of exports and changes.

Still needed (*verify*): a lawful-basis assessment and DPIA, a privacy notice, data-subject request
handling (access, correction, objection), retention rules for exports and logs, a decision on whether
person search is offered at all outside investigative or oversight customers.

## Hosting and costs

* Snowflake: every uncached query spends warehouse credits; Cortex translation is off by default
  because it is billed per call. The result cache keeps repeat views free.
* Map tiles: CARTO basemaps are free for commercial use up to a monthly request cap and need an API
  key and attribution above that; register the key as commercial or self-host OpenStreetMap tiles
  (e.g. PMTiles) before launch. *verify* the current CARTO terms.
* Fonts (Inter, Source Serif 4, JetBrains Mono) are under the SIL Open Font License: commercial use allowed.
* Every runtime dependency is open source (MIT, Apache-2.0, BSD); no paid service is configured.

## Naming and claims

* "Prozorro" is the name of the state system. The product is named "Integrity Console" and states
  in its footer that it is independent and not affiliated with Prozorro, AMCU, DASU or NAZK.
* Every flag is presented as a reason to look closer, never as a probability of corruption; DASU
  findings as detected irregularities, not convictions; unaudited as unaudited, not clean.
  Keep this wording in all marketing.
* Defense results cover only what is published: classified wartime defense procurement is absent.

## Security review before launch

Penetration test; dependency audit (`npm audit`, `pip-audit`); the gaps in DEPLOYMENT.md
(migrations, e-mail verification, password reset, MFA, edge rate limiting, dedicated Snowflake role).

## Sources consulted

* [Open Contracting Data Registry: Ukraine, Prozorro](https://data.open-contracting.org/en/publication/154)
* [data.gov.ua dataset page (reuse with attribution)](https://test.data.gov.ua/en/dataset/f9c0acdb-23c5-4a2d-b549-9868df8ca927)
* [codeforua.org: Prozorro (software license)](https://codeforua.org/en/projects/prozorro)
* [CARTO basemaps FAQ](https://docs.carto.com/faqs/carto-basemaps) and [basemap terms](https://www.carto.com/legal/basemap-terms/)
* [Linklaters: Data Protected, Ukraine](https://www.linklaters.com/insights/data-protected/data-protected---ukraine)
* [DLA Piper: Data protection in Ukraine](https://www.dlapiperdataprotection.com/index.html?c=UA&t=law)
* [BDO: key legislative act on data protection in Ukraine](https://www.bdo.ua/en-gb/ukraine-recovery-1/investments-in-ukraine/key-legislative-act-regulating-data-protection-in-ukraine)
