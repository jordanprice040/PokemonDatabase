"""Photos and the versions kept for recovery belong together, and a backup comes in whole or not at all."""
import base64, io, json, shutil, subprocess, sys, time
from pathlib import Path
from types import SimpleNamespace
import pytest
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT)]
from finder import backup, files                    # noqa: E402
from finder import photos as P                      # noqa: E402
from finder.profiles import Profiles                # noqa: E402

A, B = "item-a", "item-b"; ITEMS = {i: SimpleNamespace(title=i.title()) for i in (A, B)}
HURT = "damaged"


def jpg(colour, size=(450, 600), **k): b = io.BytesIO(); Image.effect_noise(size, 40).convert("RGB").save(b, "JPEG") if colour == "noise" else Image.new("RGB", size, colour).save(b, "JPEG", **k); return b.getvalue()


RED, BLUE, GREEN = jpg("red"), jpg("blue"), jpg("green")


@pytest.fixture()
def pr(tmp_path): return Profiles(tmp_path, ITEMS)


def start(pr, *items): pid = pr.all()[0]["id"]; pr.marks(dict(profile=pid, marks=[dict(item=i, owned={}) for i in items or (A,)])); return pid
def shot(pr, pid, b=None, item=A): return pr.photo(dict(profile=pid, item=item), [b] if b else [])["owned"][item]["photo"]
def tint(f):
    with Image.open(f) as im: return "RGB"[max(range(3), key=lambda c: im.convert("RGB").getpixel((0, 0))[c])]
def ruin(pr, pid): pr._path(pid).write_text('{"id": ', encoding="utf-8")
def later(pr, monkeypatch, days=2): now = time.time() + days * 86_400; monkeypatch.setattr(P.time, "time", lambda: now); return Profiles(pr.dir.parent, ITEMS)
def everything(folder): return {f.relative_to(folder).as_posix(): f.read_bytes() for f in folder.rglob("*") if f.is_file()}


# ---- recovery ----------------------------------------------------------------
def test_the_version_before_opens_with_the_photo_it_had(pr):
    pid = start(pr); shot(pr, pid, RED); shot(pr, pid, BLUE); assert tint(pr.photos / pr.get(pid)["owned"][A]["photo"]) == "B"
    ruin(pr, pid); assert tint(pr.photos / pr.get(pid)["owned"][A]["photo"]) == "R"
    pr.save(dict(id=pid, name="Carried on")); assert tint(pr.photos / Profiles(pr.dir.parent, ITEMS).get(pid)["owned"][A]["photo"]) == "R"


def test_a_missing_main_file_recovers_too(pr):
    pid = start(pr); shot(pr, pid, RED); shot(pr, pid, BLUE); pr._path(pid).unlink(); assert tint(pr.photos / pr.get(pid)["owned"][A]["photo"]) == "R"


def test_an_item_taken_off_the_list_can_be_recovered_with_its_photo(pr):
    pid = start(pr); n = shot(pr, pid, RED); pr.mark(dict(profile=pid, item=A)); ruin(pr, pid); assert pr.get(pid)["owned"][A]["photo"] == n and (pr.photos / n).is_file()


def test_old_photos_go_a_day_after_nothing_can_open_them(pr, monkeypatch):
    pid = start(pr); red, blue, green = (shot(pr, pid, b) for b in (RED, BLUE, GREEN)); has = lambda n: (pr.photos / n).is_file()
    assert has(red) and has(blue) and has(green)                    # a page left open may still undo
    Profiles(pr.dir.parent, ITEMS); assert has(red)
    later(pr, monkeypatch); assert not has(red) and has(blue) and has(green)          # blue is in the version before


def test_undoing_within_the_day_keeps_the_photo(pr, monkeypatch):
    pid = start(pr); n = shot(pr, pid, RED); was = pr.get(pid)["owned"][A]; pr.mark(dict(profile=pid, item=A)); pr.save(dict(id=pid, name="x")); pr.save(dict(id=pid, name="y"))
    assert pr.mark(dict(profile=pid, item=A, owned=was))["owned"][A]["photo"] == n; later(pr, monkeypatch); assert (pr.photos / n).is_file()


