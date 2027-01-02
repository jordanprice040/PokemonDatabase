import json
import re
from pathlib import Path
from test_finder import CAT, ROOT, claims, eng, shot, svc  # noqa: F401
from finder import names
from finder.checklists import load
from finder.schema import Collectible, Fact, Listing, load_all
from finder.merged import load as load_merged
from finder.engine import Engine, EXACT, PROBABLE, SHOWN
from finder.profiles import ASKED
import pytest
LIST = [c for n in ("checklists", "daiichi", "arcade", "toys") for c in load(ROOT / f"data/{n}.txt")]


def test_checklists_are_sound():
    assert len(LIST) > 21_000 and len({c.id for c in LIST}) == len(LIST)
    assert not any(c.images for c in LIST)                                          # facts only, so never matched to a photo
    assert all(s.startswith("https://") or s == "owner" for c in LIST for f in c.facts.values() for s in [f.source, *f.also])
    assert all((f.status == "hand_checked") == (f.source == "owner") and f.status in ("documented", "reported", "hand_checked") for c in LIST for f in c.facts.values())


def test_a_bad_line_is_refused(tmp_path):
    p = tmp_path / "x.txt"; p.write_text("@ x | topps | https://example.com | X\n1-3=1-2\n", encoding="utf-8")
    with pytest.raises(ValueError): load(p)


def test_unpictured_entries_are_never_exact_or_lookalike(svc):
    r = svc.search([], "Topps Pikachu 25"); rows = [c for c in r["candidates"] if not svc.engine.items[c["id"]].images]
    assert rows and {c["verdict"] for c in rows} == {"insufficient"}


def test_long_text_results_are_capped_and_counted(svc):
    r = svc.search([], "Amada Pikachu"); assert len([c for c in r["candidates"] if not svc.engine.items[c["id"]].images]) <= SHOWN
    assert str(len(r["candidates"]) + r["more"]) in r["outcome"]["text"]


def test_words_that_all_fit_come_first(svc):
    top = svc.search([], "Amada attack Pikachu Surf")["candidates"][0]; assert svc.engine.items[top["id"]].title.endswith("Pikachu (Surf)")


def test_unpictured_neighbour_stops_an_exact_claim(eng):
    """Same card, same number, a version nobody has a picture of: the photo can't rule it out."""
    base = eng.items["carddass96-pikachu-red"]; photo = [shot("carddass96-pikachu-red")]; alone = Engine([c for c in eng.items.values() if c.images], ROOT)
    assert alone.identify(photo)["outcome"]["verdict"] == EXACT
    src = "https://example.com"; twin = Collectible(id="twin", title="Twin", family=base.family, facts={k: Fact(v, "documented", src) for k, v in dict(character=base.get("character"), card_number=base.get("card_number")).items() if v})
    r = Engine([*(c for c in eng.items.values() if c.images), twin], ROOT).identify(photo)
    assert r["outcome"]["verdict"] == PROBABLE and [n["id"] for n in r["unpictured"]] == ["twin"]


def test_listing_for_an_unpictured_item(eng):
    t = next(c for c in LIST if c.id.startswith("amada98waza") and "Pikachu (Surf)" in c.title)
    assert eng.check_listing(t.id, Listing(id="1", title=t.title), [])["verdict"] == "insufficient"
    assert eng.check_listing(t.id, Listing(id="1", title="Amada attack sticker 1998 Mewtwo"), [])["verdict"] == "unrelated"


def test_pages_for_catalogue_and_review(svc):
    c = svc.catalog(); assert len(c["items"]) == len(svc.engine.items) and sum(s["count"] for s in c["sets"]) == len(c["items"])
    u = svc.unsure(); assert u and all(set(r) >= {"id", "group", "name", "known", "why", "settle", "url"} for r in u); assert len({r["id"] for r in u}) == len(u) and all(ASKED.fullmatch(r["id"]) for r in u)
    assert svc.item("tazo3d-1")["title"] and pytest.raises(ValueError, svc.item, "nope")


