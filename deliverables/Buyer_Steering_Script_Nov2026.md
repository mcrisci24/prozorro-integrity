# Who steers public money, and how: presentation script

Mark Crisci and Peter · 17 November 2026 · goes with `Buyer_Steering_Joint_Nov2026.pptx`

About 1,733 words, roughly 13 minutes at a steady pace with pauses, before questions. Each section is one slide; read it as written. The same text is in the slide notes. Sections marked [Peter] are his to say; the rest are Mark's.

Peter's figures are as he reported them. Where we checked them in the warehouse, the slide says so. The rebuild of Peter's favoured list (slides 3 and 5) is a first pass made on 17 November and has not been double-checked.

---

## Slide 1. Who steers public money, and how

Good afternoon. Peter and I are presenting two studies of Ukraine's public procurement system, Prozorro, from opposite sides. Peter looks at buyers: who gets their money. I look at bidders: who bids against whom, and whether they are really rivals. One rule for the whole talk: every flag is a reason to look closer, never proof that anyone did anything wrong.

## Slide 2. The Buyer 

[Peter] Thanks, Mark. My study, Study A, looks at buyers: does a public body send far more of its money to one supplier than neighboring buyers in the same sector do? I use every award, including direct awards, 27.75 million of them. I compare each buyer with its regional peers, adjust for how much it buys, and call a vendor favored when it takes at least five times its peer market share. Mark works from the other side: competitive lots with bids, the company register, and the phones and emails in the bids. Along the bottom are my numbers for the whole market: the median buyer's HHI is 2,067, and 39.5 percent of buyer-years are above the 2,500 antitrust line. But concentration alone is not a red flag, and Mark's data agrees: 279 of the 290 buyers where he finds a favored supplier are not concentrated at all. So we both test against an expectation.

## Slide 3. How do buyers steer?

[Peter] I tested three ways a buyer could steer money to a favored vendor. A2, rejecting a cheaper rival: favored firms gain from it less often, 10.35 against 12.24 percent, so I rejected that channel. A5, direct awards: favored vendors get 1.48 times as many large contracts without a tender. Mark rebuilt my list and got the same gap, but most of it is between buyers: within the same buyer it falls to 1.22, and it reverses if utilities are included, so I want to test it within buyers next. A3, a losing rival that shares an owner with the winner: 1.73 times. It holds, but it is rare and mostly before the invasion. We plan to re-run all three together on my list. Mark will show what the audit data adds on the first one.

## Slide 4. Bid evaluation bends towards the favorite

This is the main thing we add to Peter's result. Bid evaluation can help a favorite in two ways: reject a cheaper rival, or accept the favorite's own bid when it should have been rejected. Peter found no sign of the first. But on tenders won by a favored supplier, DASU found that the winning bid should have been rejected in 54.6 percent of its audits, against 37.7 percent for other suppliers at the same buyers. That gap holds within procedure type and period. Unlawful rejection of rivals shows no gap. So Peter's result and Mark's DASU result fit together: the evaluation is bent, by leniency toward the favorite, not harshness toward rivals.

## Slide 5. Staged competition: rivals with a shared owner

Here the two studies agree most strongly. Pairs of firms that keep bidding against each other share a registered owner 24 times as often as random pairs, and 60 percent of their shared lots have only the two of them. When a pair shares an owner, AMCU has ruled against both firms 8.4 times as often; for a shared phone or email, 20.4 against 1.1 percent. Peter's A3 finds the same thing from the buyer's side: a favored winner's losing rival shares an owner 1.73 times as often. It is rare, but it is strongly tied to enforcement, and it is cheap to check on every tender.

## Slide 6. Where: local buyers, Zhytomyr, army supply

[Peter] Where does it happen? Both studies point local. In my data, city councils and municipal departments show 3.4 times the excess concentration of central ministries, which face more media scrutiny. Mark's data points the same way: lots contested by commonly owned pairs are 4.3 times over-represented in Zhytomyr region, in wartime linked bidders concentrate in army clothing and food, and sanctioned firms keep winning in defense 2.6 times as often. One limit for both of us: secret wartime defense purchases are not published, so none of this covers them. Mark checked my two case studies in the warehouse, and he'll take you through them.

## Slide 7. Case A is Marhanets, driven by one contract

Peter's Case A has the right code and the wrong city: 02142359 is the education department of Marhanets, not Mykolaiv. His headline holds: about 84 percent of its money went without a competitive tender. But more than half of everything it spent comes from one direct contract, 233 million hryvnia in December 2023, to repair a lyceum. The same construction firm got 190 million more in emergency contracts from the town's water utility that year, and nothing since. DASU audited the lyceum contract and found a pricing violation, since corrected. Wartime rules allowed emergency works to be bought directly, so this is a lead for an auditor, not a finding.

## Slide 8. Case B: one linked pair, about 24x, not 100x

