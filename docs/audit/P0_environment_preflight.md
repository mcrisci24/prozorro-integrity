# P0 pre-gate — environment and materials inventory

**Date:** 2026-09-21
**Scope:** local machine and supplied materials only. No repository was available and no warehouse
query was executed, so this is **not** the P0 gate artifact (`P0_state_of_project.md`), which
requires a dependency map, source inventory, and ranked issue list built from real code and real
read-only warehouse metadata.

Evidence tags follow `CLAUDE.md` hard rule 2.

---

## 1. Finding: credentials in plaintext on disk — rotate

`Matt message Ukraine project.txt` (working directory, **not** in version control, **not** copied
into `docs/reference/`) contains two Snowflake usernames with plaintext passwords and a documented
grant of *full read/write access to all tables, views, and future objects in database `PROZORRO`*.

- Status: `inspected`.
- These credentials were distributed over chat and are therefore **compromised by disclosure**
  regardless of what happens to this file (`CLAUDE.md` hard rule 4). Deleting the file does not
  undo the exposure.
- No git repository exists here, so nothing is committed. Verified: `git rev-parse` fails in this
  directory — `reproduced`.
- Mitigation applied: `.gitignore` now excludes the file by name plus `.env`, `*.p8`, `*.pem`,
  `*.key`, and `connections.toml`, so the exclusion travels with `docs/` into the real checkout.
- **Outstanding action for Matt, not automatable here:** rotate both passwords, and consider
  whether a read-only role is the correct default grant for a second engineer performing an audit.
  `CLAUDE.md` hard rule 5 makes the warehouse read-only by default; the granted role
  (`PROZORRO_RW_ROLE`) exceeds that by construction.
- The pasted setup advice lists this file for `docs/reference/`. That step was **not** followed and
  should not be followed.

## 2. Finding: the repository is not on this machine

Searched `C:\Users\markc` to depth 6 for directories matching `*prozorro*`, `*ukraine*`,
`*competitiveness*`, and for `13_full_rerun*`.

- Status: `reproduced` (search executed this session).
- Hits: this working directory, Claude session caches, and
  `Downloads\Potential_Projects\Potential_Projects\Ukraine_Project\MacFarlane_NCF_Project_Application_1.pdf`
  — a project-application PDF, not a checkout.
- Consequence: every phase from P0 onward is blocked on obtaining the repository. P0 requires
  mapping entry points and the bronze→silver→gold→features→labels→splits→training→SHAP chain; none
  of that code is present. The manuscript alone cannot substitute for it.
- Unblocking requires the git URL or an archive from Matt. The profile link mentioned in the
  supplied assessment is not a repository URL — `reported`, and consistent with what is on disk.

## 3. Finding: key-pair authentication is not installed here

The handoff documents RSA keys at `~/.snowflake/guest_keys/guest_user_{1,2}_rsa_key.p8`.

- `C:\Users\markc\.snowflake` does not exist — `contradicted` on this machine.
- No `connections.toml` exists either.
- Therefore the non-interactive auth path described in the handoff is unavailable until a key is
  generated locally and its public half registered on the Snowflake user. A path named in chat is
  not an installed key.

## 4. Local runtime inventory

| Item | Observed | Status | Note |
|---|---|---|---|
| Python | 3.12 via `py` launcher, `AppData\Local\Programs\Python\Python312` | `reproduced` | Use `py -3.12`, not `python`. |
| `python` on PATH | `AppData\Local\Microsoft\WindowsApps\python.exe` | `reproduced` | Windows Store alias stub; from Git Bash it errors instead of running. Known hazard — always invoke `py -3.12`. |
| `snowflake-connector-python` | not installed under 3.12 | `reproduced` | Preflight fails cleanly with install instructions. |
| git | 2.54.0.windows.1 | `reproduced` | |
| `SNOWFLAKE_*` env vars | none set | `reproduced` | |
| Working directory | `C:\Users\markc\Downloads\ukraine`, not a git repo | `reproduced` | |

## 5. Warehouse claims — all unverified

Every quantity in `docs/reference/message.txt` and `message (1).txt` (≈28.75–28.78M tender records,
≈4.54M competitive subset, ≈2.3M bids, ≈3.6M awards, ≈76,000 DASU monitorings) is `reported`. None
has been queried. The two files are near-duplicates of one another and are one source, not two.

The same applies to the object names in `CLAUDE.md`'s Stack section and to the canonical run IDs
`v_10pct_20260507_230051` and `V_20260513_223800`: `reported`, pending `DESCRIBE`/`SHOW`.

## 6. What was done to the working tree

- Created `docs/`, `docs/reference/`, `docs/audit/`, `tools/`.
- Moved the phase spec to `docs/CLAUDE_CODE_PROMPT_ukraine_corruption.md`; moved the manuscript PDF,
  both warehouse summaries, and the third-party assessment to `docs/reference/`. `CLAUDE.md` stays
  at root. Filenames preserved.
