"""Reads the official cards: tcg.txt, one entry for every known version (see data/build_tcg.py), and tcg_more.txt, cards missing there.
tcg_checked.txt says which English cards a second project lists the same way."""
from __future__ import annotations
import re
from pathlib import Path
from .names import EN, characters
from .schema import Collectible, Fact

REPO = "https://github.com/tcgdex/cards-database/tree/master/"
LANGUAGE = {"en": "English", "ja": "Japanese"}
FINISH = {"normal": "not holo", "holo": "holo", "reverse": "reverse holo"}
UNNUMBERED = re.compile(r"ja (?:PMCG\d|neo\d|DP[1-5][ab]?)|\w\w miscp")      # nothing but the Pokédex number is printed on these
NOTE = "Card facts from TCGdex. "
SEREBII = "The name and number come from a list on Serebii.net, which doesn't say which versions exist. "
BULBAPEDIA = "The name and place in the set come from a list on Bulbapedia, which doesn't say which versions exist. Small symbols after a name (G, GL, EX) may be missing. "
POKEWIKI = "The name and place in the set come from a list on PokéWiki, in German, which doesn't say which versions exist. "
MISNAMED = " The Japanese name in this list looks machine translated, so it may differ from the card."
SECOND = "https://github.com/PokemonTCG/pokemon-tcg-data/blob/master/cards/en/{}.json"
# TCGdex's Japanese names for these sets are machine translations (Weezing became "pee"), so a Pokémon is named from its Pokédex number and the words around it from this list.
TRANSLATED = re.compile(r"neo\d|E\d|VS1|web1|PCG\d")
AROUND = [(re.compile(rx, re.I), en) for rx, en in ((r"^フォークナー", "Falkner's"), (r"^Bugsy", "Bugsy's"), (r"^ホイットニー", "Whitney's"), (r"^(?:モーティ|Morty)", "Morty's"), (r"^(?:ジャスミン|Jasmine)", "Jasmine's"), (r"^チャック", "Chuck's"),
    (r"^プライス", "Pryce's"), (r"^クレア", "Clair's"), (r"^サブリナ", "Sabrina's"), (r"^ミスティ", "Misty's"), (r"^エリカ", "Erika's"), (r"^ジャニーン", "Janine's"), (r"^ブロック", "Brock's"), (r"^ブレイン", "Blaine's"), (r"^(?:コガ|Koga)", "Koga's"), (r"^ブルーノ", "Bruno's"),
    (r"^ウィル", "Will's"), (r"^(?:カレン|Karen)", "Karen's"), (r"^ランス", "Lance's"), (r"^Surge", "Lt. Surge's"), (r"^(?:ロケット|Rocket)", "Rocket's"), (r"^ホロン", "Holon's"))]

# Trainer cards whose Japanese name has a Pokémon's name inside it, or a word spelled like one (ファイヤー is Moltres, クラブ is Krabby). The names are those of the
# English cards, checked against each card's page on Serebii.net on 31 December 2026. Only the last has no English card yet: that is Serebii's own name for it.
TRAINER = {"アルセウスフォン": "Arc Phone", "キャンプファイヤー": "Kindler", "ファイヤーメモリ": "Fire Memory", "ブルーの探索": "Green's Exploration", "ポケモンだいすきクラブ": "Pokémon Fan Club", "リーリエのピッピ人形": "Lillie's Poké Doll",
           "ロトムじてんしゃ": "Rotom Bike", "ロトム図鑑": "Rotom Dex", "ロトム図鑑 ポケファインダーモード": "Rotom Dex—Poké Finder Mode", "メガレックウザキャップ": "Mega Rayquaza Cap"}


def _named(name: str, who: list[str]) -> str:
    owner = next((en for rx, en in AROUND if rx.match(name) and re.search(r"の|は|'s", name)), "")
    if not who: return f"{owner} Technical Machine {m[1]}" if owner and (m := re.search(r"(?:テクニカルマシン|Technical Machine ?)(\d+)", name)) else name
    kind = "Dark" if re.match(r"暗い|ダーク|Dark ", name) else "Light" if re.match(r"軽い|ライト|Light ", name) else "Shining" if re.match(r"輝く|Shining ", name) else ""
    after = [w for w, on in (("ex", re.search(r"ex(?:（|$)", name, re.I) and not re.search(r"[a-z]{3}ex(?:（|$)", name)), ("★", re.search(r"の星|スター（", name)), ("δ", "デルタ種" in name)) if on]
    return " ".join(x for x in (owner, kind, " & ".join(who), *after) if x)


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


