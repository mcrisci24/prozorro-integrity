# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Render the whole project as one interactive decision tree.

Every source, every method, every result, and the reason each step was taken. The point
is not decoration: the project has five data sources, two registers that measure
different things, forty-odd analyses, several results that were withdrawn and several
routes that are blocked. Nobody can hold that in their head, and a reader should be able
to start at any finding and walk back to the raw file it came from.

Node colour encodes what kind of thing each box is, which is the part people get wrong
when they skim: a positive finding and a withdrawn claim look identical in a bullet list.

Nodes are grouped into five bands, because the project has five distinct lines of work
and interleaving them makes the diagram unreadable. Layout is hand-placed by column and
band rather than force-directed, since a methods diagram has an order a force layout
would destroy.

Writes methods_tree.html next to the other visuals.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DELIV  # noqa: E402

import json

OUT = DELIV / "methods_tree.html"

BANDS = [
    ("sources", "The data, and where it came from"),
    ("infra", "Infrastructure and data quality"),
    ("dasu", "DASU: what the violation records are, and labelling the gap"),
    ("collusion", "Collusion: ownership, co-bidding and enforcement"),
    ("audit", "Audit of the existing cartel-screening paper"),
]

# kind: question, source, method, finding, negative, withdrawn, blocked, open
def n(id, band, col, row, kind, label, why, detail):
    return dict(id=id, band=band, col=col, row=row, kind=kind,
                label=label, why=why, detail=detail)


