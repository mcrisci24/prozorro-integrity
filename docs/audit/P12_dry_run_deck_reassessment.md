# Final deck reassessed against the dry-run feedback (2026-12-01)

Deck: `deliverables/Prozorro_Final_Presentation.pptx` (10 shown slides, 5 hidden), read from a copy. Source: the
professor's comments in `Practical DS Dry Run_transcript.txt` (the audio file was not reviewed; only the transcript).

## What the professor asked for

1. **One or two primary results**, clearly the main point.
2. **A higher-level story**: what this means about corruption in Ukraine, "or the lack thereof".
3. **Data slide**: keep it, but explain the sources in plain words for an average listener.
4. **HHI**: explain what it is.
5. **Compress**: far too much information; less detail, more meaning.
6. **Zhytomyr**: why that region? Kyiv would have seemed the natural example.

## Verdict, slide by slide

| # | slide | keep / change / move | why |
|---|---|---|---|
| 1 | Title | change | 82 words. The stats strip (27.75M awards) conflicts with slide 3 (28.7M tender events), and the Tender and Lot definitions belong with the data. Keep only the title, subtitle and presenters. The presenter line names Peter; the standing rule for deliverables is no co-author names (confirm for a class talk). |
| 2 | What we found | keep, fix one number | This is the story slide (point 1). "0.795" is price position alone, while slide 9 shows "0.841" for the full model. As written they look contradictory; label 0.795 as "price alone". |
| 3 | Where the data comes from | keep, enlarge | Meets point 3. The descriptions are about 9 pt grey and won't read in a room. Raise the body to 14 pt and cut the italic second lines. |
| 4 | Outsider penalty | keep | Main result 1; clear chart. |
| 5 | What is HHI | move to backup | Point 4 is met, but concentration on its own does not show favoritism, and slide 6's favored-vendor test does not use HHI. Removing it serves point 5. Keep it ready for questions. |
| 6 | How buyers steer money | move to backup | Three tests, one rejected (0.85x): accurate, but hard to follow live, and its 1.73x repeats slide 8. |
| 7 | Where it happens | change | Answer point 6 on the slide: "Zhytomyr was not chosen; it stood out" (the notes already say so). Label the bar units (HHI points above peers). Move "defense" and "unseen" to the closing slide. |
| 8 | Staged competition | simplify | Main result 2. Lead with 8.4x (matching slide 2) and the 60% two-bidder lots; drop 1.73x. The p-values are colored almost the same as the background, which can show on a projector; remove them from the slide and keep them in the notes. Preserve the animations. |
| 9 | What we modeled | keep, relabel | Needed for a data-science course. Fix the 0.841 label: "with track record and competition: 0.841 (price alone 0.795)". Say in the notes that it explains outcomes after bidding, not a pre-bid forecast. |
| 10 | Who would pay | keep, but not last | The practical use. Ending here leaves the class without the answer to point 2. |
| new | So, how corrupt is it? | add as the close | Answers point 2 in three lines. Most awards go to the lowest price. Distortion is local and favors familiar firms; staged rivals are rare and were mostly pre-war. We cannot see secret defense spending. Then the hidden "What we would tell AMCU and DASU" as one line of action. |
| 11-15 | backup | keep hidden | Penalty mechanism, method, and cases are good Q&A material. Add the moved HHI and steering slides here. |

## Proposed running order (9 slides)

1. Title. 2. What we found. 3. Data. 4. Finding 1: outsider penalty. 5. Where it happens. 6. Finding 2: staged
competition. 7. What we modeled. 8. Who would pay. 9. So, how corrupt is Ukrainian procurement?

## Design issues across the deck

- Body and caption text around 9-10 pt on slides 3, 6, 9 and 10: too small for a projector. Use at least 14 pt
  for body text and 12 pt for footnotes.
- Too many numbers per slide: slide 8 shows five statistics, slide 10 four products. Use one headline number per
  card.
- Hidden-by-color text (slide 8 p-values) risks showing on a bright projector.
- The section kickers ("FINDING 1 · ...") work and should stay, because they carry the story.
- The palette is consistent (dark title slides, white content, blue accent).
