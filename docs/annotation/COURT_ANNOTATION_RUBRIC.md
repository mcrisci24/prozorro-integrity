# Court-outcome annotation: 424 rows, four labels

**For:** a Ukrainian reader (Anna, or a hired native speaker).
**Sheet:** `data/amcu/court_annotation_sheet.csv`, UTF-8 with BOM, opens directly in Excel.
**Time:** most rows are one line of text. The 30 rows in groups 2 and 3 are the ones that
matter; groups 1 and 4 are confirmation passes and can be sampled rather than read in full.

## Why this is being asked

The AMCU register records, for some decisions, what happened when the sanctioned firm challenged
them in court. We need to know whether AMCU's decision **survived**, because a decision that was
annulled should not be counted as a confirmed violation in the model's labels.

Two automatic classifiers were tried. They agree on only 11 of the 41 rows they jointly flag as
annulments. Both key off the verb `скасовано`, and that is the problem: it attaches to **a
court's judgment**, not to AMCU's decision, so it cannot tell you who won.

## The two labels to fill in

Fill in `label` with exactly one of:

| Label | Meaning |
|---|---|
| `upheld` | the court left AMCU's decision in force (the firm's claim was refused at the final instance shown) |
| `annulled` | AMCU's decision was set aside, wholly or partly |
| `remanded` | sent back for fresh consideration; no final outcome yet |
| `closed` | proceedings ended without a ruling on the merits (withdrawn, jurisdiction, time bar) |
| `unclear` | the text does not say, or says something none of the above covers |

Use `annotator_note` for anything ambiguous. A note saying "cannot tell from this text" is a
useful answer, not a failure.

## The trap, with real rows from this sheet

Both of these contain `скасовано`. They have **opposite** answers.

> `Скасовано рішення місцевого господарського суду ... і прийнято нове рішення: Про відмову у
> задоволенні позову`

The local court's judgment is set aside and replaced by one **refusing the firm's claim**. The
firm loses, so AMCU's decision stands: **`upheld`**.

> `Про скасування рішення господарського суду міста Києва, яким [firm] відмовлено у задоволенні
> позовних вимог`

The judgment being set aside is the one that **refused the firm**. Overturning it means the firm
wins: **`annulled`**.

The deciding phrase is the final disposition (`відмова у задоволенні позову` and similar), not the
presence of `скасовано`. Where several instances are described, label the **last** one.

## What the columns mean

| Column | |
|---|---|
| `agreement` | which classifier flagged this row; sorted so disagreements come first |
| `rules_label` | what the rule-based classifier guessed |
| `regex_annulled` | whether the pipeline's regex matched |
| `court_outcome` | the text to read |
| `court_case`, `court_name` | identifiers, for context only |
| `code` | the firm's EDRPOU or RNOKPP. **Do not record anything about the firm beyond this.** |

## Suggested order

1. **Groups 2 and 3 (30 rows).** The classifiers disagree here; these decide the count.
2. **Group 1 (11 rows).** Both call it annulled. Confirm.
3. **Group 4 (383 rows).** Neither flags it. Sample 50 and tell us the error rate; if it is
   near zero we accept the rest, and if not we come back for a full pass.

## One thing to know before starting

The court field is **mutable**. 78 of these records changed in the two weeks to 2026-10-12: 49
gained an outcome they did not previously have and 29 had their text revised. So this is a
snapshot, and the labels will need refreshing before publication rather than being done once.
