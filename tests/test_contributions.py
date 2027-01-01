import io, json, os, shutil, subprocess, sys, threading
from http.server import ThreadingHTTPServer
from pathlib import Path
import cv2, numpy as np, pytest
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from finder import contributions as K
from finder.contributions import Contributions
from finder.profiles import Profiles
from finder.schema import load_all

ITEMS = {c.id: c for c in load_all(ROOT / "data")}; BLUE = "topsun-charizard-blue"; YES = dict(took=True, adult=True, terms=True)
QUAD = np.float32([[400, 260], [1530, 330], [1480, 1950], [330, 1880]])


def shot(face="front", iid=BLUE, quad=QUAD, size=(1900, 2200), exif=False):
    """A drawn test card lying at an angle on a grey table."""
    card = cv2.resize(cv2.imread(str(ROOT / f"data/refs/{iid}_{face}.png")), None, fx=2, fy=2); h, w = card.shape[:2]; rng = np.random.default_rng(1)
    bg = np.clip(rng.normal(95, 4, (size[1], size[0], 3)), 0, 255).astype(np.uint8); M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), quad)
    on = cv2.warpPerspective(np.full((h, w), 255, np.uint8), M, size) > 0; bg[on] = cv2.warpPerspective(card, M, size)[on]; im = Image.fromarray(bg[..., ::-1]); b = io.BytesIO(); ex = Image.Exif()
    if exif: ex[0x010F] = "SecretCam"; ex.get_ifd(0x8825)[1] = "N"
    im.save(b, "JPEG", quality=93, exif=ex); return b.getvalue()


@pytest.fixture
def k(tmp_path):
    p = Profiles(tmp_path, ITEMS); c = Contributions(tmp_path, ITEMS, (), p); c.me = p.all()[0]["id"]; c.other = p.save(dict(name="Second person"))["id"]; return c


def send(k, faces=("front", "back"), item=BLUE, **x):
    ph = [dict(face=f, corners=(QUAD / [1900, 2200]).tolist()) for f in faces]
    return k.submit(dict(item=item, profile=k.me, version=K.TERMS, boxes=YES, photos=ph) | x, [shot("back" if f == "back" else "front", quad=QUAD + 9 * i) for i, f in enumerate(faces)])


def ok(k, sid, who, ticks=("back", "card_number"), **x): return k.review(dict(id=sid, profile=who, action="shown", fine=True, ticks=list(ticks)) | x)


def test_corners_are_found_and_the_card_is_straightened(k):
    r = k.check(dict(item=BLUE, face="front"), [shot()]); assert r["found"] and r["straight"]
    assert np.abs(np.array(r["corners"]) * [1900, 2200] - QUAD).max() < 15
    im = K.decode(shot(), K.KEEP); flat = K.straighten(im, r["corners"]); ref = cv2.resize(cv2.imread(str(ROOT / f"data/refs/{BLUE}_front.png")), flat.shape[1::-1])
    assert np.abs(flat.astype(int) - ref).mean() < 12
    blank = io.BytesIO(); Image.new("RGB", (1200, 1600), (90, 90, 90)).save(blank, "JPEG"); assert not k.check(dict(item=BLUE, face="front"), [blank.getvalue()])["found"]


def test_nothing_private_is_kept_in_the_file(k):
    r = k.submit(dict(item=BLUE, profile=k.me, version=K.TERMS, boxes=YES, photos=[dict(face="front", corners=(QUAD / [1900, 2200]).tolist(), covers=[[.4, .4, .5, .5]])]), [shot(exif=True)]); files = list((k.dir / r["id"]).glob("*.jpg")); assert len(files) == 3
    for f in files: assert not dict(Image.open(f).getexif()) and b"SecretCam" not in f.read_bytes()
    im = cv2.imread(str(next(f for f in files if "-" not in f.name))); h, w = im.shape[:2]; assert np.abs(im[int(.42 * h):int(.48 * h), int(.42 * w):int(.48 * w)].astype(int) - 40).max() < 6
    assert "hash" not in r["photos"][0]


