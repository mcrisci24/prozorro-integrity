# Who steers public money, and how: presentation script

Mark Crisci and Peter · goes with `Prozorro_Final_Presentation_v2.pptx`

About 1,244 words, roughly 10 minutes at a steady pace with pauses, before questions. Each section is one slide; read it as written. The same text is in the slide notes. Sections marked [Peter] or [Matt] are theirs to say; the rest are Mark's.

Peter's figures are as he reported them. Where we checked them in the warehouse, the slide says so. The rebuild of Peter's favoured list (slides 3 and 5) is a first pass made on 17 November and has not been double-checked.

---

## Slide 1. Who steers public money, and how

[Peter] Good afternoon. Mark, Matt and I studied Ukraine's public procurement system, Prozorro, where every public purchase is published. We asked one question: is it as competitive as it looks? One rule for the whole talk: every flag is a reason to look closer, never proof that anyone did anything wrong.

## Slide 2. What we found, in one slide

[Peter] Here is the whole talk in one slide. First, the system: price usually decides. Price position alone, whether a bid was the lowest, predicts the winner well, so most of Prozorro works like an auction. Second, buyers favor firms they know: in close wartime contests, the narrowly cheapest outsider was disqualified 35.1 percent of the time, against 14.6 percent for a firm the buyer knew. Third, some competition is staged: when rival bidders share an owner, AMCU later named both firms in bid-rigging decisions 8.4 times as often. Everything after this is the evidence for those two findings; then who would pay for it, and at the end what this tells us about corruption. Mark will start with the data.

## Slide 3. Where the data comes from

Everything starts with Prozorro, Ukraine's public procurement platform, where every tender, bid and award is published: about 28.7 million events. On its own, Prozorro tells us who bid and who won. The other sources answer two more questions. Who is behind each firm? The company register lists owners and directors, and the phone numbers and emails firms type into their bids show which 'rivals' share contacts. And who later got caught? AMCU's rulings on bid rigging, DASU's audit findings, and court records of corruption convictions. Linking all of these by company code is what lets us test whether competition is real. Matt will show the first finding.

## Slide 4. The Outsider Penalty: same price, different treatment

[Matt] Our first finding, and a causal one: the paper formerly called Winning by Favour, now The Outsider Penalty. The question is simple. When the cheapest bid comes from a firm the buyer has never contracted with, is it treated like the cheapest bid from a firm the buyer already knows? We compare contests that an outsider won on price by a hair with contests an incumbent won by a hair, so the two sides are alike except for who is cheapest. Under the wartime rules, Resolution 1178, that is 125,817 contests. A narrowly cheapest incumbent is disqualified 14.6 percent of the time; a narrowly cheapest outsider 35.1 percent. That is a gap of 20.4 percentage points, confidence interval 18.9 to 21.6, and it stays between 16.9 and 21.8 even allowing for bidders sorting around the cutoff in the cleanest period. When the outsider is thrown out, the runner-up, usually the incumbent, gets the contract at a higher price: runner-up awards rise from 6.4 to 24.1 percent. And it replicates: we wrote down a prediction before parsing any 2026 tender, and January to September 2026 gives 18.7 points. One caveat: before 1178, incumbents won 72 percent of photo finishes in open tenders, which is itself a warning sign, so the pre-war estimates are bounds, not point estimates.

## Slide 5. Buyer side: local buyers steer more money to one supplier

[Peter] HHI measures how concentrated a buyer's spending is among its suppliers: the higher it is, the more of the money goes to a few firms. Where does it happen? Both studies point local. In my data, city councils and municipal departments show 3.4 times the excess concentration of central ministries, which face more media scrutiny. Mark's data points the same way. Zhytomyr is a region west of Kyiv. It is worth showing because it accounts for 15.4 percent of the lots contested by commonly owned bidders, against 3.6 percent of all lots. That pattern warrants a closer look; it does not show that there is more corruption there, or that the war caused it. In wartime, linked bidders also concentrate in army clothing and food, and sanctioned firms keep winning in defense. One limit: secret wartime defense purchases are not published. Mark will show the second finding.

## Slide 6. Staged competition: rivals with a shared owner

The second finding is on the bidders' side: some competition is staged. We linked firms that keep bidding against each other to the company register and to AMCU's bid-rigging decisions. When two such rivals share a registered owner, AMCU later named both firms 8.4 times as often: 10.1 against 1.2 percent. There are 188 such pairs, and each is a concrete case an investigator can open. It is rare, and mostly before the invasion, but it is cheap to check on every tender. The detail, including shared phones and emails, is in the backup.

## Slide 7. What we modeled, and how well it worked

To check this at scale, we built three models, each tested on data it never saw. The first reads DASU's audit text and assigns violation codes: AUC 0.987. It finds 86 percent of violations, 82 percent of its codes are right, and it raises a false alarm 1.6 percent of the time, F1 0.838. It has given a code to 9,726 of the 10,736 audits that had none. The second predicts who wins a lot: 0.841 for the full model, which uses final bidding information, such as whether a bid ended up the lowest and how many firms bid. Price position alone gives 0.795. Because it uses information known only after bidding, it explains awards; it is not the newer pre-bid pricing model. Price decides most awards, but familiarity counts: the cheapest newcomer still loses about one time in three, a familiar firm only 5 to 7 percent. The third forecasts who AMCU sanctions next: 0.752. Of the top 10 percent it flags, 48.5 percent were later sanctioned, against 17.6 percent overall, 2.8 times better than random. It mostly tracks firm size, so it is a triage tool, not a detector. The detailed breakdowns are in the backup.

## Slide 8. Who would pay for this, and why

Our professor asked what this is worth in practice. Here is who would use each check, and the evidence behind it. For lenders and guarantors, a counterparty check: in a back-test on 2023 and 2024, 57 percent of the companies in our top-10 percent risk band lost 80 percent or more of their public-contract revenue the next year, against 25 percent of all companies. For bidders, bid or no bid: when the buyer had never awarded the firm a contract, its cheapest bid still lost a third of the time, against 15 percent for a firm the buyer knew. For investors, a due-diligence report: after a public AMCU bid-rigging decision, 55 percent of companies saw their public revenue collapse the next year, against 29. For insurers, the legal risk the revenue data does not show: when rival bidders share an owner, both were later sanctioned by AMCU 8.4 times as often. These are signals from historical data, not measured savings: no customer has used the checks yet, and a pilot would measure that. Every check is about a company, and a reason to look, not proof. To close: what does this tell us about corruption?

## Slide 9. What does this tell us about corruption in Ukrainian procurement?

What does this tell us about corruption in Ukrainian procurement? Two things to remember. In close wartime contests, where two bids were nearly tied on price, the narrowly cheapest outsider was disqualified 35.1 percent of the time, against 14.6 percent for an incumbent. And shared ownership among competing bidders gives investigators another concrete reason to examine a tender. Linking Prozorro to ownership and enforcement records turns these patterns into named cases. Together, these findings identify where to look. They cannot estimate the nationwide prevalence of corruption: that would need evidence these records do not contain, and secret wartime defense purchases are not published at all. Thank you; we are happy to take questions.

---

© 2026 Mark Crisci for the bidder-side analyses, methods and tools. Study A is Peter's work.