def test_other_family_names_are_read():
    for text, fam in [("Amada Pikachu", "amada"), ("Topps Pikachu", "topps"), ("Tazos Pikachu", "tazo"), ("Topsun Pikachu", "topsun"), ("第一パン ピカチュウ", "snack"), ("ポケモンキッズ ミュウ", "figure")]: assert claims.parse(text)["family"] == fam
    assert claims.parse("Topps Ho-Oh")["character"] == "Ho-Oh" and names.character("Raichu 26") == "Raichu"


def test_later_pokemon_are_read_in_both_languages():
    assert names.character("ニャオハ") == "Sprigatito" and names.characters("Quaxly & Fuecoco") == ["Quaxly", "Fuecoco"] and names.character("ポリゴン2") == names.character("ポリゴン２") == "Porygon2"


def test_arcade_plush_and_text_order():
    from finder.engine import Engine
    from finder.schema import load_all
    root = Path(__file__).resolve().parent.parent; c = load_all(root / "data"); ids = {x.id: x for x in c}; e = Engine(c, root)
    assert ids["mezastar1-1-001"].get("character") == "Zacian" and ids["mezastar1-1-001"].get("marks") == "grade 6"
    assert ids["battrio07-07-star-treecko"].get("card_number") == "07-★" and "battrio07-07-star-piplup" in ids       # one printed mark, two pucks
    for text, first in (("topsun charizard blue back", "topsun-charizard-blue"), ("トップサン リザードン 青裏", "topsun-charizard-blue"), ("mezastar zacian", "mezastar1-1-001"), ("play by play plush charizard", "playbyplay-3")):
        assert e.identify([], text)["candidates"][0]["id"] == first


def test_second_sources(tmp_path):
    f = tmp_path / "x.txt"; wiki = "https://bulbapedia.bulbagarden.net/wiki/X"
    def items(*lines): f.write_text("\n".join([f"@ k | topps | {wiki} | X", "= product Box; maker Topps", *lines, "+ finish foil | finish plain", "1-3=1-3"])); return {c.id: c for c in load(f)}
    assert {c.bulbapedia() for c in items().values()} == {"all"}
    got = items("& https://a.example | name; card_number; year 1999 | 1-2", "& https://b.example | finish foil; product; maker; name; card_number")
    assert got["k-1-foil"].bulbapedia() == "none" and got["k-1-plain"].bulbapedia() == "some" and got["k-3-plain"].bulbapedia() == "all"      # a source that names one finish leaves the other alone
    assert got["k-1-foil"].facts["year"].source == "https://a.example" and got["k-3-foil"].get("year") is None
    for bad in ("& https://a.example | name | 7-9", "& https://a.example | finish gold", "& https://a.example | nmae", "& a.example | name"):
        with pytest.raises(ValueError): items(bad)


def test_what_still_rests_on_bulbapedia():
    by = {c.id: c for c in LIST}
    assert by["topsun97-7-blue"].bulbapedia() == by["topsun97-7-green"].bulbapedia() == "none"
    assert by["carddass97p3-4"].get("card_number") == "004" and by["carddass97p3-4"].bulbapedia() == "none"      # a second list now says which part it is in
    assert by["mc2-1"].bulbapedia() == "some"      # the name has a second source, the series rests on Bulbapedia
    arcade = next(c for c in LIST if c.id.startswith("battrio01-")) if any(c.id.startswith("battrio01-") for c in LIST) else None
    assert arcade is None or arcade.bulbapedia() == "all" and arcade.get("year") == "2007"
    d = by["topsun97-7-blue"].to_dict(); assert d["bulbapedia"] == "none" and d["facts"]["year"]["also"]