@pytest.mark.parametrize("bad", [dict(boxes=dict(YES, adult=False)), dict(boxes=dict(YES, took="yes")), dict(boxes={}), dict(version="old"), dict(item="nope"), dict(item="own-0123456789"), dict(profile="0000000000"), dict(photos=[]),
                                 dict(photos=[dict(face="back"), dict(face="closeup")]), dict(photos=[dict(face="front"), dict(face="back")]), dict(photos=[dict(face="front", corners=[[0, 0], [2, 0], [1, 1], [0, 1]]), dict(face="back")]),
                                 dict(photos=[dict(face="front", corners=[[.1, .1], [.1, .1], [.1, .1], [.1, .1]]), dict(face="back")])])
def test_a_bad_form_saves_nothing(k, bad):
    with pytest.raises(ValueError): send(k, **bad)
    assert k.all() == [] and not list(k.dir.glob("*"))


def test_small_photos_are_refused(k):
    im = Image.open(io.BytesIO(shot())).resize((760, 880)); b = io.BytesIO(); im.save(b, "JPEG")
    with pytest.raises(ValueError, match="pixels"): k.submit(dict(item=BLUE, profile=k.me, version=K.TERMS, boxes=YES, photos=[dict(face="front", corners=(QUAD / [1900, 2200]).tolist())]), [b.getvalue()])


def test_a_photo_is_shown_only_when_every_lookalike_is_ruled_out(k):
    r = send(k); sid = r["id"]; assert r["status"] == "waiting" and r["test"]
    o = k.open(sid); kin = {x["id"] for x in o["kin"]}; assert {"topsun-charizard-green", "topsun-charizard-nonum"} <= kin
    with pytest.raises(ValueError, match="still possible"): ok(k, sid, k.me, ())
    with pytest.raises(ValueError, match="fine to show"): ok(k, sid, k.me, fine=False)
    with pytest.raises(ValueError, match="separate"): ok(k, sid, k.me, ("year",))
    assert k.get(sid)["status"] == "waiting"
    every = [p["field"] for p in o["points"] if p["can"]]; r = ok(k, sid, k.me, every); assert r["status"] == "shown" and r["label"] == "Checked by its owner only" and not r["matching"]


def test_a_detail_needs_a_photo_that_can_show_it(k):
    r = send(k, ("front",)); p = {x["field"]: x for x in k.open(r["id"])["points"]}; assert not p["back"]["can"] and p["card_number"]["can"]
    with pytest.raises(ValueError, match="No photo here"): ok(k, r["id"], k.me)


def test_matching_needs_two_different_people_and_not_a_test_copy(k):
    sid = send(k)["id"]; t = [p["field"] for p in k.open(sid)["points"] if p["can"]]; ok(k, sid, k.me, t)
    with pytest.raises(ValueError, match="someone else"): ok(k, sid, k.me, t)
    r = ok(k, sid, k.other, t); assert r["checked"] == 2 and r["label"] == "Checked by two people" and not r["matching"]
    sid = send(k)["id"]; ok(k, sid, k.me, t, test=False); assert ok(k, sid, k.other, t)["matching"]


def test_trainer_cards_are_compared_by_name_and_the_closest_come_first(k):
    kin = [x["title"] for x in k.points("tcg-en-base1-77-normal-shadowless")["kin"]]; assert kin and all("Pokémon Trader" in t for t in kin) and "Base Set" in kin[0]


def test_twins_the_catalogue_cannot_tell_apart_can_not_be_shown(k):
    iid = next(i for i in ITEMS if i.startswith("daiichi") and k.points(i)["twins"]); assert k.standing(dict(item=iid, photos=[dict(face=f) for f in K.FACES]), [p["field"] for p in k.points(iid)["points"]])


def test_sent_back_then_replaced(k):
    sid = send(k)["id"]
    with pytest.raises(ValueError, match="reason"): k.review(dict(id=sid, profile=k.me, action="fix"))
    with pytest.raises(ValueError): send(k, replace=sid)                      # still waiting
    r = k.review(dict(id=sid, profile=k.me, action="fix", reason="Glare on the number")); assert r["status"] == "fix"
    old = {f.name for f in (k.dir / sid).glob("*.jpg")}; r = send(k, replace=sid); assert r["id"] == sid and r["status"] == "waiting" and r["history"][0]["reason"] == "Glare on the number"
    assert not old & {f.name for f in (k.dir / sid).glob("*.jpg")}
    k.review(dict(id=sid, profile=k.me, action="refused", reason="Copied"))
    with pytest.raises(ValueError): ok(k, sid, k.me)


