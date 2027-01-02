"""Versions of one card whose pictures were not cropped at quite the same place, versions nobody has listed, and print on foil."""
import sys
from pathlib import Path
import cv2, numpy as np, pytest
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import render as R                                          # noqa: E402
from finder import layouts, vision as V                     # noqa: E402
from finder.engine import Engine                            # noqa: E402
from finder.schema import Collectible, Fact, load_all       # noqa: E402
from test_same_frame import art, photo                      # noqa: E402
CUT = [(0, 0, 0, 0), (11, 3, 0, 9), (2, 10, 9, 0)]           # left, top, right and bottom, as a hand crops them


@pytest.fixture(scope="module")
def known(): return {c.id: c for c in load_all(ROOT / "data") if c.id in R.items()}


def engine(known, folder, ids):
    cat, out = R.items(), []
    for n, k in enumerate(ids):
        sp = R.spec_of(cat[k]); im = {}
        for face in cat[k]["images"]:
            a = np.asarray(R.front(sp) if face == "front" else R.back(sp))[..., ::-1]; l, t, r, b = CUT[n % 3]; im[face] = f"{k}-{face}.png"; cv2.imwrite(str(folder / im[face]), a[t:a.shape[0] - b, l:a.shape[1] - r])
        c = known[k]; out.append(Collectible(k, c.title, c.family, c.facts, im, c.layout))
    return Engine(out, folder)


def shots(k, back=True): sp = R.spec_of(R.items()[k]); return [R.photo(R.front(sp, 77), 77, tilt=6)] + ([R.photo(R.back(sp, cut_seed=78), 79)] if back else [])


PIKACHU = ["topsun-pikachu-blue", "topsun-pikachu-green", "topsun-pikachu-nonum"]


@pytest.mark.parametrize("k", PIKACHU)
def test_differently_cropped_pictures_do_not_hold_the_right_card_back(known, tmp_path, k):
    r = engine(known, tmp_path, PIKACHU).identify(shots(k)); assert r["outcome"]["verdict"] in ("exact", "probable") and r["outcome"]["id"] == k


def test_a_missing_number_is_not_taken_for_shine(known, tmp_path):
    r = engine(known, tmp_path, PIKACHU[:2]).identify(shots(PIKACHU[2])); assert r["outcome"]["verdict"] == "insufficient" and "card number" in r["outcome"]["text"]


@pytest.mark.parametrize("have,shown", [("norarity", "rarity"), ("rarity", "norarity")])
def test_a_rarity_symbol_too_many_or_too_few_asks_for_a_close_up(known, tmp_path, have, shown):
    r = engine(known, tmp_path, [f"jbase-charizard-{have}"]).identify(shots(f"jbase-charizard-{shown}", back=False)); assert r["outcome"]["verdict"] == "insufficient" and "rarity" in r["outcome"]["text"]


def test_a_front_alone_never_names_a_back(known, tmp_path):
    r = engine(known, tmp_path, PIKACHU[1:2]).identify(shots(PIKACHU[0], back=False)); assert r["outcome"]["verdict"] == "insufficient" and "back" in r["outcome"]["text"]


def sticker(named):
    im = cv2.convertScaleAbs(art(1), alpha=.7); cv2.rectangle(im, (70, 360), (650, 530), (70, 110, 140), -1)
    if named: cv2.putText(im, "WINDIE", (85, 490), 2, 4.2, (10, 20, 30), 20, cv2.LINE_AA)
    return im


def sheen(im, seed):
    """Foil under another light: every part changes its colour and brightness, and the print stays where it is."""
    c = cv2.resize(np.random.default_rng(seed).uniform(.75, 1.25, (5, 4, 3)).astype(np.float32), (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC); return (im * c).clip(0, 255).astype(np.uint8)


@pytest.fixture
def foil(tmp_path, monkeypatch):
    monkeypatch.setitem(layouts.FRONT, "unmeasured", {"border": "rim", "art": (.06, .06, .94, .94)}); out = []
    for k, seed in (("gold", 1), ("plain", 2)):
        cv2.imwrite(str(tmp_path / f"{k}.png"), sheen(sticker(k == "gold"), seed)); out.append(Collectible(k, k, "seal", {f: Fact(v, "hand_checked", "t") for f, v in dict(character="Arcanine", finish="holo", printing=f"{k} name").items()}, {"front": f"{k}.png"}, "unmeasured"))
    return Engine(out, tmp_path)


def rows(r): return {c["id"]: c for c in r["candidates"]}


def test_print_on_foil_rules_out_the_version_without_it_and_proves_nothing_more(foil):
    r = foil.identify([photo(sheen(sticker(True), 3))]); c = rows(r); assert c["plain"]["verdict"] == "lookalike" and c["gold"]["verdict"] == "insufficient"


def test_print_that_is_not_seen_on_foil_rules_nothing_out(foil):
    r = foil.identify([photo(sheen(sticker(False), 4))]); c = rows(r); assert {x["verdict"] for x in c.values()} == {"insufficient"} and "close-up of the name" in r["outcome"]["text"]


def test_shine_on_one_reference_is_not_missing_print(tmp_path):
    a = sheen(sticker(True), 1); b = a.copy(); cv2.ellipse(b, (230, 440), (170, 70), 0, 0, 360, (255, 255, 255), -1)
    for n, im in (("a", a), ("b", b)): cv2.imwrite(str(tmp_path / f"{n}.png"), im)
    A, B = (V.make_ref(tmp_path / f"{n}.png", "carddass", "front") for n in "ab"); p = V.Photo(photo(sheen(sticker(True), 5))); assert V.print_apart(V.refine(p, V.register(p, A), A), A, B) is None


def test_earlier_searches_and_photo_order_change_nothing(known, tmp_path):
    """The shift between two pictures used to be measured from whichever side came up first, and a close call could tip with it."""
    def said(r): return r["outcome"]["verdict"], r["outcome"]["id"], sorted((c["id"], c["verdict"], sorted(c["flags"]), sorted(c["unresolved"])) for c in r["candidates"])
    sp = R.spec_of(R.items()[PIKACHU[1]]); photos = [*shots(PIKACHU[1]), R.photo(R.front(sp, 91), 91, tilt=14)]; seen, moves = [], []
    for first, order in ((1, photos), (-1, photos[::-1])):
        e = engine(known, tmp_path, PIKACHU)
        for a, b in zip(PIKACHU, PIKACHU[1:] + PIKACHU[:1]): e._move(*(a, b)[::first], "front")
        moves.append([e._move(a, b, "front") for a in PIKACHU for b in PIKACHU if a != b]); seen.append(said(e.identify(order)))
    assert seen[0] == seen[1] and any(m is not None for m in moves[0]) and all(x is y is None or np.array_equal(x, y) for x, y in zip(*moves))
