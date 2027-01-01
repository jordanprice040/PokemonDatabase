"""The Scan page's picture suggestions: the right picture is named, nothing is forced, and no verdict ever comes of it."""
import csv, json, sys, threading, time, urllib.request
from pathlib import Path
import cv2, numpy as np, pytest
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import render                                       # noqa: E402
from finder import library as L, looks as K         # noqa: E402
from finder.display import DisplayImages            # noqa: E402
from finder.library import Library                  # noqa: E402

IDS = [f"item-{i}" for i in range(6)]


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch): d = tmp_path / "cache"; d.mkdir(); monkeypatch.setattr(L, "_cache", lambda: d); return d


def art(seed): return np.asarray(render.art(seed, 300, 420).convert("RGB"))[..., ::-1].copy()


def photo(im, turn=0):
    """The item on a table, seen at an angle."""
    h, w = im.shape[:2]; H = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32([[190, 120], [590, 150], [560, 700], [150, 670]]))
    o = cv2.warpPerspective(im, H, (780, 820), borderValue=(120, 125, 130)); return cv2.imencode(".jpg", np.rot90(o, turn))[1].tobytes()


def folder(d, rows):
    """rows: [(entry, picture)]. Entries given the same picture share its file, as they do in the real folder."""
    d.mkdir(parents=True, exist_ok=True); out = []
    for iid, im in rows:
        b = cv2.imencode(".webp", im)[1].tobytes(); name = f"{__import__('hashlib').sha256(b).hexdigest()}.webp"; (d / name).write_bytes(b); out.append(dict(entry_id=iid, file=name, source="https://example.org/x", credit="Drawn"))
    with (d / "index.csv").open("w", encoding="utf-8", newline="") as f: w = csv.DictWriter(f, list(out[0])); w.writeheader(); w.writerows(out)


def made(tmp, rows, refs=()):
    folder(tmp / "display", rows); r = tmp / "reference-images/mine"; r.mkdir(parents=True, exist_ok=True); (r / "index.csv").write_text("entry_id,file,zip\n" + "".join(f"{i},{i}.png,\n" for i, _ in refs), encoding="utf-8")
    for i, im in refs: cv2.imwrite(str(r / f"{i}.png"), im)
    return K.Looks(DisplayImages(tmp / "display", set(IDS)), Library(tmp / "reference-images", set(IDS)))


def test_the_right_picture_is_named_whichever_way_up_and_all_entries_that_share_it(tmp_path):
    x = made(tmp_path, [(IDS[0], art("one")), (IDS[1], art("two")), (IDS[2], art("two"))], [(IDS[3], art("three"))]).prepare()
    assert [h["id"] for h in x.find(photo(art("one")))] == [IDS[0]] and [h["id"] for h in x.find(photo(art("one"), 2))] == [IDS[0]]
    assert sorted(h["id"] for h in x.find(photo(art("two")))) == IDS[1:3]
    assert [h["id"] for h in x.find(photo(art("three")))] == [IDS[3]]          # a sticker reference counts too


def test_an_item_without_a_picture_brings_up_nothing(tmp_path):
    x = made(tmp_path, [(i, art(i)) for i in IDS[:4]]).prepare()
    assert x.find(photo(art("something else"))) == [] and x.find(cv2.imencode(".jpg", np.full((400, 300, 3), 200, np.uint8))[1].tobytes()) == []
    assert x.find(photo(art(IDS[0])[:, ::-1].copy())) == []                      # a mirrored drawing isn't the same item
    assert made(tmp_path / "none", [("unknown", art("one"))]).prepare().find(photo(art("one"))) == []


def test_only_new_pictures_are_read_again_and_a_damaged_file_does_not_matter(tmp_path, cache, monkeypatch):
    made(tmp_path, [(i, art(i)) for i in IDS[:3]]).prepare(); read = []; real = K.Looks._one; monkeypatch.setattr(K.Looks, "_one", lambda s, n: read.append(n) or real(s, n))
    x = made(tmp_path, [(i, art(i)) for i in IDS[1:4]]).prepare(); assert len(read) == 1 and [h["id"] for h in x.find(photo(art(IDS[3])))] == [IDS[3]] and [h["id"] for h in x.find(photo(art(IDS[1])))] == [IDS[1]]
    f, = cache.glob("looks-*.npz"); f.write_bytes(f.read_bytes()[:200]); read.clear(); x = made(tmp_path, [(i, art(i)) for i in IDS[1:4]]).prepare(); assert len(read) == 3 and x.find(photo(art(IDS[2])))
    next((tmp_path / "display").glob("*.webp")).write_bytes(b"not a picture"); f.unlink(); assert made(tmp_path, [(i, art(i)) for i in IDS[1:4]]).prepare().ready


