"""Cards that share a frame, a logo or a picture with the only reference on file must not be taken for it. Drawn after the first test on real cards."""
import sys
from pathlib import Path
import cv2, numpy as np, pytest
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import render as R                                      # noqa: E402
from finder import layouts                              # noqa: E402
from finder.engine import Engine                        # noqa: E402
from finder.schema import Collectible, Fact, load_all   # noqa: E402


PAD = 150


def art(seed):
    """A picture of its own inside a frame, title and footer that every card of the set has."""
    im = np.full((1000, 720, 3), 235, np.uint8); rng = np.random.default_rng(seed)
    for _ in range(45):
        x, y = int(rng.integers(90, 630)), int(rng.integers(190, 760)); cv2.circle(im, (x, y), int(rng.integers(15, 70)), tuple(int(v) for v in rng.integers(20, 230, 3)), -1)
        cv2.line(im, (x, y), (int(rng.integers(70, 650)), int(rng.integers(170, 780))), tuple(int(v) for v in rng.integers(0, 200, 3)), 5)
    cv2.rectangle(im, (20, 20), (700, 980), (60, 40, 30), 12); cv2.rectangle(im, (50, 150), (670, 800), (60, 40, 30), 6)
    for n, t in enumerate(("DOUBLE SEAL", "POCKET STICKER SERIES", "MADE IN JAPAN 2014 (C)")): cv2.putText(im, t, (60, (110, 870, 930)[n]), 2, (2.2, 1.3, 1.1)[n], (30, 30, 120), (5, 3, 3)[n], cv2.LINE_AA)
    return im


def photo(im, k=.8, turn=0, over=None):
    """over: what lies on the card and reaches past its edge, as (picture, how much it covers), PAD pixels larger on every side."""
    bed = np.full((1200, 1000, 3), 45, np.uint8); M = cv2.getPerspectiveTransform(np.float32([[0, 0], [720, 0], [720, 1000], [0, 1000]]), np.float32([[130, 90], [850, 110], [870, 1105], [115, 1090]]) + np.float32([[turn, 0], [0, turn], [-turn, 0], [0, -turn]]))
    w = cv2.warpPerspective(im, M, (1000, 1200)); on = cv2.warpPerspective(np.full(im.shape[:2], 255, np.uint8), M, (1000, 1200)) > 0; bed[on] = (w[on] * k + 12).astype(np.uint8)
    if over: f, a = (cv2.warpPerspective(x, M @ np.float32([[1, 0, -PAD], [0, 1, -PAD], [0, 0, 1]]), (1000, 1200)) for x in over); bed = (bed * (1 - a[..., None]) + (f * k + 12) * a[..., None]).astype(np.uint8)
    return cv2.imencode(".jpg", cv2.GaussianBlur(bed, (0, 0), .8))[1].tobytes()


@pytest.fixture
def one(tmp_path, monkeypatch):
    monkeypatch.setitem(layouts.FRONT, "unmeasured", {"border": "rim", "art": (.06, .06, .94, .94)}); cv2.imwrite(str(tmp_path / "a.png"), art(1))
    def make(**facts): return Engine([Collectible("a", "Seal 01", "seal", {k: Fact(v, "hand_checked", "t") for k, v in {"character": "Xerneas", "card_number": "01", **facts}.items()}, {"front": "a.png"}, "unmeasured")], tmp_path)
    return make


def test_another_card_in_the_same_frame_is_held_back(one):
    r = one().identify([photo(art(2))]); row = next((c for c in r["candidates"] if c["id"] == "a"), None)
    assert r["outcome"]["verdict"] == "insufficient" and row and "unlike" in row["unresolved"]


def test_the_right_card_is_still_found_but_never_exact_without_measured_places(one):
    r = one().identify([photo(art(1))]); assert r["outcome"]["verdict"] == "probable" and r["outcome"]["id"] == "a" and any("nobody has measured" in f for f in r["candidates"][0]["flags"])


def swapped(a, b, x, y, side): im = a.copy(); im[y:y + side, x:x + side] = b[y:y + side, x:x + side]; return im


def spot(im, x, y, r): im = im.copy(); cv2.circle(im, (x, y), r, (255,) * 3, -1); return im


def shade(im, k): im = im.astype(float); im[:, :320] *= k; return im.astype(np.uint8)


def of(r): return next((c for c in r["candidates"] if c["id"] == "a"), None)


# from the review of the merged code, 2026-12-31. The other seeds were not looked at when the limits were chosen
@pytest.mark.parametrize("seed,x,y,side", [(2, 120, 200, 400), (31, 120, 200, 400), (32, 300, 420, 340), (33, 90, 330, 300), (34, 250, 180, 480)])
def test_another_picture_in_part_of_the_card_is_not_averaged_away(one, seed, x, y, side):
    r = one().identify([photo(swapped(art(1), art(seed), x, y, side))]); assert r["outcome"]["verdict"] == "insufficient" and "unlike" in of(r)["unresolved"]


