# Mark's parts: presentation script

Goes with `Prozorro_Final_Presentation.pptx`

Slides 3, 8, 9, 10: about 693 words, roughly 5 minutes. Peter and Matt take the others. Where you take over, the cue is their last line.

---

## Slide 3. Where the data comes from

*Cue: Peter ends slide 2 with "Mark will start with the data."*

Everything starts with Prozorro, Ukraine's public procurement platform, where every tender, bid and award is published: about 28.7 million events. On its own, Prozorro tells us who bid and who won. The other sources answer two more questions. Who is behind each firm? The company register lists owners and directors, and the phone numbers and emails firms type into their bids show which 'rivals' share contacts. And who later got caught? AMCU's rulings on bid rigging, DASU's audit findings, and court records of corruption convictions. Linking all of these by company code is what lets us test whether competition is real. Matt will show the first finding.

## Slide 8. Staged competition: rivals with a shared owner

*Cue: Peter ends slide 7 with "Mark will show the second finding."*

The second finding: some competition is staged. Pairs of firms that keep bidding against each other share a registered owner 24 times as often as random pairs, and 60 percent of their shared lots have only the two of them. When a pair shares an owner, AMCU has ruled against both firms 8.4 times as often; for a shared phone or email, 20.4 against 1.1 percent. That’s the bidders’ side, and AMCU is the agency that judges bidders. Favoritism is the buyer’s side, and it shows up in DASU’s audits instead: the winning bid should have been rejected in 54.6 against 37.7 percent of them, with no link to AMCU at all. The buyer-side study finds the same staged rivals from its end: a favored winner’s losing rival shares an owner 1.73 times as often. It is rare, but it is strongly tied to enforcement, and it is cheap to check on every tender.

## Slide 9. What we modeled, and how well it worked

To check this at scale, we built three models, each tested on data it never saw. The first reads DASU's audit text and assigns violation codes: AUC 0.987. It finds 86 percent of violations, 82 percent of its codes are right, and it raises a false alarm 1.6 percent of the time, F1 0.838. It has given a code to 9,726 of the 10,736 audits that had none. The second predicts who wins a lot: 0.841. Price decides most awards, but familiarity counts: the cheapest newcomer still loses about one time in three, a familiar firm only 5 to 7 percent. The third forecasts who AMCU sanctions next: 0.752. Of the top 10 percent it flags, 48.5 percent were later sanctioned, against 17.6 percent overall, 2.8 times better than random. It mostly tracks firm size, so it is a triage tool, not a detector.

NLP is how it reads the input. The model works on the written text of DASU’s audit conclusions. That text is turned into numbers using word counts weighted by how distinctive each word is (TF-IDF). It counts single words, word pairs, and 3–5 letter fragments, the fragments so that Ukrainian word endings don’t need special handling.
Logistic regression is how it decides. Those numbers go into a logistic regression, one per violation code. Each one outputs a yes or no for whether that code applies, which is why one audit can get several codes.

## Slide 10. Who would pay for this, and why

Our professor asked what this is worth in practice. Here is who would use each check, and the evidence behind it. For lenders and guarantors, a counterparty check: in a back-test on 2023 and 2024, 57 percent of the companies in our top-10 percent risk band lost 80 percent or more of their public-contract revenue the next year, against 25 percent of all companies. For bidders, bid or no bid: when the buyer had never awarded the firm a contract, its cheapest bid still lost a third of the time, against 15 percent for a firm the buyer knew. For investors, a due-diligence report: after a public AMCU bid-rigging decision, 55 percent of companies saw their public revenue collapse the next year, against 29. For insurers, the legal risk the revenue data does not show: when rival bidders share an owner, both were later sanctioned by AMCU 8.4 times as often. These are signals from historical data, not measured savings: no customer has used the checks yet, and a pilot would measure that. Every check is about a company, and a reason to look, not proof. Thank you; we are happy to take questions.
