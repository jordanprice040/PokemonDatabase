"""Saved collections follow entries that were merged into another. The entries here are made up: no real ones are merged by these tests."""
import copy, json, random, re, shutil, subprocess, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from finder import backup, merged
from finder.browse import KINDS
from finder.contributions import Contributions
from finder.corrections import Corrections
from finder.display import DisplayImages
from finder.library import Library
from finder.names import EN
from finder.profiles import Profiles
from finder.schema import load_all

ITEMS = {c.id: c for c in load_all(ROOT / "data")}; A, B = "topsun-pikachu-green", "topsun-charizard-blue"; TO = {"old-a": A, "older-a": A, "old-b": B}; TITLE = lambda i: ITEMS[i].title if i in ITEMS else None
SHOT = "a" * 32 + ".jpg"
own = lambda **k: dict(title="Old title", added="2026-01-05", qty=1, keep=1, condition="", paid=None, value=None, currency="JPY", acquired=None, note="", photo=None) | k
want = lambda **k: dict(title="Old title", added="2026-01-05", priority="normal", most=None, currency="JPY", note="") | k
def prof(owned=(), wanted=(), binders=()): return dict(id="00000000aa", created="2026-01-01", name="Me", colour="blue", owned=dict(owned), wanted=dict(wanted), custom={}, binders=list(binders))
def go(p): return merged.follow(p, TO, TITLE)
def ids(x): return set(x)


def test_the_real_list_is_sound():
    to = merged.load(ROOT / "data", ITEMS); used = re.findall(r'"([^"]+)"', (ROOT / "data/guides.json").read_text(encoding="utf-8") + (ROOT / "data/unsure.json").read_text(encoding="utf-8")); assert not set(to) & set(used)


@pytest.mark.parametrize("bad,why", [({A: B}, "still in the catalogue"), ({"x": "nope"}, "not in the catalogue"), ({"x": "y", "y": "x"}, "itself"), ({"x": "x"}, "itself"), ({"x": None}, "nowhere"), ({"own-0123456789": A}, "entry id"), ({"../x": A}, "entry id"), ({"25": A}, "entry id"), ([], "must map")])
def test_a_mistake_in_the_list_is_refused(bad, why):
    with pytest.raises(ValueError, match=why): merged.check(bad, ITEMS)


def test_an_entry_merged_twice_goes_to_the_last_one(): assert merged.check({"x": "y", "y": "z", "z": A}, ITEMS) == dict(x=A, y=A, z=A)


def test_everything_saved_moves_along():
    look = dict(front="old-a", pattern="dots"); b = dict(id="00000000a1", slots=["old-b", None, "old-a", "kept"], picks={"25": "old-a", "6": B}, look=look); p = prof({"old-a": own(qty=2, note="n", photo=SHOT, paid=5.0), "kept": own()}, {"old-b": want(most=9.0)}, [b]); was = copy.deepcopy(p); q = go(p)
    assert q["owned"] == {A: own(qty=2, note="n", photo=SHOT, paid=5.0, title=ITEMS[A].title), "kept": own()} and q["wanted"] == {B: want(most=9.0, title=ITEMS[B].title)}
    assert q["binders"] == [dict(b, slots=[B, None, A, "kept"], picks={"25": A, "6": B}, look=dict(look, front=A))] and p == was and go(q) == q


def test_two_plain_records_become_one():
    q = go(prof({A: own(qty=2, added="2026-01-09"), "old-a": own(), "older-a": own(keep=2)}, {"old-b": want(priority="high"), B: want()}))
    assert q["owned"] == {A: own(qty=4, keep=3)} and q["wanted"] == {B: want(priority="high")}


@pytest.mark.parametrize("a,b,both", [((2, 2), (2, 2), (4, 4)), ((1, 1), (1, 1), (2, 2)), ((2, 1), (4, 4), (6, 5)), ((3, 1), (3, 1), (6, 2)), ((1, 5), (3, 1), (4, 2))])
def test_copies_someone_keeps_never_become_spare(a, b, both):
    r = go(prof({A: own(qty=a[0], keep=a[1]), "old-a": own(qty=b[0], keep=b[1])}))["owned"][A]; assert (r["qty"], r["keep"]) == both


