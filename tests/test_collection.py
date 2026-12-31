import json, shutil, subprocess, sys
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
    for bad in (dict(name=" "), dict(name="x", pockets=7), dict(name="x", pockets=8, cols=3), dict(name="x", pockets=7, cols=1), dict(name="x", fill="all"), dict(name="x", rule=dict(dex=[0])), dict(name="x", picks={"x": A}), dict(name="x", sort="price"), dict(name="x", slots=[A, A]), dict(name="x", id="../a")):
        with pytest.raises(ValueError): pr.binder(dict(profile=pid, binder=bad))
    assert not pr.remove_binder(dict(profile=pid, id=b["id"]))["binders"]; assert pr.binder(dict(profile=pid, binder=b))["binders"][0]["id"] == b["id"]      # undo


def test_custom_binders_and_spare_copies(pr):
    pid = pr.all()[0]["id"]; mk = lambda **k: pr.binder(dict(profile=pid, binder=dict(name="B") | k))["binders"][-1]
    b = mk(fill="dex", cols=4, pockets=16, missing=1, picks={"25": A, "26": ""}, rule=dict(line=["Topsun", "Meiji", "Topsun"], kind="Cards", dex=[25, "26"], q=" prism ", spare=1, dex_from="1", dex_to=151))
    assert (b["cols"], b["pockets"], b["missing"], b["picks"]) == (4, 16, True, {"25": A})
    assert b["rule"] == dict(line=["Topsun", "Meiji"], kind=["Cards"], set=[], lang=[], q="prism", spare=True, dex=[25, 26], dex_from=1, dex_to=151, year_from=None, year_to=None)
    assert [mk(pockets=n)["cols"] for n in (4, 9, 12)] == [2, 3, 4]                  # saved before the page size was free
    assert mk(rule=dict(kind="Cards", dex=6))["rule"]["dex"] == [6]                  # and before a rule could hold several values
    r = pr.mark(dict(profile=pid, item=A, owned=dict(qty=3)))["owned"][A]; assert (r["qty"], r["keep"]) == (3, 1)
    assert pr.mark(dict(profile=pid, item=A, owned=r | dict(keep="2")))["owned"][A]["keep"] == 2
    with pytest.raises(ValueError): pr.mark(dict(profile=pid, item=A, owned=dict(qty=3, keep=0)))


def test_removed_profile_is_set_aside(pr, tmp_path):
    a = pr.all()[0]["id"]; b = pr.save(dict(name="Second", colour="red"))["id"]; assert [p["id"] for p in pr.remove(a)] == [b] and (tmp_path / "profiles/removed" / f"{a}.json").exists()
    assert len(pr.remove(b)) == 1


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_page_logic(): r = subprocess.run(["node", str(ROOT / "tests/core_test.js")], capture_output=True, text=True); assert r.returncode == 0, r.stderr


