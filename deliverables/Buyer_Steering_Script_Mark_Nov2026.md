# Mark's parts: presentation script

17 November 2026 · goes with `Buyer_Steering_Joint_Nov2026.pptx`

Slides 2, 8, 9, 10: about 423 words, roughly 3 minutes. Peter takes the others. Where you take over from him, the cue is his last line.

---

## Slide 2. Where the data comes from

*Cue: Peter ends slide 1 with "One rule for the whole talk: every flag is a reason to look closer, never proof that anyone did anything wrong."*

Before my results, where the data comes from. Everything starts with Prozorro, Ukraine's public procurement platform: about 28.7 million tender events, published openly. Peter works from every award; I work from every bid on competitive lots. Everything else joins to it by company code or tender ID. The company register tells us who owns and runs each firm, and the phones and emails in bids show which rivals share contacts. AMCU's bid-rigging decisions and DASU's audit findings are the outcomes we check against. And the anti-corruption and court registers name convicted people.

## Slide 8. Staged competition: rivals with a shared owner

*Cue: Peter ends slide 7 with "Mark will take it from here."*

Here the two studies agree most strongly. Pairs of firms that keep bidding against each other share a registered owner 24 times as often as random pairs, and 60 percent of their shared lots have only the two of them. When a pair shares an owner, AMCU has ruled against both firms 8.4 times as often; for a shared phone or email, 20.4 against 1.1 percent. Peter's A3 finds the same thing from the buyer's side: a favored winner's losing rival shares an owner 1.73 times as often. It is rare, but it is strongly tied to enforcement, and it is cheap to check on every tender.

## Slide 9. What we modelled, and how well it worked

Three models we use, each tested on data it never saw. ROC AUC: 0.5 is a coin flip, 1 is perfect. The first reads DASU's audit text and assigns violation codes: AUC 0.987. It finds 86 percent of violations, 82 percent of its codes are right, and it raises a false alarm 1.6 percent of the time, F1 0.838. It now codes the 10,736 audits that had no code. The second predicts who wins a lot: 0.841. Price decides most awards, but familiarity counts: the cheapest newcomer still loses about one time in three, a familiar firm only 5 to 7 percent. The third forecasts who AMCU sanctions next: 0.752. Of the top 10 percent it flags, 48.5 percent were later sanctioned, against 17.6 percent overall, 2.8 times better than random. It mostly tracks firm size, so it is a triage tool, not a detector.

## Slide 10. What we would tell AMCU and DASU

A few things we would recommend at the moment is to check the bidders before the award: shared owners, phones and emails between rivals are cheap to check, and the Tender X-ray does it. Review direct awards against peers, but compare a buyer with itself and leave the utilities out. When auditing, ask whether the winning bid met the rules, not only whether rivals were rejected. Peter and I came from opposite sides and agree on where to look.