@pytest.mark.parametrize("a,b", [(dict(note="x"), {}), ({}, dict(condition="Near mint")), (dict(paid=5.0), dict(paid=5.0)), (dict(photo=SHOT), dict(photo="b" * 32 + ".jpg")), (dict(qty=9999), {}), (dict(acquired="2026-01-01"), dict(acquired="2026-01-02")), (dict(sleeve="yes"), {})])
def test_records_that_differ_both_stay(a, b):
    p = prof({A: own(**a), "old-a": own(**b)}, (), [dict(id="00000000a1", slots=[A, "old-a"], picks={"25": "old-a"}, look=None)]); assert go(p) == p


def test_a_binder_never_holds_an_item_twice():
    q = go(prof({A: own(), "old-a": own()}, (), [dict(id="00000000a1", slots=["old-a", B, A, "older-a"], picks={})])); assert q["binders"][0]["slots"] == [None, B, A]


def many(n=400):
    r = random.Random(7); k = [*TO, A, B, "kept"]; out = []
    for _ in range(n):
        o = {i: own(qty=r.randint(1, 3), keep=r.randint(1, 2), note=r.choice(["", "", "", "x"]), paid=r.choice([None] * 5 + [4.5]), photo=r.choice([None] * 5 + [SHOT]), added=f"2026-01-0{r.randint(1, 9)}") for i in r.sample(k, r.randint(0, 6))}
        w = {i: want(priority=r.choice(["high", "normal", "low"]), most=r.choice([None, None, 3.0])) for i in r.sample(k, r.randint(0, 6))}; s = r.sample([*k, None, None], r.randint(0, 8))
        while s and s[-1] is None: s.pop()
        out.append(prof(o, w, [dict(id="00000000a1", slots=s, picks={"25": r.choice(k)}, look=dict(front=r.choice([*k, None])))]))
    return out


def test_nothing_is_ever_lost():
    for p in many():
        q = go(p); assert go(q) == q
        assert sum(r["qty"] for r in p["owned"].values()) == sum(r["qty"] for r in q["owned"].values()) and {r["note"] for r in p["owned"].values()} == {r["note"] for r in q["owned"].values()}
        spare = lambda x: sum(max(0, r["qty"] - r["keep"]) for r in x["owned"].values()); assert spare(p) == spare(q)
        for f in ("paid", "photo"): assert sorted(str(r[f]) for r in p["owned"].values() if r[f]) == sorted(str(r[f]) for r in q["owned"].values() if r[f])
        assert {r["most"] for r in p["wanted"].values()} <= {r["most"] for r in q["wanted"].values()}
        for k in ("owned", "wanted"): assert {TO.get(i, i) for i in p[k]} == {TO.get(i, i) for i in q[k]}
        s = [x for x in q["binders"][0]["slots"] if x]; assert len(s) == len(set(s)) and {TO.get(i, i) for i in p["binders"][0]["slots"] if i} == {TO.get(i, i) for i in s}


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_the_website_follows_the_same_way():
    steps = [("/api/marks", dict(marks=[dict(item="old-a", owned=dict(title="Put back", note="x"))])), ("/api/mark", dict(item="old-b", wanted={})), ("/api/mark", dict(item="nope", owned={}))]; ps = [prof({A: own(note="mine")}), *many()]
    raw = json.dumps(dict(format="collection-backup", version=1, profiles=[prof({"old-a": own(note="x")}) | dict(name=f"P{i}", id=f"{i:010x}") for i in range(2)], photos={}))
    r = subprocess.run(["node", str(ROOT / "tests/store_test.js")], input=json.dumps(dict(titles={i: ITEMS[i].title for i in (A, B)}, kinds=KINDS, dexes=len(EN), moved=TO, follow=ps, steps=steps, backup=raw)), capture_output=True, text=True, encoding="utf-8"); assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout); assert got["followed"] == [go(p) for p in ps]; first, second, third = got["out"]; assert set(first["owned"]) == {A, "old-a"} and first["owned"]["old-a"]["title"] == "Put back" and set(second["wanted"]) == {B} and third == "Unknown item."
    assert all(set(p["owned"]) == {A} for p in got["brought"])