def test_server_keeps_private_pictures_and_other_sites_apart(tmp_path):
    import csv, threading, urllib.error, urllib.request, app
    from finder.service import Service
    display = tmp_path / "display"
    display.mkdir()
    key, filename = "amada1-1", "a" * 64 + ".webp"
    Image.new("RGB", (12, 14)).save(display / filename)
    (display / "index.csv").write_text(
        f"entry_id,file,source,credit\n{key},{filename},https://example.org/item,Example\n"
        f"{A},../{filename},https://example.org,Invalid\n{B},{filename},javascript:bad,Invalid\n"
        f"unknown,{filename},https://example.org,Unknown\n")
    d = tmp_path / "reference-images/x"; d.mkdir(parents=True); b = io.BytesIO(); Image.new("RGB", (9, 9)).save(b, "PNG"); (d / "a.png").write_bytes(b.getvalue()); (d / "index.csv").write_text(f"entry_id,file,zip\n{A},a.png,\n{B},../../../secret,\n")
    app.S = Service(tmp_path); srv = app.ThreadingHTTPServer(("127.0.0.1", 0), app.H); old, app.PORT = app.PORT, srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
    def go(path, body=None, **h):
        q = urllib.request.Request(f"http://127.0.0.1:{app.PORT}{path}", None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"} | h)
        try: r = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q); return r.status, r.read()
        except urllib.error.HTTPError as e: return e.code, e.read()
    try:
        assert json.loads(go("/api/catalog")[1])["display"] == {key: ["Example", "https://example.org/item"]}
        assert go(f"/api/display?id={key}") == (200, (display / filename).read_bytes())
        assert go("/api/display?id=../app.py")[0] == 404
        assert go(f"/api/reference?id={key}")[0] == 404
        assert go(f"/api/reference?id={A}") == (200, b.getvalue()) and go(f"/api/reference?id={B}")[0] == 404 and go("/api/reference?id=nope")[0] == 404 and set(json.loads(go("/api/catalog")[1])["private"]) == {A, B}
        pid = json.loads(go("/api/profiles")[1])[0]["id"]; mark = dict(profile=pid, item=A, owned={}); assert go("/api/mark", mark, Origin="https://evil.example")[0] == 403 and go("/api/mark", mark)[0] == 200 and go("/api/mark", dict(profile="../x", item=A))[0] == 400
        assert go("/mine/..%2f..%2fapp.py")[0] == 404 and go("/core.js")[0] == 200
        h = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{app.PORT}/").headers; assert "frame-ancestors 'none'" in h["Content-Security-Policy"] and h["Cross-Origin-Resource-Policy"] == "same-origin"
        import http.client
        for n in ("-1", "x"): c = http.client.HTTPConnection("127.0.0.1", app.PORT, timeout=5); c.putrequest("POST", "/api/mark"); c.putheader("Content-Type", "application/json"); c.putheader("Content-Length", n); c.endheaders(); assert c.getresponse().status == 400; c.close()
    finally: srv.shutdown(); app.PORT = old



def test_a_damaged_file_never_loses_a_collection(tmp_path):
    p = Profiles(tmp_path, ITEMS); a = p.all()[0]["id"]; b = p.save({"name": "Second"})["id"]; f = p._path(a)
    p.mark(dict(profile=a, item=A, owned={})); p.mark(dict(profile=a, item=B, owned={})); f.write_text('{"id": "', encoding="utf-8")       # the power went out half way
    assert set(p.get(a)["owned"]) == {A} and {x["id"] for x in p.all()} == {a, b}         # the version before it
    p.mark(dict(profile=a, item=B, owned={})); assert set(json.loads(f.read_text(encoding="utf-8"))["owned"]) == {A, B} and set(json.loads(f.with_suffix(".bak").read_text(encoding="utf-8"))["owned"]) == {A}        # a damaged file never replaces the good copy
    f.unlink(); assert {x["id"] for x in p.all()} == {a, b}
    (p.dir / f"{b}-LAPTOP.json").write_text("{}", encoding="utf-8"); assert {x["id"] for x in p.all()} == {a, b}         # OneDrive's name for a second copy
    p._path(b).write_text("", encoding="utf-8"); p._path(b).with_suffix(".bak").unlink(missing_ok=True); assert [x["id"] for x in p.all()] == [a] and p._path(b).exists()
    with pytest.raises(ValueError, match="damaged"): p.get(b)


def test_a_removed_profile_stays_removed(tmp_path):
    p = Profiles(tmp_path, ITEMS); a = p.all()[0]["id"]; b = p.save({"name": "Second"})["id"]; p.mark(dict(profile=b, item=A, owned={}))
    p.remove(b); assert [x["id"] for x in p.all()] == [a] and set(json.loads((p.dir / "removed" / f"{b}.json").read_text(encoding="utf-8"))["owned"]) == {A}


def test_saving_waits_for_a_file_that_is_in_use(tmp_path, monkeypatch):
    from finder import files
    real, left = Path.replace, [3]
    def busy(self, to):
        if left[0]: left[0] -= 1; raise PermissionError
        return real(self, to)
    monkeypatch.setattr(Path, "replace", busy); monkeypatch.setattr(files.time, "sleep", lambda s: None); f = tmp_path / "x.json"; files.write(f, "[1]"); assert files.read(f) == [1]
    left[0] = 99
    with pytest.raises(OSError, match="in use"): files.write(f, "[2]")
    assert files.read(f) == [1]


