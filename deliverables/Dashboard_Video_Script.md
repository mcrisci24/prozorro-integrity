# Prozorro Integrity Console: video walkthrough script

Mark Crisci · recorded walkthrough of `analysis/dashboard/app.py` · numbers as on screen on 9 November 2026

## Before you record

1. Start the dashboard: `py -3.12 -m streamlit run analysis/dashboard/app.py`. Wait until the first screen shows four numbers and a map.
2. Open tab 4 (DASU codes) once before you press record and wait about a minute. The first visit trains the coding model; after that it is instant.
3. In the left sidebar, click **English**, and leave the switch **Show data in English** on. The script follows the English labels. Do this once before recording too: the first time, the names are translated (about a minute), and after that they load instantly. Names in the script are given in Ukrainian; on screen they appear in English.
4. Make the browser window wide (full screen). The map and charts need the width.
5. The numbers in this script are what the screen showed on 9 November 2026. If the nightly refresh has run since, some numbers will be higher. **Always read the number on the screen, not the number in this script.** The script marks live numbers with *(read from screen)*.
6. The video shows real names of companies, procurement officers and convicted people. That is allowed under the project rules, but if the video will go beyond the team, blur the name columns in editing.
7. Scene 7 (Registers) records a test entry in the referral log. Afterwards, delete the row that says `TEST` from `data/gold/referral_log.csv`.

8. Open and close the video with a title card: "© 2026 Mark Crisci. All rights reserved. Confidential: not for redistribution." Keep the dashboard's copyright footer visible in at least one shot.

How to read this script: lines in *[square brackets and italics]* are what you do on screen. Everything else is what you say, word for word. Approximate times are in each heading. Total: about 20 to 25 minutes.

---

## Scene 1. Opening (1 minute)

*[Screen: the first page of the dashboard, scrolled to the top. Do not click anything yet.]*

Hello everyone. In this video I will walk you through the Prozorro Integrity Console.

This is a tool we built from our research. It takes everything we found in Ukraine's public procurement data, and turns it into seven working tools. Each tool matches one of the seven recommendations we made to the Ukrainian government.

I want to say one thing clearly before we start. Every flag in this tool is a reason to look closer. It is never proof that someone is guilty. A shared owner, a shared phone number, a supplier who wins very often: each of these can have an innocent explanation. The tool tells an investigator where to look first. The investigator decides what it means.

*[Point to the small text in the sidebar under the language switch.]*

You can see that reminder here, in the sidebar, on every page.

---

## Scene 2. The top of the page (2 minutes)

*[Point to the green pulsing dot and the word LIVE in the sidebar.]*

First, where the data comes from. The green dot means the data is live. Every night, a program on my computer downloads the newest tenders from Prozorro's public website and adds them to our database. Next to the dot you can see when the data was last refreshed.

*[Point to the switch "Show data in English".]*

The data itself comes from Ukrainian registers, so it is in Ukrainian. With this switch on, people's names are written in Latin letters, the same way as in a Ukrainian passport. Names of organisations, and texts like audit conclusions, are translated automatically. Switch it off, and you see the original Ukrainian.

*[Point to "Newest tender in the data" in the sidebar.]*

This line shows the newest tender we have. Right now it says 17 April 2026 *(read from screen)*. That is because the main project database stopped updating in April. The nightly download is now catching up month by month, so this date will move forward over the next nights.

*[Point to the four boxes with large numbers.]*

These four numbers are the headline results.

*[Point to the first box.]*

The first box: 11,860 *(read from screen)*. This is the number of lots where two bidders who are connected to each other both took part. Connected means they share an owner, a phone number, or an email address. On paper they look like competitors. In reality, the same people may be behind both.

*[Point to the second box.]*

The second box is why we trust that first number. Take pairs of bidders who meet on three or more lots and give the same phone number or email. In 20.4 percent of those pairs, the competition authority, AMCU, has already found both companies guilty of bid rigging. For other pairs it is only 1.1 percent. AMCU never saw our method. So this is an independent check, and it is very strong.

