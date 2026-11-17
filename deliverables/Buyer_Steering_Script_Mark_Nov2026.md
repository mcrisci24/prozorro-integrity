# Mark's parts: presentation script

17 November 2026 · goes with `Buyer_Steering_Joint_Nov2026.pptx`

Slides 6, 7, 8, 9: about 444 words, roughly 3 minutes. Peter takes the others. Where you take over from him, the cue is his last line.

---

## Slide 6. Bid evaluation bends towards the favorite

*Cue: Peter ends slide 5 with "Mark will show what the audit data adds."*

This is the main thing we add to Peter's result. Bid evaluation can help a favorite in two ways: reject a cheaper rival, or accept the favorite's own bid when it should have been rejected. Peter found no sign of the first. But on tenders won by a favored supplier, DASU found that the winning bid should have been rejected in 54.6 percent of its audits, against 37.7 percent for other suppliers at the same buyers. That gap holds within procedure type and period. Unlawful rejection of rivals shows no gap. So Peter's result and Mark's DASU result fit together: the evaluation is bent, by leniency toward the favorite, not harshness toward rivals.

## Slide 7. Staged competition: rivals with a shared owner

Here the two studies agree most strongly. Pairs of firms that keep bidding against each other share a registered owner 24 times as often as random pairs, and 60 percent of their shared lots have only the two of them. When a pair shares an owner, AMCU has ruled against both firms 8.4 times as often; for a shared phone or email, 20.4 against 1.1 percent. Peter's A3 finds the same thing from the buyer's side: a favored winner's losing rival shares an owner 1.73 times as often. It is rare, but it is strongly tied to enforcement, and it is cheap to check on every tender.

## Slide 8. What we modelled, and how well it worked

Now the models, each tested on data it never saw. ROC AUC: 0.5 is a coin flip, 1 is perfect. The strongest reads DASU's audit text: AUC 0.987 and F1 0.838, finding 86 percent of violations with a 1.6 percent false positive rate. The winner model shows price decides most awards, 0.841. Forecasting who AMCU sanctions next reaches 0.752: of the top 10 percent, 192 of 396 firms were later sanctioned, 48.5 percent against 17.6. But a random forest, gradient boosting and neural networks all land within 0.01 of each other, and firm size alone gets 0.758, so the label is the limit, not the algorithm. Two ideas failed, a company score and a surprise-award detector, and simple rules replaced them. Clustering and the details are in the appendix.

## Slide 9. What we would tell AMCU and DASU

Four things we would tell AMCU and DASU. Check the bidders before the award: shared owners, phones and emails between rivals are cheap to check, and the Tender X-ray does it. Review direct awards against peers, but compare a buyer with itself and leave the utilities out. When auditing, ask whether the winning bid met the rules, not only whether rivals were rejected. And treat every flag as a reason to look, never as proof. Peter and I came from opposite sides and agree on where to look. Thank you. We're happy to take questions.
