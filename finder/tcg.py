"""Reads the official cards: tcg.txt, one entry for every known version (see data/build_tcg.py), and tcg_more.txt, cards missing there.
tcg_checked.txt says which English cards a second project lists the same way, tcg_ja_names.txt gives Japanese cards their English names."""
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
ENGLISH = " The English name comes from CardCorpus (CC BY 4.0)."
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


# Players whose signature is printed on the gray bordered cards of the World Championships decks. TCGdex lists the signatures as stamps.
SIGNED = {re.sub(r"[^a-z]+", " ", n.lower()): n for n in """Akira Miyazaki, Chase Moloney, Chris Fulop, Christopher Kan, Curran Hill, David Cohen, Dylan Lefavour, Gabriel Fernandez, Gustavo Wada, Hiroki Yano, Igor Costa, Jason Klaczynski, Jason Martinez, Jeremy Maron, Jeremy Scharff-Kim, Jesse Parker, Jimmy Ballard, Jose Cruz Galindo-Resendiz, Jun Hasebe, Kevin Nguyen, Liao Fu Guan, Michael Gonzalez, Michael Pramawat, Miska Saari, Mychael Bryan, Paul Atanassov, Reed Weichler, Ross Cawthon, Sakuya Ota, Shao Tong Yen, Shuto Itagaki, Stephen Silvestro, Takashi Yoneda, Tom Roos, Tristan Robinson, Tsubasa Nakamura, Tsuguyoshi Yamato, Yuka Furusawa, Yuta Komatsuda, Zachary Bokhari""".split(", ")}


def _version(code: str) -> tuple[dict[str, str], str]:
    """holo+shadowless+stamp:1st-edition -> its facts, and the words for the title."""
    f: dict[str, str] = {}; printing, marks = [], []
    for w in code.split("+"):
        kind, _, x = w.partition(":"); x = x.replace("-", " ")
        if w in FINISH: f["finish"] = FINISH[w]
        elif kind == "foil": f["finish"] = f"{f['finish']}, {x} pattern"
        elif w == "jumbo": f["size"] = "jumbo"
        elif w == "stamp:1st-edition": printing.append("1st edition")
        elif kind == "stamp": marks.append(f"{SIGNED[x]}'s signature, World Championships deck" if x in SIGNED else f"{x} stamp")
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
    english: dict[tuple[str, str], list[str]] = {}; named = path.with_name("tcg_ja_names.txt")
    if path.name == "tcg.txt" and named.exists():
        for l in named.read_text(encoding="utf-8").splitlines():
            if l[:1] == "@": k = l[2:]
            elif l[:1] not in ("", "#"): num, *rest = (x.strip() for x in (l + " | | ").split("|")[:4]); english[k, num] = rest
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
        en, ja, species = english.get((sid, num), ("", "", "")) if lang == "ja" and not who else ("", "", "")      # finder/names.py can't read the Japanese name, so a second list gives the English one
        if species: who = [EN[int(d) - 1] for d in species.split(",")]
        ok = bool(also) and re.sub(r"^([A-Za-z]*)0+(?=\d)", r"\1", num).upper() not in but
        shown = f"{trainer} ({name})" if trainer else _named(name, who) if odd else name if lang == "en" or not who or name.isascii() or not re.search(r"[ぁ-ヿ一-鿿]", name) else f"{' & '.join(who)} ({name})"; no = num + of if num.isdigit() else num
        if en: shown = en if ja == "none" else f"{en} ({ja or name})"
        if sid in printed: no = printed[sid][1][num]
        facts = dict(base)
        if who: facts["character"] = fact(" & ".join(who), ok)
        if not plain: facts["card_number"] = Fact(no, "documented", printed[sid][0]) if sid in printed else fact(no, ok)
        stem = f"tcg-{lang}-{sid}-{num}".lower()
        for code in codes.split(", "):
            f, words = _version(code) if code else ({}, ""); iid = re.sub(r"[^a-z0-9!?]+", "-", f"{stem}-{code}".lower()).strip("-")
            out.append(Collectible(iid, f"{shown}{'' if plain else ' ' + no}, {label}" + (f" ({words})" if words else ""), "tcg", facts | {k: fact(v) for k, v in f.items()}, notes=(note + (ENGLISH if en else MISNAMED if odd and not who and shown == name else "") + (" CardCorpus gives every card of these decks as not holo, so the finish is doubtful." if f.get("finish", "").startswith("holo") and "World Championships deck" in words else "")).replace("  ", " ").strip()))
    return out


CORPUS = "https://github.com/cardcorpus/pokemon-card-dataset/blob/main/v1/sets/{}.json"
TONGUES = {"english": "English", "japanese": "Japanese", "korean": "Korean", "thai": "Thai", "indonesian": "Indonesian", "zh-hans": "Simplified Chinese", "zh-hant": "Traditional Chinese"}
FOIL = (("first edition ", "", "1st edition"), ("no rarity ", "", "no rarity symbol"), ("unlimited ", "", "unlimited"), ("non holo", "not holo", ""), ("mirror holo", "mirror holo", ""), ("mirage holo", "mirage holo", ""), ("reverse cosmos holo", "reverse holo, cosmos pattern", ""), ("reverse holo", "reverse holo", ""),
        ("cosmos holo", "holo, cosmos pattern", ""), ("speckle holo", "holo, speckle pattern", ""), ("holo", "holo", ""), ("glossy", "glossy", ""),
        ("no e reader ", "", "no e-Reader border"), ("vertical line holo", "holo, vertical line pattern", ""), ("vertical line reverse holo", "reverse holo, vertical line pattern", ""), ("crosshatch holo", "holo, crosshatch pattern", ""), ("sheen holo", "holo, sheen pattern", ""), ("tinsel holo", "holo, tinsel pattern", ""), ("water web holo", "holo, water web pattern", ""))

