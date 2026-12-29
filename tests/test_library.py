import csv, io, sys, zipfile
from pathlib import Path
import cv2, numpy as np, pytest
from PIL import ImageDraw
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import render                                       # noqa: E402
from finder import library as L                     # noqa: E402
from finder.engine import Engine                    # noqa: E402
from finder.schema import load_all                  # noqa: E402


def art(n, label="plain"):
    im = render.art(f"sticker {n}", 400, 400); d = ImageDraw.Draw(im); dark = label == "dark"
    d.rectangle((60, 330, 340, 390), fill=(60, 90, 200) if dark else (250, 250, 240)); d.text((80, 340), f"NAME {n}", font=render.font(36), fill=(255, 255, 255) if dark else (20, 20, 20)); return im


def shot(im, blur=1.):
    q = np.float32([[180, 150], [610, 190], [580, 620], [150, 570]]); H = cv2.getPerspectiveTransform(np.float32([[0, 0], [400, 0], [400, 400], [0, 400]]), q)
    o = cv2.warpPerspective(np.asarray(im)[..., ::-1], H, (800, 760), borderValue=(120, 125, 130)); return cv2.imencode(".jpg", cv2.GaussianBlur(o, (0, 0), blur))[1].tobytes()


@pytest.fixture(scope="module")
def setup(tmp_path_factory):
    home = tmp_path_factory.mktemp("refs"); d = home / "stickers"; d.mkdir(); mp = pytest.MonkeyPatch(); mp.setattr(L, "_cache", lambda: home)
    items = load_all(ROOT / "data"); ids = [c.id for c in items if c.id.startswith("daiichi")][:12]; rows = []
    with zipfile.ZipFile(d / "a.zip", "w") as z:
        for i, iid in enumerate(ids):               # 0 and 1 share their art and differ in the label, 2 and 3 are the same picture
            b = io.BytesIO(); art({1: 0, 3: 2}.get(i, i), "dark" if i == 1 else "plain").save(b, "PNG"); z.writestr(f"{i}.png", b.getvalue()); rows.append((iid, f"{i}.png", "a.zip"))
        z.writestr("bad.png", b"not a picture"); rows.append((items[-1].id, "bad.png", "a.zip"))
    with open(d / "index.csv", "w", newline="", encoding="utf-8") as f: w = csv.writer(f); w.writerow(("entry_id", "file", "zip")); w.writerows([*rows, ("not-an-entry", "0.png", "a.zip")])
    lib = L.Library(home, {c.id for c in items}); yield Engine(items, ROOT, lib), ids, lib; mp.undo()


def test_private_picture_is_probable_at_best(setup):
    e, ids, _ = setup; r = e.identify([shot(art(7))]); assert r["outcome"]["verdict"] == "probable" and r["outcome"]["id"] == ids[7]
    assert any("not to a printed copy" in f for f in r["candidates"][0]["flags"]) and r["candidates"][0]["item"]["private_picture"]


def test_same_art_is_told_apart_by_its_label(setup):
    e, ids, _ = setup
    for label, i in (("plain", 0), ("dark", 1)):
        r = e.identify([shot(art(0, label))]); assert r["outcome"]["id"] == ids[i] and {c["id"]: c["verdict"] for c in r["candidates"]}[ids[1 - i]] == "lookalike"


def test_identical_pictures_stay_undecided(setup):
    e, ids, _ = setup; r = e.identify([shot(art(2))]); assert r["outcome"]["verdict"] == "insufficient" and set(r["outcome"]["options"]) == {ids[2], ids[3]}


def test_unknown_sticker_and_two_stickers(setup):
    e, ids, _ = setup; assert e.identify([shot(render.art("never seen", 400, 400))])["outcome"]["id"] is None
    r = e.identify([shot(art(6)), shot(art(7))]); assert r["outcome"]["verdict"] == "insufficient" and "more than one card" in r["outcome"]["text"]


def test_text_that_disagrees_is_said(setup):
    e, ids, _ = setup; r = e.identify([shot(art(7))], "english"); assert r["candidates"][0]["verdict"] == "lookalike"


def test_bad_rows_are_skipped(setup): assert len(setup[2]) == 13 and "not-an-entry" not in setup[2]


def test_same_drawing_on_a_sticker_we_do_not_have_is_not_named(setup):
    e, ids, _ = setup; im = art(7); ImageDraw.Draw(im).rectangle((60, 20, 340, 120), fill=(20, 140, 60)); r = e.identify([shot(im)])
    assert r["outcome"]["verdict"] == "insufficient" and r["outcome"]["id"] is None and r["outcome"]["options"] == [ids[7]] and "another series" in r["candidates"][0]["flags"][0]