def test_without_a_place_to_keep_them_it_still_works(tmp_path, monkeypatch):
    def no(): raise OSError("full")
    monkeypatch.setattr(L, "_cache", no); assert made(tmp_path, [(IDS[0], art("one"))]).prepare().find(photo(art("one")))


def test_the_page_can_ask_and_no_verdict_comes_of_it(tmp_path):
    import app
    from base64 import b64encode
    from finder.service import Service
    iid = "tcg-en-base1-4-holo-unlimited"; folder(tmp_path / "display", [(iid, art("one"))]); app.S = s = Service(tmp_path); srv = app.ThreadingHTTPServer(("127.0.0.1", 0), app.H); was, app.PORT = app.PORT, srv.server_port
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    def go(d=None): return json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{app.PORT}/api/looks", d and json.dumps(d).encode(), {"Content-Type": "application/json"})))
    try:
        assert go({"images": ["data:," + b64encode(photo(art("one"))).decode()]}) == []       # nothing is claimed before the pictures are read
        end = time.time() + 30
        while not (st := go())["ready"] and time.time() < end: time.sleep(.05)
        assert st == dict(ready=True, done=1, of=1); hit, = go({"images": ["data:," + b64encode(photo(art("one"))).decode()]}); assert set(hit) == {"id", "points"} and hit["id"] == iid
        assert s.library.rows == [] and not any(c["id"] == iid and c["verdict"] in ("exact", "probable") for c in s.search([photo(art("one"))], "")["candidates"])
    finally: srv.shutdown(); srv.server_close(); app.PORT = was


def test_a_picture_that_could_not_be_read_is_tried_again(tmp_path):
    rows = [(i, art(i)) for i in IDS[:2]]; folder(tmp_path / "display", rows); x = made(tmp_path, rows); bad = next(iter(x._read)); iid = x._ids[bad][0]; (tmp_path / "display" / bad).write_bytes(b"half"); x.prepare(); assert x.ready and x.find(photo(art(iid))) == []
    assert [h["id"] for h in made(tmp_path, rows).prepare().find(photo(art(iid)))] == [iid]


def test_pictures_added_while_the_app_is_open_are_picked_up(tmp_path, monkeypatch):
    import os
    from finder import service as V
    a, b = "tcg-en-base1-4-holo-unlimited", "topsun-pikachu-blue"; d = tmp_path / "display"; folder(d, [(a, art("one"))]); s = V.Service(tmp_path)
    def until(f):
        end = time.time() + 30
        while not f() and time.time() < end: s.looks_state(); time.sleep(.05)
        assert f()
    def found(x): return [h["id"] for h in s.look([photo(art(x))])]
    until(lambda: s.looks and s.looks.ready); assert found("one") == [a] and found("two") == []
    folder(d, [(a, art("one")), (b, art("two"))]); s.looks_state(); assert s._next is None                # only just written, so perhaps not finished
    old = time.time() - 60; os.utime(d / "index.csv", (old, old)); monkeypatch.setattr(V, "DisplayImages", lambda *a: (_ for _ in ()).throw(PermissionError("in use"))); assert s.looks_state()["ready"] and found("one") == [a]
    monkeypatch.undo(); monkeypatch.setattr(L, "_cache", lambda: tmp_path / "cache"); s.looks_state(); assert found("one") == [a]      # the earlier pictures keep answering
    until(lambda: s._next is None and len(s.looks.names) == 2); assert found("two") == [b] and b in s.catalog()["display"]
    next(p for p in d.glob("*.webp") if p.name in s.looks._read and s.looks._ids[p.name] == [b]).unlink(); assert found("two") == []      # a file that is gone is no error