def test_the_app_reads_old_files_and_saves_them_moved(tmp_path):
    old = Profiles(tmp_path, {**ITEMS, "old-a": ITEMS[A], "old-b": ITEMS[B]}); pid = old.all()[0]["id"]; old.marks(dict(profile=pid, marks=[dict(item="old-a", owned=dict(note="mine")), dict(item="old-b", wanted={})])); before = backup.make(old); f = old._path(pid); text = f.read_text(encoding="utf-8")
    new = Profiles(tmp_path, ITEMS, TO); p = new.get(pid); assert ids(p["owned"]) == {A} and ids(p["wanted"]) == {B} and new.all() == [p] and f.read_text(encoding="utf-8") == text          # only looking changes no file
    new.mark(dict(profile=pid, item=B, owned={})); assert ids(json.loads(f.read_text(encoding="utf-8"))["owned"]) == {A, B} and "old-a" in f.with_suffix(".bak").read_text(encoding="utf-8")
    fresh = Profiles(tmp_path / "fresh", ITEMS, TO); fresh.all(); assert len(backup.restore(fresh, json.loads(before))["add"]) == 1 and ids(fresh.get(pid)["owned"]) == {A} and backup.restore(fresh, json.loads(before)) == dict(add=[], already=1)


def test_taking_a_moved_photo_out_also_clears_the_kept_version(tmp_path):
    import io
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (60, 80), "red").save(b, "JPEG"); old = Profiles(tmp_path, {**ITEMS, "old-a": ITEMS[A]}); pid = old.all()[0]["id"]; old.mark(dict(profile=pid, item="old-a", owned={})); n = old.photo(dict(profile=pid, item="old-a"), [b.getvalue()])["owned"]["old-a"]["photo"]
    new = Profiles(tmp_path, ITEMS, TO); assert new.get(pid)["owned"][A]["photo"] == n and (new.photos / n).is_file(); new.photo(dict(profile=pid, item=A), []); assert not (new.photos / n).exists() and n not in new._path(pid).with_suffix(".bak").read_text(encoding="utf-8")


def test_undoing_the_removal_of_a_record_kept_under_its_old_id(tmp_path):
    ps = Profiles(tmp_path, ITEMS, TO); pid = ps.all()[0]["id"]; f = ps._path(pid); p = json.loads(f.read_text(encoding="utf-8")); p["owned"] = {A: own(note="one"), "old-a": own(note="two")}; f.write_text(json.dumps(p), encoding="utf-8")
    r = ps.get(pid)["owned"]["old-a"]; ps.mark(dict(profile=pid, item="old-a")); assert ids(ps.get(pid)["owned"]) == {A}; assert ps.mark(dict(profile=pid, item="old-a", owned=r))["owned"]["old-a"] == r


def undone(gone):
    """A collection that holds both records of a merged pair on both lists and in a binder, the two calls a window makes to take one out and put it back, and a later edit between them."""
    b = dict(id="00000000a1", name="One", slots=[B, A, "old-a"], picks={"25": "old-a"}, look=None); n = ITEMS[A].title; p = prof({A: own(note="one", photo=SHOT, title=n), "old-a": own(note="two", qty=3)}, {A: want(note="w1", title=n), "old-a": want(note="w2", most=4.0)}); cut = lambda q, i: {k: q[k].get(i) for k in ("owned", "wanted")}
    out = dict(item=gone, owned=None, wanted=None, was=cut(p, gone)); q = go(p | {k: {i: r for i, r in p[k].items() if i != gone} for k in ("owned", "wanted")})
    return p, b, out, lambda binders, after: dict(marks=[dict(item=i, **cut(p, i), was=cut(q, i), exact=True) for i in (gone, *({A, "old-a"} - {gone}))], binders=[dict(binder=binders, was=after)])


