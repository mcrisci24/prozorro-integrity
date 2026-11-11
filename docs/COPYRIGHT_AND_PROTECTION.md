# Copyright and protection of this work

© 2026 Mark Crisci. All rights reserved.

This is a practical summary, not legal advice. For a dispute, or before selling or licensing
the work, talk to a lawyer: NCF student legal services, or an IP attorney.

## What is protected automatically

Under US copyright law, copyright exists from the moment a work is written down or saved. No
notice or registration is needed for it to exist. It covers:

- the code (every script, the dashboard, the translation module);
- the text (write-ups C1 to C18, the Word documents, the scripts, this repository's
  documentation);
- the visual design of the dashboard, the deck and the HTML visuals;
- the selection and arrangement of the derived datasets you built.

It does **not** cover facts or the public data itself (Prozorro, EDR, AMCU, DASU, NAZK, court
records).

## What copyright does not protect: ideas and methods

US law (17 U.S.C. § 102(b)) excludes ideas, procedures, processes and methods. Your *code* that
flags bidders sharing a phone number is protected. The *idea* of flagging bidders who share a
phone number is not, and anyone who reads a write-up describing it can rebuild it in their own
code. Two ways to protect methods:

1. **Trade secret.** A method is protected only while it is kept secret and you take
   reasonable steps to keep it so. The methods are already described in documents shared with
   the team, so this applies mainly to future work. From now on, mark anything you share
   "Confidential", share results rather than code, and consider a short written
   confidentiality agreement before sharing details with anyone.
2. **Patent.** Rarely practical for analytic methods. It is expensive, and there is a filing
   deadline after public disclosure.

## Notices now in place

| where | notice |
|---|---|
| `LICENSE` (repository root) | all rights reserved; no licence granted; no copying, deploying, presenting, selling or use of the work or its methods without written permission |
| every Python file (119) | `# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.` |
| every write-up and Markdown deliverable (58) | copyright and confidentiality notice at the end |
| every Word document | copyright and confidentiality line in the footer of every page (added by `plainify`, which every builder runs) |
| dashboard | sidebar notice, and a terms-of-use footer on every page, in Ukrainian and English |
| `deliverables/index.html` | notice in the footer |
| HTML visuals (network, pairs, methods tree) | notice fixed in the bottom corner |
| video script | title card at the start and end |

Not covered automatically: the PowerPoint deck. Your hand-edited 1 November copy should not be
regenerated, so add a footer by hand in PowerPoint: Insert, Header & Footer, Footer,
"© 2026 Mark Crisci. All rights reserved."

## Steps that add real legal force

1. **Register the copyright** with the US Copyright Office (copyright.gov, electronic
   registration). Registration is required before you can sue over a US work, and registering
   before an infringement (or within three months of publication) makes statutory damages and
   attorney's fees available. A single-author filing costs tens of dollars; check the current
   fee. Register the software (a "computer program": deposit the code) and, separately if
   wanted, the written report.
2. **Keep dated evidence of authorship.**
   - Your private repository's commit history.
   - Your commits `67f1082`, `ca9e6d9` and `08c104f` (27 to 29 October 2026) in
     `matthewrobertmac/prozorro-research-master`, which name you as author.
   - `docs/PROJECT_STATE.md`, which logs each step with dates and Snowflake query IDs.
   - Emails and messages.

   Do not delete any of these.
3. **Check NCF's intellectual property policy.** Student work done on your own is usually yours,
   but policies can differ when work is funded, part of employment, or done under an agreement.
   Confirm with your programme director or the university's research office.
4. **Put credit in writing.** A short email to the professor and Roman stating which work is
   yours (the analyses, code, data connections and dashboard) creates a dated record.

## Fair credit, which also protects you

Some research *questions* came from team meetings:

- the professor's officer-favouritism and spread-of-awards questions;
- Peter's middleman and subcontracting point;
- Roman's request for policy recommendations.

Matt provided the original Snowflake warehouse and its Prozorro load. Questions and data
access are not copyrightable and do not give anyone rights to your code, analysis or dashboard.
Acknowledging them accurately makes your own authorship claim harder to dispute.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
