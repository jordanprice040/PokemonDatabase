"""Rebuilds data/tcg.txt from a copy of https://github.com/tcgdex/cards-database (MIT licence, see tcg-LICENSE.txt).

    git clone --depth 1 https://github.com/tcgdex/cards-database ../cards-database
    python data/build_tcg.py ../cards-database

Only names, numbers, sets, years and versions are taken: no card text and no pictures. The files are read as text, and nothing in that repository is run.
Collections store entry ids, so a rebuild that would lose one is refused.
"""
from __future__ import annotations
import re, sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from finder.tcg import load

TOKEN = re.compile(r"""\s+|//[^\n]*|/\*.*?\*/|(?P<s>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)|(?P<n>-?\d+(?:\.\d+)?)|(?P<i>[A-Za-z_$][\w$]*)|(?P<p>[{}\[\]:,+])""", re.S)
HAVE = {("PMCG1", 6)}       # the Japanese Base Set Charizard already has its own two entries, with pictures
# Slips in the source: a Pokédex number or name that belongs to another card.
DEX = {("2021swsh", "12"): [390], ("mfb", "22"): [101], ("mfb", "31"): [131], ("SV-P", "132"): [569], ("S6K", "017"): [883], ("S6K", "072"): [883]}
NAME = {("xyp", "XY153"): "Ho-Oh", ("VS1", "087"): "Karen's Rapidash",
        # These four are in another order there. Pokumon, Card Rush and Yuyu-tei all give the numbers this way (read 31 December 2026).
        ("S8", "126"): "パワータブレット", ("S8", "127"): "トレーニングコート", ("S8", "128"): "基本草エネルギー", ("S8", "129"): "基本炎エネルギー"}
SIZE = {"SM7a": 60}         # printed over 060 on the cards, 50 there
WORDS = {"true": True, "false": False, "undefined": None, "null": None}


def tokens(t: str, i: int):
    while i < len(t):
        m = TOKEN.match(t, i)
        if not m: raise ValueError(f"unexpected {t[i:i + 20]!r}")
        i = m.end()
        if m.lastgroup: yield m.lastgroup, m[m.lastgroup]


class Reader:
    def __init__(self, text: str, start: int): self.t = tokens(text, start); self.back = []
    def next(self): return self.back.pop() if self.back else next(self.t)

    def value(self):
        k, v = self.next()
        if k == "s":
            v = re.sub(r"\\u([0-9a-fA-F]{4})|\\(.)", lambda m: chr(int(m[1], 16)) if m[1] else {"n": "\n", "t": "\t"}.get(m[2], m[2]), v[1:-1], flags=re.S)
            n = self.next()
            if n == ("p", "+"): return v + self.value()
            self.back.append(n); return v
        if k == "n": return float(v) if "." in v else int(v)
        if k == "i": return WORDS.get(v)            # any other name is an import, which we look up ourselves
        if v == "[":
            out = []
            while (n := self.next()) != ("p", "]"):
                if n != ("p", ","): self.back.append(n); out.append(self.value())
            return out
        if v == "{":
            out = {}
            while (n := self.next()) != ("p", "}"):
                if n == ("p", ","): continue
                key = n[1][1:-1] if n[0] == "s" else n[1]; c = self.next()
                if c == ("p", ":"): out[key] = self.value()
                else: self.back.append(c)
            return out
        raise ValueError(f"unexpected {v!r}")


def read(p: Path) -> dict:
    t = p.read_text(encoding="utf-8"); m = re.search(r"const\s+\w+\s*:\s*(?:Card|Set|Serie)\s*=\s*(?=\{)", t)
    if not m: raise ValueError("no card or set in it")
    return Reader(t, m.end()).value()


def versions(v, lang: str) -> list[str]:
    """Each version as words joined by +, for example holo+shadowless+1st-edition. No list means the version is unknown."""
    if isinstance(v, dict): v = [dict(type=k) for k, on in v.items() if on and k in ("normal", "reverse", "holo")]
    out = []
    for d in v or []:
        if d.get("languages") and lang not in d["languages"]: continue
        size = d.get("size"); words = [d["type"], *([f"foil:{d['foil']}"] if d.get("foil") else []), *([d["subtype"]] if d.get("subtype") else []), *([size] if size and size != "standard" else []), *(f"stamp:{s}" for s in d.get("stamp") or [])]
        w = "+".join(re.sub(r"\s+", "-", x.strip().lower()) for x in words)
        if w not in out: out.append(w)
    return out


def main(root: Path, out: Path):
    lines, bad, n = ["# Official Pokémon Trading Card Game cards, English and Japanese. Written by build_tcg.py from TCGdex (MIT licence, see tcg-LICENSE.txt); don't edit by hand.",
                      "# @ language | set id | set name | year | cards in the set | folder in the TCGdex repository", "# number | name | Pokédex numbers | versions"], [], 0
    for top, lang in (("data", "en"), ("data-asia", "ja")):
        for sp in sorted((root / top).glob("*/*.ts")):
            if "Pocket" in sp.parent.name or not sp.with_suffix("").is_dir(): continue          # Pocket is a phone game: there is no card to own
            s = read(sp); rel = s.get("releaseDate"); rel = rel.get(lang) if isinstance(rel, dict) else rel; name = s["name"].get(lang) or s["name"].get("en") or s["id"]; cards = []
            for f in sorted(sp.with_suffix("").glob("*.ts"), key=lambda f: [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", f.stem) if x]):
                try: c = read(f)
                except (ValueError, StopIteration) as e: bad.append(f"{f.relative_to(root)}: {e}"); continue
                if not (c.get("name") or {}).get(lang) or any((s["id"], d) in HAVE for d in c.get("dexId") or []): continue
                name1 = NAME.get((s["id"], f.stem)) or " ".join(c["name"][lang].replace("|", "/").split()) + (" LV.X" if c.get("stage") == "LEVEL-UP" and "LV.X" not in c["name"][lang].upper() else ""); dex = DEX.get((s["id"], f.stem)) or c.get("dexId") or []
                cards.append(" | ".join([f.stem, name1, ",".join(dict.fromkeys(str(int(d)) for d in dex)), ", ".join(versions(c.get("variants"), lang))]).rstrip())
            if cards: n += len(cards); lines += ["", f"@ {lang} | {s['id']} | {name} | {(rel or '')[:4]} | {SIZE.get(s['id']) or (s.get('cardCount') or {}).get('official') or 0} | {quote(str(sp.with_suffix('').relative_to(root).as_posix()))}", *cards]
    new = out.with_suffix(".new"); new.write_text("\n".join(lines) + "\n", encoding="utf-8"); gone = {c.id for c in load(out)} - {c.id for c in load(new)} if out.exists() else set()
    if gone: raise SystemExit(f"Not replaced: {len(gone):,} entry ids would disappear, such as {', '.join(sorted(gone)[:5])}. Saved collections use them. The new list is in {new.name}.")
    new.replace(out); print(f"{n:,} cards"); print("Not read:", *bad, sep="\n  ") if bad else None


if __name__ == "__main__": main(Path(sys.argv[1]), Path(__file__).with_name("tcg.txt"))
