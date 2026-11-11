# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""English versions of the Ukrainian data the dashboard shows.

Three kinds of text, three methods:

  * PEOPLE (officers, sole traders, founders): transliterated, never translated, with the
    official Ukrainian national system (Cabinet of Ministers Resolution No. 55, 2010), the
    one used in Ukrainian passports. A machine translator turns surnames into words
    (Коваль -> "Blacksmith"); transliteration cannot.
  * ORGANISATIONS AND FREE TEXT: machine-translated inside Snowflake with
    SNOWFLAKE.CORTEX.TRANSLATE(text, 'uk', 'en'), so the text never leaves the warehouse.
    The legal form (ТОВ, ПрАТ, ДП ...) is split off first and given its standard English
    abbreviation, because the translator leaves those as "TOV", "DP". Every translation is
    stored in data/gold/translation_cache.csv and never requested twice.
  * REGIONS: a fixed table of the official English names.

If a translation comes back empty or still in Cyrillic, the transliteration is used.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

_SINGLE = {
    "А": "A", "Б": "B", "В": "V", "Г": "H", "Ґ": "G", "Д": "D", "Е": "E", "Ж": "Zh", "З": "Z",
    "И": "Y", "І": "I", "К": "K", "Л": "L", "М": "M", "Н": "N", "О": "O", "П": "P", "Р": "R",
    "С": "S", "Т": "T", "У": "U", "Ф": "F", "Х": "Kh", "Ц": "Ts", "Ч": "Ch", "Ш": "Sh",
    "Щ": "Shch", "Ь": "", "'": "", "’": "", "ʼ": "",
    # Russian letters that turn up in some names
    "Ы": "Y", "Э": "E", "Ъ": "", "Ё": "Yo",
}
# first letter of a word / anywhere else
_POSITIONAL = {"Є": ("Ye", "ie"), "Ї": ("Yi", "i"), "Й": ("Y", "i"), "Ю": ("Yu", "iu"), "Я": ("Ya", "ia")}

REGION_EN = {
    "Вінницька": "Vinnytsia Oblast", "Волинська": "Volyn Oblast", "Дніпропетровська": "Dnipropetrovsk Oblast",
    "Донецька": "Donetsk Oblast", "Житомирська": "Zhytomyr Oblast", "Закарпатська": "Zakarpattia Oblast",
    "Запорізька": "Zaporizhzhia Oblast", "Івано-Франківська": "Ivano-Frankivsk Oblast", "Київська": "Kyiv Oblast",
    "м. Київ": "Kyiv City", "Кіровоградська": "Kirovohrad Oblast", "Луганська": "Luhansk Oblast",
    "Львівська": "Lviv Oblast", "Миколаївська": "Mykolaiv Oblast", "Одеська": "Odesa Oblast",
    "Полтавська": "Poltava Oblast", "Рівненська": "Rivne Oblast", "Сумська": "Sumy Oblast",
    "Тернопільська": "Ternopil Oblast", "Харківська": "Kharkiv Oblast", "Херсонська": "Kherson Oblast",
    "Хмельницька": "Khmelnytskyi Oblast", "Черкаська": "Cherkasy Oblast", "Чернівецька": "Chernivtsi Oblast",
    "Чернігівська": "Chernihiv Oblast", "Крим": "Crimea", "Севастополь": "Sevastopol",
}

# legal form at the start of a name -> standard English abbreviation
LEGAL = [
    (r"ТОВАРИСТВО З ОБМЕЖЕНОЮ ВІДПОВІДАЛЬНІСТЮ|ТОВ\b", "LLC"),
    (r"ПРИВАТНЕ АКЦІОНЕРНЕ ТОВАРИСТВО|ПрАТ\b|ПРАТ\b", "PrJSC"),
    (r"ПУБЛІЧНЕ АКЦІОНЕРНЕ ТОВАРИСТВО|ПАТ\b", "PJSC"),
    (r"АКЦІОНЕРНЕ ТОВАРИСТВО|АТ\b", "JSC"),
    (r"ПРИВАТНЕ ПІДПРИЄМСТВО|ПП\b", "PE"),
    (r"ДЕРЖАВНЕ ПІДПРИЄМСТВО|ДП\b", "State Enterprise"),
    (r"КОМУНАЛЬНЕ ПІДПРИЄМСТВО|КП\b", "Municipal Enterprise"),
]
SOLE = re.compile(r"^\s*(ФОП|Ф\.?\s*О\.?\s*П\.?|ФІЗИЧНА\s+ОСОБА[\s\-–]*ПІДПРИЄМЕЦЬ)\b\s*", re.I)
CYR = re.compile(r"[А-ЯІЇЄҐа-яіїєґ]")
PERSON = re.compile(r"^[А-ЯІЇЄҐа-яіїєґ'’ʼ\-]+(?:\s+[А-ЯІЇЄҐа-яіїєґ'’ʼ\-.]+){1,3}$")
PATRONYMIC = re.compile(r"(ОВИЧ|ЕВИЧ|ЄВИЧ|ІВНА|ЇВНА|ОВНА|ЕВНА|ІЧ|ИЧ)\.?$", re.I)


