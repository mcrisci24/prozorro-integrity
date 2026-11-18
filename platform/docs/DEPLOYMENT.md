# Deployment

Nothing has been deployed. This is the plan and the local procedure.

## Local (today)

Two processes on the desktop: uvicorn (API, :8000) and `next dev` (web, :3000); see `../README.md`.
State lives in `apps/api/var/` (git-ignored): `app.db` (SQLite), `cache/` (warehouse results),
`models/` (the trained DASU coder), `jobs/` (batch outputs), `jwt_secret`, `dev_account.json`.

### Known local constraint

Windows Application Control on this machine blocks psycopg's binary DLL inside a venv, so the
Windows-native API uses SQLite. PostgreSQL is exercised inside Docker (Linux), where it loads.

## Docker Compose (production-shaped, local)

`docker compose up --build` from `platform/` starts PostgreSQL 17, Redis 7 (LRU, no persistence),
the API (two uvicorn workers, non-root) and the web app (Next.js standalone, non-root). Ports bind
to 127.0.0.1 only. Research code and data are mounted read-only; nothing from `data/` is copied into
an image.

**Snowflake credentials in the container.** The compose file mounts `~/.snowflake` read-only at
`/home/app/.snowflake`. The `prozorro` profile names its private key by path; a Windows path will not
resolve inside Linux. Use a second profile for containers, for example `prozorro_container`, with
`private_key_file = "/home/app/.snowflake/keys/<key>.p8"`, and set `PIP_SNOWFLAKE_CONNECTION` to it in
`platform/.env`. Never copy the key into the image or the repository.

Status: the compose file validates (`docker compose config`) but the images are **not yet built
here**. Docker Desktop is installed but cannot start: its log says WSL is not installed. To enable it
(administrator PowerShell, then reboot): `wsl --install`. Then `docker compose up --build`.

## Cloud (planned, not provisioned; no cost incurred)

| Component | Choice | Why |
|---|---|---|
| Web | container (or a managed Next.js host) | standalone output, stateless |
| API | container service, 2+ replicas behind HTTPS LB | stateless; sessions are JWTs, cache is Redis |
| App DB | managed PostgreSQL | migrations needed first (see gaps) |
| Cache / jobs | managed Redis | already supported (`PIP_REDIS_URL`) |
| Warehouse | existing Snowflake account | unchanged; separate service user + role for the product |
| Secrets | the cloud's secret manager | JWT secret, DB URL, Snowflake key |
| Logs / metrics | JSON stdout -> log store; `server-timing` header per request; query id + duration per warehouse call | |

Scale-out path: more API replicas (stateless), Redis for shared cache and job queue, Snowflake
warehouse size per load, CDN in front of the web app. No horizontal-scaling infrastructure is
provisioned until there is load that needs it.

## Gaps before any public deployment

1. Database migrations (Alembic); today the schema is created with `create_all`.
2. E-mail verification, password reset, optional MFA/SSO for organisations.
3. Rate limiting at the edge (per IP and per API key) in addition to the daily plan limits.
4. CSRF: cookies are SameSite=Lax and every state change is a JSON POST/PATCH/DELETE; add an
   explicit CSRF token if any cross-site form posting is ever allowed.
5. A dedicated Snowflake service user and least-privilege role for the product (today: the
   researcher's read-only dev role).
6. Background jobs in a queue (RQ/Celery) once more than one API process runs.
7. Alert scheduling (today alerts run on demand from the workspace).
8. Self-hosted or licensed map tiles (see COMMERCIAL_READINESS.md).