OWN = "own-0123456789"
def test_many_at_once_is_all_or_nothing(pr):
    pid = pr.all()[0]["id"]; go = lambda **k: pr.marks(dict(profile=pid, **k)); item = dict(title="Shop display Pikachu", dex=[25], kind="Other items", year="1999")
    p = go(custom={OWN: item}, marks=[dict(item=A, owned={}), dict(item=OWN, owned=dict(qty=2)), dict(item=B, wanted={})]); assert set(p["owned"]) == {A, OWN} and p["owned"][OWN]["title"] == item["title"] and p["custom"][OWN]["year"] == 1999 and B in p["wanted"]
    for bad in (dict(marks=[dict(item=A), dict(item="nope", owned={})]), dict(marks=[dict(item=A)], custom={OWN: dict(title="")}), dict(marks=[dict(item=A)], custom={"../x": item}), dict(custom={OWN: item | dict(dex=[9999])}), dict(custom={OWN: item | dict(kind="Boats")})):
        with pytest.raises(ValueError): go(**bad)
    assert pr.get(pid) == p
    p = go(custom={OWN: None}); assert OWN not in p["custom"] and OWN not in p["owned"] and A in p["owned"]


def test_profiles_made_before_own_items_still_work(pr):
    p = pr.all()[0]; del p["custom"]; pr._write(p); assert A in pr.mark(dict(profile=p["id"], item=A, owned={}))["owned"]


def test_xlsx():
    import zipfile
    from finder import sheets
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    def book(row, **more):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("xl/workbook.xml", f'<workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Cards" r:id="r1"/></sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="r1" Target="worksheets/sheet7.xml"/></Relationships>'); z.writestr("xl/worksheets/sheet7.xml", f"<worksheet {ns}><sheetData>{row}</sheetData></worksheet>")
            z.writestr("xl/sharedStrings.xml", f"<sst {ns}><si><t>Name</t></si><si><r><t>漢</t></r><r><t>字</t></r><rPh><t>かんじ</t></rPh></si></sst>")
        return b.getvalue()
    r = sheets.read(book('<row><c r="A1" t="s"><v>0</v></c><c r="C1" t="inlineStr"><is><t>Qty</t></is></c></row><row/><row><c r="A3" t="s"><v>1</v></c><c r="C3"><v>2</v></c></row>')); assert r == dict(sheet="Cards", rows=[["Name", "", "Qty"], ["漢字", "", "2"]])
    for bad in (b"no", book('<row><c r="A1" t="s"><v>9</v></c></row>'), book("<row>")):
        with pytest.raises(ValueError): sheets.read(bad)


def test_binder_designs_and_estimates(pr):
    pid = pr.all()[0]["id"]; go = lambda **k: pr.binder(dict(profile=pid, binder=dict(name="Mine", **k)))["binders"][-1]; plain = dict(pattern="plain", cover="fan", paper="auto", pocket="soft", front=None, names=False, note="")
    assert go()["look"] == plain and go(look=None)["look"] == plain and go(colour="teal", look=dict(paper="black", cover="one", front=A, names=1, note=" Since 1997 "))["look"] == plain | dict(paper="black", cover="one", front=A, names=True, note="Since 1997")
    for bad in (dict(pattern="<b>"), dict(paper="red"), dict(pocket=["soft"])):
        with pytest.raises(ValueError): go(look=bad)
    own = lambda **k: pr.mark(dict(profile=pid, item=A, owned=k))["owned"][A]; assert own()["value"] is None and own(value="0", paid=5)["value"] == 0 and own(value=1200.5)["value"] == 1200.5
    for bad in ("-1", "lots", "nan"):
        with pytest.raises(ValueError): own(value=bad)


def test_exported_spreadsheet_reads_back(tmp_path):
    """The .xlsx is written by web/core.js and read by finder/sheets.py."""
    import json, shutil, subprocess
    from finder import sheets
    if not shutil.which("node"): pytest.skip("needs Node.js")
    rows = [["Item name", "Item number", "Copies"], ["リザードン <&> \"x\" 🔥\nline", "10/12", 2], ["=1+1", "", 0.5]]; f = tmp_path / "a.xlsx"
    subprocess.run(["node", "-e", "const C=require(process.argv[1]);require('fs').writeFileSync(process.argv[2],C.xlsx(JSON.parse(process.argv[3])))", str(Path(__file__).parent.parent / "web/core.js"), str(f), json.dumps(rows)], check=True)
    assert sheets.read(f.read_bytes()) == dict(sheet="Collection", rows=[rows[0], [rows[1][0], "10/12", "2"], ["=1+1", "", "0.5"]])