def test_lines_added_on_request(tmp_path):
    """Poker cards, hanafuda, scratch cards, Frienda, capsule toys, Edy: present, and read as their own family."""
    root = Path(__file__).resolve().parent.parent; from finder.schema import load_all
    c = load_all(root / "data"); n = lambda p: sum(x.id.startswith(p) for x in c)
    assert n("scratch97-") == 72 and n("hana13-") == n("hana16-") == 48 and n("pparkedy-") == 3 and n("frienda") > 900
    for text, fam in [("Pokemon poker card Mew", "playingcard"), ("ポケモン花札 ピカチュウ", "playingcard"), ("Tomy scratch card Mew", "scratch"), ("フルカラースタジアム ピカチュウ", "capsule"),
                      ("Pokemon Frienda Mew", "arcade"), ("Zukan figure Mew", "figure")]: assert claims.parse(text)["family"] == fam


def test_ranges_for_numbers_with_hyphens(tmp_path):
    f = tmp_path / "x.txt"; f.write_text("\n".join(["@ k | arcade | https://a.example | X", "= product Box", "& https://b.example | name; card_number | 2-2-048-2-2-050, 2-2-070", *(f"2-2-0{i}: Mew" for i in (47, 48, 50, 70, 71))]))
    assert [bool(x.facts["name"].also) if "name" in x.facts else bool(x.facts["character"].also) for x in load(f)] == [False, True, True, True, False]


def test_official_cards():
    """One entry per version, English and Japanese, read from TCGdex's names, numbers and versions."""
    from finder.engine import Engine
    from finder.tcg import load as cards
    root = Path(__file__).resolve().parent.parent; c = cards(root / "data/tcg.txt"); by = {x.id: x for x in c}
    assert len(by) == len(c) > 50000 and all(x.bulbapedia() == "none" and x.family == "tcg" for x in c)
    z = [x for x in c if x.id.startswith("tcg-en-base1-4-")]; assert len(z) == 4 and {x.get("card_number") for x in z} == {"4/102"} and {x.get("character") for x in z} == {"Charizard"}
    assert by["tcg-en-base1-4-holo-shadowless-stamp-1st-edition"].get("printing") == "shadowless, 1st edition"
    j = by["tcg-ja-pmcg1-006-normal-no-rarity"]; assert j.get("card_number") is None and j.get("language") == "Japanese" and "ドガース" in j.title          # early Japanese cards print no set number
    assert not any(x.get("character") == "Charizard" for x in c if x.id.startswith("tcg-ja-pmcg1-"))       # these two are already in catalog.json, with pictures
    e = Engine(z, root); assert e.identify([], "charizard base set shadowless 1st edition")["candidates"][0]["id"] == "tcg-en-base1-4-holo-shadowless-stamp-1st-edition"
    assert claims.parse("Pokemon TCG Pikachu")["family"] == "tcg"
    v = by["tcg-ja-vs1-001-holo"]; assert v.title.startswith("Falkner's Pidgeot 001/141") and v.get("character") == "Pidgeot"          # the source's Japanese name is a machine translation
    assert not any(re.search("[ぁ-ヿ一-鿿]", x.title.split(",")[0]) for x in c if x.id.startswith(("tcg-ja-neo", "tcg-ja-pcg1-", "tcg-ja-vs1-")) and x.get("character"))
    assert by["tcg-ja-pcg2-076-normal-unlimited"].title.startswith("Professor Cozmo's Discovery (ソライシはかせの発見) 076/82") and by["tcg-en-dpp-dp09-holo"].title.startswith("Torterra LV.X")
    assert by["tcg-en-base1-4-holo-unlimited"].facts["card_number"].also and not any(f.also for f in v.facts.values())


def test_reprints_carry_the_old_number():
    """Classic Collection cards print the number of the card they copy. The ids keep the place in the set."""
    from finder.tcg import load as cards
    c = {x.id: x.get("card_number") for x in cards(Path(__file__).resolve().parent.parent / "data/tcg.txt") if x.id.startswith(("tcg-en-cel25cc-", "tcg-en-30th-c-"))}
    assert len(c) == 55 and c["tcg-en-cel25cc-cc002-holo"] == "4/102" and c["tcg-en-30th-c-018-holo-stamp-30th-anniversary"] == "94/102"


