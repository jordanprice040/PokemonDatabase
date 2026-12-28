"""Every problem the independent review reproduced, kept as a test."""
import math, pytest
from test_finder import CAT, T, by_id, eng, shot, svc      # noqa: F401  (fixtures)
import render as R
from finder.schema import Listing
NO, YES = "jbase-charizard-norarity", "jbase-charizard-rarity"
FP, PP, BL = "pokepark-forest-pikachu", "pokepark-promo-pikachu", "pokepark-blue-lugia"


def top(e, imgs, text=""): return e.identify(imgs, text)["outcome"]


# 1. something missing can simply be hidden
def test_one_photo_cannot_prove_a_symbol_is_missing(eng):
    r = top(eng, [shot(NO, seed=3)]); assert r["verdict"] == "probable"
    assert top(eng, [shot(NO, seed=3), shot(NO, seed=4, tilt=6, persp=.04)])["verdict"] == "exact"


def test_same_photo_twice_is_one_photo(eng): assert top(eng, [shot(NO, seed=3)] * 2)["verdict"] == "probable"


def test_covered_symbol_is_never_exact(eng):
    for c in ([.82, .86, .95, .95], [.84, .88, .93, .94]): assert top(eng, [shot(YES, seed=2, cover=c)])["verdict"] != "exact"


# 2 and 4. versions that are not in the catalogue
@pytest.mark.parametrize("item,spec", [(T + "blue", {"number": "7"}), (T + "blue", {"number": "8"}), (BL, {"number": "007/009"}), ("meiji97-mewtwo", {"number": "153"}),
                                       (PP, {"logo": False}), (FP, {"rarity": True}), (FP, {"number": None}), (FP, {"language": "English"}), (YES, {"number": "004/102"}), ("carddass96-pikachu-red", {"language": "English"})])
def test_unlisted_version_is_never_exact(eng, item, spec):
    back = [shot(item, "back", 9)] if item.startswith("topsun") else []
    for kw in (dict(seed=1), dict(seed=2, blur=2)): assert top(eng, [shot(item, spec=spec, **kw), *back])["verdict"] != "exact"


# 3. parts that are out of frame
@pytest.mark.parametrize("crop", [[0, 0, 1, .84], [0, .13, 1, 1]])
def test_cropped_parts_block_exact(eng, crop): assert top(eng, [shot("carddass96-pikachu-red" if crop[1] else FP, seed=1, crop=crop)])["verdict"] != "exact"


def test_complete_photo_is_exact(eng):
    for i in (FP, "carddass96-pikachu-red"): assert top(eng, [shot(i, seed=1)]) | {"text": ""} == dict(verdict="exact", id=i, text="")


# 6. two cards in one search
def test_two_cards_in_one_search(svc):
    im = [shot(FP), shot("jbase-charizard-rarity", seed=2)]; r = svc.search(im, ""); assert r["outcome"]["verdict"] == "insufficient" and "more than one card" in r["outcome"]["text"]
    assert not {c["verdict"] for c in r["candidates"]} & {"exact", "probable"}
    l = Listing("x", "lot", status="sold", sale_date="2026-01-01", evidence="sold page", price=5, currency="USD"); assert not svc.judge(FP, l, im)["counts_as_comp"]


def test_two_versions_of_one_card_in_one_search(eng):
    r = top(eng, [shot("carddass96-charizard-red"), shot("carddass96-charizard-green", seed=2)]); assert r["verdict"] == "insufficient" and "more than one card" in r["text"]


# 7. files that are not pictures
def test_unreadable_photo_is_refused_before_saving(svc):
    with pytest.raises(ValueError): svc.add_listing(dict(title="x"), [b"not a picture"])
    assert svc.compare(FP) == []


def test_one_damaged_listing_does_not_break_the_rest(svc):
    a = svc.add_listing(dict(title="a"), [shot(FP)]); svc.add_listing(dict(title="b"), [shot(FP)]); (svc.dir / "photos" / a["images"][0]).write_bytes(b"broken")
    x, y = svc.compare(FP); assert x["match"]["verdict"] == "insufficient" and not x["counts_as_comp"] and y["match"]["verdict"] == "exact"


# 8. impossible prices and dates
@pytest.mark.parametrize("bad", [dict(price="nan"), dict(price="inf"), dict(price="-1"), dict(shipping="-5"), dict(sale_date="yesterday"), dict(sale_date="2999-01-01")])
def test_bad_numbers_and_dates(svc, bad):
    with pytest.raises(ValueError): svc.add_listing(dict(title="x", currency="USD") | bad, [])


# 9. a rejection does not outlive new evidence
def test_added_photo_reopens_a_rejection(svc):
    a, b = shot(FP, seed=1), shot(FP, seed=2, tilt=5); svc.corrections.reject(FP, "other", svc.search([a], "")["photo_ids"])
    assert by_id(svc.search([a], ""))[FP]["rejected"]; r = by_id(svc.search([a, b], ""))[FP]; assert not r["rejected"] and r["reminders"]


# found on real photos: the foil check read square prisms as cracked ice
def test_foil_pattern_is_never_guessed(eng):
    r = eng.identify([shot("meiji98-prism-cracked-white")], ""); assert r["outcome"]["verdict"] == "insufficient" and "foil" in r["outcome"]["text"]
    v = {c["id"]: c["verdict"] for c in r["candidates"]}; assert v["meiji98-prism-prism-white"] == v["meiji98-prism-cracked-white"] == "insufficient" and v["meiji98-prism-prism-none"] == "lookalike"
