"""Rebuilds data/cardcorpus.txt from a copy of https://github.com/cardcorpus/pokemon-card-dataset (CC BY 4.0, credit "CardCorpus").

    git clone --depth 1 https://github.com/cardcorpus/pokemon-card-dataset ../pokemon-card-dataset
    python data/build_cardcorpus.py ../pokemon-card-dataset

Japanese promos, special cards, decks and boxes that the other lists lack. Only names, numbers, sets, years, versions and where a card was given out are taken: no card text and no pictures.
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
# Decks, boxes and small sets, oldest first. Two can share a printed code, so the ids use its name for the set.
DECKS = """cerulean-city-gym-deck pewter-city-gym-deck celadon-city-gym-deck vermilion-city-gym-deck quick-starter-gift-set cinnabar-city-gym-deck saffron-city-gym-deck intro-pack-bulbasaur intro-pack-squirtle
        intro-pack-neo-chikorita intro-pack-neo-totodile pokemon-e-starter-deck mudkip-constructed-starter-deck torchic-constructed-starter-deck treecko-constructed-starter-deck flygon-constructed-starter-deck
        salamence-constructed-starter-deck aqua-deck-kit magma-deck-kit gift-box-latias gift-box-latios metagross-constructed-starter-deck venusaur-charizard-blastoise-random-constructed-starter-decks
        deoxys-constructed-starter-deck rayquaza-constructed-starter-deck black-deck-kit silver-deck-kit emerald-gift-box-deoxys emerald-gift-box-rayquaza fighting-quick-construction-pack fire-quick-construction-pack
        grass-quick-construction-pack lightning-quick-construction-pack psychic-quick-construction-pack water-quick-construction-pack feraligatr-constructed-starter-deck meganium-constructed-starter-deck
        typhlosion-constructed-starter-deck mirage-s-mew-constructed-starter-deck master-kit-bulbasaur master-kit-side-deck master-kit-torchic holon-research-tower-fire-quarter-deck holon-research-tower-lightning-quarter-deck
        holon-research-tower-water-quarter-deck mew-lucario-gift-box-crawdaunt mew-lucario-gift-box-lucario mew-lucario-gift-box-mew mew-lucario-gift-box-mightyena mew-lucario-gift-box-pokemon
        earth-s-groudon-ex-constructed-starter-deck ocean-s-kyogre-ex-constructed-starter-deck imprison-gardevoir-ex-constructed-standard-deck shockwave-tyranitar-ex-constructed-standard-deck entry-pack
        bastiodon-the-defender-rampardos-the-attacker-constructed-half-decks dialga-palkia-lv-x-constructed-standard-decks magmortar-vs-electivire-deck-kit entry-pack-08 heatran-vs-regigigas-deck-kit
        giratina-vs-dialga-deck-kit-dialga giratina-vs-dialga-deck-kit-giratina dpt-entry-pack-dialga dpt-entry-pack-giratina dpt-entry-pack-palkia dpt-gift-box-chimchar dpt-gift-box-pikachu dpt-gift-box-piplup
        dpt-gift-box-turtwig infernape-vs-gallade-sp-deck-kit-gallade infernape-vs-gallade-sp-deck-kit-infernape garchomp-vs-charizard-sp-deck-kit-charizard garchomp-vs-charizard-sp-deck-kit-garchomp
        mewtwo-lv-x-collection-pack regigigas-lv-x-collection-pack shaymin-lv-x-collection-pack arceus-lv-x-deck-grass-fire arceus-lv-x-deck-lightning-psychic battle-starter-deck-blastoise battle-starter-deck-magmortar
        battle-starter-deck-raichu battle-starter-deck-torterra leafeon-vs-metagross-expert-deck-leafeon leafeon-vs-metagross-expert-deck-metagross journey-partners beginning-set-black-white cobalion-battle-strength-deck
        terrakion-battle-strength-deck virizion-battle-strength-deck battle-theme-deck-victini beginning-set-black-white-2 reshiram-ex-battle-strength-deck zekrom-ex-battle-strength-deck battle-gift-set-thundurus-vs-tornadus
        beginning-set-pikachu garchomp-half-deck hydreigon-half-deck keldeo-battle-strength-deck national-beginning-set master-deck-build-box-ex team-plasma-powered-half-deck black-kyurem-ex-battle-strength-deck
        white-kyurem-ex-battle-strength-deck everyone-s-exciting-battle team-plasma-battle-gift-set blastoise-kyurem-ex-combo-deck mewtwo-vs-genesect-deck-kit-genesect mewtwo-vs-genesect-deck-kit-mewtwo xy-beginning-set
        xerneas-half-deck yveltal-half-deck m-charizard-ex-mega-battle-deck super-legend-set-xerneas-ex-yveltal-ex m-rayquaza-ex-mega-battle-deck emboar-ex-vs-togekiss-ex-battle-starter-set m-master-deck-build-box-power-style
        m-master-deck-build-box-speed-style noivern-break-evolution-pack raichu-break-evolution-pack golduck-break-palkia-ex-combo-deck fire-lightning-battle-strength-set grass-fighting-battle-strength-set
        water-psychic-battle-strength-set 20th-anniversary-starter-pack m-audino-ex-mega-battle-deck zygarde-ex-perfect-battle-deck decidueye-gx-incineroar-gx-primarina-gx-starter-sets premium-trainer-box
        rockruff-full-power-deck tapu-bulu-gx-enhanced-starter-set ash-vs-team-rocket-battle-set solgaleo-gx-lunala-gx-legendary-starter-set ultra-sun-ultra-moon-premium-trainer-box ultra-sun-ultra-moon-deck-build-boxes
        gx-starter-decks flareon-gx-vaporeon-gx-jolteon-gx-starter-sets tag-team-gx-premium-trainer-box trainer-battle-decks tag-team-gx-deck-build-box sun-moon-family-pokemon-card-game great-detective-pikachu
        tag-team-gx-starter-sets extra-regulation-box fighting-starter-set-v fire-starter-set-v grass-starter-set-v lightning-starter-set-v water-starter-set-v sword-shield-premium-trainer-box zacian-zamazenta-box
        v-starter-decks vmax-special-set blastoise-vmax-starter-set charizard-vmax-starter-set-december-2020 venusaur-starter-set-vmax single-strike-rapid-strike-premium-trainer-boxes
        silver-lance-jet-black-spirit-jumbo-pack-set eevee-heroes-vmax-special-set gengar-vmax-high-class-deck inteleon-vmax-high-class-deck sword-shield-family-pokemon-card-game v-union-special-card-sets
        zacian-zamazenta-vs-eternatus-special-deck-set 25th-anniversary-golden-box start-deck-100 25th-anniversary-creatures-deck charizard-vstar-vs-rayquaza-vmax-special-deck-set fuecoco-ampharos-ex-starter-set-ex
        premium-trainer-box-ex quaxly-mimikyu-ex-starter-set-ex sprigatito-lucario-ex-starter-set-ex ex-starter-set-pikachu-ex-pawmot ex-special-set sv-ex-start-decks ruler-of-the-black-flame-deck-build-box
        mewtwo-ex-starter-set-terastal skeledirge-ex-starter-set-terastal pokemon-tcg-classic-blastoise pokemon-tcg-classic-charizard pokemon-tcg-classic-venusaur svg-special-deck-set
        ancient-koraidon-ex-starter-deck-build-set future-miraidon-ex-starter-deck-build-set pokemon-card-game-battle-academy chien-pao-ex-battle-master-deck terastal-charizard-ex-battle-master-deck generations-start-decks
        battle-partners-deck-build-box ex-starter-set-steven-s-beldum-metagross-ex marnie-s-morpeko-grimmsnarl-ex-starter-set-ex premium-trainer-box-mega mega-diancie-ex-starter-set-mega
        start-deck-100-battle-collection-corociao-version eevee-ex-starter-set-ex sprigatito-meowscarada-ex-starter-set-ex zorua-zoroark-ex-starter-set-ex special-deck-set-mega aura-seeker charizard-vmax-starter-set
        grimmsnarl-vmax-starter-set dialga-ex-aegislash-ex-hyper-metal-chain-deck steelix-constructed-standard-deck tyranitar-constructed-standard-deck""".split()
# Sets another list has most of: only the numbers it lacks, under the set name already used there.
REST = {"sword-shield-promos": ("S-P", "S-P"), "scarlet-violet-promos": ("SV-P", "スカーレット&バイオレット プロモカード (SV-P)"), "mega-evolution-promos": ("M-P", "メガ プロモカード (M-P)")}
# Cards that the other lists leave out of a set they cover (the first set's Charizard is in catalog.json): its name for the set -> our set name, and its ids for the cards ("001-": all after 001).
MISSING = {"adv-expansion-pack": ("ADV1", "拡張パック (ADV1)", "darkness-energy metal-energy"),
           "pokemon-vs": ("VS1", "ポケモンカード★VS (VS1)", "142"),
           "pokemon-web": ("web1", "ポケモンカード★web (web1)", "039"),
           "bandit-ring": ("XY7", "バンデットリング (XY7)", "094 095 096 097"),
           "enhanced-expansion-pack-sun-moon": ("SM1p", "サン＆ムーン (SM1p)", "069 070 071 072 073"),
           "facing-a-new-trial": ("SM2p", "新たなる試練の向こう (SM2p)", "066"),
           "islands-await-you": ("SM2K", "キミを待つ島々 (SM2K)", "062"),
           "ultradimensional-beasts": ("SM4A", "超次元の暴獣 (SM4A)", "062"),
           "rebellion-crash": ("S2", "反逆クラッシュ (S2)", "106 107 108 109 110 111 112 113 114 115"),
           "shiny-star-v": ("S4a", "シャイニースターV (S4a)", "327 328 329 330"),
           "matchless-fighters": ("S5a", "双璧のファイター (S5a)", "096"),
           "blue-sky-stream": ("S7R", "蒼空ストリーム (S7R)", "090"),
           "25th-anniversary-collection": ("S8a", "25th アニバーサリーコレクション (S8a)", "026 027 028 030"),
           "vstar-universe": ("S12a", "VSTARユニバース (S12a)", "251 252 253 254"),
           "start-deck-100-corocoro-comic-version": ("SN", "SN", "lig"),
           "2023-pokemon-world-championships-yokohama-deck-pikachu": ("WCS23", "ポケモンワールドチャンピオンシップス2023横浜 記念デッキ「ピカチュウ」 (WCS23)", "001-")}
HAVE = {("miscellaneous-promos", "ancient-mew", "cosmos-holo")}         # already in tcg.txt
# Lists elsewhere that give the same names for the same numbers, compared on 1 January 2027.
SEREBII, POKEWIKI, BULBAPEDIA = "https://www.serebii.net/card/{}/", "https://www.pokewiki.de/{}_(TCG)", "https://bulbapedia.bulbagarden.net/wiki/{}_(TCG)"
CHECKED = {"DPt-P": [(SEREBII.format("dpt-p"), "1-51")], "L-P": [(SEREBII.format("lpromos"), "1-79")], "P": [(SEREBII.format("ppromos"), "1-47")],
           "BW-P": [(SEREBII.format("bwpromo"), "1-24, 32-131"), (POKEWIKI.format("BW-P_Promotional_cards"), "132-236")],
           "XY-P": [(SEREBII.format("xypromo"), "1-123"), (POKEWIKI.format("XY-P_Promotion_Cards"), "124-266")],
           "SM-P": [(SEREBII.format("smpromo"), "1-15, 17-136"), (POKEWIKI.format("SM-P_Promotion_Cards"), "137-292")],
           "aura-seeker": [(SEREBII.format("auraseeker"), "1-114")], "tapu-bulu-gx-enhanced-starter-set": [(SEREBII.format("startersettapubulugx"), "1-21")],
           "golduck-break-palkia-ex-combo-deck": [(SEREBII.format("breakcombodeckgolduckbreakpalkiaex"), "1-16")], "m-audino-ex-mega-battle-deck": [(SEREBII.format("perfectbattledeck60megaaudinoex"), "1-26")],
           "zygarde-ex-perfect-battle-deck": [(SEREBII.format("perfectbattledeck60zygardeex"), "1-2, 4-19")], "m-rayquaza-ex-mega-battle-deck": [(SEREBII.format("megabattledeckmrayquazaex"), "1-18")],
           "m-charizard-ex-mega-battle-deck": [(SEREBII.format("megabattledeckmcharizardex"), "1-21")], "team-plasma-powered-half-deck": [(SEREBII.format("teamplasmapowerdeck"), "1-17")],
           "hydreigon-half-deck": [(SEREBII.format("hydreigondeck"), "1-15")], "garchomp-half-deck": [(SEREBII.format("garchompdeck"), "1-7, 9-15")],
           "dialga-ex-aegislash-ex-hyper-metal-chain-deck": [(SEREBII.format("hypermetalchaindeck"), "1-18")], "master-kit-bulbasaur": [(BULBAPEDIA.format("Master_Kit"), "all")],
           "master-kit-torchic": [(BULBAPEDIA.format("Master_Kit"), "all")], "master-kit-side-deck": [(BULBAPEDIA.format("Master_Kit"), "all")],
           "entry-pack": [(BULBAPEDIA.format("Entry_Pack"), "all")], "quick-starter-gift-set": [(BULBAPEDIA.format("Quick_Starter_Gift_Set"), "all")],
           "vending-sheet-1": [(SEREBII.format("vendingmachineset1"), "all")], "vending-sheet-2": [(BULBAPEDIA.format("Vending_Machine_cards"), "all")]}
LANGUAGE = re.compile(r"^An? (?!Japanese)(\w+)-language")
VERSION = (re.compile(r"[Tt]his is the (boy|girl)'s"), re.compile(r"design(?:, by [^,]+,)? won in (?:Shogakukan's )?(.+?)(?:\s\(|,|\.)"), re.compile(r"card of the magazine (.+?) \("))
REGION = re.compile(r"^The (\S+(?: and \S+)?) (?:card|version) of")
GROUP = re.compile(r"\b(Secret Super Battle|Tropical Mega Battle|(?:junior|senior|masters|open|elementary)(?:[ -]school)? (?:division|league|class))\b", re.I)


def first(text: str) -> str:
    """The first sentence. A full stop after an abbreviation or a number doesn't end it."""
    return re.split(r"(?<=[^.\s]{3}[.!?])\s+(?=[A-Z])", text.strip().replace("\n", " "))[0].replace("|", "/")


