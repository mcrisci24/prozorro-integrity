# Who steers public money, and how: presentation script

Mark Crisci and Peter · 17 November 2026 · goes with `Buyer_Steering_Joint_Nov2026.pptx`

About 702 words, roughly 5 minutes at a steady pace with pauses, before questions. Each section is one slide; read it as written. The same text is in the slide notes. Sections marked [Peter] are his to say; the rest are Mark's.

Peter's figures are as he reported them. Where we checked them in the warehouse, the slide says so. The rebuild of Peter's favoured list (slides 3 and 5) is a first pass made on 17 November and has not been double-checked.

---

## Slide 1. Who steers public money, and how

[Peter] Good afternoon. Mark and I are presenting two studies of Ukraine's public procurement system, Prozorro, from opposite sides. I look at buyers: who gets their money. Mark looks at bidders: who bids against whom, and whether they are really rivals. One rule for the whole talk: every flag is a reason to look closer, never proof that anyone did anything wrong.

## Slide 2. How buyers steer money to a favorite

[Peter] My study asks whether a buyer sends far more money to one supplier than its regional peers do. Concentration alone isn't the signal: a hospital buys gas from the only pipeline. So I call a vendor favored when it takes at least five times its peer market share, and compare favored vendors with ordinary winners on three ways of steering. Disqualifying a cheaper rival: favored firms gain from it less often, so I rejected it. Direct awards: favored vendors get 1.48 times as many large contracts without a tender, though Mark's rebuild shows most of that gap is between buyers. And a staged rival that shares an owner with the winner: 1.73 times, rare but real.

## Slide 3. Where: local buyers, Zhytomyr, army supply

[Peter] Where does it happen? Both studies point local. In my data, city councils and municipal departments show 3.4 times the excess concentration of central ministries, which face more media scrutiny. Mark's data points the same way: Zhytomyr region, army clothing and food, and defense. One limit for both of us: secret wartime defense purchases are not published. My two case studies, with the figures Mark checked, are in the appendix. Mark will show what the audit data adds.

## Slide 4. Bid evaluation bends towards the favorite

This is the main thing we add to Peter's result. Bid evaluation can help a favorite in two ways: reject a cheaper rival, or accept the favorite's own bid when it should have been rejected. Peter found no sign of the first. But on tenders won by a favored supplier, DASU found that the winning bid should have been rejected in 54.6 percent of its audits, against 37.7 percent for other suppliers at the same buyers. That gap holds within procedure type and period. Unlawful rejection of rivals shows no gap. So Peter's result and Mark's DASU result fit together: the evaluation is bent, by leniency toward the favorite, not harshness toward rivals.

## Slide 5. Staged competition: rivals with a shared owner

Here the two studies agree most strongly. Pairs of firms that keep bidding against each other share a registered owner 24 times as often as random pairs, and 60 percent of their shared lots have only the two of them. When a pair shares an owner, AMCU has ruled against both firms 8.4 times as often; for a shared phone or email, 20.4 against 1.1 percent. Peter's A3 finds the same thing from the buyer's side: a favored winner's losing rival shares an owner 1.73 times as often. It is rare, but it is strongly tied to enforcement, and it is cheap to check on every tender.

## Slide 6. What we modelled, and how well it worked

Now the models, each tested on data it never saw. ROC AUC: 0.5 is a coin flip, 1 is perfect. The strongest reads DASU's audit text: AUC 0.987 and F1 0.838, finding 86 percent of violations with a 1.6 percent false positive rate. The winner model shows price decides most awards, 0.841. Forecasting who AMCU sanctions next reaches 0.752: of the top 10 percent, 192 of 396 firms were later sanctioned, 48.5 percent against 17.6. But a random forest, gradient boosting and neural networks all land within 0.01 of each other, and firm size alone gets 0.758, so the label is the limit, not the algorithm. Two ideas failed, a company score and a surprise-award detector, and simple rules replaced them. Clustering and the details are in the appendix.

## Slide 7. What we would tell AMCU and DASU

Four things we would tell AMCU and DASU. Check the bidders before the award: shared owners, phones and emails between rivals are cheap to check, and the Tender X-ray does it. Review direct awards against peers, but compare a buyer with itself and leave the utilities out. When auditing, ask whether the winning bid met the rules, not only whether rivals were rejected. And treat every flag as a reason to look, never as proof. Peter and I came from opposite sides and agree on where to look. Thank you. We're happy to take questions.

---

© 2026 Mark Crisci for the bidder-side analyses, methods and tools. Study A is Peter's work.