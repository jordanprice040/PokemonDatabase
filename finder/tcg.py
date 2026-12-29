"""Reads data/tcg.txt: one entry for every known version of an official card. See data/build_tcg.py for where it comes from."""
from __future__ import annotations
import re
from pathlib import Path
from .names import EN, characters
from .schema import Collectible, Fact

REPO = "https://github.com/tcgdex/cards-database/tree/master/"
LANGUAGE = {"en": "English", "ja": "Japanese"}
FINISH = {"normal": "not holo", "holo": "holo", "reverse": "reverse holo"}
UNNUMBERED = re.compile(r"ja (?:PMCG\d|neo\d)|\w\w miscp")      # nothing but the Pokédex number is printed on these
NOTE = "Card facts from TCGdex. "


def _version(code: str) -> tuple[dict[str, str], str]:
    """holo+shadowless+stamp:1st-edition -> its facts, and the words for the title."""
    f: dict[str, str] = {}; printing, marks = [], []
    for w in code.split("+"):
        kind, _, x = w.partition(":"); x = x.replace("-", " ")
        if w in FINISH: f["finish"] = FINISH[w]
        elif kind == "foil": f["finish"] = f"{f['finish']}, {x} pattern"
        elif w == "jumbo": f["size"] = "jumbo"
        elif w == "stamp:1st-edition": printing.append("1st edition")
        elif kind == "stamp": marks.append(f"{x} stamp")
        elif w in ("lenticular", "metal"): f["finish"] = w
        else: printing.append(re.sub(r"(?<!\d)-|-(?!\d)", " ", w))
    if printing: f["printing"] = ", ".join(printing)
    if marks: f["marks"] = ", ".join(marks)
    return f, ", ".join(f.values())


def load(path: Path) -> list[Collectible]:
    out, seen, made = [], {}, {}
    for l in path.read_text(encoding="utf-8").splitlines():
        if not l or l[0] == "#": continue
        if l[0] == "@":
            lang, sid, name, year, count, folder = l[2:].split(" | "); src = REPO + folder; made = {}
            fact = lambda v: made.get(v) or made.setdefault(v, Fact(v, "documented", src))         # the same facts recur all through a set, so they are shared
            label = name if lang == "en" or name == sid else f"{name} ({sid})"
            base = {"product": fact("Pokémon Trading Card Game"), "set_name": fact(label), "language": fact(LANGUAGE[lang])} | ({"year": fact(year)} if year else {})
            plain = bool(UNNUMBERED.fullmatch(f"{lang} {sid}")); of = "" if count == "0" or "Promo" in name else "/" + count
            note = NOTE + ("The number in this list is a place in the set and isn't printed on the card." if plain else "")
            continue
        num, name, dex, codes = (x.strip() for x in l.split("|")); who = [EN[int(d) - 1] for d in dex.split(",") if d and 0 < int(d) <= len(EN)] or characters(name)
        shown = name if lang == "en" or not who or name == " & ".join(who) else f"{' & '.join(who)} ({name})"; no = num + of if num.isdigit() else num
        facts = dict(base)
        if who: facts["character"] = fact(" & ".join(who))
        if not plain: facts["card_number"] = fact(no)
        stem = f"tcg-{lang}-{sid}-{num}".lower()
        for code in codes.split(", "):
            f, words = _version(code) if code else ({}, ""); iid = re.sub(r"[^a-z0-9!?]+", "-", f"{stem}-{code}".lower()).strip("-")
            out.append(Collectible(iid, f"{shown}{'' if plain else ' ' + no}, {label}" + (f" ({words})" if words else ""), "tcg", facts | {k: fact(v) for k, v in f.items()}, notes=note.strip()))
    return out