*[Point to the third box.]*

The third box: 161. These are cases where one procurement officer gives one supplier at least twice as many wins as that supplier gets anywhere else.

*[Point to the fourth box.]*

The fourth box: 288. Court decisions in Ukraine hide people's names. But the national anti-corruption agency, NAZK, publishes the names of people convicted of corruption, with the court case number. We matched the two. So for 288 convictions in procurement cases, we now know who was convicted.

*[Point to the blue line chart under the four boxes. Move the mouse along the line so the hover labels appear.]*

This line shows, month by month, how many lots had connected bidders competing. If you move the mouse over it, you see the number for each month. The dotted line marks the full-scale invasion in February 2022.

---

## Scene 3. Overview: the map (3 minutes)

*[Click the tab "Overview". Scroll so the 3D map fills the screen.]*

Now the map of Ukraine.

*[Point to the columns.]*

Each column stands on one region. The taller the column, the more lots in that region had connected bidders competing.

*[Point to a red column, then to a blue one.]*

The colour tells you something different: whether a region has more of these lots than you would expect for its size. Red means more than normal. Blue means less than normal. Grey means about normal. So a big region like Kyiv can have a tall column just because it has many tenders. The colour corrects for that.

*[Hold the right mouse button and drag to rotate the map a little. Scroll the mouse wheel to zoom in on a region. Hover over one column so its label appears.]*

You can turn the map, zoom in, and point at any column to see the region and its numbers.

*[Point to the golden arcs.]*

Now the arcs. These are my favourite part. Each arc is a procurement officer who moved from one government buyer to another. The arc goes from the old buyer to the new one. We only show cases where we are sure it is the same person: the same full name and the same phone number at both places. And we only show cases where a supplier the officer used before started winning at the new buyer after the officer arrived. In other words: the supplier followed the officer.

*[Hover over one arc so its tooltip appears.]*

If you point at an arc, you see the officer and the two buyers.

*[Point to the bar chart "Regions above their weight" on the right.]*

On the right, the same regional result as a simple list. The number is how many times its normal share each region has. At the top is Mykolaiv region at 2.0 times, then Ternopil at 1.9, and Zhytomyr at 1.4 *(read from screen)*. Below the dotted line at 1.0, a region has fewer of these lots than normal.

*[Point to the heatmap "What wins: price or familiarity?"]*

And this is a question our professor asked: do buyers choose the cheapest offer, or the company they already know?

*[Point to the top-left cell, then along the top row.]*

Each row is a type of bidder. Each column is how many times that bidder has already won from the same buyer. The top row is the cheapest bidder, before the war. A cheapest newcomer, someone the buyer does not know, wins 69 percent of the time. But a cheapest bidder the buyer already knows wins 93 to 95 percent of the time.

So price matters most. But the cheapest newcomer still loses about one time in three, while the cheapest familiar company almost never loses. That is not proof of corruption. Newcomers make more paperwork mistakes. But it is a real cost to competition, and it is worth watching.

---

## Scene 4. Tool 1: Linked bidders (3 minutes)

*[Click the tab "1 Linked bidders".]*

Tool one. This is our first recommendation: start a review automatically whenever two bidders on the same lot share an owner, a phone number, or an email.

*[Point to the blue text box under the title.]*

Every tool starts with a short box like this one. It explains why the tool works. Here it repeats the check we just saw: 20.4 percent against 1.1 percent. It also explains one important rule. Some phone numbers and emails belong to tender agents or accountants who submit bids for many different companies. If a contact is used by more than five bidders, we ignore it. Otherwise every client of the same accountant would look connected.

*[Point to the slider "Window". Leave it on "last 180 days".]*

With this slider you choose the time period. Right now it shows the last 180 days of data.

*[Point to the four numbers.]*

In that time there are 1,080 lots to review *(read from screen)*. In 157 cases the two bidders share an owner. In 1,164 cases they share a phone or an email. And in 125 cases, both companies already have a decision against them from AMCU *(read from screen)*.