def _lines(path: Path):
    """The file's lines. In tcg_more.txt "12: Name, Name" stands for the cards 12, 13 and so on, whose versions are unknown."""
    for l in path.read_text(encoding="utf-8").splitlines():
        if not l or l[0] == "#": continue
        if m := re.match(r"(\w+): (.+)", l):
            names = m[2].split(", ")
            yield from (f"{int(m[1]) + i:03} | {n} | | " for i, n in enumerate(names)) if m[1].isdigit() else [f"{m[1]} | {names[0]} | | "]
        else: yield l


def load(path: Path) -> list[Collectible]:
    out, made, checked, printed = [], {}, {}, {}; second = path.with_name("tcg_checked.txt")
    if path.name == "tcg.txt" and second.exists():
        for l in second.read_text(encoding="utf-8").splitlines():
            if l[:1] == "=": k, there, nos = l[2:].split(" | "); printed[k] = (SECOND.format(there), dict(x.split() for x in nos.split(", ")))
            elif l[:1] not in ("", "#"): k, there, but = (x.strip() for x in (l + " | ").split("|")[:3]); checked[k] = (SECOND.format(there), set(but.split()))
    for l in _lines(path):
        if l[0] == "@":
            lang, sid, name, year, count, folder = l[2:].split(" | "); src = folder if folder.startswith("https:") else REPO + folder; made = {}
            also, but = checked.get(sid, ("", ())) if lang == "en" else ("", ()); odd = src.startswith(REPO) and lang == "ja" and bool(TRANSLATED.fullmatch(sid))
            def fact(v, ok=False): return made.get((v, ok)) or made.setdefault((v, ok), Fact(v, "documented", src, [also] if ok else []))         # the same facts recur all through a set, so they are shared
            label = name if lang == "en" or name == sid else f"{name} ({sid})"
            base = {"product": fact("Pokémon Trading Card Game"), "set_name": fact(label), "language": fact(LANGUAGE[lang])} | ({"year": fact(year)} if year else {})
            plain = bool(UNNUMBERED.fullmatch(f"{lang} {sid}")); of = "" if count == "0" or "Promo" in name else "/" + count
            note = (NOTE if src.startswith(REPO) else SEREBII if "serebii" in src else BULBAPEDIA if "bulbagarden" in src else POKEWIKI if "pokewiki" in src else "Which versions exist isn't listed. ") + ("The number in this list is a place in the set and isn't printed on the card." if plain else "The card prints the number of the older card it copies, not its place in this set." if sid in printed else "")
            continue
        num, name, dex, codes = (x.strip() for x in l.split("|")); trainer = TRAINER.get(name) if lang == "ja" else None; who = [EN[int(d) - 1] for d in dex.split(",") if d and 0 < int(d) <= len(EN)] or characters(trainer or name)
        ok = bool(also) and re.sub(r"^([A-Za-z]*)0+(?=\d)", r"\1", num).upper() not in but
        shown = f"{trainer} ({name})" if trainer else _named(name, who) if odd else name if lang == "en" or not who or name.isascii() or not re.search(r"[ぁ-ヿ一-鿿]", name) else f"{' & '.join(who)} ({name})"; no = num + of if num.isdigit() else num
        if sid in printed: no = printed[sid][1][num]
        facts = dict(base)
        if who: facts["character"] = fact(" & ".join(who), ok)
        if not plain: facts["card_number"] = Fact(no, "documented", printed[sid][0]) if sid in printed else fact(no, ok)
        stem = f"tcg-{lang}-{sid}-{num}".lower()
        for code in codes.split(", "):
            f, words = _version(code) if code else ({}, ""); iid = re.sub(r"[^a-z0-9!?]+", "-", f"{stem}-{code}".lower()).strip("-")
            out.append(Collectible(iid, f"{shown}{'' if plain else ' ' + no}, {label}" + (f" ({words})" if words else ""), "tcg", facts | {k: fact(v) for k, v in f.items()}, notes=(note + (MISNAMED if odd and not who and shown == name else "")).replace("  ", " ").strip()))
    return out
