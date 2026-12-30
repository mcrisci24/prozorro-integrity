# Keeping AMCU and company-registry data current: authorized options

24 November 2026. Facts are `reported` from the sources linked at the end unless marked `inspected` (checked on
this machine) or `estimate`.

## The problem

- **Refreshes fail here.** The scheduled `\Integrity\AMCU refresh` and `\Integrity\EDR refresh` jobs fail on
  data.gov.ua with **HTTP 403 Forbidden** (`inspected`, refresh logs of 24 Nov 2026). The newest AMCU register
  snapshot we hold is 28 Sep 2026, and the newest registry snapshot 29 Sep 2026.
- **Consequence:**
  - the forecast's prospective outcomes cannot be scored;
  - the AMCU-history features age;
  - the freshness gate stays failed.
- **Why the portal refuses us, on the public evidence.** data.gov.ua was suspended at the start of the full-scale
  invasion and resumed on 1 August 2022 with new rules for access to open data during martial law. Access was
  limited because some data could be used by Russia against Ukraine.
  - This fits our snapshot collection: there are no files at all between 21 Feb and 1 Aug 2022. That explains the
    2022 gap in F5 as source availability, not AMCU behavior.
  - Whether today's 403 comes from a country filter, an automated-client filter or something else is not
    documented. **Routing around it (a VPN, a foreign proxy) would bypass an intentional restriction and is not
    an option.**

## What the sources are

| Data | Primary source | Legal basis / cadence |
|---|---|---|
| AMCU bid-rigging findings | Weekly "Зведені відомості" files of the register of undertakings held liable for violations in tenders, on data.gov.ua (dataset 1b98d102-…); decisions also on amcu.gov.ua | AMCU bodies must post decisions on the AMCU website within 10 days of the decision |
| Company registry (USR / EDR) | Ministry of Justice open-data publication, weekly, on data.gov.ua | publication resumed 19 Jan 2026 after an outage following a cyberattack in Dec 2024 |

## Options, best first

| Option | Coverage | Freshness | Licence | Reliability | Cost | Verdict |
|---|---|---|---|---|---|---|
| **1. Ask the data owners for access.** Write to the data.gov.ua team (Ministry of Digital Transformation) and to AMCU, explaining the research and asking for the access route the martial-law rules allow (allow-listing, an API key, or a periodic extract). A draft data request already exists: `docs/cartel/AMCU_data_request_draft.md` | full | weekly (as published) | open data | depends on the agreement | none | **do first** |
| **2. Institutional partner in Ukraine** that downloads the same open datasets lawfully and shares them under the open licence: a university, an NGO already working on procurement oversight, or the collaborator's institution | full, same files | weekly, if the partner automates it | open data, redistributed with attribution | depends on the partner | staff time | **good**; agree it in writing |
| **3. Licensed commercial API** for the registry (and possibly AMCU data): Opendatabot (registry history since 2016, JSON, uptime 99.98% in 2023, price on request, test access within a day), YouScore (free test API), YouControl, Topograph | registry full; AMCU coverage to verify per provider | near real time | commercial terms; check redistribution rights | high | not published; one comparable data API is listed at 36,000 UAH a month (`estimate` of the order of magnitude, not this provider's price) | **good for the registry**; ask each for AMCU coverage |
| 4. Manual, authorized download by a person with legitimate access, copied into `data/bronze/amcu/snapshots` with the manifest entry | full | as often as someone does it | open data | low (manual) | staff time | **stopgap** |
| 5. AMCU website decisions (amcu.gov.ua), parsed | decisions, not the register's structured fields | 10-day legal deadline | public | site changes break parsers; same access question | development | backup only |
| 6. Aggregators (OpenSanctions carries a Ukrainian registry beneficial-ownership dataset) | registry ownership, not AMCU findings | varies | own licence (commercial use may need a licence) | medium | varies | supplementary |

## What the pipeline needs from any option

- **The AMCU register as weekly snapshots, with their dates.** The point-in-time method depends on knowing
  *when* each finding became public (F5). A provider that gives only the current state loses that.
  - If an option gives only the current state, the monthly job must take its own dated copy each week.
- **Codes kept as published:** EDRPOU with leading zeros, and 10-digit codes for sole traders.
- **A written licence** covering storage and use in a product.

## Recommendation

1. Send the access requests (option 1) and line up a partner (option 2) in parallel.
2. Trial Opendatabot or YouScore for the registry. Their test access costs nothing and shows whether they carry
   the AMCU register too.
3. Until a route works, the monthly job keeps scoring from the Prozorro feed, which is current. The register
   stays marked stale and probabilities stay withheld. **No prospective result can be reported until a newer
   register snapshot exists.**

## Sources

- data.gov.ua resumed on 1 Aug 2022 with martial-law access rules: [Government of Ukraine](https://www.kmu.gov.ua/en/news/portal-vidkrytykh-danykh-datagovua-vidnovyv-svoiu-robotu-vpershe-vid-pochatku-povnomasshtabnoi-viiny); access limited during martial law: [data.europa.eu country insights](https://data.europa.eu/en/publications/country-insights/ukraine)
- AMCU law (decision publication, register of undertakings penalized for violations in tenders): [amcu.gov.ua, English translation](https://amcu.gov.ua/storage/app/sites/1/2023newAMCU/%D0%90%D0%BD%D0%B3%D0%BB%20%D0%BC%D0%BE%D0%B2%D0%BD%D0%B0%20%D0%B2%D0%B5%D1%80%D1%81%D1%96%D1%8F/2024/8/law-on-amcu-after-01-jan-2024-2en.pdf)
- Registry open-data publication resumed 19 Jan 2026: [Crowe Ukraine](https://www.crowe.com/ua/croweacu/en-us/news/registry-access-restored), [Komersant](https://komersant.ua/en/yedr-znovu-vidkrytyy-shcho-teper-mozhut-pereviryty-ukraintsi-ta-biznes/); outage after the Dec 2024 cyberattack: [Yahoo News](https://www.yahoo.com/news/ukraines-justice-ministry-resumes-operation-123146743.html)
- Commercial APIs: [Opendatabot API](https://opendatabot.ua/api), [YouScore pricing](https://youscore.com.ua/en/pricing), [YouControl sources](https://youcontrol.com.ua/en/sources/), [Topograph Ukraine](https://www.topograph.co/countries/ua); price reference: [SaveEcoBot](https://esg.saveecobot.com/en/static/prices)
- Registry ownership aggregator: [OpenSanctions ext_ua_edr](https://www.opensanctions.org/datasets/ext_ua_edr)
