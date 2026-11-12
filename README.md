# Prozorro integrity research

© 2026 Mark Crisci. All rights reserved. See [LICENSE](LICENSE). Private repository.

Original research, methods and tools by Mark Crisci on corruption risk in Ukrainian public
procurement:

- shared-owner and shared-contact screens for staged competition;
- buyer- and officer-level favouritism;
- the sole-trader, court-name and register joins;
- the DASU violation-code model;
- the Prozorro Integrity Console dashboard.

## Layout

| folder | contents |
|---|---|
| `analysis/` | all code; start with `py -3.12 analysis/run.py` (see `analysis/README.md`) |
| `analysis/studies/` | one folder per study, numbered like the write-ups |
| `analysis/pipeline/` | data in: fetch, parse, warehouse builds, live refresh |
| `analysis/reports/` | builders for the Word documents and the index |
| `analysis/dashboard/` | the Prozorro Integrity Console (`py -3.12 -m streamlit run analysis/dashboard/app.py`) |
| `docs/` | write-ups (`docs/cartel/C1` to `C21`), project state, independence plan; `docs/archive/` old versions |
| `deliverables/` | current Word documents, deck, scripts, visuals; `deliverables/archive/` October material |
| `tests/` | offline tests |
| `meetings/` | recordings, transcript and notes (local only, not in git) |

Data is not stored in this repository. It is rebuilt from public sources by the scripts in
`analysis/pipeline/`; see `docs/INDEPENDENCE_PLAN.md`.

No credentials belong in this repository. Snowflake access uses `~/.snowflake/connections.toml`
only.