*[Scroll down to the chart "Clusters of linked bidders".]*

This picture shows the connections. Each small group is one cluster of companies that are linked to each other.

*[Point to the legend on the right side of the chart.]*

The colour of the line tells you the type of link. Blue means a shared owner. Orange means a shared phone number. Green means a shared email. A circle is a company. A diamond is a person or a sole trader, a ФОП. And a red ring around a shape means AMCU has already found that company guilty of bid rigging.

*[Point to a cluster where several shapes are all joined to each other.]*

Look at this one. Several bidders, all joined to each other by the same phone number. On paper these are separate competitors. In the bids, they all gave the same phone.

*[Hover over one shape so the name appears.]*

Point at any shape to see the company name and its code.

*[Scroll down to the table "Review queue".]*

And this is the review queue: one row for every pair of linked bidders on a lot. You can see the date, the buyer, the region, both bidders, the reason they are linked, and who won.

*[Point to the last column with the arrow symbol.]*

The arrow in the last column opens that tender directly on Prozorro, so an investigator can check the original documents.

*[Point to the "CSV" download button.]*

And with this button the whole list downloads as a spreadsheet.

---

## Scene 5. Tool 2: AMCU check (2 minutes)

*[Click the tab "2 AMCU check".]*

Tool two. Ukrainian law, Article 17, already says that a company found guilty of bid rigging by AMCU can be refused in tenders for three years. But to apply that rule, a buyer must know the company's full AMCU history. This tool gives it to them.

*[Point to the blue text box.]*

What we found: 221 companies found guilty by AMCU still won 1,700 lots during their own three-year window. That is a list to check, not a list of violations. A company can prove that it has "cleaned itself", and some small purchases do not apply the full rule.

*[Point to the empty text box "Bidder EDRPOU / RNOKPP codes".]*

A buyer pastes the codes of all the bidders on a tender here.

*[Point to the timeline chart.]*

When the box is empty, it shows an example: the eight companies with the most wins inside their own window.

*[Point to one red band.]*

Each red band is three years, starting from an AMCU decision against that company.

*[Point to the yellow dots inside a red band, then to a blue dot outside.]*

Each dot is a tender the company won. Yellow means it won inside its three-year window. Blue means a win outside the window.

*[Point to the red badges under the chart.]*

And these red badges show the companies that are still inside their window today, and until what date.

*[Click inside the text box and type the code 36579053. Press Enter.]*

Let me type the code of one company. This is ТОВ «Фронта».

*[Wait for the chart to update.]*

Now we see only this company: its AMCU decisions, its window, and every tender it won.

*[Delete the code from the box.]*

---

## Scene 6. Tool 3: Quiet markets (2 minutes)

*[Click the tab "3 Quiet markets".]*

Tool three. AMCU mostly opens cases when someone complains. But in fake competition, the losing company belongs to the same people as the winner. So nobody complains. These are what we call quiet markets. This tool finds them without waiting for a complaint.

*[Point to the slider "Minimum shared lots". Leave it on 5.]*

We look at every pair of companies that bid against each other on at least five lots.

*[Point to the x-axis label at the bottom, then to the y-axis label on the left.]*

Along the bottom: how often these two were the only two bidders. Up the side: how often one of the two always wins. Real competitors take turns and face other bidders. A staged pair is often alone, and one side always wins.

*[Point to the grey cloud on the left.]*

The grey cloud is all ordinary pairs. Most of them sit here, on the left, because they usually face other bidders too.

*[Point to the orange and blue dots.]*

The coloured dots are pairs with a known connection. Orange: they share a phone or an email. Blue: they share an owner. The bigger the dot, the more lots they shared. A red ring means AMCU already found both guilty.

*[Point to the red box in the top-right corner labelled "staged-competition zone".]*

And this red box is the danger zone: almost always alone together, and almost always the same winner.

*[Point to the three numbers under the chart.]*

