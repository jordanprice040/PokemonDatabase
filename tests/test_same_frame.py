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


def test_foil_of_an_unmeasured_kind_is_never_claimed(one):
    r = one(finish="holo").identify([photo(art(1))]); assert r["outcome"]["verdict"] == "insufficient" and "unchecked" in r["candidates"][0]["unresolved"]


def test_a_printed_number_rules_out_the_card_without_one():
    items = [c for c in load_all(ROOT / "data") if c.id == "topsun-charizard-nonum"]; assert items
    cat = R.items(); shots = [R.render_view(cat, dict(item="topsun-charizard-blue", face=f, seed=21, tilt=4, spec={})) for f in ("front", "back")]
    r = Engine(items, ROOT).identify(shots); row = r["candidates"][0]
    assert r["outcome"]["verdict"] == "lookalike" and any(k["field"] == "card_number" for k in row["contradictions"])