def test_official_cards_from_other_lists():
    """tcg_more.txt: cards the main list lacks. Their versions are unknown, and each links to the page it was read on."""
    from finder.tcg import load as cards
    root = Path(__file__).resolve().parent.parent; c = cards(root / "data/tcg_more.txt"); by = {x.id: x for x in c}
    assert len(by) == len(c) > 5300 and all(x.bulbapedia() == ("all" if "bulbagarden" in x.facts["set_name"].source else "none") and "finish" in x.unknown_fields() for x in c)
    a = by["tcg-ja-s1w-001"]; assert (a.title.split(",")[0], a.get("character"), a.get("card_number"), a.get("language")) == ("Roselia 001/60", "Roselia", "001/60", "Japanese") and "serebii.net" in a.facts["character"].source
    assert by["tcg-en-smp-sm30a"].get("card_number") == "SM30a" and by["tcg-en-sm2-121a"].title.startswith("Choice Band 121a")
    assert by["tcg-ja-adv3-047"].get("card_number") == "047/54" and not by["tcg-ja-dp1a-001"].get("card_number") and "isn't printed" in by["tcg-ja-dp1a-001"].notes       # Japanese DP cards have no number of their own
    assert "MIT License" in (root / "data/tcg-LICENSE.txt").read_text(encoding="utf-8")


def test_japanese_cards_checked_against_cardcorpus():
    """Wrong names are corrected under their old ids, gaps are filled, and no Japanese card is named by a machine translation."""
    cards = {c.id: c for c in load_all(ROOT / "data")}; ja = [c for c in cards.values() if c.id.startswith("tcg-ja-")]
    for iid, title in (("tcg-ja-xy2-005", "Seedot 005/80"), ("tcg-ja-xy2-006", "Nuzleaf 006/80"), ("tcg-ja-xy5a-037", "Trapinch 037/70"), ("tcg-ja-xy11b-030", "Spiritomb 030/54"), ("tcg-ja-s1a-045", "Barbaracle 045/70"), 
                       ("tcg-ja-vs1-142", "Rocket's Tyranitar (R団のバンギラス) 142/141"), ("tcg-ja-pcg1-081-normal-unlimited", "EXP.ALL (学習装置) 081/82"), ("tcg-ja-sv7a-011-holo", "Black Kyurem ex (ブラックキュレムex) 011/64")): assert cards[iid].title.startswith(title), iid
    assert cards["tcg-ja-sv7a-011-holo"].get("character") == "Kyurem" and not [c.id for c in ja if "machine translated" in c.notes]


def test_japanese_decks_from_cardcorpus():
    """Every deck or box whose cards print a total has all its numbers, and a 1st edition never leaves its other printing unnamed."""
    import re
    from finder.tcg import cardcorpus
    sets: dict[str, list] = {}; c = cardcorpus(ROOT / "data/cardcorpus.txt")
    for x in c: sets.setdefault(x.facts["set_name"].value, []).append(x)
    decks = {k: v for k, v in sets.items() if re.search(r"Deck|Starter|Box|Kit|Aura Seeker", k) and "Promo" not in k and "25th Anniversary Creatures" not in k}; assert len(decks) > 150
    for name, cards in decks.items():
        printed = [m for x in cards if (m := re.match(r"(\d+)/(\d+)$", x.facts["card_number"].value if "card_number" in x.facts else ""))]
        for total in {m[2] for m in printed}: assert {int(m[1]) for m in printed if m[2] == total} >= set(range(1, int(total) + 1)), name
        both = {(x.title.split(", ")[0]) for x in cards if "1st edition" in x.title}
        assert all("1st edition" in x.title or "unlimited" in x.title for x in cards if x.title.split(", ")[0] in both), name
    assert next(x for x in c if x.id == "tcg-ja-aura-seeker-057").facts["card_number"].value == "057/078"