def lines(folder: Path, name: str, sid: str, label: str | None, have: set[str], only: str = "") -> list[str]:
    d = json.loads((folder / f"v1/sets/japanese/{name}.json").read_text(encoding="utf-8")); en, ja = d["englishName"], d["name"]
    if name in DECKS and d.get("code"): label = f"{en} ({d['code']})"
    label = label or (f"{en} ({sid})" if sid != name else f"{en} ({ja})" if re.search("[ぁ-ヿ一-鿿]", ja) else en)
    out = [f"@ {sid} | {label} | {name}", *(f"& {u} | {n}" for u, n in CHECKED.get(sid, []))]; rows, who = [], []
    for c in d["cards"]:
        if only and not (c["id"] > only[:-1] if only.endswith("-") else c["id"] in only.split()): continue
        no = (c.get("number") or {}).get("printed") or ""; text = (c.get("description") or {}).get("text", "")
        dexno = no.startswith("No. ") and int(no[4:]) in [s["id"] for s in c.get("species") or []]
        if no.startswith("No. ") or not re.search(r"\d|^[A-Z]{3}$", no): no = ""          # a Pokédex number, or a place in the list
        if no and re.sub(r"\D.*", "", no).lstrip("0") in have: continue
        title = re.sub(r"^.*\[(.+)\]$", r"\1", c["englishName"]) if re.match("[ぁ-ヿ一-鿿]", c["englishName"]) else c["englishName"]
        for v in sorted(c["variants"], key=lambda v: v["id"] != c.get("defaultVariant")):
            if (name, c["id"], v["id"]) in HAVE or "champions-league-2027" in v["id"]: continue      # that season is still being played, so not all of its copies exist yet
            code = v["id"]
            if name in DECKS and v.get("printRun") == "unlimited" and "unlimited" not in code and any(x.get("edition") == "first_edition" for x in c["variants"]): code = "unlimited-" + code      # the card's other printing says 1st edition
            stamped = re.search(r"-(20\d\d)-", v["id"]); year = c["released"]["date"][:4]
            where = [x["name"] for x in v.get("distributions") or []]; extra = [m[1] for m in (REGION.match(text), GROUP.search(first(text)), *(x.search(text) for x in VERSION)) if m and not no]
            extra = [{"boy": "boy's version", "girl": "girl's version"}.get(x, x) for x in extra]
            rows.append([c["id"] + ("" if v["id"] == c.get("defaultVariant") else "+" + v["id"]), no, c["name"] if c["name"] != title and re.search("[ぁ-ヿ一-鿿]", c["name"]) else "", title, ",".join(str(s["id"]) for s in c.get("species") or []),
                         "" if stamped and stamped[1] != year else year, code, "; ".join(where), ", ".join(x for x in extra if x not in where), "" if no and (where or name in DECKS) else first(text), m[1] if (m := LANGUAGE.match(text)) else "", "dex" if dexno else ""])
            who.append("" if "Illust Contest" in "; ".join(where) else c.get("credit") or "")        # not the names of people who won a colouring contest
    same = Counter(tuple(r[1:9]) for r in rows); pairs = Counter((*r[1:9], a) for r, a in zip(rows, who)); seen = set(); keep = []
    for r, artist in zip(rows, who):              # two cards that read the same: the artist printed on them tells them apart
        key = tuple(r[1:9])
        if same[key] > 1 and (n := pairs[(*key, artist)]) > 1: why = f"{n} different cards, kept as one entry"      # kept as one entry that says so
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
    for name in DECKS: text += lines(folder, name, name, None, set())
    for name, (sid, label) in REST.items(): text += lines(folder, name, sid, label, have[sid])
    for name, (sid, label, only) in MISSING.items(): text += lines(folder, name, sid, label, set(), only)
    old = {c.id for c in cardcorpus(out)} if out.exists() else set(); new = out.with_suffix(".new"); new.write_text("\n".join(text), encoding="utf-8")
    ids = [c.id for c in cardcorpus(new)]; gone = old - set(ids)
    if gone or len(ids) != len(set(ids)): raise SystemExit(f"Refused: {len(gone)} ids would be lost ({sorted(gone)[:5]}), {len(ids) - len(set(ids))} doubled. See {new}.")
    new.replace(out); print(f"{len(ids)} entries")


if __name__ == "__main__": main(Path(sys.argv[1]), Path(__file__).with_name("cardcorpus.txt"))
