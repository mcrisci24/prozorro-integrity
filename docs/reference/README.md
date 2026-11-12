# Source materials — evidence status

Everything in this directory is **input to be verified**, not established fact. Per `CLAUDE.md`
hard rule 2, tag every claim drawn from these files with its evidence status. Nothing here has
status higher than `reported` until it is checked against the repository, the warehouse, or the
manuscript's own artifacts.

| File | What it is | Status of its contents | How to use it |
|---|---|---|---|
| `MacFarlane_Romanova_Yeh_Displaced_Not_Diminished_REVISED (3).pdf` | The 39-page working paper (primary artifact) | `reported` — the paper's own tables/figures are the object of the P1 reconciliation, not evidence for it | Read specific pages on demand. Do not read it whole into context. Its internal arithmetic is checkable offline and is P1 work. |
| `message.txt` | Warehouse scope summary (plain text) | `reported` — every count in it is an unverified claim | Use as a list of claims to confirm with `DESCRIBE` / bounded `COUNT` queries. Never quote its numbers as observed. |
| `message (1).txt` | Same content, markdown formatting | `reported` — duplicate of the above | Same. Note it is a near-duplicate; treat as one source, not two corroborating ones. |
| `Ukraine_Project_Assessment_and_Claude_Code_Prompt.md` | Third-party review of the project, written without repo or warehouse access | `reported` — it says so itself in §1 | A list of **leads**, not findings. Its arithmetic (e.g. the Figure 7 N≈10,042 / N≈54,858 reconciliation) is specific enough to be worth checking early, but it must be re-derived from the PDF before being cited. |

## Not in this directory, deliberately

`Matt message Ukraine project.txt` (the access handoff) stays outside the repo tree and is listed in
`.gitignore`. It contains plaintext Snowflake passwords. Do not copy it here, do not quote it in an
artifact, and do not read its credential values into a notebook, log, or deliverable. The
non-secret facts it carries (account identifier, warehouse, database, schema, role names) are
recorded in `docs/PROJECT_STATE.md` and in `tools/snowflake_preflight.py`'s documented environment
variables.

## The manuscript

`CLAUDE.md` deliverable rules say to preserve the supplied manuscript. Do not edit this PDF. A
correction memo goes in `docs/audit/`; edits to manuscript source happen only if the source
document (LaTeX/Word) is supplied separately.

On 2026-11-12 Matt's paper PDF and his two message files were moved out of the project to
`C:/Users/markc/Downloads/ukraine_archive_2026-11-12/matt/`, with his repo copies.