def test_japanese_promos_from_cardcorpus():
    """cardcorpus.txt: whole number runs, places in a list are never given as card numbers, and no two titles are the same."""
    from finder.tcg import cardcorpus
    c = cardcorpus(ROOT / "data/cardcorpus.txt"); by = {x.id: x for x in c}; assert len(by) == len(c) == len({x.title for x in c}) > 2300 and all(x.id.startswith("tcg-ja-") and "CardCorpus (CC BY 4.0)" in x.notes for x in c)
    for code, last in (("dpt-p", 51), ("l-p", 79), ("bw-p", 236), ("xy-p", 298), ("sm-p", 408), ("p", 47)): assert all(f"tcg-ja-{code}-{n:03}" in by for n in range(1, last + 1)), code
    assert not [x.id for x in c if (x.get("card_number") or "").startswith("No.")]
    a = by["tcg-ja-xy-p-215"]; assert (a.get("character"), a.get("card_number"), len(a.facts["character"].also)) == ("Rayquaza", "215/XY-P", 1) and not by["tcg-ja-xy-p-290"].facts["card_number"].also and "finish" in a.unknown_fields()
    a = by["tcg-ja-miscellaneous-promos-pokemon-illustrator"]; assert (a.get("year"), a.get("card_number")) == ("1998", "none printed") and "card_number" in by["tcg-ja-vending-sheet-1-no-150"].unknown_fields()
    assert by["tcg-ja-bw-p-025"].notes.count("never handed out") == 1 and by["tcg-ja-pikachu-world-collection-pikachu-de"].get("language") == "German" and "boy's version" in by["tcg-ja-miscellaneous-promos-no-1-trainer-331a8d"].title


def test_english_reprints_from_cardcorpus():
    """cardcorpus_en.txt: no two titles are the same, every signed card names its player, and what tcg.txt has with the same signature isn't listed twice."""
    from finder.tcg import cardcorpus
    c = cardcorpus(ROOT / "data/cardcorpus_en.txt"); by = {x.id: x for x in c}; assert len(by) == len(c) == len({x.title for x in c}) > 2800 and all(x.id.startswith("tcg-en-") and "CardCorpus (CC BY 4.0)" in x.notes for x in c)
    decks = [x for x in c if "World Championships Deck" in x.get("set_name")]; assert len({x.get("set_name") for x in decks}) > 75 and all("signature" in x.get("marks") and x.get("border") == "gray" for x in decks)
    signed = [x for x in load_all(ROOT / "data") if "World Championships deck" in (x.get("marks") or "")]; assert len(signed) > 700 and all(("finish is doubtful" in x.notes) == ((x.get("finish") or "").startswith("holo")) for x in signed)
    key = lambda x: (x.title.split(", ")[0], x.get("marks").split("'s signature")[0]); assert not {key(x) for x in signed} & {key(x) for x in decks if x.get("card_number") != "none printed"}
    packs = [x for x in c if "Prize Pack" in x.get("set_name")]; assert any("Series One; Play! Pokémon Prize Pack Series Two" in x.notes for x in packs) and all("Play! Pokémon stamp" in x.get("marks") for x in packs)
    a = by["tcg-en-battle-academy-2020-18"]; assert a.get("marks") == "Charizard silhouette stamp" and a.notes.count("order of play: ") == 1 and a.facts["card_number"].also
    assert by["tcg-en-miscellaneous-promos-no-1-trainer"].get("year") == "2023" and not [x for x in c if x.title.startswith("Ancient Mew")]


def test_cards_made_only_for_other_languages():
    """cardcorpus_more.txt: each card names its language and says that its picture isn't known from an English or Japanese card. The same card in two languages is two entries."""
    from finder.tcg import cardcorpus
    c = cardcorpus(ROOT / "data/cardcorpus_more.txt"); by = {x.id: x for x in c}; assert len(by) == len(c) == len({x.title for x in c}) == 150
    assert {x.get("language") for x in c} == {"Simplified Chinese", "Traditional Chinese", "Korean", "Thai", "Indonesian"} and all(x.get("language") in x.title and "not known from an English or Japanese card" in x.notes for x in c)
    assert {x.get("language") for x in c if x.get("character") == "Victini" and "SV-P" in x.get("card_number")} == {x.get("language") for x in c}
    a = by["tcg-zh-hans-gem-pack-volume-1-0109"]; assert (a.get("character"), a.get("card_number")) == ("Sprigatito", "0109/09") and a.facts["character"].also and not a.facts["card_number"].also      # that second list gives no numbers
    assert by["tcg-zh-hant-scarlet-violet-promos-057"].facts["card_number"].also and not by["tcg-zh-hant-scarlet-violet-promos-153"].facts["card_number"].also and not by["tcg-zh-hans-gem-pack-volume-5-0107"].facts["character"].also