There are 91 connected pairs inside this zone *(read from screen)*. For 10 percent of them, AMCU has already found both companies guilty. For the other pairs in the zone, without a known connection, it is 3 percent *(read from screen)*. So the connected pairs in the zone are where AMCU should look first.

*[Hover over one dot in the red box.]*

Point at any dot to see the two company names.

*[Scroll down to the table.]*

The table below lists these pairs, and you can download it.

---

## Scene 7. Tool 4: DASU codes (2 minutes)

*[Click the tab "4 DASU codes".]*

Tool four is for DASU, the State Audit Service.

*[Point to the line chart on the left.]*

When DASU finds a violation, the auditor is supposed to give it a code, like "the winner should have been rejected". This line shows the share of DASU conclusions that had a code. For years it was around 80 percent. Then, at the end of 2024, it fell to 3 percent, and then to zero. The auditors kept writing their reports. They just stopped coding them. Without codes, nobody can count or compare the violations.

*[Point to the text box "Conclusion text" on the right.]*

So we trained a model to read the text and suggest the code. Here is an example text. It says, in Ukrainian: the buyer did not reject a bid that did not meet the tender rules, and declared that bidder the winner.

*[Point to the bar chart of suggested codes.]*

The model suggests the code "corruptionAwarded" with a score of 0.99 *(read from screen)*. That is the official code for "a bid that should have been rejected was not rejected". The other codes score much lower.

Please note: this score is how well the text matches the code. It is not a probability of corruption. The auditor always confirms the code.

*[Point to the highlighted words in the box under the chart.]*

And this is my favourite detail. The highlighted words are the words that made the model choose this code. So the auditor can see why. Nothing is hidden.

*[Optional: click in the text box, add a sentence, and press Ctrl+Enter to show the suggestion change.]*

Our model gives a code back to 87 percent of the more than ten thousand conclusions that have none.

---

## Scene 8. Tool 5: Registers (3 minutes)

*[Click the tab "5 Registers".]*

Tool five. Ukraine has several public registers: the company register, AMCU decisions, court decisions, the NAZK corruption register. Today they are not connected. Our recommendation is to connect them with company codes. This tool shows what that looks like.

*[Click in the box "EDRPOU or full name". Type 36579053 and press Enter.]*

Let me look up the same company as before: ТОВ «Фронта», code 36579053.

*[Point to the company name and the badges under it.]*

We see the company, when it was registered, and a red badge: three AMCU decisions, the last one in November 2025 *(read from screen)*.

*[Point to the four numbers.]*

In Prozorro it made 57 bids, won 27, worth 38.2 million hryvnia in total, from 15 different buyers *(read from screen)*.

*[Scroll to the network chart.]*

And here is the web. In the middle, the company. The diamond is the person registered as its founder or director. And from that person, lines go out to every other company the same person holds.

*[Hover over the company "ПОРТ І ФЛОТ" so its name appears.]*

One of them is ТОВ «Порт і Флот». This is the company that bid against Фронта on 17 lots. On paper they were competitors. In the register, the same person stands behind both. And AMCU has found both guilty of bid rigging. This is exactly the pattern our research was about, and you can see it here in one picture.

*[Scroll back up to the search box. Go to the tab "6 Favouritism", copy the first officer name in the list, come back to "5 Registers", paste it into the search box and press Enter.]*

You can also search for a person. Let me take the name of an officer from the favouritism list.

*[Point to the badges and the network.]*

Now we see every company this person founded or runs, and every buyer where this person was the contact officer on tenders, with the number of tenders. If the NAZK register names this person in a conviction, it appears here as well.

Again: this is a picture of connections. It is not an accusation.

*[Scroll down to "Referral log DASU → AMCU → NABU".]*

Finally, the referral log. Today, when DASU sends a case to AMCU, or AMCU sends a case to NABU, the anti-corruption bureau, there is no shared record of it. So nobody can say how many cases were passed on, or what happened to them.

*[Choose "ДАСУ/DASU" in "From", "АМКУ/AMCU" in "To", type TEST in "Tender / case ID", type "demo entry" in the note, and click "Record referral".]*