@pytest.mark.parametrize("facts", [{}, dict(finish="not holo"), dict(finish="holo")], ids=str)
def test_two_different_cards_are_told_apart_in_either_order(one, facts):
    shots = [photo(art(1)), photo(art(2))]
    for s in (shots, shots[::-1]): r = one(**facts).identify(s)["outcome"]; assert r["verdict"] == "insufficient" and "one at a time" in r["text"]


def test_the_same_photo_twice_is_still_the_right_card(one): assert one().identify([photo(art(1))] * 2)["outcome"]["verdict"] == "probable"


@pytest.mark.parametrize("finish", ["not holo", "no foil", "not holo, cosmos pattern", "embossed"])
def test_a_finish_that_does_not_shine_is_not_foil(one, finish):
    assert one(finish=finish).identify([photo(art(1))])["outcome"]["verdict"] == "probable"
    r = one(finish=finish).identify([photo(art(2))]); assert r["outcome"]["verdict"] == "insufficient" and "unlike" in of(r)["unresolved"]


@pytest.mark.parametrize("finish", ["holo", "reverse holo", "holo, cosmos pattern", "cracked ice", "metal", "something new"])
def test_any_other_finish_is_taken_for_foil(one, finish): assert "unchecked" in of(one(finish=finish).identify([photo(art(1))]))["unresolved"]


def test_glare_is_missing_evidence_and_not_agreement(one):
    r = one().identify([photo(spot(art(1), 360, 480, 300))]); assert r["outcome"]["verdict"] == "insufficient" and "hidden" in of(r)["unresolved"] and "without glare" in of(r)["ask"]
    assert one().identify([photo(spot(art(1), 360, 480, 100))])["outcome"]["verdict"] == "probable"                        # a small spot hides little
    assert one().identify([photo(spot(art(1), 360, 480, 300)), photo(art(1))])["outcome"]["verdict"] == "probable"         # and a second photo settles it


@pytest.mark.parametrize("change", [lambda im: shade(im, .3), lambda im: cv2.GaussianBlur(im, (0, 0), 11)], ids=["deep shadow", "heavy blur"])
def test_a_poor_photo_finds_the_right_card_and_no_other(one, change):
    """Until 2027-01-01 such photos of the right card were held back, because a shadow pulled the picture out of line."""
    assert one().identify([photo(change(art(1)))])["outcome"]["verdict"] == "probable" and one().identify([photo(change(art(2)))])["outcome"]["verdict"] == "insufficient"


def test_a_light_shadow_or_some_blur_is_no_obstacle(one):
    for im in (shade(art(1), .6), cv2.GaussianBlur(art(1), (0, 0), 6)): assert one().identify([photo(im)])["outcome"]["verdict"] == "probable"


# small differences, 2027-01-01. Limits were chosen on other drawings (seeds 1 to 8)
@pytest.mark.parametrize("seed,x,y,side", [(41, 300, 400, 100), (42, 150, 620, 100), (43, 480, 250, 130), (44, 220, 300, 130)])
@pytest.mark.parametrize("light", [.8, .45])
def test_a_small_change_in_the_picture_is_asked_about(one, seed, x, y, side, light):
    r = one().identify([photo(swapped(art(1), art(seed), x, y, side), light)]); assert r["outcome"]["verdict"] == "insufficient" and {"detail", "unlike"} & set(of(r)["unresolved"])


def test_added_print_is_asked_about_and_the_place_is_named(one):
    im = art(1); cv2.putText(im, "No.25", (400, 740), 2, 1.8, (20, 20, 160), 5, cv2.LINE_AA)
    for shots in ([photo(im)], [photo(im), photo(im, .6, 40)]):       # print is still there in a second photo
        r = one().identify(shots); assert r["outcome"]["verdict"] == "insufficient" and "detail" in of(r)["unresolved"] and "lower" in of(r)["ask"]


