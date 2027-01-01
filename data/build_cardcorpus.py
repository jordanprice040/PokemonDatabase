"""Rebuilds data/cardcorpus.txt from a copy of https://github.com/cardcorpus/pokemon-card-dataset (CC BY 4.0, credit "CardCorpus").

    git clone --depth 1 https://github.com/cardcorpus/pokemon-card-dataset ../pokemon-card-dataset
    python data/build_cardcorpus.py ../pokemon-card-dataset

Japanese promos and special cards that the other lists lack. Only names, numbers, sets, years, versions and where a card was given out are taken: no card text and no pictures.
Collections store entry ids, so a rebuild that would lose one is refused.
"""
from __future__ import annotations
import json, re, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from finder.tcg import cardcorpus

# Its name for the set -> the short name in our ids (its own name where there is none).
SETS = {"platinum-promos": "DPt-P", "legend-promos": "L-P", "black-white-promos": "BW-P", "xy-promos": "XY-P", "sun-moon-promos": "SM-P", "p-promos": "P", "t-promos": "T", "play-promos": "PLAY", "j-promos": "J", "ppp-promos": "PPP",
        "promo-card-pack-25th-anniversary-edition": "S8a-P"} | dict.fromkeys("""miscellaneous-promos corocoro-comics how-i-became-a-pokemon-card all-card-calendar-1998 tropical-mega-battle vending-series-0-1997-world-hobby-fair vending-sheet-1 vending-sheet-2
        vending-sheet-3 southern-islands neo-premium-file-1 neo-premium-file-2 neo-premium-file-3 pikachu-world-collection pikachu-s-new-friends leaders-pokemon-movie-limited-edition theater-limited-vs-pack mcdonald-s-pokemon-e-minimum-pack
        movie-commemoration-random-pack movie-commemoration-vs-pack movie-commemoration-vs-pack-sky-splitting-deoxys movie-commemoration-vs-pack-aura-s-lucario movie-commemoration-vs-pack-sea-s-manaphy 10th-movie-commemoration-set
        11th-movie-commemoration-set melee-pokemon-scramble pokepark-blue pokepark-forest 2009-energies mega-evolution-energies""".split())
# Sets another list has most of: only the numbers it lacks, under the set name already used there.
REST = {"sword-shield-promos": ("S-P", "S-P"), "scarlet-violet-promos": ("SV-P", "スカーレット&バイオレット プロモカード (SV-P)"), "mega-evolution-promos": ("M-P", "メガ プロモカード (M-P)")}
HAVE = {("miscellaneous-promos", "ancient-mew", "cosmos-holo")}         # already in tcg.txt
# Lists elsewhere that give the same names for the same numbers, compared on 1 January 2027.
SEREBII, POKEWIKI, BULBAPEDIA = "https://www.serebii.net/card/{}/", "https://www.pokewiki.de/{}_(TCG)", "https://bulbapedia.bulbagarden.net/wiki/{}_(TCG)"
CHECKED = {"DPt-P": [(SEREBII.format("dpt-p"), "1-51")], "L-P": [(SEREBII.format("lpromos"), "1-79")], "P": [(SEREBII.format("ppromos"), "1-47")],
           "BW-P": [(SEREBII.format("bwpromo"), "1-24, 32-131"), (POKEWIKI.format("BW-P_Promotional_cards"), "132-236")],
           "XY-P": [(SEREBII.format("xypromo"), "1-123"), (POKEWIKI.format("XY-P_Promotion_Cards"), "124-266")],
           "SM-P": [(SEREBII.format("smpromo"), "1-15, 17-136"), (POKEWIKI.format("SM-P_Promotion_Cards"), "137-292")],
           "vending-sheet-1": [(SEREBII.format("vendingmachineset1"), "all")], "vending-sheet-2": [(BULBAPEDIA.format("Vending_Machine_cards"), "all")]}
LANGUAGE = re.compile(r"^An? (?!Japanese)(\w+)-language")
VERSION = (re.compile(r"[Tt]his is the (boy|girl)'s"), re.compile(r"design(?:, by [^,]+,)? won in (?:Shogakukan's )?(.+?)(?:\s\(|,|\.)"), re.compile(r"card of the magazine (.+?) \("))
REGION = re.compile(r"^The (\S+(?: and \S+)?) (?:card|version) of")
GROUP = re.compile(r"\b(Secret Super Battle|Tropical Mega Battle|(?:junior|senior|masters|open|elementary)(?:[ -]school)? (?:division|league|class))\b", re.I)


def first(text: str) -> str:
    """The first sentence. A full stop after an abbreviation or a number doesn't end it."""
    return re.split(r"(?<=[^.\s]{3}[.!?])\s+(?=[A-Z])", text.strip().replace("\n", " "))[0].replace("|", "/")