An officer chooses who sends the case, who receives it, the tender number and a note, and clicks Record.

*[Point to the flow diagram that appears.]*

Every referral then appears in this flow, from agency to agency, so anyone can follow a case from start to end.

---

## Scene 9. Tool 6: Favouritism (2 minutes)

*[Click the tab "6 Favouritism".]*

Tool six answers our professor's main question. Does a procurement officer choose the same company again and again, more than you would expect?

*[Point to the blue text box.]*

The important words are "more than you would expect". Some companies simply win a lot everywhere, because they are big or cheap. So we compare each supplier's wins with this officer against that same supplier's wins with every other officer, and we adjust for how many bidders each tender had. We flag a case only when the supplier wins at least twice as often as expected, and when the result is very unlikely to be chance.

*[Point to the "Level" switch, showing "Officer" selected.]*

You can look at the level of the individual officer, or of the whole buyer organisation.

*[Point to one row of the chart: the grey dot, then the orange dot.]*

Each row is one officer and one supplier. The grey dot is how many tenders the supplier would be expected to win. The orange dot is how many it actually won. The longer the line between them, the stronger the pattern.

*[Point to the three numbers under the chart, one at a time.]*

Why do we trust this? First: when DASU audits a tender that went to a favoured supplier, it finds that a bid should have been rejected in 54.5 percent of cases. For the same officers' other tenders, it is 41.7 percent.

Second: when an officer moves to a new buyer, the suppliers that officer used start winning at the new place more often than other suppliers do. 17.7 percent against 12.5 percent. These are the golden arcs we saw on the map.

Third: 43 percent of these patterns are invisible if you only look at the buyer organisation. They hide inside big buyers with many officers. That is why the officer level matters.

*[Click "Buyer" in the "Level" switch, then click "Officer" again.]*

You can switch to the buyer level here, and search by name, buyer or code in this box.

---

## Scene 10. Tool 7: Subcontracting (2 minutes)

*[Click the tab "7 Subcontracting".]*

The last tool. This one came from our team member Peter. A big company wins a tender, and then gives the work to a small company that bid against it, and keeps part of the money. The OECD lists this as a classic sign of bid rigging, because it is how a losing company gets paid for losing.

*[Point to the flow diagram.]*

In Prozorro, bidders can declare their planned subcontractors. This diagram follows those declarations. On the left is the winner. In the middle is the subcontractor. And when that subcontractor itself names another company, the chain goes on to the right.

*[Point to a green node, then to a red flow if one is visible.]*

Green boxes are middle companies: companies that receive work and then pass it on again. A red flow means the subcontractor had bid against the winner on the same lot.

*[Point to the four numbers under the diagram.]*

In total we see 1,700 links from a winner to a subcontractor. 136 of the subcontractors are sole traders. 137 companies sit in the middle of chains. And in 11 cases the winner named a rival from the same lot *(read from screen)*.

That last number is small. And that is the real finding. Prozorro only records what bidders promise before the award. What happens after the contract is signed, who is actually paid, is not recorded anywhere. So this pattern is mostly invisible. That is why our recommendation is to record every subcontract after the award, with a company code, or the personal tax number for a sole trader.

*[Point to the yellow-bordered box at the bottom.]*

And because small companies see the middleman first, this box links to the two channels that already exist for reporting it anonymously: the NAZK whistleblower portal, and AMCU's leniency programme. A small firm only needs the tender number.

---

## Scene 10b. New: sanctions, war industries, where to draw the line, review priority (3 minutes)

*[Click "Overview" and scroll to the chart "War-critical industries".]*

This chart shows where connected bidders appear, industry by industry, before the war in grey and during the war in orange. In wartime they concentrate in army supply: clothing and kit, at 3.4 times the normal rate, and food, at 2.2 times *(read from screen)*. Secret wartime defence purchases are not published, so this is only what we can see.

*[Click "2 AMCU check" and scroll to "Do sanctions work?".]*

