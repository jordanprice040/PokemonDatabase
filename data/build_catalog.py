"""Writes data/catalog.json. Facts come from the linked pages, read on 2026-12-28.
Anything a page did not say is left out, so it loads as unknown."""
import json
from pathlib import Path
B = "https://bulbapedia.bulbagarden.net/wiki/"
TS, CD, CDX = B + "Pok%C3%A9mon_Topsun_cards", B + "Pok%C3%A9mon_Carddass_Part_1_%26_2", B + "Pocket_Monsters_Carddass_Trading_Cards"
PP, PPX = B + "PokePark_Premium_Files", "https://retrododo.com/every-pokepark-pokemon-card-ever-made-2005-2026/"
MJ7, MJ8, MJF = B + "Pok%C3%A9mon_Meiji_Get_Cards", B + "1998_Meiji_set", "https://www.elitefourum.com/t/1998-japanese-meiji-prism-differences/37104"
CGC = "https://www.cgccards.com/news/article/11258/no-rarity-charizard/"
SUI, JR = "https://bulbanews.bulbagarden.net/wiki/Pok%C3%A9mon_train_pass_released_in_Japan", "https://soranews24.com/2025/08/01/tokyo-train-stations-giving-out-awesome-giant-pokemon-cards-but-youll-want-to-hurry/"
YT, TBG = "https://yurutoreca.com/collection/pokemon-topsun", B + "Pok%C3%A9mon_Topsun_Blue_&_Green"
PSA = "https://www.psacard.com/psasetregistry/tcg/famous-figures/pokemon-pikachu-master-set/composition/21958"
BK, SG1, SG2 = B + "Burger_King_trading_cards", "https://www.pokemonstickerpedia.com/topsunsealgum2", "https://www.pokemonstickerpedia.com/toppusealgum1"
CD3 = B + "Pok%C3%A9mon_Carddass_Part_3_%26_4"
rows = []


def add(id, title, family, layout, src, faces=("front",), reported=(), notes="", over=None, **facts):
    f = {"franchise": dict(value="Pokémon", status="documented", source=src)}
    for k, v in facts.items():
        f[k] = dict(value=str(v), status="reported" if k in reported else "documented", source=(over or {}).get(k, src))
    rows.append(dict(id=id, title=title, family=family, layout=layout, facts=f, notes=notes,
                     images={x: f"data/refs/{id}_{x}.png" for x in faces}))


ts = dict(product="Topsun gum cards", year=1997, copyright_year=1995, language="Japanese", maker="Topsun")
FB = ("front", "back")
tn = "©1995 on the card is a copyright date, not the release year. Fronts of blue- and green-back copies are the same."
for ch, n in (("Charizard", "6"), ("Gengar", "94"), ("Pikachu", "25")):
    c = ch.lower()
    add(f"topsun-{c}-blue", f"Topsun {ch} #{n}, blue back", "topsun", "topsun", TS, FB, notes=tn, character=ch, card_number=n, back="blue", artwork=f"topsun {c}", **ts)
    add(f"topsun-{c}-green", f"Topsun {ch} #{n}, green back", "topsun", "topsun", TS, FB, notes=tn, character=ch, card_number=n, back="green", artwork=f"topsun {c}", **ts)
for ch in ("Charizard", "Pikachu"):      # the linked list has 50 cards with a missing number. Gengar is not one of them.
    c = ch.lower()
    add(f"topsun-{c}-nonum", f"Topsun {ch}, no number, blue back", "topsun", "topsun", TS, FB, character=ch, card_number="none printed", back="blue", artwork=f"topsun {c}",
        printing="no-number error", over={"card_number": YT, "printing": YT, "back": YT}, **ts, notes=tn + " Sources disagree on which version was printed first, so no print order is recorded.")

cd = dict(product="Bandai Carddass", language="Japanese", maker="Bandai")
for ch, n, dex in (("Charizard", "6", "6"), ("Pikachu", "21", "25")):
    for col in ("green", "red"):
        add(f"carddass96-{ch.lower()}-{col}", f"Carddass Part 1 {ch}, {col} version", "carddass", "carddass", CD, character=ch,
            set_name="Part 1", year=1996, border=col, printing=f"{col} version", artwork=f"sugimori {ch.lower()}", over={"year": CDX}, **cd,
            notes=f"Checklist index {n}, Pokédex #{dex}. No source read so far says which number is printed on the card, so none is recorded.")
