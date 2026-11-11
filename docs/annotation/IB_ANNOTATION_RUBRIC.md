# Annotation rubric — Screen I.b (brand reference without «або еквівалент»)

**Purpose.** Measure the precision of screen I.b. The screen currently flags 20.6% of tenders, and
nobody has ever checked whether those flags are correct. Until that number exists, no claim about
the screen — or about any composite built on it — is supported.

**Sheet:** `ib_annotation_sheet.csv` · 75 rows · shuffled (seed 42) so flagged cases and controls are
interleaved. **Do not sort or filter by the `_sample_type` or `_score_ib` columns while annotating.**
They are there only for scoring afterwards, and seeing them first would bias the labels.

**Who can do this.** Someone who reads Ukrainian. The judgements below cannot be made from a
translation, because they turn on whether a word is a proper noun or an ordinary descriptor.

**Time.** About 2–4 minutes per row. Budget two hours.

---

## The legal standard

Ukraine's public procurement law prohibits specifying a trademark, a specific make or origin, or a
particular producer, unless there is no other sufficiently precise way to describe the subject of
procurement — and in that case the reference **must** be accompanied by the words «або еквівалент».

Two consequences for annotation:

1. **A brand name alone is not a violation.** It is a violation only if it lacks the qualifier.
2. **A generic descriptor is not a brand**, even if it is capitalised, quoted, or written in Latin
   script. This is where the screen is expected to fail most often.

*Verify the exact article and its wartime amendments against the primary legal source before any of
this is published. It is restated here from the project materials and carries status `reported`.*

---

## Fill in three columns

### `is_brand` — is the matched term actually a brand, make, model, or producer?

| Answer | When |
|---|---|
| `yes` | A real proprietary name: a manufacturer, a trademark, a specific product line |
| `no` | A generic descriptor, a common noun, a unit, a standard, a material grade, an ordinary English or Latin-script word |
| `unsure` | You genuinely cannot tell without seeing the full document |

Cases that should be `no`, based on what the screen is known to match:

- **Generic descriptors in quotes.** Ukrainian uses «» for emphasis and ordinary naming, not only
  for brands. A microphone stand «типу "журавель"» is "boom type" — «журавель» is the ordinary word
  for the shape, not a producer.
- **Units and abbreviations.** `mm`, `kg`, `W`, `USB`, `LED`, `PVC`, `IP65`.
- **Ordinary English words.** The screen matches any Latin-script word of two or more characters, so
  `of`, `see annex`, `specification page` all register as "brands."
- **Standards and material grades.** `DIN`, `ISO 9001`, `марка бетону М200`, steel grades.
- **Place names and organisation names** that are not the producer of the goods.

### `needs_equiv` — does this reference legally require «або еквівалент»?

| Answer | When |
|---|---|
| `yes` | It is a brand/make/model reference, so the qualifier is required |
| `no` | It is a brand name but used in a way that does not require the qualifier — for example naming the buyer's existing installed equipment for compatibility, or a legally mandated standard |
| `na` | `is_brand` = `no`, so the question does not arise |

### `verdict` — the label the screen is being scored against

| Answer | When |
|---|---|
| `violation` | A genuine brand reference, the qualifier is required, and it is absent from the surrounding text |
| `not_violation` | Any of: not a brand, qualifier not required, or the qualifier is present nearby |
| `unsure` | Cannot decide from the context shown |

Also fill `annotator` with your initials, and use `notes` freely — especially for a term that is a
false positive in a way the exclusion list should catch. Those notes become the exclusion list.

---

## What the context column shows, and its limit

`context` is roughly 300 characters around the matched term, taken from the tender's combined text.
It may be truncated mid-sentence, and the qualifier «або еквівалент» may sit outside the window.

**If you cannot see whether the qualifier is present, mark `unsure` rather than guessing.** A high
`unsure` rate is itself a finding: it would mean the screen's global brand-vs-qualifier counting has
no positional basis, which is a known defect in the current implementation (it counts brand mentions
and qualifier mentions across the whole document and subtracts, with no requirement that they be
anywhere near each other).

---

## What happens with the labels

Scoring, once at least ~50 rows are done:

- **Precision** of the flag = `violation` / (`violation` + `not_violation`) among `positive_flag` rows.
- **False-positive rate by pattern** — the decisive number. `latin_multiword` and `quoted_name`
  account for 41 of the 50 flagged rows in this sheet, and together drive ~80% of all flags in the
  full run. If their precision is near zero, the screen reduces to "does this document contain Latin
  characters or quotation marks."
- **Control contamination** = flags that should have fired among `negative_control` rows.
- **Inter-annotator agreement** if a second reader does a 20-row overlap. Worth doing: if two
  Ukrainian speakers disagree about what "restrictive" means, no model will settle it.

A precision estimate on 50 rows has a 95% interval of roughly ±14 points, which is wide but decisive
at the extremes. If precision lands near 10%, the screen is broken. If it lands near 70%, the screen
works and the null result reported in `docs/audit/P5N_nlp_prototype_assessment.md` needs a different
explanation.

Either outcome is publishable. A measured false-positive rate on a named pattern set is a real
contribution; an unvalidated screen is not.