def finger(at=(150, 300), r=45, start=None):
    """A fingertip that comes in over the left edge, or from start: shaded at the sides, with a nail. It goes on outside the card."""
    at, start = (at[0] + PAD, at[1] + PAD), (start[0] + PAD, start[1] + PAD) if start else (-60, at[1] + PAD - 20)
    m = np.zeros((1000 + 2 * PAD, 720 + 2 * PAD), np.uint8); cv2.line(m, start, at, 255, 2 * r); d = cv2.distanceTransform(m, cv2.DIST_L2, 5); f = np.float32([140, 170, 225]) * (.72 + .28 * np.clip(d / r, 0, 1) ** .5)[..., None]
    nail = np.zeros_like(m); cv2.ellipse(nail, at, (r // 2, r // 3), 0, 0, 360, 255, -1); f[nail > 0] = f[nail > 0] * .85 + 45
    return f, cv2.GaussianBlur(m, (0, 0), 1.2).astype(np.float32) / 255


@pytest.mark.parametrize("r", [45, 70])
def test_a_second_photo_clears_a_finger_of_any_size(one, r):
    """The larger one used to be answered with "one card at a time"."""
    a, b, same = photo(art(1), over=finger(r=r)), photo(art(1), .7, 40), photo(art(1), .7)
    x = one().identify([a]); assert x["outcome"]["verdict"] == "insufficient" and "detail" in of(x)["unresolved"] and "nothing over the upper left" in of(x)["ask"]
    for shots in ([a, b], [b, a]): x = one().identify(shots); assert x["outcome"]["verdict"] == "probable" and any("Something covers" in f for f in of(x)["flags"])
    for shots in ([a, same], [same, a]): x = one().identify(shots); assert x["outcome"]["verdict"] == "insufficient" and "another angle" in of(x)["ask"]


def test_a_clean_photo_of_another_card_does_not_clear_a_real_difference(one):
    """Until 2027-01-01 the clean photo won, in either order."""
    other = swapped(art(1), art(41), 300, 400, 100); said = art(1); cv2.putText(said, "No.25", (400, 740), 2, 1.8, (20, 20, 160), 5, cv2.LINE_AA)
    for im in (other, said):
        for shots in ([photo(im), photo(art(1), .7, 40)], [photo(art(1)), photo(im, .7, 40)]):
            r = one().identify(shots); assert r["outcome"]["verdict"] == "insufficient" and "mixed" in of(r)["unresolved"] and "one card at a time" in of(r)["ask"]


def test_a_finger_over_a_plain_part_is_still_a_finger(one, tmp_path):
    """There only its colour gives it away, and the outer strip is left out of the colour check, so it seems to start inside the card."""
    im = art(1); im[160:790, :480] = (120, 200, 140); cv2.imwrite(str(tmp_path / "a.png"), im); e = one()
    for at, r in (((150, 300), 45), ((130, 500), 60)): assert e.identify([photo(im, over=finger(at, r)), photo(im, .7, 40)])["outcome"]["verdict"] == "probable"


@pytest.mark.parametrize("box,colour", [((0, 370, 170, 460), (40, 85, 160)), ((0, 370, 170, 460), (160, 85, 40)), ((300, 860, 460, 1000), (140, 170, 225)), ((0, 500, 80, 570), (90, 120, 180))])
def test_a_printed_stripe_at_the_edge_is_no_finger(one, box, colour):
    """Found by Codex on 2027-01-01. It stops where the card does, so a clean photo of another card must not clear it."""
    im = art(1); cv2.rectangle(im, box[:2], box[2:], colour, -1)
    for shots in ([photo(im)], [photo(im), photo(art(1), turn=18)], [photo(art(1), turn=18), photo(im)], [photo(cv2.GaussianBlur(im, (0, 0), 11)), photo(art(1), turn=18)]):
        assert one().identify(shots)["outcome"]["verdict"] == "insufficient"


def test_a_photo_too_blurred_to_judge_names_the_card_and_asks_for_a_sharper_one(one):
    """A sharp reference doesn't fit it, one as soft does. That is no proof, because a changed card would pass too."""
    for im in (art(1), swapped(art(1), art(41), 300, 400, 100)):
        r = one().identify([photo(cv2.GaussianBlur(im, (0, 0), 15))]); assert r["outcome"]["verdict"] == "insufficient" and "sharp" in of(r)["unresolved"] and "sharper" in of(r)["ask"]


@pytest.mark.parametrize("blur", [5, 7])
def test_a_small_change_shows_in_a_blurred_photo_too(one, blur):
    for s, x, y in ((41, 300, 400), (43, 480, 250), (44, 220, 300)):
        r = one().identify([photo(cv2.GaussianBlur(swapped(art(1), art(s), x, y, 130), (0, 0), blur))]); assert r["outcome"]["verdict"] == "insufficient"


def test_a_shadow_across_most_of_the_right_card_is_no_difference(one):
    for k in (.6, .45):
        im = art(1).astype(float); m = np.zeros(im.shape[:2], np.uint8); cv2.fillPoly(m, [np.int32([[0, 300], [720, 650], [720, 1000], [0, 1000]])], 255); im[m > 0] *= k
        assert one().identify([photo(im.astype(np.uint8))])["outcome"]["verdict"] == "probable"


def test_a_plain_patch_in_another_colour_is_no_shine(one, tmp_path):
    """Brown over violet with nothing drawn on it: dimmed print under a haze could nearly look like that."""
    plain = np.full((1000, 720, 3), (200, 140, 150), np.uint8); im = art(1); im[200:460, 180:440] = plain[200:460, 180:440]; changed = im.copy(); changed[250:410, 230:390] = (120, 150, 180)
    cv2.imwrite(str(tmp_path / "a.png"), im); p = one(); assert p.identify([photo(im)])["outcome"]["verdict"] == "probable"
    assert p.identify([photo(changed)])["outcome"]["verdict"] == "insufficient"


def test_a_miscut_of_the_right_card_is_still_that_card():
    """Its print is shifted, so a strip along one edge shows the border where the picture should be."""
    cat = R.items(); e = Engine([c for c in load_all(ROOT / "data") if c.id == "topsun-gengar-blue"], ROOT)
    for cut in ((60, 8), (-60, 0)):
        o = e.identify([R.render_view(cat, dict(item="topsun-gengar-blue", face=f, seed=18, photo=dict(seed=18), **({"miscut": list(cut)} if f == "front" else {}))) for f in ("front", "back")])["outcome"]
        assert o["verdict"] in ("exact", "probable") and o["id"] == "topsun-gengar-blue"


def test_foil_of_an_unmeasured_kind_is_never_claimed(one):
    r = one(finish="holo").identify([photo(art(1))]); assert r["outcome"]["verdict"] == "insufficient" and "unchecked" in r["candidates"][0]["unresolved"]


def test_a_printed_number_rules_out_the_card_without_one():
    items = [c for c in load_all(ROOT / "data") if c.id == "topsun-charizard-nonum"]; assert items
    cat = R.items(); shots = [R.render_view(cat, dict(item="topsun-charizard-blue", face=f, seed=21, tilt=4, spec={})) for f in ("front", "back")]
    r = Engine(items, ROOT).identify(shots); row = r["candidates"][0]
    assert r["outcome"]["verdict"] == "lookalike" and any(k["field"] == "card_number" for k in row["contradictions"])


def two(tmp_path, monkeypatch, second, **facts):
    """Two entries on file in one frame. By default they show different Pokémon."""
    monkeypatch.setitem(layouts.FRONT, "unmeasured", {"border": "rim", "art": (.06, .06, .94, .94)}); cv2.imwrite(str(tmp_path / "a.png"), art(61)); cv2.imwrite(str(tmp_path / "b.png"), second)
    mk = lambda i, **f: Collectible(i, i, "seal", {k: Fact(v, "hand_checked", "t") for k, v in f.items()}, {"front": f"{i}.png"}, "unmeasured")
    return Engine([mk("a", character="Xerneas", card_number="01"), mk("b", **{"character": "Yveltal", "card_number": "02", **facts})], tmp_path)


def test_different_pokemon_in_one_frame_are_told_apart_by_their_pictures(tmp_path, monkeypatch):
    """Two real sheets were held back for a close-up of the number, although their pictures have nothing in common."""
    e = two(tmp_path, monkeypatch, art(62))
    for i, seed in (("a", 61), ("b", 62)): o = e.identify([photo(art(seed))])["outcome"]; assert o["verdict"] == "probable" and o["id"] == i
    assert e.identify([photo(art(63))])["outcome"]["verdict"] == "insufficient"          # a third sheet, which isn't on file
    o = e.identify([photo(art(61)), photo(art(62), turn=12)])["outcome"]; assert o["verdict"] == "insufficient" and "more than one card" in o["text"]


def test_wear_does_not_settle_two_versions_of_one_picture(tmp_path, monkeypatch):
    """The reference of the other version is worn. That it looks different there proves nothing about which version the photo shows."""
    worn = swapped(art(61), art(64), 300, 400, 200); e = two(tmp_path, monkeypatch, worn, character="Xerneas", card_number="01", printing="no number")
    o = e.identify([photo(art(61))])["outcome"]; assert o["verdict"] == "insufficient"


@pytest.mark.parametrize("back, want", [("green", "insufficient"), ("blue", "probable"), (None, "probable")])
def test_a_front_photo_does_not_choose_between_two_backs(one, back, want):
    """A version known to have another back has the same front, whether or not there is a picture of it."""
    e = one(back="blue"); a = e.items["a"]; f = {k: v for k, v in a.facts.items() if k != "back"} | ({"back": Fact(back, "documented", "t")} if back else {})
    e.items["t"] = t = Collectible("t", "Seal 01, other", "seal", f); e.unpictured.append(t); e.who["t"] = e.who["a"]; e.words["t"] = set()
    r = e.identify([photo(art(1))]); assert r["outcome"]["verdict"] == want
    if want == "insufficient": assert r["outcome"]["text"].endswith("Add a photo of the back to settle it.")
