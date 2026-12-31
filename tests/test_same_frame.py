"""Cards that share a frame, a logo or a picture with the only reference on file must not be taken for it. Drawn after the first test on real cards."""
import sys
from pathlib import Path
import cv2, numpy as np, pytest
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import render as R                                      # noqa: E402
from finder import layouts                              # noqa: E402
from finder.engine import Engine                        # noqa: E402
from finder.schema import Collectible, Fact, load_all   # noqa: E402


def art(seed):
    """A picture of its own inside a frame, title and footer that every card of the set has."""
    im = np.full((1000, 720, 3), 235, np.uint8); rng = np.random.default_rng(seed)
    for _ in range(45):
        x, y = int(rng.integers(90, 630)), int(rng.integers(190, 760)); cv2.circle(im, (x, y), int(rng.integers(15, 70)), tuple(int(v) for v in rng.integers(20, 230, 3)), -1)
        cv2.line(im, (x, y), (int(rng.integers(70, 650)), int(rng.integers(170, 780))), tuple(int(v) for v in rng.integers(0, 200, 3)), 5)
    cv2.rectangle(im, (20, 20), (700, 980), (60, 40, 30), 12); cv2.rectangle(im, (50, 150), (670, 800), (60, 40, 30), 6)
    for n, t in enumerate(("DOUBLE SEAL", "POCKET STICKER SERIES", "MADE IN JAPAN 2014 (C)")): cv2.putText(im, t, (60, (110, 870, 930)[n]), 2, (2.2, 1.3, 1.1)[n], (30, 30, 120), (5, 3, 3)[n], cv2.LINE_AA)
    return im


def photo(im, k=.8):
    bed = np.full((1200, 1000, 3), 45, np.uint8); M = cv2.getPerspectiveTransform(np.float32([[0, 0], [720, 0], [720, 1000], [0, 1000]]), np.float32([[130, 90], [850, 110], [870, 1105], [115, 1090]]))
    w = cv2.warpPerspective(im, M, (1000, 1200)); on = cv2.warpPerspective(np.full(im.shape[:2], 255, np.uint8), M, (1000, 1200)) > 0; bed[on] = (w[on] * k + 12).astype(np.uint8)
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
def test_a_poor_photo_of_the_right_card_asks_for_another(one, change):
    r = one().identify([photo(change(art(1)))]); assert r["outcome"]["verdict"] == "insufficient" and of(r) and "photo of the" in of(r)["ask"]


def test_a_light_shadow_or_some_blur_is_no_obstacle(one):
    for im in (shade(art(1), .6), cv2.GaussianBlur(art(1), (0, 0), 6)): assert one().identify([photo(im)])["outcome"]["verdict"] == "probable"


def test_foil_of_an_unmeasured_kind_is_never_claimed(one):
    r = one(finish="holo").identify([photo(art(1))]); assert r["outcome"]["verdict"] == "insufficient" and "unchecked" in r["candidates"][0]["unresolved"]


def test_a_printed_number_rules_out_the_card_without_one():
    items = [c for c in load_all(ROOT / "data") if c.id == "topsun-charizard-nonum"]; assert items
    cat = R.items(); shots = [R.render_view(cat, dict(item="topsun-charizard-blue", face=f, seed=21, tilt=4, spec={})) for f in ("front", "back")]
    r = Engine(items, ROOT).identify(shots); row = r["candidates"][0]
    assert r["outcome"]["verdict"] == "lookalike" and any(k["field"] == "card_number" for k in row["contradictions"])
