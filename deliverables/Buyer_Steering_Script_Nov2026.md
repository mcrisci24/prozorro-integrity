# Who steers public money, and how: presentation script

Mark Crisci and Peter · 17 November 2026 · goes with `Buyer_Steering_Joint_Nov2026.pptx`

About 961 words, roughly 7 minutes at a steady pace with pauses, before questions. Each section is one slide; read it as written. The same text is in the slide notes. Sections marked [Peter] are his to say; the rest are Mark's.

Peter's figures are as he reported them. Where we checked them in the warehouse, the slide says so. The rebuild of Peter's favoured list (slides 3 and 5) is a first pass made on 17 November and has not been double-checked.

---

## Slide 1. Who steers public money, and how

[Peter] Good afternoon. Mark and I are presenting two studies of Ukraine's public procurement system, Prozorro, from opposite sides. I look at buyers: who gets their money. Mark looks at bidders: who bids against whom, and whether they are really rivals. One rule for the whole talk: every flag is a reason to look closer, never proof that anyone did anything wrong.

## Slide 2. Where the data comes from

Before my results, where the data comes from. Everything starts with Prozorro, Ukraine's public procurement platform: about 28.7 million tender events, published openly. Peter works from every award; I work from every bid on competitive lots. Everything else joins to it by company code or tender ID. The company register tells us who owns and runs each firm, and the phones and emails in bids show which rivals share contacts. AMCU's bid-rigging decisions and DASU's audit findings are the outcomes we check against. And the anti-corruption and court registers name convicted people.

## Slide 3. What is HHI? Why procurement looks concentrated

[Peter] First, what we measure. The Herfindahl-Hirschman Index adds up each supplier's squared market share. A hundred equal firms gives 100, one vendor gives 10,000, and 2,500 is the line US antitrust agencies use for a highly concentrated market. Across 27.75 million awards, the median buyer sits at 2,067, just under that line. 39.5 percent of buyer-years are above it, and the median buyer gives 35 percent of its money to one firm. So procurement is naturally concentrated, and concentration alone can't be the red flag: a hospital buys gas from the only pipeline, and a small school buys four times a year.

## Slide 4. How we isolate real favoritism

[Peter] So how do I separate real favoritism from natural concentration? The null hypothesis is that a buyer spreads its money like the average of its regional peers in the same sector; the alternative is that it channels money to one vendor far beyond that. Step one sets the peer baseline. Step two adjusts for volume, because a buyer that purchases a few times a year looks concentrated by chance. What is left is the excess favoritism gap. It persists: odd and even months correlate at 0.48. A vendor counts as favored at five times its peer market share, with a false-discovery control.

## Slide 5. How buyers steer money to a favorite

[Peter] Then I compare favored vendors with ordinary winners on three ways of steering. Disqualifying a cheaper rival: favored firms gain from it less often, so I rejected it. Direct awards: favored vendors get 1.48 times as many large contracts without a tender, though Mark's rebuild shows most of that gap is between buyers. And a staged rival that shares an owner with the winner: 1.73 times, rare but real.

## Slide 6. Where: local buyers, Zhytomyr, army supply

[Peter] Where does it happen? Both studies point local. In my data, city councils and municipal departments show 3.4 times the excess concentration of central ministries, which face more media scrutiny. Mark's data points the same way: Zhytomyr region, army clothing and food, and defense. One limit for both of us: secret wartime defense purchases are not published. Two cases show what this looks like.

## Slide 7. Two cases worth an audit

[Peter] Two cases. Case A is the education department of Marhanets; my report called it Mykolaiv, and Mark's check corrected the city. About 85 percent of its money went without a competitive tender, and one direct contract, 233 million hryvnia in December 2023 to repair a lyceum, is more than half of everything it spent. The same firm got 190 million more in emergency contracts from the town's water utility that year. Case B is Oliivka, a village council near Zhytomyr. One pair of firms that share a signatory met on 7 of its 90 contested lots, about 24 times the national rate; I had reported about 100 times. The same pair bid together at 17 buyers, 16 in Zhytomyr region. Both are leads for an auditor, not findings. Mark will take it from here.

## Slide 8. Staged competition: rivals with a shared owner

Here the two studies agree most strongly. Pairs of firms that keep bidding against each other share a registered owner 24 times as often as random pairs, and 60 percent of their shared lots have only the two of them. When a pair shares an owner, AMCU has ruled against both firms 8.4 times as often; for a shared phone or email, 20.4 against 1.1 percent. Peter's A3 finds the same thing from the buyer's side: a favored winner's losing rival shares an owner 1.73 times as often. It is rare, but it is strongly tied to enforcement, and it is cheap to check on every tender.

## Slide 9. What we modelled, and how well it worked

Now the models, each tested on data it never saw. ROC AUC: 0.5 is a coin flip, 1 is perfect. The strongest reads DASU's audit text: AUC 0.987 and F1 0.838, finding 86 percent of violations with a 1.6 percent false positive rate. The winner model shows price decides most awards, 0.841. Forecasting who AMCU sanctions next reaches 0.752: of the top 10 percent, 192 of 396 firms were later sanctioned, 48.5 percent against 17.6. But a random forest, gradient boosting and neural networks all land within 0.01 of each other, and firm size alone gets 0.758, so the label is the limit, not the algorithm. Two ideas failed, a company score and a surprise-award detector, and simple rules replaced them. Clustering and the details are in the appendix.

## Slide 10. What we would tell AMCU and DASU

Four things we would tell AMCU and DASU. Check the bidders before the award: shared owners, phones and emails between rivals are cheap to check, and the Tender X-ray does it. Review direct awards against peers, but compare a buyer with itself and leave the utilities out. When auditing, ask whether the winning bid met the rules, not only whether rivals were rejected. And treat every flag as a reason to look, never as proof. Peter and I came from opposite sides and agree on where to look. Thank you. We're happy to take questions.

---

© 2026 Mark Crisci for the bidder-side analyses, methods and tools. Study A is Peter's work.