add("carddass97-charizard", "Carddass Part 3 Charizard (1997 art)", "carddass", "carddass", CDX, character="Charizard", set_name="Part 3", year=1997,
    artwork="shiozaki charizard", over={"set_name": CD3}, **cd,
    notes="Checklist index 6, Flamethrower. One page credits the art to Masaya Shiozaki, another says no definitive source names the artist. Printed number and border not recorded.")

pk = dict(product="PokéPark", year=2005, language="Japanese")
for ch, fn, pn in (("Pikachu", "004/009", "043/PCG-P"), ("Munchlax", "008/009", "040/PCG-P"), ("Celebi", "001/009", "044/PCG-P")):
    c = ch.lower()
    add(f"pokepark-forest-{c}", f"PokéPark's {ch} {fn}, Forest file", "pokepark", "tcg", PP, character=ch, set_name="PokéPark Forest", card_number=fn,
        marks="no ride logo", artwork=f"forest {c}", over={"marks": PPX}, **pk)
    add(f"pokepark-promo-{c}", f"PokéPark's {ch} {pn}, ride promo", "pokepark", "tcg", PPX, character=ch, set_name="PCG-P promo", card_number=pn,
        marks="ride logo", artwork=f"ride promo {c}", over={"marks": PP}, **pk)
add("pokepark-blue-lugia", "Lugia 006/009, PokéPark Blue file", "pokepark", "tcg", PP, character="Lugia", set_name="PokéPark Blue", card_number="006/009",
    marks="no ride logo", artwork="blue lugia", over={"marks": PPX}, **pk)
add("pokepark-promo-lugia", "Lugia 038/PCG-P, ride promo", "pokepark", "tcg", PPX, character="Lugia", set_name="PCG-P promo", card_number="038/PCG-P",
    marks="ride logo", artwork="ride promo lugia", over={"marks": PP}, **pk)
add("english-reprint-lugia", "Lugia, English reprint of the Blue file art", "pokepark", "tcg", PP, character="Lugia", language="English", artwork="blue lugia",
    notes="Bulbapedia says Blue cards were reused in English sets but not which card went where, so set and number are unknown here.")

add("jbase-charizard-norarity", "Japanese Base Charizard, no rarity symbol", "jbase", "tcg", CGC, character="Charizard", product="Pokémon Card Game",
    set_name="Japanese Base Set", year=1996, language="Japanese", printing="no rarity symbol", artwork="base charizard")
add("jbase-charizard-rarity", "Japanese Base Charizard, with rarity symbol", "jbase", "tcg", CGC, character="Charizard", product="Pokémon Card Game",
    set_name="Japanese Base Set", language="Japanese", printing="rarity symbol", artwork="base charizard")

mj = dict(product="Meiji chocolate cards", language="Japanese", maker="Meiji")
add("meiji97-mewtwo", "Meiji Get Card Mewtwo #150", "meiji", "meiji", MJ7, character="Mewtwo", set_name="Get Cards", year=1997, card_number="150", printing="regular", artwork="get card mewtwo", **mj)
add("meiji97-mewtwo-gold", "Meiji Get Card Golden Mewtwo #153", "meiji", "meiji", MJ7, character="Mewtwo", set_name="Get Cards", year=1997, card_number="153", printing="golden", artwork="golden mewtwo", **mj)
for fin in ("cracked ice", "prism square"):
    for bd in ("white", "none"):
        add(f"meiji98-prism-{fin.split()[0]}-{bd}", f"1998 Meiji prism card, {fin}, {'white border' if bd == 'white' else 'no border'}", "meiji", "meiji", MJF,
            reported=("border",), set_name="1998 movie set", year=1998, finish=fin, border=bd, artwork="meiji98 prism sample",
            over={"set_name": MJ8, "year": MJ8, "finish": B + "Pok%C3%A9mon_Meiji_Movie"}, **mj, notes="Both foils are published. The border difference comes from collectors comparing copies. Character left unknown.")