def test_a_photo_nobody_noted_is_never_deleted(pr, monkeypatch):
    pid = start(pr); shot(pr, pid, RED); stray = pr.photos / ("f" * 32 + ".jpg"); stray.write_bytes(RED); (pr.photos / "holiday.jpg").write_bytes(RED); later(pr, monkeypatch); assert stray.is_file() and (pr.photos / "holiday.jpg").is_file()


def test_nothing_is_cleared_up_while_a_profile_cant_be_read(pr, monkeypatch):
    pid = start(pr); red = shot(pr, pid, RED); shot(pr, pid, BLUE); shot(pr, pid, GREEN); (pr.dir / f"{pid}-LAPTOP.json").write_text("{", encoding="utf-8"); later(pr, monkeypatch); assert (pr.photos / red).is_file()


# ---- taking a photo out ---------------------------------------------------------
def test_taking_a_photo_out_removes_it_from_the_recovery_version_as_well(pr):
    pid = start(pr); n = shot(pr, pid, RED); assert shot(pr, pid) is None and not (pr.photos / n).exists()
    ruin(pr, pid); r = pr.get(pid)["owned"][A]; assert r["photo"] is None and n not in pr._path(pid).with_suffix(".bak").read_text(encoding="utf-8")


def test_a_shared_photo_stays_for_the_other_profile(pr, monkeypatch):
    pid = start(pr); n = shot(pr, pid, RED); d = json.loads(backup.make(pr)); pr.save(dict(id=pid, name="Mine")); [two] = backup.restore(pr, d)["add"]; two = two["id"]; assert pr.get(two)["owned"][A]["photo"] == n
    shot(pr, two, BLUE); shot(pr, two, GREEN); shot(pr, two); later(pr, monkeypatch); assert tint(pr.photos / n) == "R"
    shot(pr, pid); assert not (pr.photos / n).exists()


def test_two_items_with_one_photo_dont_lose_it_together(pr):
    pid = start(pr, A, B); n = shot(pr, pid, RED); pr.mark(dict(profile=pid, item=B, owned=dict(photo=n))); assert shot(pr, pid) is None and (pr.photos / n).is_file() and pr.get(pid)["owned"][B]["photo"] == n


def test_a_removed_profile_keeps_its_photos(pr, monkeypatch):
    pid = start(pr); n = shot(pr, pid, RED); pr.save(dict(name="Other")); pr.remove(pid); later(pr, monkeypatch); assert (pr.photos / n).is_file() and n in (pr.dir / "removed" / f"{pid}.json").read_text(encoding="utf-8")


# ---- a crash part way -------------------------------------------------------------
def test_a_crash_before_the_profile_is_saved_leaves_the_old_photo(pr, monkeypatch):
    pid = start(pr); red = shot(pr, pid, RED); before = pr.get(pid)
    with monkeypatch.context() as m:
        m.setattr(files, "swap", lambda a, b, real=files.swap: real(a, b) if b.suffix != ".json" or b.name == "loose.json" else (_ for _ in ()).throw(OSError("in use")))
        with pytest.raises(OSError): shot(pr, pid, BLUE)
    assert pr.get(pid) == before and tint(pr.photos / red) == "R" and not list(pr.dir.glob("*.tmp")); assert len(list(pr.photos.glob("*.jpg"))) == 2
    later(pr, monkeypatch); assert [f.name for f in pr.photos.glob("*.jpg")] == [red]            # the unused blue one is cleared up


def test_a_photo_is_never_half_written(pr, monkeypatch):
    pid = start(pr); red = shot(pr, pid, RED); monkeypatch.setattr(files.os, "fsync", lambda n: (_ for _ in ()).throw(OSError("No space left")))
    with pytest.raises(OSError): shot(pr, pid, BLUE)
    assert [f.name for f in pr.photos.glob("*.jpg")] == [red] and pr.get(pid)["owned"][A]["photo"] == red and not list(pr.photos.glob("*.tmp"))


def test_a_save_still_works_when_clearing_up_fails(pr, monkeypatch, capsys):
    pid = start(pr); shot(pr, pid, RED); shot(pr, pid, BLUE); monkeypatch.setattr(P.Photos, "release", lambda *a: (_ for _ in ()).throw(OSError("read only"))); assert shot(pr, pid, GREEN) and "could not be noted" in capsys.readouterr().err


