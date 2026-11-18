# Integrity Console platform (v0.1.0)

A full-stack rebuild of the Prozorro integrity console as a commercial web application:
**Next.js 16 + React 19 + TypeScript** in front, **FastAPI** behind, reading the same Snowflake
views and `data/gold` research outputs as the original console. Local-first: nothing here is
deployed, and nothing costs money to run beyond the Snowflake warehouse the console already uses.

The original Streamlit console (`analysis/dashboard/app.py`) is untouched and remains the
reference implementation. The platform reproduces its numbers; `baseline/` holds what the console
itself rendered, and `apps/api/tests/regression/` checks the API against it.

```
platform/
  apps/api/        FastAPI: routers (thin) -> services (one per section) -> warehouse/ + data/ (read-only)
  apps/web/        Next.js app: design system, charts, map, network, Tender X-ray, workspace
  packages/        shared contracts (the X-ray check copy used by both the API exports and the UI)
  baseline/        regression baseline captured from the original Streamlit console
  docs/            architecture, API inventory, deployment, commercial readiness, test report
  docker-compose.yml   production-shaped local stack (PostgreSQL, Redis, API, web)
```

## Run it locally (Windows, PowerShell)

Windows PowerShell blocks npm's `npm.ps1` wrapper under the default script policy, so the commands below
use `npm.cmd` and `npx.cmd`, which are not affected.

Prerequisites already on this machine: Python 3.12, `uv`, Node 26, the Snowflake profile `prozorro`
in `~/.snowflake/connections.toml` (RSA key-pair). Docker Desktop is optional (see below).

**1. API** (first time: create the environment and a local dev account)

```powershell
cd platform\apps\api
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev,redis]"
.venv\Scripts\python scripts\seed_dev.py
```

```powershell
cd platform\apps\api
.venv\Scripts\python -m uvicorn app.main:app --port 8000 --reload --reload-dir app
```

The seed script writes the dev account's generated credentials to `apps\api\var\dev_account.json`
(git-ignored). Alternatively sign up in the browser: the first account on a fresh local install
owns a workspace on the Enterprise plan; later sign-ups start on Free.

**2. Web** (second terminal)

```powershell
cd platform\apps\web
npm.cmd install
npm.cmd run dev
```

Open http://localhost:3000. API docs (OpenAPI): http://127.0.0.1:8000/docs.

**3. Tests**

```powershell
cd platform\apps\api
.venv\Scripts\python -m pytest -q                       # unit + live contract + regression vs the console
.venv\Scripts\python -m pytest -q tests\unit            # offline only
.venv\Scripts\python -m ruff check app tests
```

```powershell
cd platform\apps\web
npm.cmd run typecheck
npm.cmd run lint
npx.cmd playwright install chromium                          # once
npx.cmd playwright test                                      # desktop + mobile; screenshots in test-results\screens
```

**Re-capture the regression baseline** from the original console (only when the data moves):

```powershell
cd platform\apps\api
.venv\Scripts\python ..\..\baseline\capture_streamlit_baseline.py --tid f22e2b777fec47ffada662ea14982c7c
```

**Production-shaped stack in Docker** (PostgreSQL + Redis + API + web):

```powershell
cd platform
copy .env.example .env          # set POSTGRES_PASSWORD and PIP_JWT_SECRET
docker compose up --build
```

See `docs/DEPLOYMENT.md` for the Snowflake key path inside the container.

## How it relates to the old dashboard

| | Streamlit console | Platform |
|---|---|---|
| Location | `analysis/dashboard/app.py` (unchanged) | `platform/` |
| Sections | 11 tabs in one script | 11 routes + company, buyer and pair investigations + workspace |
| Data | inline SQL, string-formatted | same SQL, bound parameters, read-only guard, cached |
| Users | none | accounts, organizations, roles, plans, API keys |
| Referral log | appended to `data/gold/referral_log.csv` | per-organization table in the app database |
| Translation | Cortex on demand | cache + transliteration; Cortex only if enabled (costs credits) |
| People's names | always shown | shown only with personal-data permission (plan + role) |

## Rules the platform keeps

Every flag is a reason to look closer, not proof of guilt and not a probability of corruption.
Unaudited is not clean. The warehouse is only read (`SELECT`/`WITH` enforced in code). Research
datasets in `data/` are only read. Numbers that come from the research write-ups rather than a live
query carry a `research` tag in the UI; figures reported by a co-author and not reproduced here carry
`reported`.