def test_sealdass_part_1_follows_its_printed_list_card():
    seals = [c for c in LIST if c.id.startswith("sealdass") and c.get("set_name") == "Part 1"]
    assert len(seals) == 48 and sum("mini seals" in c.get("product") for c in seals) == 5                       # 43 seals and 5 sheets
    by = {c.id: c for c in LIST}; assert by["sealdass2-6"] in seals and by["sealdass-105"].facts["year"].source == "owner"
    assert not any(by[f"sealdass-{n}"].get("set_name") for n in (26, 39, 65, 87))


def test_trainer_cards_are_not_named_after_a_pokemon_inside_their_name():
    """キャンプファイヤー ends in ファイヤー (Moltres) and is the Trainer card Kindler. The ids stay as they were."""
    cards = {c.id: c for c in load_all(ROOT / "data")}
    for iid, title, who in (("tcg-ja-s9-092-normal", "Kindler (キャンプファイヤー) 092/100", None), ("tcg-ja-sm10-086-normal", "Pokémon Fan Club (ポケモンだいすきクラブ) 086/95", None), ("tcg-ja-sm9b-048-normal", "Green's Exploration (ブルーの探索) 048/54", None),
                            ("tcg-ja-s10a-063-reverse", "Arc Phone (アルセウスフォン) 063/71", None), ("tcg-ja-sm1s-056-normal", "Rotom Dex (ロトム図鑑) 056/60", "Rotom"), ("tcg-ja-s6k-017-holo", "Arctovish (ウオチルドンV) 017/70", "Arctovish"), ("tcg-ja-s9-014-holo", "Charizard (リザードンV) 014/100", "Charizard")):
        assert cards[iid].title.startswith(title) and cards[iid].get("character") == who
    assert all(c.get("language") == "Japanese" and "game.watch.impress.co.jp" in c.facts["language"].source for i, c in cards.items() if i.startswith("scaleworld"))


def test_a_corrected_name_keeps_the_id_it_was_saved_under(tmp_path):
    """Collections store ids, and the id of a number that can't be counted up holds the name. "New {was Old}" corrects the name only."""
    from finder.checklists import load
    head = "@ x | arcade | https://example.org/ | Pick,\n= product X\n"
    (tmp_path / "old.txt").write_text(head + "7★: Impidimp\n8: Impidimp\n", encoding="utf-8"); (tmp_path / "new.txt").write_text(head + "7★: Morgrem {was Impidimp}\n8: Morgrem {was Impidimp}\n", encoding="utf-8")
    old, new = load(tmp_path / "old.txt"), load(tmp_path / "new.txt")
    assert [c.id for c in old] == [c.id for c in new] == ["x-7-star-impidimp", "x-8"] and [c.get("character") for c in new] == ["Morgrem", "Morgrem"] and new[0].title == "Pick Morgrem 7★"