# ---- which files are pictures -------------------------------------------------------
CUT = [b"\xff\xd8", b"\xff\xd8\xff\xd9", RED[:len(RED) // 2], RED[:-2], jpg("noise")[:-400], b"\xff\xd8" + b"\0" * 500, b"", RED[:200] + RED[600:]]
WHOLE = [RED, jpg("noise"), jpg("red", progressive=True), jpg("red", (1, 1)), jpg("red", quality=88, exif=b"Exif\0\0" + b"x" * 40), RED + b"\0\0"]


def test_only_whole_jpegs_open():
    png = io.BytesIO(); Image.new("RGB", (9, 9)).save(png, "PNG"); assert [P.opens(b) for b in CUT + [png.getvalue()]] == [False] * (len(CUT) + 1) and all(P.opens(b) for b in WHOLE)


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_the_website_accepts_the_same_pictures():
    code = "const S=require(process.argv[1]);let t='';process.stdin.on('data',d=>t+=d).on('end',()=>console.log(JSON.stringify(JSON.parse(t).map(b=>S.whole(Uint8Array.from(Buffer.from(b,'base64')))))))"
    r = subprocess.run(["node", "-e", code, str(ROOT / "web/store.js")], input=json.dumps([base64.b64encode(b).decode() for b in CUT + WHOLE]), capture_output=True, text=True); assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [P.whole(b) for b in CUT + WHOLE] and json.loads(r.stdout)[-len(WHOLE):] == [True] * len(WHOLE)


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_the_website_settles_a_taken_name_the_way_the_app_does(tmp_path):
    n, free = "a" * 32 + ".jpg", "b" * 32 + ".jpg"; ps = Profiles(tmp_path, ITEMS); ps.photos.mkdir(); (ps.photos / n).write_bytes(BLUE); want = backup._settle(ps, {n: RED, free: GREEN})
    code = """const S=require(process.argv[1]);let t='';process.stdin.on('data',d=>t+=d).on('end',async()=>{const [n,free,red,green,blue]=JSON.parse(t),u=b=>Uint8Array.from(Buffer.from(b,'base64')),here={[n]:u(blue)}
      const go=async()=>{const r=await S.settle({profiles:[{owned:{x:{photo:n},y:{photo:free},z:{photo:null}}}],photos:new Map([[n,new Blob([u(red)])],[free,u(green)]])},async k=>here[k]);return [Object.values(r.profiles[0].owned).map(o=>o.photo),[...r.photos.keys()]]}
      const one=await go();here[one[0][0]]=u(red);here[free]=u(green);console.log(JSON.stringify([one,await go()]))})"""
    e = lambda b: base64.b64encode(b).decode(); r = subprocess.run(["node", "-e", code, str(ROOT / "web/store.js")], input=json.dumps([n, free, e(RED), e(GREEN), e(BLUE)]), capture_output=True, text=True); assert r.returncode == 0, r.stderr
    one, again = json.loads(r.stdout); assert list(want) == [n] and one == again == [[want[n], free, None], [want[n], free]]


# ---- bringing a backup in -------------------------------------------------------------
@pytest.fixture()
def made(tmp_path): old = Profiles(tmp_path.with_name(tmp_path.name + "-old"), ITEMS); pid = start(old); shot(old, pid, RED); return json.loads(backup.make(old))


def name(d): return d["profiles"][0]["owned"][A]["photo"]
def put(d, b): d["photos"][name(d)] = base64.b64encode(b).decode(); return d


@pytest.mark.parametrize("bad", CUT)
def test_a_damaged_photo_stops_the_whole_import(pr, made, bad, tmp_path):
    pid = start(pr); shot(pr, pid, BLUE); was = everything(tmp_path)
    with pytest.raises(ValueError, match=HURT): backup.restore(pr, put(made, bad))
    assert everything(tmp_path) == was


def test_a_name_already_used_by_another_picture(pr, made, tmp_path):
    pid = start(pr); mine = shot(pr, pid, BLUE); n = name(made); (pr.photos / n).write_bytes((pr.photos / mine).read_bytes()); was = pr.get(pid)
    [a] = backup.restore(pr, made)["add"]; got = pr.get(a["id"])["owned"][A]["photo"]; assert got != n and tint(pr.photos / got) == "R" and tint(pr.photos / n) == "B" and pr.get(pid) == was
    before = everything(tmp_path); assert backup.restore(pr, made) == dict(add=[], already=1) and everything(tmp_path) == before          # the same file again adds nothing


def test_the_same_profile_with_another_picture_comes_in_beside_it(pr, made):
    pr.all(); backup.restore(pr, made); n = name(made); [a] = backup.restore(pr, put(made, jpg("green")))["add"]; assert a["name"].endswith("(imported)") and tint(pr.photos / pr.get(a["id"])["owned"][A]["photo"]) == "G" and tint(pr.photos / n) == "R"


def test_a_photo_that_went_missing_is_put_back(pr, made):
    pr.all(); backup.restore(pr, made); f = pr.photos / name(made); f.unlink(); assert backup.restore(pr, made) == dict(add=[], already=1) and tint(f) == "R"


def test_a_profile_here_that_cant_be_read_is_left_alone(pr, made):
    pr.all(); pid = made["profiles"][0]["id"]; pr._path(pid).write_text("{ damaged", encoding="utf-8"); [a] = backup.restore(pr, made)["add"]; assert a["id"] != pid and pr._path(pid).read_text(encoding="utf-8") == "{ damaged"


class Killed(BaseException): pass


@pytest.mark.parametrize("step", range(1, 8))
def test_an_import_cut_off_at_any_write_leaves_nothing(tmp_path, made, monkeypatch, step):
    made["profiles"].append(made["profiles"][0] | dict(id="00000000cc", name="Second", owned={})); here = Profiles(tmp_path / "here", ITEMS); pid = start(here); shot(here, pid, BLUE); was = everything(tmp_path / "here"); n = []

    def stop(a, b, real=files.swap):
        n.append(b)
        if len(n) == step: raise Killed
        return real(a, b)
    with monkeypatch.context() as m:
        m.setattr(files, "swap", stop); m.setattr(backup, "undo_unfinished", lambda ps: None)          # the power went: nothing gets to tidy up
        try: backup.restore(here, made); done = True
        except Killed: done = False
    again = Profiles(tmp_path / "here", ITEMS); left = {k: v for k, v in everything(tmp_path / "here").items() if not k.endswith((".tmp", "loose.json"))}; was.pop("collection-photos/loose.json")          # the note of what may be cleared up is brought up to date at every start
    if done: assert len(again.all()) == 3 and step > len(n)
    else: assert left == was; assert len(backup.restore(again, made)["add"]) == 2 and len(again.all()) == 3


def test_an_error_during_the_import_is_undone_at_once(pr, made, tmp_path, monkeypatch):
    pid = start(pr); shot(pr, pid, BLUE); was = everything(tmp_path); real = files.write

    def full(f, *a, **k):
        if f.stem == made["profiles"][0]["id"]: raise OSError("No space left")
        return real(f, *a, **k)
    monkeypatch.setattr(files, "write", full)
    with pytest.raises(OSError): backup.restore(pr, made)
    assert everything(tmp_path) == was


def test_a_backup_from_before_these_checks_still_comes_in(pr, made):
    """Same format, and every photo the app or the website has saved is a whole JPEG."""
    assert made["version"] == 1; pr.all(); assert backup.restore(pr, made)["already"] == 0 and tint(pr.photos / name(made)) == "R"
    made["photos"] = {}; made["profiles"][0].update(id="00000000dd", name="No photos"); made["profiles"][0]["owned"][A]["photo"] = None; [a] = backup.restore(pr, made)["add"]; assert pr.get(a["id"])["owned"][A]["qty"] == 1


# ---- a backup that names a photo it doesn't hold ------------------------------------------
@pytest.fixture(params=["first start", "empty", "populated"])
def anywhere(request, pr):
    """An import into a computer that has never been used, one with only the empty profile, and one with a collection."""
    if request.param != "first start": pr.all()
    if request.param == "populated": shot(pr, start(pr), BLUE)
    return pr


@pytest.mark.parametrize("ref", ["a" * 32 + ".jpg", "holiday.jpg", "../../app.py", 5, ["x"], {"x": 1}])
def test_a_photo_that_isnt_in_the_backup_stops_the_import(anywhere, made, ref, tmp_path):
    good = json.loads(json.dumps(made)); made["profiles"].append(made["profiles"][0] | dict(id="00000000cc", name="Second", owned={B: dict(title="Item-B", photo=ref)})); was = everything(tmp_path)
    with pytest.raises(backup.MissingPhotos, match='photo of "Item-B" in "Second" is not in the file. Nothing was brought in'): backup.restore(anywhere, made)
    assert everything(tmp_path) == was and len(backup.restore(anywhere, good)["add"]) == 1


def test_a_file_here_with_the_same_name_is_no_proof(pr, made, tmp_path):
    pid = start(pr); shot(pr, pid, BLUE); n = name(made); (pr.photos / n).write_bytes(BLUE); made["photos"] = {}; was = everything(tmp_path)
    with pytest.raises(backup.MissingPhotos): backup.restore(pr, made)
    assert everything(tmp_path) == was
    (pr.photos / n).write_bytes(RED)                      # not even when it happens to be the right picture: the file has to hold it
    with pytest.raises(backup.MissingPhotos): backup.restore(pr, made)


def test_the_rest_comes_in_only_when_someone_asks_for_that(pr, made):
    start(pr); n = name(made); (pr.photos).mkdir(exist_ok=True); (pr.photos / n).write_bytes(BLUE); made["photos"] = {}; made["without_missing"] = True          # the file itself can't ask
    with pytest.raises(backup.MissingPhotos): backup.restore(pr, made)
    r = backup.restore(pr, made, without_missing=True); assert r["lost"] == 1 and pr.get(r["add"][0]["id"])["owned"][A]["photo"] is None and tint(pr.photos / n) == "B"


def test_a_backup_says_which_photos_were_already_gone(pr, tmp_path):
    pid = start(pr); n = shot(pr, pid, RED); (pr.photos / n).unlink(); d = json.loads(backup.make(pr)); assert d["lost"] == [dict(profile="My collection", item="Item-A", photo=n)] and d["profiles"][0]["owned"][A]["photo"] is None
    r = backup.restore(Profiles(tmp_path / "new", ITEMS), d); assert len(r["add"]) == 1 and r["lost"] == 1


def test_a_photo_that_is_away_for_a_moment_is_not_forgotten(pr):
    pid = start(pr); n = shot(pr, pid, RED); f = pr.photos / n; f.rename(f.with_suffix(".away")); r = pr.get(pid)["owned"][A]
    assert pr.mark(dict(profile=pid, item=A, owned=r | dict(note="new")))["owned"][A]["photo"] == n and pr.mark(dict(profile=pid, item=A, owned=r | dict(photo="b" * 32 + ".jpg")))["owned"][A]["photo"] is None


# ---- what an import says is what happened ------------------------------------------------
def refuse(*a, **k): raise OSError("read only")


def test_a_finished_import_is_a_success_even_when_tidying_up_fails(pr, made, monkeypatch, capsys):
    pr.all(); monkeypatch.setattr(pr, "remove", refuse); [a] = backup.restore(pr, made)["add"]; assert pr.has(a["id"]) and "The import is saved" in capsys.readouterr().err
    assert backup.restore(pr, made) == dict(add=[], already=1) and len(pr.all()) == 2 and len(Profiles(pr.dir.parent, ITEMS).all()) == 2


def test_a_note_that_cant_be_deleted_is_emptied(anywhere, made, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(files, "gone", refuse); [a] = backup.restore(anywhere, made)["add"]
    again = Profiles(anywhere.dir.parent, ITEMS); assert again.get(a["id"])["owned"][A]["photo"] == name(made) and tint(again.photos / name(made)) == "R" and not (again.dir / "import.unfinished").exists()


def test_an_import_that_failed_and_cant_be_taken_out_yet_stays_out_of_sight(anywhere, made, monkeypatch, tmp_path):
    made["profiles"].append(made["profiles"][0] | dict(id="00000000cc", name="Second", owned={})); was = [p["id"] for p in anywhere.all()]; real = anywhere._write
    with monkeypatch.context() as m:
        m.setattr(files, "gone", refuse); m.setattr(anywhere, "_write", lambda p: refuse() if p["name"] == "Second" else real(p))
        with pytest.raises(OSError, match="read only"): backup.restore(anywhere, made)
        assert [p["id"] for p in anywhere.all()] == was and [p["id"] for p in Profiles(tmp_path, ITEMS).all()] == was          # nor after a restart that can't either
        with pytest.raises(OSError): backup.restore(anywhere, made)
    assert len(backup.restore(anywhere, made)["add"]) == 2 and not (anywhere.dir / "import.unfinished").exists() and anywhere.unfinished == set()
    assert len(Profiles(tmp_path, ITEMS).all()) == len(anywhere.all())


@pytest.mark.parametrize("step", range(1, 7))
def test_a_first_import_cut_off_leaves_nothing_and_can_be_repeated(tmp_path, made, monkeypatch, step):
    here, n = Profiles(tmp_path / "here", ITEMS), []

    def stop(a, b, real=files.swap):
        n.append(b)
        if len(n) == step: raise KeyboardInterrupt
        return real(a, b)
    with monkeypatch.context() as m:
        m.setattr(files, "swap", stop); m.setattr(backup, "undo_unfinished", lambda ps: None)
        try: backup.restore(here, made)
        except KeyboardInterrupt: pass
    again = Profiles(tmp_path / "here", ITEMS); backup.restore(again, made); assert sum(1 for p in again.all() if p["owned"]) == 1 and backup.restore(again, made)["already"] == 1


def test_an_import_with_photos_is_never_undone_over_someone_elses(pr, made):
    """The note of a cut-off import names a photo that a profile here uses by now."""
    pid = start(pr); mine = shot(pr, pid, BLUE); (pr.dir / "import.unfinished").write_text(json.dumps(dict(profiles=["00000000ee", "../../x"], photos=[mine, "../x"])), encoding="utf-8"); again = Profiles(pr.dir.parent, ITEMS); assert tint(again.photos / mine) == "B" and again.get(pid)["owned"][A]["photo"] == mine


# ---- putting the earlier photo back --------------------------------------------------------
def test_the_earlier_photo_can_be_put_back_for_a_day(pr, monkeypatch):
    pid = start(pr, A, B); red = shot(pr, pid, RED); assert pr.earlier(dict(profile=pid, item=A)) == dict(photo=None); blue = shot(pr, pid, BLUE); pr.save(dict(id=pid, name="x")); pr.save(dict(id=pid, name="y")); d = dict(profile=pid, item=A)
    assert pr.earlier(d) == dict(photo=red) and pr.earlier(d | dict(item=B)) == dict(photo=None); assert pr.photo(d | dict(back=True), [])["owned"][A]["photo"] == red and pr.earlier(d) == dict(photo=blue)
    assert pr.photo(d | dict(back=True), [])["owned"][A]["photo"] == blue; again = later(pr, monkeypatch); assert again.earlier(d) == dict(photo=None)
    with pytest.raises(ValueError, match="no longer kept"): again.photo(d | dict(back=True), [])
    assert again.get(pid)["owned"][A]["photo"] == blue and tint(pr.photos / blue) == "B"


def test_taking_a_photo_out_takes_the_earlier_one_too(pr):
    pid = start(pr); shot(pr, pid, RED); shot(pr, pid, BLUE); shot(pr, pid); assert not list(pr.photos.glob("*.jpg")) and pr.earlier(dict(profile=pid, item=A)) == dict(photo=None)
    assert ".jpg" not in pr._path(pid).with_suffix(".bak").read_text(encoding="utf-8")


# ---- the app as a whole -------------------------------------------------------------------
def test_a_listing_keeps_its_photos_when_removing_it_fails(tmp_path, monkeypatch):
    from finder.service import Service
    s = Service.__new__(Service); s.dir, s.book = tmp_path, tmp_path / "listings.json"; a = s.add_listing(dict(title="x"), [RED]); f = tmp_path / "photos" / a["images"][0]
    with monkeypatch.context() as m:
        m.setattr(files, "write", refuse)
        with pytest.raises(OSError): s.remove_listing(a["id"])
    assert f.is_file() and len(s._rows()) == 1; s.remove_listing(a["id"]); assert not f.exists() and s._rows() == []


def test_a_second_copy_stops_before_it_opens_the_collection():
    """It binds first. Otherwise it would tidy up, or undo an import, under the copy that is running."""
    import app
    first = app.Server(("127.0.0.1", 0), app.H)
    try:
        with pytest.raises(OSError): app.Server(("127.0.0.1", first.server_port), app.H)
    finally: first.server_close()
    text = (ROOT / "app.py").read_text(encoding="utf-8").split("__main__")[1]; assert text.index("Server((") < text.index("Service()")


def test_many_pictures_asked_for_at_once_are_not_turned_away():
    """A collection of 39 photos showed 35 on Windows: the others were refused while the app was busy."""
    import app, socket
    srv = app.Server(("127.0.0.1", 0), app.H); waiting = []          # it isn't answering yet, so all of them have to wait in line
    try:
        for _ in range(60): waiting.append(socket.create_connection(("127.0.0.1", srv.server_port), timeout=3))
    finally:
        for s in waiting: s.close()
        srv.server_close()


def test_the_page_is_told_when_a_backup_lacks_photos(tmp_path, made):
    import app, threading, urllib.request, urllib.error
    srv = app.Server(("127.0.0.1", 0), app.H); was = app.S if hasattr(app, "S") else None, app.PORT; app.S, app.PORT = SimpleNamespace(profiles=Profiles(tmp_path / "web", ITEMS)), srv.server_port; threading.Thread(target=srv.serve_forever, daemon=True).start(); made["photos"] = {}

    def post(path):
        r = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}{path}", json.dumps(made).encode(), {"Content-Type": "application/json"})
        try: return json.load(urllib.request.urlopen(r))
        except urllib.error.HTTPError as e: return e.code, json.load(e)
    try:
        code, d = post("/api/restore"); assert code == 400 and d["code"] == "missing-photos" and "incomplete" in d["error"]; assert post("/api/restore/without-photos")["lost"] == 1
        icon = urllib.request.urlopen(f"http://127.0.0.1:{srv.server_port}/favicon.ico"); assert icon.headers["Content-Type"] == "image/x-icon" and icon.read(4) == b"\0\0\1\0"
    finally: srv.shutdown(); srv.server_close(); app.S, app.PORT = was


# ---- photos of wishes ----
def test_a_wish_keeps_its_photo_takes_it_along_and_can_lose_it(pr, monkeypatch):
    pid = pr.all()[0]["id"]; d = dict(profile=pid, item=A); plain = pr.mark(d | dict(wanted={}))["wanted"][A]; assert "photo" not in plain          # as it was saved before wishes could have one
    n = pr.photo(d, [RED])["wanted"][A]["photo"]; assert tint(pr.photos / n) == "R" and pr.mark(d | dict(wanted=dict(note="blue back", photo=n)))["wanted"][A]["photo"] == n
    blue = pr.photo(d, [BLUE])["wanted"][A]["photo"]; assert pr.earlier(d) == dict(photo=n) and pr.photo(d | dict(back=True), [])["wanted"][A]["photo"] == n; pr.photo(d | dict(back=True), [])
    p = pr.mark(d | dict(owned=dict(photo=blue))); assert p["owned"][A]["photo"] == blue and A not in p["wanted"]; pr.mark(d | dict(wanted=dict(photo=blue))); pr = later(pr, monkeypatch); assert (pr.photos / blue).is_file()
    assert "photo" not in pr.photo(d, [])["wanted"][A] and not (pr.photos / blue).exists() and blue not in pr._path(pid).with_suffix(".bak").read_text(encoding="utf-8")
    assert pr.mark(d | dict(wanted=dict(photo="../x.jpg")))["wanted"][A].get("photo") is None
    with pytest.raises(ValueError, match="collection or wishlist first"): pr.photo(dict(profile=pid, item=B), [RED])


def test_a_backup_holds_the_photos_of_wishes(pr, tmp_path):
    pid = pr.all()[0]["id"]; d = dict(profile=pid, item=A, wanted={}); pr.mark(d); n = pr.photo(d, [RED])["wanted"][A]["photo"]; made = json.loads(backup.make(pr)); assert list(made["photos"]) == [n] and not backup.restore(pr, made)["add"]
    there = Profiles(tmp_path / "there", ITEMS); [a] = backup.restore(there, made)["add"]; assert tint(there.photos / there.get(a["id"])["wanted"][A]["photo"]) == "R"
    made["photos"] = {}
    with pytest.raises(ValueError, match="incomplete"): backup.restore(Profiles(tmp_path / "third", ITEMS), made)
    fourth = Profiles(tmp_path / "fourth", ITEMS); [a] = backup.restore(fourth, made, without_missing=True)["add"]; assert "photo" not in fourth.get(a["id"])["wanted"][A]
