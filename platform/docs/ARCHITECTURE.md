# Architecture

## Shape

```
Browser ──▶ Next.js (apps/web, :3000) ──/api/* rewrite──▶ FastAPI (apps/api, :8000)
                                                            │ routers   validate input, check role/plan, meter usage
                                                            │ services  one per section; the console's logic, ported
                                                            ├─▶ warehouse/  Snowflake, read-only, bound params, pooled
                                                            ├─▶ data/gold   research outputs (CSV), read-only, mtime-cached
                                                            ├─▶ core/cache  memory + (Redis | JSON on disk)
                                                            └─▶ db/         app data: SQLite locally, PostgreSQL in Docker
```

The browser only ever talks to the Next.js origin; `/api/*` is proxied, so the session cookie is
same-origin (httpOnly, SameSite=Lax) and no CORS is needed in the browser.

## Decisions

**D1. Monorepo inside the research repository, on its own branch.** `platform/` sits beside
`analysis/` so the API can import the console's own modules (`en_names.py`) and read `data/gold`
without copying research code or data. The original dashboard is not edited. If the product is
split into its own repository later, `platform/` is self-contained except for those two read-only
mounts, which Docker already treats as volumes.

**D2. Reuse the analysis, do not rewrite it.** Each service is a line-by-line port of one console
tab, with the same SQL and the same thresholds (owner keys over 25 firms ignored, contacts used by
more than 5 bidders ignored, review ties = round(score / 25), the 0.6 / 0.8 quiet-market zone, the
DASU model's exact TF-IDF and logistic-regression settings). Ports are checked against the console's
rendered output, not against themselves (`baseline/`, `tests/regression/`).

**D3. Snowflake stays the analytical store.** The data is 28.7M tender events already modelled in
Snowflake; moving it would add cost and a second source of truth. The platform adds a result cache
(6 h TTL, disk or Redis) so most page loads never touch the warehouse.

**D4. PostgreSQL only for what customers create.** Accounts, organisations, watchlists, saved
investigations, alerts, usage, audit log, referral log. SQLite locally (zero setup), PostgreSQL in
Docker and production via `PIP_DATABASE_URL`. PostGIS is **not** used: the only geography is 27
region centroids, which a constant table covers. Add it when there is polygon or distance analysis.

**D5. No worker cluster yet.** The one long job (coding the DASU backlog, about 10k texts) runs in a
background thread with a status endpoint. Redis is wired as the shared cache. Move jobs to a queue
(RQ or Celery on the same Redis) when more than one API process must share them.

**D6. Client-side data fetching, Cache Components off.** Every page fetches with React Query from
the API, so server rendering adds little; Next 16's Cache Components kept hidden copies of earlier
routes in the DOM (duplicate ids), so it is disabled.

**D7. Visualisation stack.** ECharts (canvas, tree-shaken) for charts, MapLibre + deck.gl for the
map, Cytoscape (fcose layout) for networks. Colours come from the validated dataviz palette with
separate light and dark steps; status colours always come with an icon and a word.

**D8. Motion.** Motion for React for reveals, staggers, counters and route transitions;
GSAP ScrollTrigger only for the pinned scroll story on the overview. `MotionConfig reducedMotion="user"`
and a CSS `prefers-reduced-motion` block switch everything off; the story falls back to static cards.

**D9. Security model.** scrypt password hashes (stdlib), HS256 JWT in an httpOnly cookie, hashed API
keys (`X-API-Key`), roles owner > admin > analyst > viewer, per-plan limits enforced server-side,
tenant isolation on every workspace query, read-only SQL guard, parameterised queries only.

**D10. Personal data is gated.** Names of natural persons (officers, founders, directors, the
convicted, sole traders) are returned only when the deployment allows it *and* the plan and role
allow it; otherwise a stable pseudonym keeps the pattern visible without the identity.

## What runs where

| Concern | Local dev | Docker compose | Production (planned, not deployed) |
|---|---|---|---|
| Web | `next dev` :3000 | standalone Node server | container or Vercel-like host |
| API | uvicorn --reload | uvicorn, 2 workers | containers behind a load balancer, N replicas |
| App DB | SQLite `var/app.db` | PostgreSQL 17 | managed PostgreSQL |
| Cache | JSON files `var/cache` | Redis 7 | managed Redis |
| Warehouse | Snowflake X-Small | same | same (size per load) |
| Logs | JSON lines to stdout | same | shipped to the log store |