def test_names_corrected_from_the_makers_pictures_and_other_lists():
    """What the first list had wrong, settled on 31 December 2026 by the maker's own picture or by two sources that agree. Ids stay."""
    cards = {c.id: c for c in load_all(ROOT / "data")}
    for iid, who, art in (("frienda12-1-2-043", "Orthworm", None), ("frienda15-1-5-024", "Glaceon", None), ("frienda15-1-5-025", "Leafeon", None), ("frienda25-2-5-040", "Impidimp", None), ("frienda25-2-5-041-star-impidimp", "Morgrem", None),
                          ("frienda33-3-3-059-star-slowpoke", "Slowpoke", "Galarian Slowpoke"), ("ga-ole02-02-042", "Greninja", "Ash-Greninja"), ("zukandp12-3", "Piplup / Pikachu / Pichu", None), ("zukandp10-4", "Misdreavus / Mismagius / Shuckle", None),
                          ("zukanbw3-2", "Pansage / Simisage", None)):
        assert cards[iid].get("character") == who and (art is None or cards[iid].get("artwork") == art), iid
    assert [cards[f"tcg-ja-s8-{n}-holo"].title.split("(")[1].split(")")[0] for n in range(126, 130)] == ["パワータブレット", "トレーニングコート", "基本草エネルギー", "基本炎エネルギー"] and cards["tcg-ja-dp6-086"].title.startswith("Energy Link") and cards["tcg-ja-sm7a-069-holo"].get("card_number") == "069/60"
    assert sum(i.startswith("ga-olegr2-") for i in cards) == 64 and sum(i.startswith("mcms-") for i in cards) == 60 and sum(i.startswith("mezastar") for i in cards) == 1361


def test_spanish_sets_and_announced_monster_collection_figures():
    """Read on 31 December 2026. What a source leaves open stays out of the facts: the year of the Roks, and numbers the page doesn't give."""
    cards = {c.id: c for c in load_all(ROOT / "data")}; n = lambda key: sum(i.startswith(key + "-") for i in cards)
    assert {k: n(k) for k in ("capses", "capsesslam", "staks02", "roksch", "rokschip", "chapses", "blixes", "mtazochip", "mtazomat", "tazovol", "tazoattack", "tazoes2b", "tazoesgr", "tazostick", "tazostickun", "gigan1", "gigan4g", "kelloggses")} == dict(
        capses=189, capsesslam=30, staks02=260, roksch=50, rokschip=40, chapses=40, blixes=40, mtazochip=50, mtazomat=40, tazovol=50, tazoattack=45, tazoes2b=100, tazoesgr=51, tazostick=35, tazostickun=35, gigan1=20, gigan4g=40, kelloggses=10)
    assert cards["capses-242"].get("character") == "Blissey" and cards["tazoes2b-151"].get("character") == "Mewtwo"
    assert all("year" not in c.facts for i, c in cards.items() if i.startswith(("roksch-", "rokschip-", "tazoesgr-"))) and "card_number" not in cards["mtazochip-1"].facts
    assert cards["mcl27-ml-28"].get("year") == "2027" and "before release" in cards["mcl27-ml-28"].notes and n("mcex27") == 5 and n("mc30set") == 18


def test_polish_tazos_caps_and_the_years_of_the_bread_stickers():
    """Read on 1 January 2027. A year worked out from the neighbouring series says so, and a year two sources disagree on stays out."""
    cards = {c.id: c for c in load_all(ROOT / "data")}; n = lambda key: sum(i.startswith(key + "-") for i in cards)
    assert {k: n(k) for k in ("tazopl1", "tazopl2", "tazopl3d", "tazoplmaster", "tazoplzap", "tazoplflesz", "tazoplduo", "tazopltrio", "tazoplmetal1", "tazoplmetal2", "tazoplmetal3", "tazoplmetal4", "tazoplattack", "rokspl", "tazosid", "flipposurprise")} == dict(
        tazopl1=51, tazopl2=50, tazopl3d=90, tazoplmaster=10, tazoplzap=20, tazoplflesz=33, tazoplduo=40, tazopltrio=10, tazoplmetal1=50, tazoplmetal2=10, tazoplmetal3=50, tazoplmetal4=10, tazoplattack=50, rokspl=40, tazosid=48, flipposurprise=45)
    assert cards["tazopl2-101"].get("character") == "Vileplume" and cards["tazoplmetal3-110"].get("character") == "Drowzee" and cards["tazoplattack-50"].get("character") == "Kyogre" and cards["tazopl3d-90"].get("character") == "Diglett / Dugtrio"
    assert all("year" not in c.facts for i, c in cards.items() if i.startswith(("tazoplattack-", "tazoplmetal3-", "tazoplmetal4-"))) and len(cards["roksch-01"].facts["character"].also) == 1 and not cards["roksch-41"].facts["character"].also
    assert not cards["tazoplzap-17"].facts["character"].also and cards["tazoplzap-18"].facts["character"].value == "Swinub" and "card_number" not in cards["captwbattle-151"].facts
    assert {k: n("daiichi" + k) for k in ("pokepeace", "pokemaze", "25th", "brishifes", "20th2", "20th", "samuraiblue", "7th", "luckyseal")} == dict(pokepeace=25, pokemaze=25, brishifes=20, samuraiblue=12, luckyseal=20, **{"25th": 25, "20th2": 20, "20th": 8, "7th": 7})
    assert cards["daiichi1-1"].get("year") == "1998" and cards["daiichi158-1"].get("year") == "2017" and "the year follows from" in cards["daiichi74-1"].notes and "year" not in cards["daiichi2-1"].facts


