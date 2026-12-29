"""What the search page filters and sorts by, worked out from the facts each entry already has. An unknown stays None, and the page sorts it last."""
from __future__ import annotations
from .names import EN, JA, characters
from .schema import OWNER, Collectible

DEX = {n: i for i, n in enumerate(EN, 1)}
RESTS = ["none", "some", "all"]      # see Collectible.bulbapedia()
KINDS = ["Cards", "Stickers", "Arcade pieces", "Discs and coins", "Plush", "Figures and toys", "Other items", "TCG cards"]        # new ones go at the end, because rows hold positions in this list
CARD, STICKER, ARCADE, DISC, PLUSH, FIGURE, OTHER, TCG = range(len(KINDS))
# family -> what the page calls it, and its product type unless the product name says otherwise
LINES = {"snack": ("Food and snack extras", CARD), "topps": ("Topps", CARD), "amada": ("Amada and Ensky", STICKER), "arcade": ("Arcade games", ARCADE), "merlin": ("Merlin", CARD), "figure": ("Figures and models", FIGURE),
         "lamincard": ("Lamincards", CARD), "artbox": ("Artbox", CARD), "plush": ("Plush toys", PLUSH), "toy": ("Toys", FIGURE), "sealgum": ("Seal gum", STICKER), "carddass": ("Carddass", CARD), "sealdass": ("Sealdass", STICKER), "meiji": ("Meiji", CARD), "burgerking": ("Burger King", CARD),
         "topsun": ("Topsun", CARD), "promo": ("Japanese card game promos", TCG), "tazo": ("Tazos", DISC), "panini": ("Panini", CARD), "coin": ("Battling coins", DISC), "pokepark": ("PokéPark", TCG), "transit": ("Trains and transit", OTHER),
         "jbase": ("Japanese Base Set", TCG), "tcg": ("Pokémon Trading Card Game", TCG), "playingcard": ("Playing cards and hanafuda", CARD), "scratch": ("Tomy scratch cards", CARD), "capsule": ("Capsule toys", FIGURE), "other": ("Other Japanese cards and stickers", CARD)}


def kind(c: Collectible) -> int:
    p = (c.get("product") or "").lower()
    if any(w in p for w in ("sticker", "seal")): return STICKER
    if c.family == "burgerking" and "toy" in p: return FIGURE
    if c.family == "pokepark" and "edy" in p: return CARD          # electronic money cards, not game cards
    return LINES.get(c.family, ("", OTHER))[1]


def line(c: Collectible) -> str: return LINES[c.family][0] if c.family in LINES else c.family.replace("_", " ").capitalize()


def dex(c: Collectible) -> list[int]: return [DEX[n] for n in characters(c.get("character") or "")]


def number(c: Collectible) -> str | None:
    n = c.get("card_number"); return None if not n or n.startswith("none") else n


def year(c: Collectible) -> int | None:
    y = c.get("year"); return int(y) if y and y.isdigit() else None


# What tells versions of one item apart, besides its set, number and language. The version guide asks about these.
DETAILS = ["finish", "border", "back", "marks", "printing", "size"]


def details(c: Collectible) -> dict[str, str]:
    d = {k: c.get(k) for k in DETAILS if c.get(k)}
    if (c.get("card_number") or "").startswith("none"): d["number"] = "none"          # known to have no number, which is not the same as an unknown one
    return d


def rows(items) -> dict:
    """One short row an item, so the whole catalogue can be searched in the page: id, title, set, has a picture, Pokédex numbers, product type, line, year, item number, language, how far it rests on Bulbapedia (an index into RESTS), and its details (an index into the details list)."""
    sets, at, out, lines, langs, more, seen = [], {}, [], [], [None], [{}], {(): 0}
    def ix(seq, v):
        if v not in seq: seq.append(v)
        return seq.index(v)
    for c in items:
        f = next(iter(c.facts.values())); name = c.get("product") or c.title
        if c.get("set_name") and c.get("set_name") not in name: name += ", " + c.get("set_name")
        if c.get("year") and str(c.get("year")) not in name: name += f" ({c.get('year')})"
        if name not in at: at[name] = len(sets); sets.append(dict(name=name, url="" if f.source == OWNER else f.source, reported=f.status == "reported", notes=c.notes, count=0, maker=c.get("maker") or ""))
        sets[at[name]]["count"] += 1
        d = details(c); key = tuple(d.items())
        if key not in seen: seen[key] = len(more); more.append(d)
        out.append([c.id, c.title, at[name], int(bool(c.images)), dex(c), kind(c), ix(lines, line(c)), year(c), number(c), ix(langs, c.get("language")), RESTS.index(c.bulbapedia()), seen[key]])
    return dict(sets=sets, items=out, kinds=KINDS, lines=lines, languages=langs, details=more, names=EN, names_ja=JA)
