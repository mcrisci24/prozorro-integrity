# Who steers public money, and how: presentation script

Mark Crisci and Peter · goes with `Prozorro_Final_Presentation.pptx`

About 1,425 words, roughly 11 minutes at a steady pace with pauses, before questions. Each section is one slide; read it as written. The same text is in the slide notes. Sections marked [Peter] or [Matt] are theirs to say; the rest are Mark's.

Peter's figures are as he reported them. Where we checked them in the warehouse, the slide says so. The rebuild of Peter's favoured list (slides 3 and 5) is a first pass made on 17 November and has not been double-checked.

---

## Slide 1. Who steers public money, and how

[Peter] Good afternoon. Mark, Matt and I studied Ukraine's public procurement system, Prozorro, where every public purchase is published. We asked one question: is it as competitive as it looks? One rule for the whole talk: every flag is a reason to look closer, never proof that anyone did anything wrong.

## Slide 2. What we found, in one slide

[Peter] Here is the whole talk in one slide. First, the system: price usually decides. If you know who bid lowest, you can predict the winner well, so most of Prozorro works like an auction. Second, buyers favor firms they know: when a firm the buyer has never used narrowly has the cheapest bid, it is disqualified 2.4 times as often as a familiar firm. Third, some competition is staged: rival bidders that secretly share an owner are the ones AMCU later sanctions, both firms 8.4 times as often. Everything after this is the evidence for those points, and the last slide shows who would pay for it, and why. Mark will start with the data.

## Slide 3. Where the data comes from

Everything starts with Prozorro, Ukraine's public procurement platform, where every tender, bid and award is published: about 28.7 million events. On its own, Prozorro tells us who bid and who won. The other sources answer two more questions. Who is behind each firm? The company register lists owners and directors, and the phone numbers and emails firms type into their bids show which 'rivals' share contacts. And who later got caught? AMCU's rulings on bid rigging, DASU's audit findings, and court records of corruption convictions. Linking all of these by company code is what lets us test whether competition is real. Matt will show the first finding.

## Slide 4. The Outsider Penalty: same price, different treatment

[Matt] Our first finding, and a causal one: the paper formerly called Winning by Favour, now The Outsider Penalty. The question is simple. When the cheapest bid comes from a firm the buyer has never contracted with, is it treated like the cheapest bid from a firm the buyer already knows? We compare contests that an outsider won on price by a hair with contests an incumbent won by a hair, so the two sides are alike except for who is cheapest. Under the wartime rules, Resolution 1178, that is 125,817 contests. A narrowly cheapest incumbent is disqualified 14.6 percent of the time; a narrowly cheapest outsider 35.1 percent. That is a gap of 20.4 percentage points, confidence interval 18.9 to 21.6, and it stays between 16.9 and 21.8 even allowing for bidders sorting around the cutoff in the cleanest period. When the outsider is thrown out, the runner-up, usually the incumbent, gets the contract at a higher price: runner-up awards rise from 6.4 to 24.1 percent. And it replicates: we wrote down a prediction before parsing any 2026 tender, and January to September 2026 gives 18.7 points. One caveat: before 1178, incumbents won 72 percent of photo finishes in open tenders, which is itself a warning sign, so the pre-war estimates are bounds, not point estimates.

## Slide 5. What is HHI? Why procurement looks concentrated

[Peter] Now the buyer's side of the first finding. To see whether a buyer favors some firms, we measure how concentrated its spending is, with the Herfindahl-Hirschman Index, or HHI. You take each supplier's share of the buyer's money, square it, and add them up. If a buyer gives 50 percent to one firm, 30 to another and 20 to a third, that is 2,500 plus 900 plus 400: 3,800. A hundred equal suppliers gives 100, one supplier gives 10,000, and 2,500 is the line US antitrust agencies use for a highly concentrated market. The median buyer sits at 2,067, and 39.5 percent of buyer-years are above 2,500. But concentration alone is not a red flag: a hospital buys gas from the only pipeline. So I compare each buyer with neighboring buyers in the same sector, and call a supplier favored when it gets at least five times its normal share.

## Slide 6. How buyers steer money to a favorite