def test_merged_pairs_dated_plush_and_zukan_years():
    """The 35 pairs the owner approved on 1 January 2027, and what was read that day. Each old id leads to the same Pokémon."""
    cards = {c.id: c for c in load_all(ROOT / "data")}; n = lambda key: sum(i.startswith(key + "-") for i in cards); moved = load_merged(ROOT / "data", set(cards))
    assert len(moved) == 35 and not set(moved) & set(cards) and moved["dh230311154108-1"] == "bandaifriends-42" and moved["dh240524235514-1"] == "bandaifriends-84" and moved["dh230311154112-4"] == "fd01b-4"
    assert cards["bandaifriends-42"].get("character") == "Blissey" and cards["bandaifriends-84"].get("character") == "Pikachu" and len(cards["bandaifriends-84"].facts["year"].also) == 1
    assert n("bp00ae") == n("bp00t") == 7                                                                          # unclear pairs stay apart
    assert {k: n(k) for k in ("pcstd", "pclarge", "pccanvas", "pcpika", "pcdolldated", "bplater", "tomydated", "kyunchara13")} == dict(pcstd=43, pclarge=36, pccanvas=15, pcpika=28, pcdolldated=32, bplater=31, tomydated=19, kyunchara13=7)
    assert cards["zukandp1-1"].get("year") == "2006" and cards["zukanxy3-1"].get("year") == "2014" and cards["zukanbwm13-2"].get("character") == "Genesect" and "year" not in cards["zukandp6-1"].facts
    assert sum("year" not in c.facts for c in cards.values() if c.family != "tcg") < 6_100
    assert cards["tazolg1-26"].get("character") == "Raikou" and n("tazolg1") == 38 and n("tazolg1b") == n("tazolg1unb") == 12 and n("tazolg1un") == 38        # the source's list says Raichu, its photo Raikou
    assert n("capuksmall") == 151 and cards["capuksmallt-1"].get("character") == "Togepi" and cards["capwpf-218"].get("character") == "Slugma" and n("staks02") == 260


def test_kinds_of_item_added_in_the_same_night():
    """Funko, coins and pins, Re-Ment sets and the first Pokemon Dolls: each has a year or a set that tells it apart."""
    cards = {c.id: c for c in load_all(ROOT / "data")}; n = lambda key: sum(i.startswith(key + "-") for i in cards)
    assert cards["remterra1-1"].get("maker") == "Re-Ment" and cards["remterra1-1"].get("year") == "2017" and n("remterradx") == 1 and n("remforest2") == 8
    rem = [c for c in cards.values() if c.id.startswith("rem") and c.get("maker") == "Re-Ment"]; assert len(rem) > 150 and all("year" in c.facts and "character" in c.facts for c in rem)
    assert n("plushplush") == 19 and n("pcdoll02") == 25 and cards["pcdoll02-1"].get("character") == "Butterfree" and cards["pcdoll03tin-1"].get("year") == "2003"
    assert sum(i.startswith("tcgcoin") for i in cards) == 463