@pytest.mark.parametrize("gone", [A, "old-a"])
def test_undo_puts_back_both_records_of_a_merged_pair(tmp_path, gone):
    p, b, out, back = undone(gone); ps = Profiles(tmp_path, ITEMS, TO); (ps.photos).mkdir(parents=True, exist_ok=True); (ps.photos / SHOT).write_bytes(b"x"); pid = ps.all()[0]["id"]; f = ps._path(pid); f.write_text(json.dumps(p | dict(id=pid)), encoding="utf-8"); ps.binder(dict(profile=pid, binder=b)); was = ps.get(pid)
    left = ps.mark(out | dict(profile=pid)); assert ids(left["owned"]) == ids(left["wanted"]) == {A} and left["binders"][0]["slots"] == [B, A] and left["binders"][0]["picks"] == {"25": A}
    undo = back(was["binders"][0], left["binders"][0]) | dict(profile=pid); text = f.read_text(encoding="utf-8")
    ps.mark(dict(profile=pid, item=A, owned=left["owned"][A] | dict(qty=7), wanted=left["wanted"][A])); edited = ps.get(pid)
    if gone == A:          # the record that moved there was edited since, so nothing is overwritten
        with pytest.raises(ValueError, match="in the meantime"): ps.marks(undo)
        assert ps.get(pid) == edited
    else: q = ps.marks(undo); assert q["owned"] == {A: edited["owned"][A], "old-a": was["owned"]["old-a"]} and q["binders"] == was["binders"]
    f.write_text(text, encoding="utf-8"); again = ps.marks(undo); assert again == was and Profiles(tmp_path, ITEMS, TO).get(pid) == was
    if shutil.which("node"):
        r = subprocess.run(["node", str(ROOT / "tests/store_test.js")], input=json.dumps(dict(titles={i: ITEMS[i].title for i in (A, B)}, kinds=KINDS, dexes=len(EN), moved=TO, follow=[was], steps=[("/api/mark", out), ("/api/marks", undo), ("/api/mark", out), ("/api/mark", dict(item=A, owned=dict(qty=7))), ("/api/marks", undo)], photos=[SHOT])), capture_output=True, text=True, encoding="utf-8"); assert r.returncode == 0, r.stderr
        got = json.loads(r.stdout)["out"]; assert got[:2] == [left, was] and ("in the meantime" in got[4] if gone == A else got[4]["owned"] == {A: got[3]["owned"][A], "old-a": was["owned"]["old-a"]})


def test_pictures_rejections_and_sent_photos_move_along(tmp_path):
    d = tmp_path / "display"; d.mkdir(); name = lambda c: c * 64 + ".webp"; [(d / name(c)).write_bytes(c.encode()) for c in "abc"]
    (d / "index.csv").write_text(f"entry_id,file,source\nold-a,{name('a')},https://x.example/\nold-b,{name('b')},https://x.example/\n{B},{name('c')},https://x.example/\n", encoding="utf-8"); s = DisplayImages(d, ITEMS, TO); assert set(s.paths) == {A, B} and s.raw(A) == b"a" and s.raw(B) == b"c"
    r = tmp_path / "refs/x"; r.mkdir(parents=True); (r / "index.csv").write_text(f"entry_id,file,zip\nold-a,a.png,\nold-b,b.png,\n{B},c.png,\n", encoding="utf-8"); l = Library(tmp_path / "refs", set(ITEMS), TO); assert [(x[0], x[2]) for x in l.rows] == [(B, "c.png"), (A, "a.png")]
    c = Corrections(tmp_path / "c.jsonl"); c.reject("old-a", "back", ["p"]); assert Corrections(tmp_path / "c.jsonl", TO).all()[0]["item"] == A
    k = tmp_path / "contributions/0123456789"; k.mkdir(parents=True); (k / "record.json").write_text(json.dumps(dict(id=k.name, item="old-a"))); assert Contributions(tmp_path, ITEMS, moved=TO).get(k.name)["item"] == A


def test_the_service_hands_the_list_on(tmp_path, monkeypatch):
    from finder import service
    monkeypatch.setattr(service, "load_merged", lambda *a: TO); s = service.Service(tmp_path); assert s.catalog()["merged"] == TO and s.profiles.moved == s.corrections.moved == s.contributions.moved == TO