ODD = {"energy symbol": "Energy symbol pattern", "poke ball": "Poké Ball pattern", "master ball": "Master Ball pattern", "stars": "star pattern", "rotary": "rotary pattern", "nintedo error": '"Nintedo" error', "tane text print": "たね spelled out", "ken sugimori illustrator error": "Ken Sugimori credited by mistake"}


def _corpus_version(code: str) -> dict[str, str]:
    """non-holo-battle-festa-2013-stamp -> its facts. "plain" says nothing about the finish, so it stays unknown."""
    w = code.replace("-", " "); f: dict[str, str] = {}; printing = []
    for start, finish, print_ in FOIL:
        if (w + " ").startswith(start + ("" if start.endswith(" ") else " ")):
            w = w[len(start):].strip()
            if finish and "finish" not in f: f["finish"] = finish
            if print_: printing.append(print_)
    if w.endswith("jumbo"): f["size"] = "jumbo"; w = w[:-5].strip()
    if w.startswith("jumbo ") and w.endswith(" stamp"): f["size"] = "jumbo"; w = w[6:]
    if w.endswith((" stamp", " logo")): f["marks"] = re.sub(r"\d(Nd|Rd|St|Th)\b", lambda m: m[0].lower(), w[:-5].title()).replace("Pokemon", "Pokémon").replace("Pokekyun", "PokéKyun").replace("Corocoro", "CoroCoro").replace("Play Pok", "Play! Pok").replace("Jack O Lantern", "jack-o'-lantern").replace(" Silhouette", " silhouette").replace(" Circle", " circle").replace(" Tail", " tail").replace("Xy Z", "XY&Z").replace("Champion ", "Champion, ").replace(" Place ", " place, ") + w[-5:]
    elif w and w != "plain": printing.append(ODD.get(w, w))
    if printing: f["printing"] = ", ".join(printing)
    return f


def cardcorpus(path: Path) -> list[Collectible]:
    """Promos, decks and special cards from CardCorpus (see data/build_cardcorpus.py)."""
    out, made, seconds = [], {}, []
    for l in path.read_text(encoding="utf-8").splitlines():
        if not l or l[0] == "#": continue
        if l[0] == "@":
            sid, label, name = l[2:].split(" | "); name = name if "/" in name else f"japanese/{name}"; tongue = name.partition("/")[0]; src = CORPUS.format(name); made, seconds, told = {}, [], []
            base = {k: Fact(v, "documented", src) for k, v in (("product", "Pokémon Trading Card Game"), ("set_name", label), ("language", TONGUES[tongue]))}; continue
        if l[0] == "&":
            url, nos = l[2:].split(" | "); names = nos.startswith("names"); nos = nos.removeprefix("names").strip() or "all"; seconds.append((url, names, None if nos == "all" else {i for p in nos.split(", ") for a, _, b in [p.partition("-")] for i in range(int(a), int(b or a) + 1)})); continue
        if l[0] == "=": k, v = l[2:].split(" | "); base[k] = Fact(v, "documented", src); continue
        if l[0] == "?": told.append(l[2:]); continue
        cid, no, ja, en, dex, year, code, where, which, says, lang, dexno, order = [x.strip() for x in (l + "|" * 12).split("|")][:13]
        n = int(m[0]) if (m := re.match(r"\d+", no)) else None; agree = [(u, names) for u, names, nos in seconds if nos is None or n in nos]; also = tuple(u for u, _ in agree)
        def fact(v, also=()): return made.get((v, also)) or made.setdefault((v, also), Fact(v, "documented", src, list(also)))
        who = [EN[int(d) - 1] for d in dex.split(",") if d and 0 < int(d) <= len(EN)] or characters(en); f = _corpus_version(code); facts = dict(base) | ({"year": fact(year)} if year else {})
        if lang: facts["language"] = fact(lang)
        if who: facts["character"] = fact(" & ".join(dict.fromkeys(who)), also)
        if which.endswith("signature"):
            if f.pop("marks", "") == "Gold Signature stamp": which += " in gold"
            facts["marks"] = fact(which)
        if not dexno: facts["card_number"] = fact(no or "none printed", tuple(u for u, names in agree if not names) if no else ())
        given = where.split("; ")[0]; words = [x for x in ("" if no else given, lang, which, "" if no else year, *f.values()) if x]
        note = f"Card facts from CardCorpus (CC BY 4.0). {says + ' ' if says else 'Given out: ' + where + '. ' if where else ''}{'' if no else 'Its only number is the Pokédex one. ' if dexno else 'The card prints no number of its own. '}{f'Its small mark gives its place in the order of play: {order}. ' if order else ''}{' '.join(told)}"
        out.append(Collectible(re.sub(r"[^a-z0-9]+", "-", f"tcg-{dict(english='en', japanese='ja', korean='ko', thai='th', indonesian='id').get(tongue, tongue)}-{sid}-{cid}".lower()).strip("-"), f"{en}{f' ({ja})' if ja else ''}{' ' + no if no else ''}, {label}" + (f" ({', '.join(words)})" if words else ""), "tcg", facts | {k: fact(v) for k, v in f.items()}, notes=note.strip()))
    return out