Do sanctions work? Mostly yes. When a sanctioned company is the cheapest bidder inside its three-year ban, it wins only 47 percent of the time, against 75 percent for other companies. A year after the decision, their wins have fallen by 94 percent. But in defence, sanctioned companies still win inside their ban 2.6 times more often than in other industries.

*[Click "3 Quiet markets" and scroll to "Where to draw the line".]*

We tested where to draw the line. The shape of a dot alone tells you little. What matters is a tie: a shared owner, phone number or email. Pairs that met on ten or more lots and share such a tie: investigate first. Any tie: investigate. Pairs often alone together without a known tie: watch.

*[Click "8 Review priority".]*

Last, every company gets a review flag: how many ties it has, out of four. This is not a probability of corruption. We tested it forward in time: using only data from before 2023, companies with at least one tie were later sanctioned by AMCU 2.6 times as often as others, even among companies of the same size.

## Scene 10c. New: the Tender X-ray and batch coding (3 minutes)

*[Click "4 DASU codes" and scroll down to "Code a batch of conclusions".]*

First, back to the DASU coding model, because it is the strongest model we have. Instead of one text at a time, it can now code a whole batch. With no file uploaded, it takes every DASU conclusion that has no code, more than ten thousand of them.

*[Click "Code them". Wait for the bar chart.]*

About nine in ten get at least one suggested code *(read from screen)*. The bar chart shows which violations are most common in the conclusions nobody coded. An office can also upload its own file and download every suggestion as a spreadsheet. These are suggestions for the auditor, not findings.

*[Click "10 Tender X-ray".]*

The last tab brings everything together. The other tools each answer one question. An auditor usually starts with a different one: what is wrong with this tender?

*[Point to the three numbers and the scatter chart.]*

At the top is a queue: lots where the cheapest bid lost. In DASU's audits, 99 percent of the findings that a bid was rejected unlawfully had exactly this sign. Each dot is a lot; higher means a bigger difference to the cheapest bid. This slider is the line from our meeting: any dot bigger than this, look into. Please note, a difference is not a loss. Often the cheaper bid was rejected for a good legal reason.

*[Open a tender from the queue, or type the test tender id 7f4d1620e6b24fe580266f0537d003f3.]*

Now the X-ray. Eight checks, one tile each: green is clear, red is a signal, grey means we have no record. Under every tile is how well that check held up on independent data. For this tender, three of eight checks are raised *(read from screen)*: two bidders share a founder, both have AMCU decisions, and DASU found violations.

*[Scroll down to the bid chart and the link graph.]*

Below are the bids, with the winner in blue and the cheapest losing bid in orange, and a graph of how the bidders are linked. Again: this is a list of reasons to look closer, not a probability of corruption.

One more honest note. We also tried turning our winner model into a detector of "surprise" winners. It did not work better than the simple rule "the cheapest bid lost", so we use the rule, not the model.

## Scene 11. Closing (1 minute)

*[Click back to the tab "Overview" and scroll to the top.]*

So, to sum up. Seven recommendations, seven working tools, and an X-ray that runs them all on one tender. Each one is checked against independent decisions by AMCU or findings by DASU, and each one shows real cases you can open and check.

Three honest limits. First, some tenders are hidden during the war for security reasons, so we cannot see them, and some of the most serious cases may be among them. Second, everything after the contract is signed, like real subcontracting, is not in the public data. Third, every flag here is a reason to look closer, not a judgement.

*[Point to the language switch in the sidebar and click "Українська".]*

The whole console also works in Ukrainian, so it can be used directly by AMCU, DASU, NAZK and Prozorro staff.

Thank you for watching. If you have questions about any number in this video, every one of them comes from public data and our own scripts, and I am happy to show you exactly where it comes from.

*[Stop recording.]*

---

## After recording

- Delete the `TEST` row from `data/gold/referral_log.csv`.
- If the video will be shared outside the team, blur people's names in the review queue, the Favouritism chart and the Registers web.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