def test_taking_photos_back_deletes_them(k):
    sid = send(k, credit="Ann", note="hello")["id"]
    with pytest.raises(ValueError, match="Only the person"): k.withdraw(dict(id=sid, profile=k.other))
    r = k.withdraw(dict(id=sid, profile=k.me)); assert r["status"] == "withdrawn" and r["photos"] == [] and r["credit"] == "" and r["agreed"]["version"] == K.TERMS and [f.name for f in (k.dir / sid).iterdir()] == ["record.json"]
    with pytest.raises(ValueError): k.open(sid)
    with pytest.raises(ValueError): ok(k, sid, k.me)


def test_a_taken_back_photo_that_was_held_open_goes_later(k, monkeypatch):
    from finder import files
    sid = send(k)["id"]; me = k.get(sid)["by"]["id"]; left = lambda: list((k.dir / sid).glob("*.jpg"))
    with monkeypatch.context() as m:
        m.setattr(files, "gone", lambda f: (_ for _ in ()).throw(PermissionError("in use")))
        with pytest.raises(ValueError, match="could not be deleted yet"): k.withdraw(dict(id=sid, profile=me))
    assert left() and k.get(sid)["photos"] == []; k.withdraw(dict(id=sid, profile=me)); assert not left()
    (k.dir / sid / "x.jpg").write_bytes(b"x"); K.Contributions(k.dir.parent, k.items, k.library, k.profiles); assert not left()


def test_the_same_photo_twice_is_pointed_out(k):
    send(k); assert any("already sent" in t for p in send(k)["photos"] for _, t in p["notes"])
    with pytest.raises(ValueError, match="twice"): k.submit(dict(item=BLUE, profile=k.me, version=K.TERMS, boxes=YES, photos=[dict(face="front", corners=(QUAD / [1900, 2200]).tolist()), dict(face="closeup")]), [shot(), shot()])


def test_photos_can_be_deleted_after_their_profile_is_gone(k):
    sid = send(k)["id"]; k.profiles.remove(k.me); assert next(r for r in k.all() if r["id"] == sid)["orphan"]
    assert k.withdraw(dict(id=sid, profile=k.other))["photos"] == [] and [f.name for f in (k.dir / sid).iterdir()] == ["record.json"]


def test_only_its_own_pictures_can_be_read(k):
    sid = send(k)["id"]; n = k.get(sid)["photos"][0]["name"]; assert k.picture(sid, n + "-show.jpg")[:2] == b"\xff\xd8"
    for a, b in ((sid, "record.json"), ("..", n + ".jpg"), (sid, "../record.json")):
        with pytest.raises(ValueError): k.picture(a, b)


def test_every_item_has_a_plan(k):
    for i in ITEMS:
        p = k.plan(i); f = [s["face"] for s in p["shots"]]; assert f[0] == "front" and len(set(f)) == len(f) <= K.MOST
    assert [s["face"] for s in k.plan(BLUE)["shots"]] == ["front", "back", "closeup"] and "tag" in [s["face"] for s in k.plan(next(i for i in ITEMS if i.startswith("pokedoll")))["shots"]]


def _playwright():
    if not shutil.which("node"): return False
    return subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, cwd=ROOT).returncode == 0


@pytest.mark.skipif(not _playwright(), reason="Playwright is not installed")
def test_in_a_browser(tmp_path):
    import app
    from finder.service import Service
    (tmp_path / "f.jpg").write_bytes(shot()); (tmp_path / "b.jpg").write_bytes(shot("back")); srv = ThreadingHTTPServer(("127.0.0.1", 0), app.H); app.S, app.PORT = Service(tmp_path / "private"), srv.server_port
    from finder import backup
    other = Profiles(tmp_path / "other", ITEMS); other.mark(dict(profile=other.all()[0]["id"], item=BLUE, owned={})); (tmp_path / "bk.json").write_bytes(backup.make(other)); (tmp_path / "bad.json").write_text("nonsense")
    app.S.profiles.all(); threading.Thread(target=srv.serve_forever, daemon=True).start()
    try: r = subprocess.run(["node", str(ROOT / "tests/contribute_browser.js"), f"http://127.0.0.1:{srv.server_port}/", str(tmp_path)], capture_output=True, text=True, encoding="utf-8", timeout=180)
    finally: srv.shutdown()
    assert r.returncode == 0, r.stdout + r.stderr
