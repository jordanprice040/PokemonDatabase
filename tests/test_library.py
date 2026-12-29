import shutil, subprocess, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import io
from PIL import Image
from finder.profiles import Profiles
from finder.browse import KINDS, rows
from finder.schema import load_all

ITEMS = {c.id: c for c in load_all(ROOT / "data")}; A, B = "topsun-pikachu-green", "topsun-charizard-blue"


@pytest.fixture
def pr(tmp_path): return Profiles(tmp_path, ITEMS)


def test_rows_carry_what_the_page_sorts_by():
    r = rows(ITEMS.values()); by = {x[0]: x for x in r["items"]}; assert len(by) == len(ITEMS)
    x = by[A]; assert x[4] == [25] and r["kinds"][x[5]] == "Cards" and r["lines"][x[6]] == "Topsun" and x[7] == 1997 and x[8] == "25" and r["languages"][x[9]] == "Japanese"
    assert all(1 <= d <= 1025 for x in r["items"] for d in x[4]) and all(x[7] is None or 1995 < x[7] < 2030 for x in r["items"])
    assert not any("none" in (x[8] or "") for x in r["items"])                       # "none printed" is not an item number
    assert {r["kinds"][x[5]] for x in r["items"]} == set(KINDS)


def test_wishlist_to_collection_and_back(pr):
    p = pr.all()[0]; pid = p["id"]; assert [x["id"] for x in pr.all()] == [pid]       # the first profile is made once
    p = pr.mark(dict(profile=pid, item=A, wanted=dict(priority="high", most="5000", note="for the binder"))); was = p["wanted"][A]; assert was["most"] == 5000 and was["title"]
    p = pr.mark(dict(profile=pid, item=A, owned=dict(qty=2))); assert A not in p["wanted"] and p["owned"][A]["qty"] == 2 and p["owned"][A]["paid"] is None
    p = pr.mark(dict(profile=pid, item=A, wanted=was)); assert p["wanted"][A] == was and not p["owned"]


@pytest.mark.parametrize("bad", [dict(qty=0), dict(qty="x"), dict(paid="-1"), dict(paid="nan"), dict(currency="XXX"), dict(acquired="2999-01-01"), dict(acquired="soon")])
def test_bad_details_change_nothing(pr, bad):
    pid = pr.all()[0]["id"]; pr.mark(dict(profile=pid, item=A, owned=dict(qty=3)))
    with pytest.raises(ValueError): pr.mark(dict(profile=pid, item=A, owned=bad))
    assert pr.get(pid)["owned"][A]["qty"] == 3


def test_adding_with_no_details_yet_still_adds(pr):
    pid = pr.all()[0]["id"]; assert A in pr.mark(dict(profile=pid, item=A, owned={}))["owned"] and A in pr.mark(dict(profile=pid, item=A, wanted={}))["wanted"]


def test_unknown_items_and_profiles_are_refused_but_retired_ones_stay(pr, tmp_path):
    pid = pr.all()[0]["id"]
    with pytest.raises(ValueError): pr.mark(dict(profile=pid, item="nope", owned={}, wanted=dict(note="x")))
    for x in ("../../x", "0000000000", None):
        with pytest.raises(ValueError): pr.get(x)
    t = pr.mark(dict(profile=pid, item=A, owned=dict(qty=1)))["owned"][A]["title"]; later = Profiles(tmp_path, {})
    assert later.mark(dict(profile=pid, item=A, owned=dict(qty=2)))["owned"][A]["title"] == t


def test_photo_loses_its_location_and_old_files_go(pr, tmp_path):
    pid = pr.all()[0]["id"]; im = Image.new("RGB", (60, 80), "red"); ex = im.getexif(); ex[0x010F] = "Maker"; ex.get_ifd(0x8825)[1] = "N"; b = io.BytesIO(); im.save(b, "JPEG", exif=ex)
    with pytest.raises(ValueError): pr.photo(dict(profile=pid, item=A), [b.getvalue()])
    pr.mark(dict(profile=pid, item=A, owned=dict(qty=1))); f = pr.photo(dict(profile=pid, item=A), [b.getvalue()])["owned"][A]["photo"]; out = tmp_path / "collection-photos" / f
    assert not Image.open(out).getexif()
    r = pr.get(pid)["owned"][A]; assert pr.mark(dict(profile=pid, item=A, owned=r))["owned"][A]["photo"] == f; assert pr.mark(dict(profile=pid, item=A, owned=r | dict(photo="../x.jpg")))["owned"][A]["photo"] is None
    pr.mark(dict(profile=pid, item=A, owned=r)); pr.photo(dict(profile=pid, item=A), []); assert not out.exists()


def test_binders(pr):
    pid = pr.all()[0]["id"]; b = pr.binder(dict(profile=pid, binder=dict(name="One", slots=[A, None, B, None, None])))["binders"][0]; assert b["slots"] == [A, None, B] and b["pockets"] == 9
    assert [x["name"] for x in pr.binder(dict(profile=pid, binder=b | dict(name="Two")))["binders"]] == ["Two"]
    for bad in (dict(name=" "), dict(name="x", pockets=7), dict(name="x", sort="price"), dict(name="x", slots=[A, A]), dict(name="x", id="../a")):
        with pytest.raises(ValueError): pr.binder(dict(profile=pid, binder=bad))
    assert not pr.remove_binder(dict(profile=pid, id=b["id"]))["binders"]; assert pr.binder(dict(profile=pid, binder=b))["binders"][0]["id"] == b["id"]      # undo


def test_removed_profile_is_set_aside(pr, tmp_path):
    a = pr.all()[0]["id"]; b = pr.save(dict(name="Second", colour="red"))["id"]; assert [p["id"] for p in pr.remove(a)] == [b] and (tmp_path / "profiles/removed" / f"{a}.json").exists()
    assert len(pr.remove(b)) == 1


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_page_logic(): r = subprocess.run(["node", str(ROOT / "tests/core_test.js")], capture_output=True, text=True); assert r.returncode == 0, r.stderr
