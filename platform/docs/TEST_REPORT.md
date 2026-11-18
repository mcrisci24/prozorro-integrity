# Test report, 17 November 2026

All runs on the local stack against the live warehouse (Snowflake `COMPUTE_WH`, X-Small; data anchor
2026-04-17). Commands are in `../README.md`.

## Python (pytest), `platform/apps/api`

| Suite | What it covers | Result |
|---|---|---|
| `tests/unit` | passwords, JWT, API keys, the read-only SQL guard (8 write statements refused), bound IN-lists, pseudonyms, JSON cleaning, the X-ray copy word for word, the X-ray rules on a synthetic fixture tender (owner keys over 25 firms dropped, contact agents over 5 firms dropped, single-bid lots excluded from the price check, personal-data gate), auth, roles, plan limits, 429 metering, tenant isolation, API keys, referrals, input validation | 37 passed |
| `tests/contract` | every endpoint live: shapes, invariants (n_raised equals raised checks, queue lots all have the cheapest bid losing, regional ratios average to 1, graph edges reference existing nodes), English data switch, exports, the console's own check on buyer 02142359 (419.58M UAH, 84.7% direct, 55.6% top supplier) | 25 passed |
| `tests/regression` | the API against the baseline the **original Streamlit console** rendered (captured with Streamlit AppTest from `analysis/dashboard/app.py`) | 11 passed |
| **Total** | | **73 passed, 0 failed** |

Lint: `ruff check app tests` clean.

### What the regression compares (exact)

| Section | Console rendered | API |
|---|---|---|
| Hero | 11,860 lots contested by linked bidders | 11,860 |
| Linked bidders, 180 days, all industries | 1,080 lots / 157 shared owner / 1,164 shared contact / 125 both AMCU; 1,282 rows | same |
| AMCU example + successors | 13 decisions; 113 successor firms | same |
| Quiet markets, min 5 | 91 tied pairs in the zone; 10% vs 3% both sanctioned; 91 rows | same |
| DASU codes | top code for the sample: `corruptionAwarded` | same |
| Favoritism (officer) | 161 relationships | same |
| Subcontracting | 1,700 links / 136 sole traders / 137 middle firms / 11 named rivals | same |
| Review priority, 2+ ties | 623 rows | same |
| Models | 14 model cards; 16 DASU codes | same |
| X-ray queue, 60 days | 2,864 / 12,825 lots; 1,009M UAH | same |
| X-ray, tender f22e2b77… | 8 tiles: titles, states and detail text; "2 of 8"; 3 bids | same |
| Registers, 13577250 | 450 bids / 196 wins / 395.7M UAH / 64 buyers | same |

One defect in the port was found this way and fixed: the officer tile must read "none" whenever no
bidder is favored (the port printed "0 bidder(s)").

## Browser (Playwright), `platform/apps/web`

Final run against the **production build** (`next build` + `next start`), live API and warehouse:
**55 passed, 0 failed, 54 s.** Chromium; desktop 1440x900 and Pixel 7. Re-run after the American-spelling change: 55 passed.

| Spec | Covers |
|---|---|
| `pages.spec.ts` (26) | all 12 pages in dark and light: heading, data loaded, no app error, charts drawn, no console errors; full-page screenshots to `test-results/screens/`; English interface + English data switch (request carries `en=true`, setting persists); language persists across navigation |
| `workflows.spec.ts` (9) | sidebar reaches every section with `aria-current`; collapsible sidebar; theme toggle; X-ray queue -> industry filter -> open tender -> 8 checks each with a state word -> save case -> watch -> HTML evidence download -> case listed in the workspace; tender-id validation and 404; Ctrl+K palette -> code -> company page; filters refetch (linked window, favoritism level, priority ties, model choice); company, buyer, pair pages; DASU coding assistant |
| `auth.spec.ts` (3) | signed-out redirect and wrong password; anonymous API refused; a new Free account: no exports (403), no person search (403), no API keys (402), sign out |
| `motion.spec.ts` (2) | reveals fire on scroll and the pinned story advances step 1 -> 4 with scroll; with reduced motion: no pin, static story cards, counters show exact values, CSS animations off |
| `mobile.spec.ts` (13) | every page on a phone with **no horizontal scroll**, screenshots; menu drawer opens, navigates, closes |
| `performance.spec.ts` (2) | warm-cache timings below; five concurrent analysts on the X-ray queue |

### Timings (production build, warm result cache)

| Page | heading on screen | page data received | API server time |
|---|---:|---:|---:|
| Overview | 275 ms | 275 ms | 59 ms |
| Tender X-ray queue | 131 ms | 164 ms | 66 ms |
| Linked bidders | 157 ms | 277 ms | 154 ms |
| Quiet markets | 176 ms | 192 ms | 58 ms |
| Review priority | 172 ms | 194 ms | 78 ms |
| Model performance | 204 ms | 204 ms | 18 ms |

One tender's X-ray: about 40 ms once cached; on first view 2.5 to 4 s typically (eight warehouse
lookups run concurrently), up to about 13 s when an owner name's frequency across the 6M-row owner
table is not yet cached.

### Defects the browser tests found, all fixed

1. Every table overflowed the page (document 2,476 px wide at 1,440 px): the repository's root
   `.gitignore` ignores every `data/` directory, and Tailwind skips git-ignored files, so the table
   component's classes were never generated. The same rule had kept two source folders out of git.
2. Next 16 Cache Components kept hidden copies of visited routes in the DOM (duplicate ids); disabled.
3. The Next dev-tools badge covered the sidebar's collapse button; disabled.
4. "Watch" on an already-watched item produced a 409; it now says which list it is on.
5. Heatmap labels on the palest cells were white on light blue; label ink now follows the cell.
6. Quiet-markets density drew as stripes and its legend showed default colors; both fixed.

Not a defect: one run on the dev server logged a hydration attribute warning on the first request
to /registers after source edits (route recompiling); it did not recur on repeat loads or in the
production build.

## Not covered yet

* Docker images: not built; Docker Desktop cannot start because WSL 2 is not installed here.
* Load beyond five concurrent users; cold-cache performance across all pages.
* Screen-reader walkthrough (keyboard focus, roles and labels are in place; no AT session was run).