N = [
    # ========================================================== THE SOURCES
    n("q", "sources", 0, 0.6, "question", "Can we detect procurement\ncorruption in Ukraine?",
      "The question the project exists to answer.",
      "Most of the work turned out to be establishing which question each source can actually answer, which is not the same question for any two of them."),
    n("bronze", "sources", 1, 0.0, "source", "BRONZE_RAW_TENDERS\n28,779,842 rows, 97.5 GB",
      "The raw Prozorro record: every bid and award, as JSON.",
      "Matt's Snowflake warehouse. The only source with bid-level detail, which is why the pair work had to use it despite the cost."),
    n("gold", "sources", 1, 0.8, "source", "GOLD_FEATURE_ENRICHED\n28,753,062 rows, 103 cols",
      "Matt's parsed and feature-engineered layer. Found late.",
      "1:1 with BRONZE, every column scalar, no VARIANT. This IS the silver layer under another name."),
    n("dasu_src", "sources", 1, 1.6, "source", "DASU monitorings\n76,000 conclusions",
      "State Audit Service findings on individual tenders. The only source with violation types.",
      "BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS. The table name says INCOMPLETE and says DOZORRO rather than DASU; both are worth resolving with Matt."),
    n("amcu_src", "sources", 1, 2.4, "source", "AMCU bid-rigging register\n4,859 firms, 1,774 decisions",
      "The only source that adjudicates conduct BETWEEN firms.",
      "Downloaded from data.gov.ua; 84 of 264 snapshots lost to throttling, so this is a large subset. Ten columns, no violation type, no free text."),
    n("edr_src", "sources", 1, 3.2, "source", "EDR state register\n6.26M owner records",
      "Who owns which company: the link that turns two bidders into one interest.",
      "1.99M entities and 6,262,548 ownership rows. Common names attach to hundreds of firms, so everything built on this is capped by national name frequency first."),
    n("dict_src", "sources", 1, 4.0, "source", "Official code dictionary\n21 codes",
      "Needed to find out what the violation codes actually mean.",
      "ProzorroUKR/standards. Official English and Ukrainian title per code, unchanged since June 2024."),

    # ================================================== INFRASTRUCTURE / QUALITY
    n("varchar", "infra", 2, 0.0, "finding", "48.3% of BRONZE is VARCHAR,\nand paths return NULL",
      "Found while reconciling a count that would not reconcile.",
      "13,890,558 of 28,779,842 rows store the payload as a JSON string. A path expression against a VARCHAR returns NULL with no error, so an unguarded query reads 56.8% of the table and reports it as the whole. This invalidated one of my own earlier findings before I caught it."),
    n("inventory", "infra", 2, 0.8, "method", "Inventory the warehouse",
      "Nobody had established what is actually in it.",
      "92 objects, 6 schemas, 66.2M rows, 110.6 GB. SILVER exists but is empty, and we hold no write privilege on any schema."),
    n("goldfind", "infra", 3, 0.8, "finding", "GOLD already holds\nmuch of what I computed",
      "Checked whether SILVER needed building.",
      "GOLD carries FLAG_BIDDER_SANCTIONED_BY_AMCU, WINNING_SUPPLIER_EDRPOU, co-bidder pair counts, bid spread ratio, rotation pattern and a composite collusion score. The bridge query scanned 97.5 GB for half an hour to rebuild something already held in 4.1 GB. C8."),
    n("docmeta", "infra", 4, 0.8, "open", "Document metadata overlap\nnot yet used",
      "Spotted in GOLD during the inventory.",
      "SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP exists across all 28.7M tenders. Shared metadata between two supposedly independent bids is among the strongest joint-preparation signals in the literature and we have not touched it."),
    n("register", "infra", 2, 1.6, "method", "Rebuild the AMCU register\nfrom 264 snapshots",
      "The published register is a pile of Excel files with inconsistent headers.",
      "Parsed, header-normalised, deduplicated on body, decision number, date and EDRPOU. Coverage now 267 of 267 decisions in the paper's window."),
    n("dateparse", "infra", 3, 1.6, "withdrawn", "Date-parse bug:\n745 new rows were an artefact",
      "A refresh appeared to add 745 in-window rows.",
      "pandas inferred the wrong day/month order and silently dropped 75.6% of rows. The committed register was unaffected and the true change is zero. C1 section 17."),

    # ================================================================= DASU
    n("semantics", "dasu", 2, 2.4, "method", "Read all 21 official titles",
      "The professor asked whether these are criminal or administrative.",
      "09_code_semantics.py. Compares each key against its own official title in both languages, rather than reading the key name."),
    n("notcorrupt", "dasu", 3, 2.4, "finding", "None of the 21 codes\nnames a criminal act",
      "Settles the central framing question.",
      "0 of 21 Ukrainian titles contain korupts, 0 of 21 English titles contain corrupt, 12 of 21 KEYS begin with corruption. The word is a developer's variable name. Split: 59.3% gatekeeping, 27.6% paperwork, 13.2% access."),
    n("mistrans", "dasu", 4, 2.4, "finding", "The official English for\ncorruptionAwarded is inverted",
      "Caught while reading the three codes the professor asked for.",
      "The English reads as though the violation is rejecting bids. The Ukrainian says NE vidkhylennya, the FAILURE to reject. This is the second most common code in the corpus and anyone working from English alone has it backwards."),
    n("break", "dasu", 2, 3.2, "method", "Measure the Oct 2024\ncoding collapse",
      "Coding stopped, leaving text with no label.",
      "Coded share runs 84.5% in 2024Q1, 81.1% in Q3, 3.4% in Q4, zero from 2025Q4. The narrative grew, from about 6,100 characters per finding to 9,000."),
    n("recovery", "dasu", 3, 3.2, "method", "Train on the labelled past,\napply to the gap",
      "Labels exist before the break, so this is recovery rather than invention.",
      "11,301 labelled conclusions before, 10,736 unlabelled after. Temporal holdout, train before 2023-10-01 and test after, because the real application is extrapolation forward."),
    n("f1", "dasu", 4, 3.2, "finding", "0.836 micro F1,\n87.1% relabelled",
      "The gap can be labelled, and the accuracy is measured not claimed.",
      "Macro F1 0.648 over 17 codes, at least one correct code on 92.5% of documents. Multi-label throughout at 1.44 codes per document against 1.56 before the break."),
    n("llm", "dasu", 4, 4.0, "negative", "An LLM does not beat\nthe cheap model",
      "Worth knowing before paying for 10,736 API calls.",
      "60 blind holdout documents: LLM 0.857 micro F1 against the baseline's 0.878 on the same documents. The LLM is more precise and less complete. No usable difference, so no case for the spend."),
    n("blind", "dasu", 4, 4.8, "finding", "Ran it with no API key\nat all",
      "Both hosted routes were shut: no credit, and AI Studio blocks .edu accounts.",
      "08_llm_offline.py turns the LLM call into a file exchange, with the gold labels and baseline predictions written into a manifest BEFORE the answers exist so the comparison cannot be adjusted afterwards."),
    n("contam", "dasu", 5, 4.8, "withdrawn", "First validation run\ndiscarded for contamination",
      "A sanity check printed the sample's gold distribution before labelling.",
      "Also found the prompt was quoting the test sample's own mean label count. Both are leaks of the answer key. The run was thrown away and redone blind on a fresh seed."),
    n("shift", "dasu", 5, 3.2, "finding", "What auditors find\nhas shifted",
      "The break was not only administrative.",
      "After adjusted classify-and-count, four codes move more than five points, away from documentation defects towards disclosure failures. Rank correlation +0.636, p = 0.035. Raw counts would have overstated every decline."),
    n("cluster", "dasu", 2, 4.0, "method", "Cluster the unlabelled text,\nblind to the codes",
      "The professor asked for it done both ways. This is the blind half.",
      "11_topics_kmeans.py. An assertion before the fit proves the only input is free text. Codes load afterwards and are used only to report alignment."),
    n("k10", "dasu", 3, 4.0, "finding", "k=10 validated,\nstructure is soft",
      "14 topics had been chosen by nobody for no reason.",
      "NMF against k-means, k from 4 to 24, split-half adjusted Rand index. k=4 scored highest at 0.911 but put 67% of documents in one cluster, so stability alone rewards degeneracy. Among admissible partitions k-means at k=10 wins at 0.794. Across the grid stability runs 0.535 to 0.794, so no sharp number of categories exists."),
    n("cats", "dasu", 3, 4.8, "finding", "14 categories named\nand tied to statute",
      "A term list is not a category.",
      "Six have no code in the 2018 dictionary, covering 43.0% of the corpus on the judgement test and 10.7% on the reproducible one. Both numbers are reported because they answer different questions."),
    n("entities", "dasu", 2, 5.6, "method", "Pull names and companies\nout of the findings",
      "Mark's correction: names are the signal, not contamination.",
      "22.3% of findings name a person, 68.4% name a company. 5,944 finding-to-company edges, 1,039 people in two or more monitorings. The company route is three times denser and is the backbone."),
    n("joinfail", "dasu", 5, 5.6, "negative", "DASU and AMCU\nare not related",
      "The last route by which DASU might have become corruption evidence.",
      "Pre-registered test: sanctioned firms should concentrate in gatekeeping violations if procedural breaches were a mechanism. Gatekeeping 23.70% against paperwork 25.36%, ratio 0.93x, p = 0.281. Both registers simply attend to the same large contested tenders."),
    n("dasuok", "dasu", 6, 5.6, "finding", "The DASU work\nstill stands",
      "Does the naming finding invalidate a year of Matt's work?",
      "No. Across ten papers, violation and irregularity outnumber corrupt about two to one, and Vanishing Vocabulary writes corruption-CODED, describing the key rather than the conduct. The risk is conversational, not published."),

    # ============================================================ COLLUSION
    n("pairs", "collusion", 2, 6.4, "method", "Build co-bidding pairs\nand join to ownership",
      "Repeated co-bidding is innocent; repeated co-bidding plus a shared owner is not.",
      "150,994 pairs met on three or more of the same lots. Two controls, the important one re-pairing the ring firms themselves so the result cannot be an artefact of those firms being busier."),
    n("x24", "collusion", 3, 6.4, "finding", "24x shared ownership\namong recurring co-bidders",
      "The strongest single result in the project.",
      "0.546% of recurring pairs share an owner against 0.022% of a random re-pairing of the same firms, Fisher p = 1.5e-91. Survives the national name cap, which halves the numerator and takes the control to zero."),
    n("namecap", "collusion", 3, 7.2, "withdrawn", "3.06x ownership enrichment\nwas wrong both ways",
      "A subset party cap let common names through.",
      "Under a national cap, decile 1 falls from 1.91x to 1.15x and the top decile rises from 3.06x to 5.49x. The error was mine and it ran in both directions."),
    n("hand", "collusion", 4, 6.4, "method", "Read the 188 strict pairs\nby hand",
      "A rate is not evidence until someone looks at the rows.",
      "188 pairs survive the strictest name cap. 78% have names openly sharing a token, so they are disclosed groups. The 42 with unrelated names are the interesting set, and ten put a public body opposite a private firm."),
    n("x84", "collusion", 5, 6.4, "finding", "8.4x AMCU enrichment\nin the strict 188",
      "Independent confirmation from a register the screen never saw.",
      "Both firms sanctioned in 10.1% against 1.2% of all recurring pairs, p = 2.8e-12. Either firm sanctioned is NOT enriched, 20.2% against 16.6% at p = 0.20, which is the right null: it is specifically both, which is what an adjudicated pair looks like."),
    n("notrings", "collusion", 5, 7.2, "negative", "They are pairs,\nnot rings",
      "The professor asked about rings of companies.",
      "Over the pair graph, 172 of 179 connected groups are a single pair of firms. The largest cluster in the whole set is four firms. At this threshold the structure is dyadic."),
    n("cover", "collusion", 2, 8.0, "method", "Measure the cover-bidding\nsignature per lot",
      "Is the competition real, or is one firm there to make the auction valid?",
      "Per-lot win split, share of lots with exactly two bidders, and bid amount ratio, for all 150,994 pairs. Compared against a base rate rather than asserted."),
    n("twobid", "collusion", 3, 8.0, "finding", "Only two bidders on 60%\nof their shared lots",
      "The proxy-competition answer, and it needs no matching.",
      "Median 60% for pairs sharing an owner against 15.4% for everyone else, p = 7.5e-18. One firm takes every win in 56.4% of cases against a 35.9% base rate. Prices sit closer, 1.022 against 1.066."),
    n("sizeconf", "collusion", 4, 8.0, "negative", "The one-sidedness is\npartly a size effect",
      "49 of 188 pairs span two or more size tiers.",
      "Matched on size, the one-sided effect clears significance only where the gap is widest, 85.7% against 56.8%. Same-tier and one-tier strata point the same way at 1.33x and 1.27x but are underpowered. The raw 1.57x should never be quoted alone."),
    n("enforce", "collusion", 2, 8.8, "method", "Label all 4,859\nsanctioned firms",
      "The professor asked for guilty, innocent, banned, reincorporated.",
      "93.1% never appealed, 5.8% upheld, 0.7% annulled. 878 firms have more than one decision, the most being 11. Article 17 makes eligibility derivable, so every firm carries an exclusion-window end date."),
    n("noreinc", "collusion", 3, 8.8, "negative", "Sanctioned owners do not\nreincorporate more",
      "556 new companies looked damning until controlled.",
      "Within the same person, before against after their own decision, owners register FEWER companies afterwards: 0.88x over two years, p = 0.044. Also had to fix right-censoring, the same trap that made the naive registration-timing test look significant."),
    n("baserate", "collusion", 3, 9.6, "negative", "3.8% of firms,\nnot 99%",
      "Is Ukrainian business simply like this?",
      "3.8% of 58,675 firms have an AMCU finding, 9.3% of bids, 11.7% of money. Sanctioned firms are 6.1x the median by value won. These are rates of being caught, so each is a floor."),
    n("foreign", "collusion", 3, 10.4, "negative", "Foreign bidders are\n0.099% of lot-bids",
      "Could we compare against non-Ukrainian firms?",
      "383 foreign firms across 57 registries, 2,275 lot-bids. No comparison group exists. Also found the bidder country field is unusable: five junk values account for 62,385 lot-bids."),
    n("forown", "collusion", 4, 10.4, "finding", "20,122 firms have a\nforeign corporate owner",
      "The useful version of the international question.",
      "A tightened detector: the legal form must sit at the end of the name, ambiguous forms are dropped, and a Ukrainian form at the start settles it. Mostly unspecified jurisdiction, then US 2,005, DE/AT 1,082, NL 623."),
    n("types", "collusion", 4, 9.6, "blocked", "Cannot label AMCU types:\nno training data",
      "The professor's request, applied to the register that measures collusion.",
      "AMCU has no type column and no text: the notes field is filled on 12 of 20,318 rows. No labelled past to recover and nothing to classify, so a supervised model has zero examples. A data problem, not a modelling one."),
    n("fetch", "collusion", 5, 9.6, "blocked", "Decision texts behind\nAkamai bot protection",
      "The reasoned decisions are the only regulator-asserted types.",
      "324 decisions found and all 324 PDF links resolved through the site's own API. Both the API and the static PDFs return 403 to Python and the deciding cookie is HttpOnly. The console snippets that worked are documented."),
    n("email", "collusion", 6, 9.6, "open", "Request drafted\nto AMCU",
      "A statutory right, not a favour.",
      "Law 2939-VI gives a five working day deadline. English and Ukrainian drafted. The valuable item is not the documents but asking whether AMCU already holds a field recording the type of concerted action."),
    n("visuals", "collusion", 5, 8.0, "open", "Two interactive visuals\nand a shortlist",
      "A rate nobody can inspect is not usable by an investigator.",
      "ownership_network.html is 1,618 companies against 740 owners. cobidding_pairs.html is one row per pair with the win split as a bar. Both carry size tier, conviction count, public-body and foreign-owner flags, with CSV export."),

    # ================================================================ AUDIT
    n("exact", "audit", 2, 11.2, "method", "Replicate the screened\npopulation from raw JSON",
      "The pipeline's population had never been reproduced independently.",
      "60,998 firms against the manifest's 60,993, a 0.008% difference. The screen is correct."),
    n("f287", "audit", 3, 11.2, "withdrawn", "The 287 unexplained firms\ndo not exist",
      "My own claim, withdrawn.",
      "Zero of 1,315 absent sanctioned firms pass the exact screen. My query had counted distinct tenders at any date with no method filter, against 56.8% of the bid records because of the VARCHAR trap."),
    n("f34", "audit", 3, 12.0, "withdrawn", "The 34 annulled decisions\nare not reliable",
      "Two classifiers of the same free-text field agree at Jaccard 0.27.",
      "Both of us misread skasovano, which attaches to a court's judgment and not to the AMCU decision. The honest range is 11 to 41, and the point estimate should not be quoted alone."),
    n("m7", "audit", 2, 12.0, "finding", "M7_cs is not a model",
      "Checked the results table arithmetic.",
      "It is identical to M3_graphfeat under another name. It should be removed from the tables and the figure legend, or its grid widened and rerun."),
    n("t8", "audit", 2, 12.8, "finding", "Pair recovery has a\n50.7% ceiling",
      "Every recall figure in T8 is relative to something.",
      "Only 50.7% of positives are reachable at pair level at all, and pair ROC is 0.573. Both belong in the main text, not a footnote."),
    n("r8", "audit", 2, 13.6, "negative", "Enforcement moves\nagainst detection",
      "The DASU validation claim in the paper.",
      "Violations per monitoring fall from 63.7% to 54.7% as the model's signal rises. Rank correlation -1.000 across 8 of 8 models. The claim should be dropped and the ownership result put in its place."),
    n("r9", "audit", 2, 14.4, "negative", "No price gradient\nin the ranking",
      "Does a high score mean worse value for money?",
      "p = 0.49 within the top decile. Buyer concentration, buyer count and single-bidder rate are perfectly rank-correlated with the score, so the score largely restates market structure."),
    n("regtime", "audit", 3, 13.6, "negative", "Firms do not register\njust before winning",
      "The professor asked directly.",
      "Not usable as a flag at any threshold: at one week, 0 of 12 flagged firms are sanctioned. The naive version gives p = 1.8e-10 and is a left-censoring artefact."),
    n("real", "audit", 3, 14.4, "negative", "The shadow companies\nare real",
      "Are these fictitious entities?",
      "98.82% appear in the state register, and the highest-scoring firms are MORE likely to be properly registered, not less. Whatever is happening, it is not shell companies."),
]

