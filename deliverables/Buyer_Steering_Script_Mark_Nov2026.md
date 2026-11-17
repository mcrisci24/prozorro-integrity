# Mark's parts: presentation script

17 November 2026 · goes with `Buyer_Steering_Joint_Nov2026.pptx`

Slides 4, 5, 9, 10, 11, 12: about 621 words, roughly 5 minutes. Peter takes the others. Where you take over from him, the cue is his last line.

---

## Slide 4. Bid evaluation bends towards the favorite

*Cue: Peter ends slide 3 with "Mark will show what the audit data adds on the first one."*

This is the main thing we add to Peter's result. Bid evaluation can help a favorite in two ways: reject a cheaper rival, or accept the favorite's own bid when it should have been rejected. Peter found no sign of the first. But on tenders won by a favored supplier, DASU found that the winning bid should have been rejected in 54.6 percent of its audits, against 37.7 percent for other suppliers at the same buyers. That gap holds within procedure type and period. Unlawful rejection of rivals shows no gap. So Peter's result and Mark's DASU result fit together: the evaluation is bent, by leniency toward the favorite, not harshness toward rivals.

## Slide 5. Staged competition: rivals with a shared owner

Here the two studies agree most strongly. Pairs of firms that keep bidding against each other share a registered owner 24 times as often as random pairs, and 60 percent of their shared lots have only the two of them. When a pair shares an owner, AMCU has ruled against both firms 8.4 times as often; for a shared phone or email, 20.4 against 1.1 percent. Peter's A3 finds the same thing from the buyer's side: a favored winner's losing rival shares an owner 1.73 times as often. It is rare, but it is strongly tied to enforcement, and it is cheap to check on every tender.

## Slide 9. Every model we used, by family

*Cue: Peter ends slide 8 with "Mark will take you through the models."*

Now the models. Here is every one by family, and each was tested against something simpler or more complex. On the left, reading text: a classifier for DASU's codes, a correction for its errors, topic modelling and clustering, name extraction, and an LLM benchmark, which was no better than our model. In the middle, prediction: logistic regression, a random forest, gradient boosting and neural networks, which all land within about 0.01 of each other. The winner model shows price decides most awards, AUC 0.841. On the right, tools with no fitted model: statistical tests, network clusters and calibrated rules, where every flag can be explained in one sentence. Two models failed, a company score and a surprise-award detector, and simple rules replaced them. The detail is in the appendix for questions.

## Slide 10. Reading DASU's audits: the strongest model

The strongest model reads DASU's audits. 10,736 audit conclusions had no usable violation code, so I trained one logistic regression per code on the text, using audits before October 2023, and tested it on 2,038 later ones. ROC AUC is 0.987, precision 82 percent, recall 86 percent, F1 0.838, and the false positive rate is 1.6 percent: 2,461 codes right, 538 wrong, 414 missed. 93 percent of audits get at least one code right, and the dashboard version now codes the backlog.

## Slide 11. Who AMCU sanctions next: the label is the limit

Which firms will AMCU sanction next? On 3,956 held-out firms the model scores 0.752. If AMCU took the top 10 percent, 396 firms, 192 would be firms it later sanctioned: precision 48.5 percent against a base rate of 17.6, 2.8 times better than chance, with a false positive rate of 6 percent. The chart is the honest part. Seven learners, including random forests, boosting and neural networks, all land between 0.66 and 0.76, and firm size alone gets 0.758. AMCU mostly investigates big firms, so the label limits any model, not the algorithm.

## Slide 12. What we would tell AMCU and DASU

Four things we would tell AMCU and DASU. Check the bidders before the award: shared owners, phones and emails between rivals are cheap to check, and the Tender X-ray does it. Review direct awards against peers, but compare a buyer with itself and leave the utilities out. When auditing, ask whether the winning bid met the rules, not only whether rivals were rejected. And treat every flag as a reason to look, never as proof. Peter and I came from opposite sides and agree on where to look. Thank you. We're happy to take questions.