def lines(folder: Path, name: str, sid: str, label: str | None, have: set[str]) -> list[str]:
    d = json.loads((folder / f"v1/sets/japanese/{name}.json").read_text(encoding="utf-8")); en, ja = d["englishName"], d["name"]
    label = label or (f"{en} ({sid})" if sid != name else f"{en} ({ja})" if re.search("[ぁ-ヿ一-鿿]", ja) else en)
    out = [f"@ {sid} | {label} | {name}", *(f"& {u} | {n}" for u, n in CHECKED.get(sid, []))]; rows, who = [], []
    for c in d["cards"]:
        no = (c.get("number") or {}).get("printed") or ""; text = (c.get("description") or {}).get("text", "")
        dexno = no.startswith("No. ") and int(no[4:]) in [s["id"] for s in c.get("species") or []]
        if no.startswith("No. ") or not re.search(r"\d|^[A-Z]{3}$", no): no = ""          # a Pokédex number, or a place in the list
        if no and re.sub(r"\D.*", "", no).lstrip("0") in have: continue
        title = re.sub(r"^.*\[(.+)\]$", r"\1", c["englishName"]) if re.match("[ぁ-ヿ一-鿿]", c["englishName"]) else c["englishName"]
        for v in sorted(c["variants"], key=lambda v: v["id"] != c.get("defaultVariant")):
            if (name, c["id"], v["id"]) in HAVE or "champions-league-2027" in v["id"]: continue      # that season is still being played, so not all of its copies exist yet
            stamped = re.search(r"-(20\d\d)-", v["id"]); year = c["released"]["date"][:4]
            where = [x["name"] for x in v.get("distributions") or []]; extra = [m[1] for m in (REGION.match(text), GROUP.search(first(text)), *(x.search(text) for x in VERSION)) if m and not no]
            extra = [{"boy": "boy's version", "girl": "girl's version"}.get(x, x) for x in extra]
            rows.append([c["id"] + ("" if v["id"] == c.get("defaultVariant") else "+" + v["id"]), no, c["name"] if c["name"] != title and re.search("[ぁ-ヿ一-鿿]", c["name"]) else "", title, ",".join(str(s["id"]) for s in c.get("species") or []),
                         "" if stamped and stamped[1] != year else year, v["id"], "; ".join(where), ", ".join(x for x in extra if x not in where), "" if no and where else first(text), m[1] if (m := LANGUAGE.match(text)) else "", "dex" if dexno else ""])
            who.append("" if "Illust Contest" in "; ".join(where) else c.get("credit") or "")        # not the names of people who won a colouring contest
    same = Counter(tuple(r[1:9]) for r in rows); pairs = Counter((*r[1:9], a) for r, a in zip(rows, who)); seen = set(); keep = []
    for r, artist in zip(rows, who):              # two cards that read the same: the artist printed on them tells them apart
        key = tuple(r[1:9])
        if same[key] > 1 and (n := pairs[(*key, artist)]) > 1: why = f"{n} cards that the list doesn't tell apart"      # kept as one entry that says so
        else: why = f"art by {artist}" if same[key] > 1 and artist else ""
        r[8] = ", ".join(x for x in (r[8], why) if x)
        if tuple(r[1:9]) in seen: continue
        seen.add(tuple(r[1:9])); keep.append(r)
    return out + [" | ".join(x.replace("|", "/") for x in r).rstrip(" |") for r in keep] + [""]


def main(folder: Path, out: Path) -> None:
    have: dict[str, set[str]] = {}
    for l in out.with_name("tcg.txt").read_text(encoding="utf-8").splitlines():
        if l[:1] == "@": sid = l[2:].split(" | ")[1]
        elif l and l[0] != "#": have.setdefault(sid, set()).add(re.match(r"0*(\w*)", l)[1])
    text = ["# Made by data/build_cardcorpus.py from https://github.com/cardcorpus/pokemon-card-dataset (CC BY 4.0). Don't edit by hand.",
            "# @ set | set name | its file there          & another list with the same names | numbers compared",
            "# id | number printed on the card | Japanese name | English name | Pokédex numbers | year | version | given out | which one | what the list says about it | language, if not Japanese | dex: the card prints its Pokédex number, not a card number", ""]
    for name, sid in SETS.items(): text += lines(folder, name, sid or name, None, set())
    for name, (sid, label) in REST.items(): text += lines(folder, name, sid, label, have[sid])
    old = {c.id for c in cardcorpus(out)} if out.exists() else set(); new = out.with_suffix(".new"); new.write_text("\n".join(text), encoding="utf-8")
    ids = [c.id for c in cardcorpus(new)]; gone = old - set(ids)
    if gone or len(ids) != len(set(ids)): raise SystemExit(f"Refused: {len(gone)} ids would be lost ({sorted(gone)[:5]}), {len(ids) - len(set(ids))} doubled. See {new}.")
    new.replace(out); print(f"{len(ids)} entries")


if __name__ == "__main__": main(Path(sys.argv[1]), Path(__file__).with_name("cardcorpus.txt"))