- Added `docs/reference/README.md` recording the evidence status of each source document.
- Added `.gitignore` (secrets first).
- Added `tools/snowflake_preflight.py` — env-var/`connections.toml` config only, supports password
  or key-pair auth, runs one `CURRENT_*` metadata query, prints query ID and duration, prints no
  secret, exits non-zero with remediation text. Verified `--help` and the no-config failure path;
  the success path is untested because no credentials and no connector are installed —
  `unavailable`.
- No git repository was initialized. The real branch (`mark/audit`) belongs in Matt's checkout, and
  a second repo rooted in `Downloads` would have to be reconciled with it later.

---

## 7. Open question: does the text corpus exist?

*Revised 2026-09-21 after external review. The original heading called this a contradiction. It is
not one — see the reconciling explanations below. The overstatement is logged in §8.*

`docs/reference/message.txt` and `message (1).txt` both assert an NLP sub-corpus of
"natural language indicators targeting restrictive specifications" including proprietary brand
names published without the legally required «або еквівалент» clause — `reported`.

An engineer on the project states that tender/contract descriptions were **not** saved during
ingestion (2026-09-21) — `reported`.

These two statements are **in tension, not in contradiction**. Several readings reconcile them
without either party being wrong:

- Derived indicators (a brand-name flag, an «або еквівалент» absence flag) can have been computed at
  ingestion and persisted after the source text was discarded.
- Item-level descriptions can exist while contract-level descriptions do not. They are different
  fields.
- Text may be present for a subset — a year, a procedure type, a pilot cohort — and absent for the
  bulk.
- `documents[]` may be present as URLs and metadata with no document bodies ever downloaded.
- The handoff summary may simply describe an intended design rather than a materialized object.

What the tension does justify is the measurement, which is cheap and settles a large scoping
question: the free-text inventory added to `docs/CLAUDE_CODE_PROMPT_ukraine_corruption.md` §6/P0.
Three outcomes with very different costs — text present in silver/gold (modeling problem), raw
payloads retained somewhere (parsing problem), or text never persisted (bounded API backfill).
Resolve by `DESCRIBE`/`SHOW COLUMNS` plus a bounded null/length profile, not by asking anyone to
recall.

**This does not require the repository.** It requires authentication only. See §9.

Design for the NLP direction itself is in §6/P5-NLP of the same file.

## 8. Corrections to this document and to session-1 reporting

Logged because an audit that does not record its own errors is not an audit. Raised by external
review of the session transcript, 2026-09-21; all accepted.

| Claim as originally made | Status | Correction |
|---|---|---|
| "It works, and you can use it today" — of the supplied Snowflake password | **fabricated verification** | No connection was ever attempted. The password is `reported`: untested, possibly already rotated or revoked. Validity is `unavailable` until preflight runs. |
| "These cannot both be true" — of the text-corpus tension | overstated | Downgraded above; several reconciling explanations exist. |
| "Environment variables are useless for me because they disappear between processes" | wrong reason, right conclusion | Child processes do inherit a parent environment. The accurate constraint: variables set *inside* one tool-invoked shell do not survive to the next, as each invocation is a fresh shell. Inheritance from a PowerShell session that launched the client would work — but this client was launched from Explorer, so there is no such parent. `connections.toml` remains the recommendation for a different reason than originally given. |
| "P0 cannot proceed" without the repository | overstated | P0 splits; see §9. |
| Tender descriptions are "usually one line of boilerplate" | unmeasured prior stated as fact | A hypothesis the free-text inventory tests. Softened in the phase spec. |
| Current-state text "systematically understates restriction" | unmeasured directional claim | Amendment introduces a bias whose sign and magnitude must be measured; amendments can add restrictions as well as remove them. Softened in the phase spec. |
| The narrowed NLP direction is "probably" novel | unsupported | Novelty is `unavailable` pending a focused literature review. |
| "Text can see tailored tenders with several bidders" | half supported | The structural half holds: a single-bidder target cannot by construction separate a tailored multi-bidder tender from a genuine one. Whether text *detects* it is unmeasured and needs an annotated evaluation set. |

## 9. P0 splits into two independent halves

The original framing treated all of P0 as blocked on the repository. It is not:

- **P0-A — warehouse inventory.** Needs authentication only. Object and schema discovery, grain and
  key reconciliation, date coverage, freshness, the free-text inventory in §7, and the search for
  retained raw payloads (`SHOW STAGES`, `VARIANT` columns, external-table definitions). None of this
  requires Matt's code.
- **P0-B — code and dependency map.** Needs the repository. Entry points, the
  bronze→silver→gold→features→labels→splits→training→SHAP chain, `allowlisted_columns.yaml`,
  sampling and split definitions.

Either can run first. The P0 gate artifact requires both, but work on one must not wait on the
other. "Does raw JSON survive?" is therefore a discovery query, not a blocking question — it stays
on the list for Matt only as a shortcut that saves discovery time.

Also independent of both: the manuscript arithmetic in P1 (Table 3 accuracy inconsistency, the
20-vs-25 mechanism count, the Figure 7 population, the Table 7 denominator). Those are checkable
from the PDF in `docs/reference/` right now, with no repository and no warehouse. This is the least
blocked work in the project and session 1 wrongly queued it behind everything else.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