_HOMO = str.maketrans("ABCEHIKMOPTXaceiopx", "АВСЕНІКМОРТХасеіорх")


def fix_mixed(text: str) -> str:
    """Latin look-alikes typed into a Cyrillic name ('CАУШЕВ' with a Latin C) become Cyrillic."""
    s = str(text)
    return " ".join(w.translate(_HOMO) if CYR.search(w) else w for w in s.split(" "))


def translit(text: str) -> str:
    """Official Ukrainian transliteration (KMU 2010), in Title Case."""
    out = []
    for word in re.split(r"(\s+|-)", fix_mixed(text)):
        w, first, prev = [], True, ""
        for ch in word.upper():
            if ch in _POSITIONAL:
                w.append(_POSITIONAL[ch][0 if first else 1])
            elif ch == "Г" and prev == "З":
                w.append("Gh")                  # зг -> zgh, so it is not read as ж
            else:
                w.append(_SINGLE.get(ch, ch))
            if ch.isalpha():
                first = False
            prev = ch
        s = "".join(w)
        out.append(s[:1].upper() + s[1:].lower() if s.strip() and s.strip() != "-" else s)
    return "".join(out)


def looks_like_person(name: str) -> bool:
    """A full personal name: 2-4 words, one of them a patronymic, no legal form."""
    s = str(name).strip().strip('"«»')
    if not PERSON.match(s) or any(re.match(rf"^\s*(?:{pat})", s, re.I) for pat, _ in LEGAL):
        return False
    return any(PATRONYMIC.search(w) for w in s.split())


def region_en(region) -> str:
    if not isinstance(region, str):
        return str(region)
    for k, v in REGION_EN.items():
        if k in region:
            return v
    return translit(region)


def _tidy(s: str) -> str:
    s = re.sub(r"\s+", " ", s.replace("«", '"').replace("»", '"')).strip()
    if s.isupper():                     # an all-caps register name reads better in title case
        s = re.sub(r"[A-Za-z][A-Za-z']*", lambda m: m.group(0).capitalize(), s)
        s = re.sub(r"\b(Llc|Jsc)\b", lambda m: m.group(0).upper(), s)
    s = re.sub(r"(?<=\S )(And|Of|The|In|For|On|At|To)\b", lambda m: m.group(0).lower(), s)
    return s


class Translator:
    """Batch translation through Snowflake Cortex with a permanent CSV cache."""

    def __init__(self, cursor_factory, cache_path: Path):
        self.cursor_factory = cursor_factory
        self.path = Path(cache_path)
        self.cache: dict[str, str] = {}
        if self.path.exists():
            with self.path.open(encoding="utf-8", newline="") as f:
                for row in csv.reader(f):
                    if len(row) == 2:
                        self.cache[row[0]] = row[1]

    def _fetch(self, texts: list[str]) -> None:
        todo = sorted({x for x in texts if x and CYR.search(x) and x not in self.cache})
        if not todo:
            return
        cur = self.cursor_factory()
        new = {}
        for i in range(0, len(todo), 400):
            chunk = todo[i:i + 400]
            cur.execute("SELECT column1, SNOWFLAKE.CORTEX.TRANSLATE(column1, 'uk', 'en') FROM VALUES "
                        + ", ".join(["(%s)"] * len(chunk)), chunk)
            for src, en in cur.fetchall():
                new[src] = en if en and not CYR.search(en) else translit(src)
        self.cache.update(new)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(new.items())

    def text(self, texts: list[str]) -> dict[str, str]:
        """Free text (a DASU conclusion, an offence name): translated as is."""
        self._fetch(list(texts))
        return {x: self.cache.get(x, x) for x in texts}

    def names(self, names: list) -> dict:
        """Any name column: people transliterated, organisations translated, legal form in English."""
        plan, need = {}, []
        for n in set(names):
            if not isinstance(n, str) or not CYR.search(n):
                plan[n] = ("keep", n, "")
                continue
            s = fix_mixed(n.strip())
            m = SOLE.match(s)
            if m:
                plan[n] = ("sole", s[m.end():].strip(' "«»'), "")
                continue
            if looks_like_person(s):
                plan[n] = ("person", s, "")
                continue
            form, rest = "", s
            for pat, en in LEGAL:
                mm = re.match(rf"^\s*(?:{pat})\s*", s, re.I)
                if mm:
                    form, rest = en, s[mm.end():]
                    break
            rest = rest.strip()
            core = rest.strip(' "«»“”')
            if core and " " not in core:          # a coined one-word brand: spell it, do not translate it
                plan[n] = ("brand", core, form)
                continue
            plan[n] = ("org", rest, form)
            need.append(rest)
        self._fetch(need)
        out = {}
        for n, (kind, s, form) in plan.items():
            if kind == "keep":
                out[n] = n
            elif kind == "sole":
                out[n] = f"Sole trader {translit(s)}"
            elif kind == "person":
                out[n] = translit(s)
            elif kind == "brand":
                out[n] = f"{form} {translit(s)}".strip()
            else:
                en = _tidy(self.cache.get(s, translit(s)))
                out[n] = f"{form} {en}".strip()
        return out