# Confirmed by a second source, but with no reference image yet, so photos cannot be matched to these.
NI = " No verified image, so photos cannot be matched to it."
for edge in ("perforated", "clean"):
    add(f"burgerking-pikachu-{edge}", f"Burger King PokéTrivia Pikachu #25, {edge} edges", "burgerking", None, BK, (), character="Pikachu", product="Burger King PokéTrivia cards", year=1999, language="English",
        card_number="25", printing=f"{edge} edges", over={"card_number": PSA, "character": PSA}, notes=("Came as a 9-card sheet to tear apart." if edge == "perforated" else "Cut at the factory and packed singly with a toy.") + " Canadian and German versions also exist." + NI)
for fin, pn in (("prism", "Prism"), ("cracked ice", "Prism Cracked Ice")):
    add(f"merlin1-pikachu-s1-{fin.split()[0]}", f"Merlin series 1 Pikachu S1, {fin} foil", "merlin", None, PSA, (), character="Pikachu", product="Merlin stickers series 1", year=1999, card_number="S1", finish=fin, maker="Merlin",
        notes=f"PSA lists this as {pn}. Collectors also report snowflake and pixel foils, which no second source confirms." + NI)
for brand, src, tail in (("トップサン", SG1, "88 stickers, no holos or blue borders."), ("トップ", SG2, "Adds 88 blue-bordered stickers and 20 holos.")):
    add(f"sealgum-{'topsun' if brand == 'トップサン' else 'top'}", f"Seal gum stickers, brand reads {brand}", "sealgum", None, src, (), product="Seal gum stickers", language="Japanese", maker="Top Seika", printing=f"brand {brand}",
        notes=f"{tail} The brand changed in 1998. Entry covers the set, not one sticker." + NI)

# Transit: too little is documented to match on, and there is no reference image.
add("suica-pokemon-2006", "JR East Pokémon-design Suica (announced 2006)", "transit", None, SUI, (), product="Suica IC card", year=2006, language="Japanese", maker="JR East",
    notes="Announced April 2006. No verified image, so photos cannot be matched to it.")
add("jreast-rally-2025-pikachu", "JR East 2025 stamp rally Pikachu ex, jumbo", "transit", None, JR, (), character="Pikachu ex", product="JR East Pokémon Stamp Rally prize", year=2025, language="Japanese", size="jumbo",
    notes="Stage 1 prize. Card number and other versions not confirmed.")
# Other sources, read on 2026-12-29, that give the same facts.
REG = "https://www.psacard.com/psasetregistry/"; YU = "https://yurutoreca.com/collection/pokemon-topsun"; BASE = "character product year language maker "
BLUE, GREEN = REG + "non-sports/company-sets/1995-pokemon-japanese-topsun-blue-back/composition/20727", REG + "tcg/company-sets/1995-pokemon-japanese-topsun-green-back/composition/18518"
GUIDE = "https://sleevenocardbehind.com/bandai-carddass-pokemon-cards-detailed-collectors-guide/"
for start, url, names in ((("topsun-charizard-nonum", "topsun-pikachu-nonum"), YU, BASE + "copyright_year back printing card_number artwork"),
                          (("topsun-charizard-blue", "topsun-gengar-blue", "topsun-pikachu-blue"), BLUE, BASE + "back card_number artwork"), (("topsun-charizard-green", "topsun-gengar-green", "topsun-pikachu-green"), GREEN, BASE + "back card_number artwork"),
                          (tuple(f"topsun-{n}-{b}" for n in ("charizard", "gengar", "pikachu") for b in ("blue", "green")), YU, "copyright_year"),
                          (("carddass96-",), GUIDE, BASE + "border printing artwork"), (("carddass96-charizard-",), GUIDE, "set_name"),
                          (("carddass97-",), REG + "non-sports/company-sets/1997-pocket-monsters-carddass/composition/18328", BASE), (("carddass97-",), GUIDE, "set_name"),
                          (("burgerking-",), REG + "tcg/english-company-sets/1999-pokemon-burger-king/composition/23573", "character product year language card_number")):
    for r in rows:
        for k in names.split() if r["id"].startswith(start) else ():
            f = r["facts"].get(k)
            if f and f["source"] != url: f["also"] = [*f.get("also", []), url]
Path(__file__).with_name("catalog.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(len(rows), "items")
