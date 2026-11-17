"""Evidence exports: a self-contained Markdown/HTML record of an X-ray, with its limitations stated."""
from __future__ import annotations

import datetime as dt
import html
import json
import re
from functools import lru_cache

from app.config import PLATFORM_DIR


@lru_cache
def copy() -> dict:
    return json.loads((PLATFORM_DIR / "packages" / "contracts" / "xray_checks.json").read_text(encoding="utf-8"))


def _fmt(n: float) -> str:
    return f"{n:,.0f}"


def check_text(c: dict, lang: str) -> tuple[str, str, str, str]:
    """(title, state word, detail, evidence) for one check, in the console's words."""
    cp = copy()
    k = cp["checks"][c["key"]]
    state = c["state"]
    det_key = "detail"
    if state == "none" and "detail_none" in k:
        det_key = "detail_none"
    elif (state == "clear" or (c["key"] == "officer_favoured" and not c.get("n"))) and "detail_clear" in k:
        det_key = "detail_clear"          # the officer tile says "none" whenever no bidder is favoured
    officers = ", ".join(c.get("officers") or []) or k.get("no_officer", {}).get(lang, "")
    detail = k[det_key][lang].format(n=c.get("n", ""), of=c.get("of", ""), amount=_fmt(c.get("amount") or 0),
                                     date=c.get("date", ""), status=c.get("status", ""),
                                     codes=f" · {c['codes']}" if c.get("codes") else "", officers=officers)
    ev = k["evidence_none" if state == "none" and "evidence_none" in k else "evidence"][lang]
    return k["title"][lang], cp["states"][state][lang], detail, ev


def xray_markdown(x: dict, lang: str = "en") -> str:
    t = x["tender"]
    cp = copy()
    L = (lambda uk, en: uk if lang == "uk" else en)
    lines = [f"# {L('Рентген тендера', 'Tender X-ray')} · {t['tid']}", "",
             f"**{t['buyer_name']}** · {t['buyer_region']} · CPV {t['cpv']} · {t['method']} · {t['date']}  ",
             f"{t['n_lots']} {L('лот(и)', 'lot(s)')} · {t['n_bidders']} {L('учасників', 'bidders')} · [Prozorro API]({t['prozorro_url']})",
             "", f"_{L('Створено', 'Generated')} {dt.datetime.now(dt.UTC):%Y-%m-%d %H:%M} UTC_", "",
             "## " + L("Перевірки", "Checks"), "",
             "| " + " | ".join([L("Перевірка", "Check"), L("Стан", "State"), L("Деталі", "Detail"),
                               L("Наскільки підтверджено", "How well it held up")]) + " |",
             "|---|---|---|---|"]
    for c in x["checks"]:
        title, word, det, ev = check_text(c, lang)
        lines.append(f"| {title} | **{word}** | {det} | {ev} |")
    lines += ["", cp["summary"][lang].format(n=x["n_raised"], of=x["n_checks"])]
    if x["single_bid_lots"]:
        lines.append(cp["single_bid"][lang].format(n=x["single_bid_lots"]))
    lines += ["", "## " + L("Пропозиції", "Bids"), "",
              "| " + " | ".join([L("Лот", "Lot"), L("Учасник", "Bidder"), "EDRPOU", L("Пропозиція, ₴", "Bid, UAH"),
                                L("Позначки", "Tags")]) + " |", "|---|---|---|---:|---|"]
    for b in x["bids"]:
        amt = "" if b["amount"] is None else _fmt(b["amount"])
        lines.append(f"| {b['lot_index']} | {b['name']} | {b['edrpou']} | {amt} | {', '.join(b['tags'])} |")
    if x["links"]:
        lines += ["", "## " + L("Зв'язки між учасниками", "Links between bidders"), "",
                  "| A | B | " + L("тип", "kind") + " | " + L("через", "via") + " |", "|---|---|---|---|"]
        lines += [f"| {lk['a']} | {lk['b']} | {lk['kind']} | {lk['via']} |" for lk in x["links"]]
    if x.get("buyer_side"):
        b = x["buyer_side"]
        lines += ["", "## " + L("Бік замовника", "The buyer's side"), "",
                  f"- HHI {b['hhi']:,.0f} ({L('медіана', 'national median')} {b['national_hhi']:,})",
                  f"- {L('Частка найбільшого постачальника', 'Largest supplier share')}: {b['top1']:.0%}",
                  f"- {L('Без конкурентних торгів', 'Awarded without a competitive tender')}: {b['direct']:.0%} "
                  f"{L('з', 'of')} {b['total'] / 1e6:,.1f}M UAH (2018-2025, nominal)"]
    lines += ["", "## " + L("Обмеження", "Limitations"), "",
              "- " + L("Кожен сигнал це привід придивитися, а не доказ вини і не ймовірність корупції.",
                       "Every flag is a reason to look closer, not proof of guilt and not a probability of corruption."),
              "- " + L("Неперевірене ДАСУ не означає чисте; знахідка ДАСУ це виявлена невідповідність, а не вирок.",
                       "Unaudited by DASU is not the same as clean; a DASU finding is a detected irregularity, not a conviction."),
              "- " + L("Різниця з найдешевшою пропозицією не є ні збитком, ні крадіжкою: дешевшу часто відхиляють законно.",
                       "The gap to the cheapest bid is neither a loss nor theft: the cheaper bid is often lawfully rejected."),
              "- " + L("Секретні оборонні закупівлі воєнного часу в Prozorro не публікуються; висновки стосуються лише оприлюдненого.",
                       "Classified wartime defence purchases are not published in Prozorro; results cover only what is published."),
              "", L("Джерела: Prozorro (OCDS), ЄДР, АМКУ, ДАСУ, НАЗК. © 2026 Mark Crisci. Конфіденційно.",
                    "Sources: Prozorro (OCDS), EDR, AMCU, DASU, NAZK. © 2026 Mark Crisci. Confidential.")]
    return "\n".join(lines) + "\n"


def to_html(md: str, title: str) -> str:
    """A small Markdown subset (headings, tables, lists, bold, links) to print-ready HTML, no dependencies."""
    out, table = [], []

    def inline(s: str) -> str:
        s = html.escape(s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"_(.+?)_", r"<i>\1</i>", s)
        return re.sub(r"\[(.+?)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', s)

    def flush():
        if table:
            rows = [r for r in table if not re.match(r"^\|[-:|]+\|$", r)]
            cells = [[c.strip() for c in r.strip("|").split("|")] for r in rows]
            h = "".join(f"<th>{inline(c)}</th>" for c in cells[0])
            b = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in cells[1:])
            out.append(f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>")
            table.clear()

    for line in md.splitlines():
        if line.startswith("|"):
            table.append(line)
            continue
        flush()
        if line.startswith("## "):
            out.append(f"<h2>{inline(line[3:])}</h2>")
        elif line.startswith("# "):
            out.append(f"<h1>{inline(line[2:])}</h1>")
        elif line.startswith("- "):
            out.append(f"<li>{inline(line[2:])}</li>")
        elif line.strip():
            out.append(f"<p>{inline(line.rstrip())}</p>")
    flush()
    body = "\n".join(out)
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>body{{font-family:"Times New Roman",serif;color:#000;max-width:960px;margin:32px auto;padding:0 16px;line-height:1.45}}
table{{border-collapse:collapse;width:100%;margin:8px 0 16px;font-size:13px}}th,td{{border:1px solid #000;padding:4px 6px;text-align:left;vertical-align:top}}
h1{{font-size:22px}}h2{{font-size:17px;margin-top:22px}}a{{color:#000}}</style></head><body>{body}</body></html>"""