Case B is Oliivka, a village council near Zhytomyr. Peter reports that 5.77 percent of its two-bidder contests had linked rivals, about 100 times normal. We tested twelve versions of that definition and none reproduces it. The signal is one pair of firms that share a signatory: they met on 7 of the council's 90 contested lots, about 24 times the national rate. They also bid together at 17 buyers, 16 in Zhytomyr region, so it is a pair to look at across the region. And the council is not 100 percent open tenders: 92 percent of its procedures were direct or negotiated.

## Slide 9. Every model we used, by family

Now the models. Here is every one by family, and each was tested against something simpler or more complex. On the left, reading text: a classifier for DASU's codes, a correction for its errors, topic modelling and clustering, name extraction, and an LLM benchmark. In the middle, prediction: logistic regression, a random forest, gradient boosting and neural networks, which all land within about 0.01 of each other. On the right, tools with no fitted model: statistical tests, network clusters and calibrated rules, where every flag can be explained in one sentence.

## Slide 10. Reading DASU's audits: the strongest model

The strongest model reads DASU's audits. 10,736 audit conclusions had no usable violation code, so I trained one logistic regression per code on the text, using audits before October 2023, and tested it on 2,038 later ones. ROC AUC is 0.987, precision 82 percent, recall 86 percent, F1 0.838, and the false positive rate is 1.6 percent: 2,461 codes right, 538 wrong, 414 missed. 93 percent of audits get at least one code right, and the dashboard version now codes the backlog.

## Slide 11. What the text model revealed

What the text showed. DASU stopped coding in late 2024, so the model reads the findings instead. Corrected for its errors, the mix really changed, from document defects toward disclosure failures: 32.6 percent of findings, against 23 percent if you count raw. And topic modelling found 546 findings about the EU's 2024 Ukraine Facility that no code on the 2018 list can hold.

## Slide 12. Names in the text, and is an LLM worth it?

Two more text tools. Rule-based extraction finds that 68 percent of conclusions name a company and 22 percent a person, so the useful path is from the finding to the company and its owners. And is an LLM worth paying for? On the same 60 held-out audits it scored 0.857 micro F1 against 0.878 for our model, and lower on rare codes too. So we did not pay for 10,736 API calls.

## Slide 13. Who wins a lot: price first, then familiarity

Who wins a lot? Trained before the invasion and tested on 817,000 wartime bids, the model reaches an AUC of 0.841, with precision and recall both 73 percent. Price alone gets 0.795, so price decides most awards. But familiarity counts: the cheapest newcomer loses about one time in three, the cheapest familiar firm only 5 to 7 percent. And sanctions work: inside a sanction window a firm's cheapest bid wins 47 percent of the time, against 75 percent for others.

## Slide 14. Who AMCU sanctions next: the label is the limit

Which firms will AMCU sanction next? On 3,956 held-out firms the model scores 0.752. If AMCU took the top 10 percent, 396 firms, 192 would be firms it later sanctioned: precision 48.5 percent against a base rate of 17.6, 2.8 times better than chance, with a false positive rate of 6 percent. The chart is the honest part. Seven learners, including random forests, boosting and neural networks, all land between 0.66 and 0.76, and firm size alone gets 0.758. AMCU mostly investigates big firms, so the label limits any model, not the algorithm.

## Slide 15. Two models that failed, and the rules that replaced them

Two models failed, and I report them. A score for how unusual a company is did worse than firm size alone, so I replaced it with a simple flag for any shared owner, phone or email: it finds a third of later-sanctioned firms at twice the base rate. And a detector of surprise awards scored 0.467, no better than chance. What works is a plain rule, the cheapest bid lost: it catches 99 percent of DASU's unlawful-rejection findings, but flags about half of the audited lots, so it is a review queue, not a score.

## Slide 16. Clustering: finding structure without labels

Clustering, where there is no label. For DASU's texts I compared k-means and NMF by whether two halves of the data agree: k-means with 10 groups is best, at 0.794, and the structure is soft. For the network of firms that share an owner, 172 of 179 clusters are a single pair, so these are pairs, not rings. And 38 pairs always filed bids within ten minutes of each other, but none has both firms sanctioned, so timing was dropped.

## Slide 17. Tests and rules: a tie beats size

Last, the tests and rules. The favoritism test flags suppliers that win far more than their record elsewhere predicts; on those, DASU found the bid should have been rejected 54.6 percent of the time, 1.4 times the base rate. For pairs of bidders, the size of the dot alone gives at most 1.7 times. A tie is what matters: ten or more shared lots plus a shared owner, phone or email gives 10.3 times. Recall is low by design, because careful actors use nominees, so these rules say where to look first.

## Slide 18. What we would tell AMCU and DASU

Four things we would tell AMCU and DASU. Check the bidders before the award: shared owners, phones and emails between rivals are cheap to check, and the Tender X-ray does it. Review direct awards against peers, but compare a buyer with itself and leave the utilities out. When auditing, ask whether the winning bid met the rules, not only whether rivals were rejected. And treat every flag as a reason to look, never as proof. Peter and I came from opposite sides and agree on where to look. Thank you. We're happy to take questions.

---

© 2026 Mark Crisci for the bidder-side analyses, methods and tools. Study A is Peter's work.