[Peter] Then I compare favored vendors with ordinary winners on three ways of steering. Disqualifying a cheaper rival: favored firms gain from it less often, so I rejected it. That fits Matt's result: disqualification hits unknown firms in general, not the rivals of one favorite. Direct awards: favored vendors get 1.48 times as many large contracts without a tender, though Mark's rebuild shows most of that gap is between buyers. And a staged rival that shares an owner with the winner: 1.73 times, rare but real.

## Slide 7. Where: local buyers, Zhytomyr, army supply

[Peter] Where does it happen? Both studies point local. In my data, city councils and municipal departments show 3.4 times the excess concentration of central ministries, which face more media scrutiny. Mark's data points the same way. Zhytomyr is a region just west of Kyiv, on the Belarus border. We did not choose it; it stood out in the data: it has 15.4 percent of the lots contested by commonly owned pairs, against 3.6 percent of all lots. In wartime, linked bidders also concentrate in army clothing and food, and sanctioned firms keep winning in defense. One limit: secret wartime defense purchases are not published. Mark will show the second finding.

## Slide 8. Staged competition: rivals with a shared owner

The second finding: some competition is staged. Pairs of firms that keep bidding against each other share a registered owner 24 times as often as random pairs, and 60 percent of their shared lots have only the two of them. When a pair shares an owner, AMCU has ruled against both firms 8.4 times as often; for a shared phone or email, 20.4 against 1.1 percent. That’s the bidders’ side, and AMCU is the agency that judges bidders. Favoritism is the buyer’s side, and it shows up in DASU’s audits instead: the winning bid should have been rejected in 54.6 against 37.7 percent of them, with no link to AMCU at all. The buyer-side study finds the same staged rivals from its end: a favored winner’s losing rival shares an owner 1.73 times as often. It is rare, but it is strongly tied to enforcement, and it is cheap to check on every tender.

## Slide 9. What we modeled, and how well it worked

To check this at scale, we built three models, each tested on data it never saw. The first reads DASU's audit text and assigns violation codes: AUC 0.987. It finds 86 percent of violations, 82 percent of its codes are right, and it raises a false alarm 1.6 percent of the time, F1 0.838. It has given a code to 9,726 of the 10,736 audits that had none. The second predicts who wins a lot: 0.841. Price decides most awards, but familiarity counts: the cheapest newcomer still loses about one time in three, a familiar firm only 5 to 7 percent. The third forecasts who AMCU sanctions next: 0.752. Of the top 10 percent it flags, 48.5 percent were later sanctioned, against 17.6 percent overall, 2.8 times better than random. It mostly tracks firm size, so it is a triage tool, not a detector.

NLP is how it reads the input. The model works on the written text of DASU’s audit conclusions. That text is turned into numbers using word counts weighted by how distinctive each word is (TF-IDF). It counts single words, word pairs, and 3–5 letter fragments, the fragments so that Ukrainian word endings don’t need special handling.
Logistic regression is how it decides. Those numbers go into a logistic regression, one per violation code. Each one outputs a yes or no for whether that code applies, which is why one audit can get several codes.

## Slide 10. Who would pay for this, and why

Our professor asked what this is worth in practice. Here is who would use each check, and the evidence behind it. For lenders and guarantors, a counterparty check: in a back-test on 2023 and 2024, 57 percent of the companies in our top-10 percent risk band lost 80 percent or more of their public-contract revenue the next year, against 25 percent of all companies. For bidders, bid or no bid: when the buyer had never awarded the firm a contract, its cheapest bid still lost a third of the time, against 15 percent for a firm the buyer knew. For investors, a due-diligence report: after a public AMCU bid-rigging decision, 55 percent of companies saw their public revenue collapse the next year, against 29. For insurers, the legal risk the revenue data does not show: when rival bidders share an owner, both were later sanctioned by AMCU 8.4 times as often. These are signals from historical data, not measured savings: no customer has used the checks yet, and a pilot would measure that. Every check is about a company, and a reason to look, not proof. Thank you; we are happy to take questions.

---

© 2026 Mark Crisci for the bidder-side analyses, methods and tools. Study A is Peter's work.