E = [
    ("q", "bronze"), ("q", "gold"), ("q", "dasu_src"), ("q", "amcu_src"),
    ("q", "edr_src"), ("q", "dict_src"),
    # infrastructure
    ("bronze", "varchar"), ("bronze", "inventory"), ("gold", "inventory"),
    ("inventory", "goldfind"), ("goldfind", "docmeta"),
    ("amcu_src", "register"), ("register", "dateparse"),
    # dasu
    ("dict_src", "semantics"), ("semantics", "notcorrupt"), ("notcorrupt", "mistrans"),
    ("dasu_src", "break"), ("break", "recovery"), ("recovery", "f1"),
    ("f1", "shift"), ("f1", "llm"), ("llm", "blind"), ("blind", "contam"),
    ("dasu_src", "cluster"), ("cluster", "k10"), ("k10", "cats"),
    ("dasu_src", "entities"), ("notcorrupt", "joinfail"), ("amcu_src", "joinfail"),
    ("joinfail", "dasuok"), ("notcorrupt", "dasuok"),
    # collusion
    ("bronze", "pairs"), ("edr_src", "pairs"), ("pairs", "x24"), ("x24", "namecap"),
    ("x24", "hand"), ("hand", "x84"), ("amcu_src", "x84"), ("hand", "notrings"),
    ("bronze", "cover"), ("cover", "twobid"), ("twobid", "sizeconf"),
    ("sizeconf", "visuals"), ("x84", "visuals"),
    ("amcu_src", "enforce"), ("edr_src", "enforce"), ("enforce", "noreinc"),
    ("amcu_src", "baserate"), ("bronze", "foreign"), ("edr_src", "forown"),
    ("foreign", "forown"),
    ("amcu_src", "types"), ("types", "fetch"), ("fetch", "email"),
    # audit
    ("bronze", "exact"), ("exact", "f287"), ("varchar", "f287"),
    ("register", "f34"), ("exact", "m7"), ("exact", "t8"),
    ("dasu_src", "r8"), ("bronze", "r9"),
    ("edr_src", "regtime"), ("edr_src", "real"),
]


def main() -> None:
    tmpl = (_Path(__file__).resolve().parent / "methods_tree_template.html").read_text(
        encoding="utf-8")
    html = (tmpl.replace("__NODES__", json.dumps(N, ensure_ascii=False))
                .replace("__EDGES__", json.dumps(E))
                .replace("__BANDS__", json.dumps(BANDS, ensure_ascii=False)))
    OUT.write_text(html, encoding="utf-8")

    ids = {x["id"] for x in N}
    bad = [(a, b) for a, b in E if a not in ids or b not in ids]
    assert not bad, f"edges reference unknown nodes: {bad}"
    kinds, bands = {}, {}
    for x in N:
        kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
        bands[x["band"]] = bands.get(x["band"], 0) + 1
    print(f"wrote {OUT}  ({OUT.stat().st_size / 1024:.0f} KB)")
    print(f"  {len(N)} nodes, {len(E)} edges, all edges resolve")
    print("  by kind :", ", ".join(f"{k} {v}" for k, v in
                                   sorted(kinds.items(), key=lambda x: -x[1])))
    print("  by band :", ", ".join(f"{k} {v}" for k, v in bands.items()))


if __name__ == "__main__":
    main()
