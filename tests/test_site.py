import io, json, shutil, subprocess, sys
from pathlib import Path
import pytest
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "web")]
import build_site as site
from finder import backup
from finder.browse import KINDS, rows
from finder.names import EN
from finder.profiles import Profiles
from finder.schema import load_all

ITEMS = {c.id: c for c in load_all(ROOT / "data")}; A, B, OWN = "topsun-pikachu-green", "topsun-charizard-blue", "own-0123456789"
node = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")


def js(**k):
    r = subprocess.run(["node", str(ROOT / "tests/store_test.js")], input=json.dumps(dict(titles={i: ITEMS[i].title for i in (A, B)}, kinds=KINDS, dexes=len(EN), steps=[]) | k), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr; return json.loads(r.stdout)


@pytest.fixture(scope="module")
def dist(tmp_path_factory): d = tmp_path_factory.mktemp("site") / "dist"; site.build(d); return d


STEPS = [
    ("mark", dict(item=A, owned={})), ("mark", dict(item=A, owned=dict(qty="3", condition="  Near mint ", paid="1500.5", currency="USD", acquired="2024-02-29", note="n" * 1200))), ("mark", dict(item=B, wanted=dict(priority="high", most=5000))),
    *[("mark", dict(item=A, owned=x)) for x in (dict(qty=0), dict(qty="x"), dict(paid="-1"), dict(paid="lots"), dict(currency="XXX"), dict(acquired="2999-01-01"), dict(acquired="soon"), dict(acquired="2023-02-29"), dict(photo="../x.jpg"), dict(added="2020-01-02"))],
    ("mark", dict(item=B, wanted=dict(photo="a" * 32 + ".jpg", note="no such photo"))), ("mark", dict(item="nope", owned={})), ("mark", dict(item="nope")), ("mark", dict(item=B, owned=dict(note="moved"), wanted=None)),
    ("marks", dict(custom={OWN: dict(title="Shop display Pikachu", dex=[25], kind="Other items", year="1999")}, marks=[dict(item=OWN, owned=dict(qty=2)), dict(item=A, wanted={})])),
    *[("marks", dict(marks=[dict(item=B)], custom=x)) for x in ({OWN: dict(title="")}, {"../x": dict(title="x")}, {OWN: dict(title="x", dex=[9999])}, {OWN: dict(title="x", kind="Boats")}, {OWN: dict(title="x", year=1901)})],
    ("binder", dict(binder=dict(id="00000000aa", name="One", slots=[A, None, B, None, None]))), ("binder", dict(binder=dict(id="00000000aa", name="Two", pockets=4, sort="year", desc=True, rule=dict(kind="Cards", dex="25", year_from="1997")))),
    *[("binder", dict(binder=dict(id="00000000bb") | x)) for x in (dict(name=" "), dict(name="x", pockets=7), dict(name="x", sort="price"), dict(name="x", slots=[A, A]), dict(name="x", id="../a"), dict(name="x", rule=dict(dex="x")))],
    ("mark", dict(item=A, owned=dict(qty=4, keep="2"))), ("mark", dict(item=A, owned=dict(keep=0))),
    ("binder", dict(binder=dict(id="00000000cc", name="Dex", fill="dex", pockets=20, cols=5, missing=1, picks={"25": A, "6": ""}, rule=dict(kind=["Cards", "Cards", " Coins "], line="Topsun", set=[], lang=["Japanese"], q=" x ", spare=True, dex=[25, "6", 25], dex_from="1", dex_to=151)))),
    *[("binder", dict(binder=dict(id="00000000bb", name="x") | x)) for x in (dict(pockets=12), dict(pockets=8), dict(pockets=8, cols=1), dict(pockets=37), dict(pockets=9, cols=7), dict(picks={"0": A}), dict(fill="magic"), dict(rule=dict(dex=[1026])), dict(rule=dict(dex_from="a")), dict(rule=dict(kind=[str(i) for i in range(60)])))],
    ("mark", dict(item=A, owned=dict(value="250.5"))), *[("mark", dict(item=A, owned=dict(value=x))) for x in ("lots", -1)],
    *[("binder", dict(binder=dict(id="00000000dd", name="Look", colour="teal", look=x))) for x in (None, "x", dict(pattern="dots", cover="one", paper="tint", pocket="line", front=" " + A, names=1, note="n" * 130), dict(front="", names=0), dict(pattern="flowers"), dict(paper="red"))],
    ("profile", dict(name="Renamed 漢字", colour="red")), ("profile", dict(name=" ")), ("profile", dict(name="x", colour="beige")), ("binder/remove", dict(id="00000000aa")), ("marks", dict(custom={OWN: None})),
    ("review", dict(id="meiji-vs-cards", name="Meiji VS cards", answer="own", note="  two of them ")), ("review", dict(id="nissui", name="Nissui", answer="skip", on="2026-01-02")), ("review", dict(id="karuta", note="n" * 1200)), ("review", dict(id="nissui", answer="", note=" ")),
    *[("review", x) for x in (dict(id="../x", answer="own"), dict(answer="own"), dict(id="x", answer="maybe"), dict(id="x", answer="own", on="2999-01-01"))], ("review", dict(id="meiji-vs-cards")), ("review", dict(id="karuta")),
    # A window that was behind: only what it changed is saved, and a clash saves nothing.
    ("mark", dict(item=A, owned=dict(qty=1, note="saved elsewhere", added="2026-01-02"))), ("mark", dict(item=A, owned=dict(qty="3", note="", added="2026-01-02"), was=dict(owned=dict(qty=1, note="", added="2026-01-02"), wanted=None), over=True)),
    ("mark", dict(item=A, owned=dict(qty=1, note=""), wanted=dict(priority="high"), was=dict(owned=dict(qty=1, note=""), wanted=None))), ("mark", dict(item=A, owned=dict(qty=2), was=dict(owned=dict(qty=1)))), ("mark", dict(item=A, owned=dict(qty=2), was=dict(owned=dict(qty=1)), over=True)),
    ("mark", dict(item=A, was=dict(owned=dict(qty=1)))), ("mark", dict(item=A, owned=dict(qty=3, note="x"), was=dict(owned=dict(qty=2)), exact=True)), ("marks", dict(marks=[dict(item=B, owned=dict(qty=9), was=dict(owned=None, wanted=None)), dict(item=A, was=dict(owned=None, wanted=None), wanted={})])),
    ("binder", dict(binder=dict(id="00000000ee", name="Both", slots=[A, None, B]))), ("binder", dict(binder=dict(id="00000000ee", name="Renamed", slots=[A]), was=dict(id="00000000ee", name="Both", slots=[A]))), ("binder", dict(binder=dict(id="00000000ee", name="Renamed", slots=[B]), was=dict(id="00000000ee", name="Renamed", slots=[A]))), ("binder", dict(binder=dict(id="00000000ef", name="Gone", slots=[B]), was=dict(id="00000000ef", name="Gone", slots=[A]))),
    ("review", dict(id="nissui", name="Nissui", answer="own", note="both")), ("review", dict(id="nissui", name="Nissui", answer="skip", note="", was=dict(name="Nissui", answer="own", note=""))),
]


@node
def test_the_website_saves_exactly_what_the_pc_app_saves(tmp_path):
    pr = Profiles(tmp_path, ITEMS); pid = pr.all()[0]["id"]; want = []; call = {"mark": pr.mark, "marks": pr.marks, "binder": pr.binder, "binder/remove": pr.remove_binder, "profile": pr.save, "review": pr.review}
    for k, b in STEPS:
        try: want.append(call[k](b | (dict(id=pid) if k == "profile" else dict(profile=pid))))
        except ValueError as e: want.append(str(e))
        want[-1] = json.loads(json.dumps(want[-1]))
    got = js(steps=[(f"/api/{k}", b) for k, b in STEPS])["out"]; bare = lambda x: x if isinstance(x, str) else {k: v for k, v in x.items() if k not in ("id", "created")}
    for s, w, g in zip(STEPS, want, got, strict=True): assert bare(g) == bare(w), s
    assert sum(isinstance(w, str) for w in want) > 15 and sum(isinstance(w, dict) for w in want) > 10


@node
def test_a_pc_backup_comes_in_with_nothing_lost(tmp_path):
    pr = Profiles(tmp_path, ITEMS); pid = pr.all()[0]["id"]; b = io.BytesIO(); Image.new("RGB", (60, 80), "red").save(b, "JPEG")
    pr.review(dict(profile=pid, id="nissui", name="Nissui", answer="own", note="front <b>and</b> back")); pr.marks(dict(profile=pid, custom={OWN: dict(title="Odd one", dex=[25])}, marks=[dict(item=A, owned=dict(qty=2, paid=10, note="a\nb")), dict(item=B, wanted=dict(most=3)), dict(item=OWN, owned={})])); pr.photo(dict(profile=pid, item=A), [b.getvalue()]); pr.binder(dict(profile=pid, binder=dict(name="One", slots=[A, None, OWN])))
    gone = pr.photo(dict(profile=pid, item=OWN), [b.getvalue()])["owned"][OWN]["photo"]; (pr.photos / gone).unlink(); pr.save(dict(name="Second", colour="green"))
    raw = backup.make(pr).decode(); r = js(backup=raw); want = pr.all(); want[[p["id"] for p in want].index(pid)]["owned"][OWN]["photo"] = None
    assert r["brought"] == want; f = pr.get(pid)["owned"][A]["photo"]; assert r["photos"] == [[f, (pr.photos / f).stat().st_size]]


def filled(folder):
    pr = Profiles(folder, ITEMS); pid = pr.all()[0]["id"]; b = io.BytesIO(); Image.new("RGB", (60, 80), "red").save(b, "JPEG")
    pr.review(dict(profile=pid, id="nissui", name="Nissui", answer="own", note="front <b>and</b> back")); pr.marks(dict(profile=pid, custom={OWN: dict(title="Odd one", dex=[25])}, marks=[dict(item=A, owned=dict(qty=2, paid=10, note="a\nb")), dict(item=B, wanted=dict(most=3)), dict(item=OWN, owned={})])); pr.photo(dict(profile=pid, item=A), [b.getvalue()]); pr.binder(dict(profile=pid, binder=dict(name="One", slots=[A, None, OWN]))); return pr, pid


def test_a_backup_comes_into_the_pc_app_beside_what_is_there(tmp_path):
    old, pid = filled(tmp_path / "old"); d = json.loads(backup.make(old)); new = Profiles(tmp_path / "new", ITEMS); new.all()
    assert backup.restore(new, d)["add"] == [dict(id=pid, name="My collection", items=2)] and new.all() == old.all()           # the empty first profile makes way
    shot = new.get(pid)["owned"][A]["photo"]; assert (new.photos / shot).read_bytes() == (old.photos / shot).read_bytes()
    for i in range(2): assert backup.restore(new, d) == dict(add=[], already=1)
    new.mark(dict(profile=pid, item=B, owned={})); mine = new.get(pid); [add] = backup.restore(new, d)["add"]; assert add["name"] == "My collection (imported)" and new.get(pid) == mine and len(new.all()) == 2 and backup.restore(new, d) == dict(add=[], already=1)
    new.photo(dict(profile=add["id"], item=A), []); assert (new.photos / shot).is_file(); new.photo(dict(profile=pid, item=A), []); assert not (new.photos / shot).exists()        # two profiles, one photo
    worded = json.loads(json.dumps(d)); worded["profiles"][0]["owned"][A]["title"] = "An older title"; worded["profiles"][0]["id"] = "00000000ee"; assert backup.restore(new, worded)["already"] == 0
    p = next(p for p in new.all() if p["id"] == "00000000ee"); assert p["owned"][A]["title"] == ITEMS[A].title


def test_a_harmful_or_damaged_backup_changes_nothing(tmp_path):
    old, pid = filled(tmp_path / "old"); raw = backup.make(old).decode(); new = Profiles(tmp_path / "new", ITEMS); new.all(); files = lambda: {f: f.read_bytes() for f in (tmp_path / "new").rglob("*") if f.is_file()}; was = files()
    def no(change, match="."):
        d = json.loads(raw); change(d, d["profiles"][0])
        with pytest.raises(ValueError, match=match): backup.restore(new, d)
        assert files() == was, change
    no(lambda d, p: d.update(format="x"), "not a backup"); no(lambda d, p: d.update(profiles={}), "not a backup"); no(lambda d, p: d.update(version=2), "newer version")
    for n, b in (("../x.jpg", "/9g="), ("0" * 32 + ".jpg", "PHN2Zz4="), ("0" * 32 + ".jpg", 5), ("0" * 32 + ".jpg", "é")): no(lambda d, p: d["photos"].update({n: b}), "damaged")
    for bad in (dict(colour='red"><img>'), dict(name=" "), dict(binders=[dict(name="x", id="../../x")]), dict(binders=[dict(name="x", id="00000000aa")] * 2), dict(owned=dict(x=dict(qty="many"))), dict(owned=dict(x=dict(paid=float("inf")))), dict(owned=dict(x=dict(qty=float("inf")))),
                dict(owned=dict(__proto__={})), dict(owned={"y" * 201: {}}), dict(custom={"<b>": dict(title="x")}), dict(custom={OWN: dict(title="x", dex=5)}), dict(owned={A: dict(note="\ud800")}), dict(reviews={"../x": dict(answer="own")}), dict(reviews={"x": dict(answer="maybe")})): no(lambda d, p: p.update(bad))
    d = json.loads(raw); p = d["profiles"][0]; p |= dict(id="../../evil", theme="dark", nan=float("nan"), big="x" * 200_000); p["owned"][A] |= dict(photo="../../app.py", added="soon"[:0], sleeve="yes")
    with pytest.raises(backup.MissingPhotos, match="incomplete"): backup.restore(new, d)
    assert files() == was; [a] = backup.restore(new, d, without_missing=True)["add"]; q = new.get(a["id"]); assert q["theme"] == "dark" and q["owned"][A]["sleeve"] == "yes" and q["owned"][A]["photo"] is None and "nan" not in q and "big" not in q and all(f.parent.name in ("profiles", "removed", "collection-photos") for f in files())        # unknown small fields are kept for a newer version


def test_a_full_disk_brings_nothing_in(tmp_path, monkeypatch):
    old, pid = filled(tmp_path / "old"); old.save(dict(name="Second")); d = json.loads(backup.make(old)); new = Profiles(tmp_path / "new", ITEMS); was = new.all(); real, n = new._write, []
    def full(p):
        n.append(p)
        if len(n) == 2: raise OSError("No space left")
        return real(p)
    monkeypatch.setattr(new, "_write", full)
    with pytest.raises(OSError): backup.restore(new, d)
    assert new.all() == was and not list(new.photos.glob("*"))


@node
def test_split_catalogue_is_the_same_catalogue(dist):
    index = json.loads((dist / "data/index.json").read_text(encoding="utf-8")); parts = [json.loads((dist / f"data/{s['key']}.json").read_text(encoding="utf-8")) for s in index["sources"]]; last = parts[-1]["items"][-1][0]
    got = js(parts=parts, names=index, facts=[json.loads(max((dist / "data").glob("facts-others-*.json"), key=lambda p: int(p.stem.split("-")[-1])).read_text(encoding="utf-8")), last]); want = rows(ITEMS.values()); c = got["catalog"]
    flat = lambda r: {i[0]: (i[1], r["sets"][i[2]]["name"], *i[4:6], r["lines"][i[6]], *i[7:9], r["languages"][i[9]], i[10], r["details"][i[11]]) for i in r["items"]}
    a, b = flat(c), flat(json.loads(json.dumps(want))); assert a == b and len(c["items"]) == len(ITEMS); assert sum(s["count"] for s in c["sets"]) == len(ITEMS) and len(c["sets"]) == len(want["sets"])
    two = next(c for c in ITEMS.values() if any(f.also for f in c.facts.values())); name = got["where_all"][two.id]; f = json.loads((dist / f"data/facts-{name}.json").read_text(encoding="utf-8")); assert js(facts=[f, two.id])["item"]["facts"] == {k: vars(f) for k, f in two.facts.items()}
    assert got["item"]["facts"] == {k: vars(f) for k, f in ITEMS[last].facts.items()} and got["where"] == {last: f"others-{(len(parts[-1]['items']) - 1) // site.CHUNK}"}


def test_sources_are_kept_apart(dist, tmp_path):
    for f in (dist / "data").glob("*.json"):
        if f.name in ("index.json", "guides.json", "unsure.json", "merged.json") or "bulbapedia" in f.name: continue
        d = json.loads(f.read_text(encoding="utf-8")); links = [s["url"] for s in d["sets"]] if "sets" in d else [d["urls"][x[3]] for i in d["items"].values() for x in i[1]]
        assert links and not [u for u in links if "bulbagarden" in u], f.name          # another source may still list Bulbapedia as a second one that agrees
    tcg = json.loads((dist / "data/tcgdex.json").read_text(encoding="utf-8")); sw = (dist / "sw.js").read_text(encoding="utf-8"); assert {i[0].split("-")[0] for i in tcg["items"]} == {"tcg"} and tcg["late"] and "MIT" in (dist / tcg["licence"]).read_text(encoding="utf-8")
    assert not any(i[0].startswith("tcg-") for f in ("bulbapedia", "stickerpedia", "daiichi", "others") for i in json.loads((dist / f"data/{f}.json").read_text(encoding="utf-8"))["items"]) and "facts-tcgdex-0" not in sw and "facts-bulbapediatcg-0" not in sw and "data/tcgdex.json" in sw
    for f in ("bulbapedia", "bulbapediatcg"): assert json.loads((dist / f"data/{f}.json").read_text(encoding="utf-8"))["licence_name"].startswith("CC BY-NC-SA")
    p = json.loads((dist / "data/pokewikitcg.json").read_text(encoding="utf-8")); assert p["licence_name"].startswith("CC BY-SA") and p["late"] and len(p["items"]) == 353
    p = json.loads((dist / "data/cardcorpus.json").read_text(encoding="utf-8")); assert p["licence_name"] == "CC BY 4.0" and p["late"] and len(p["items"]) > 2300
    r = site.build(tmp_path / "d", without=["bulbapedia"]); assert "bulbapedia" not in r["sources"] and not list((tmp_path / "d/data").glob("*bulbapedia*")) and r["entries"] > 5000
    with pytest.raises(SystemExit): site.build(tmp_path / "d", without=["typo"])


def test_nothing_private_or_borrowed_is_published(dist):
    names = {p.relative_to(dist).as_posix() for p in dist.rglob("*") if p.is_file()}; assert not [n for n in names if n.endswith((".jpg", ".jpeg", ".webp", ".zip", ".csv", ".pdf"))] and {n for n in names if n.endswith(".png")} == {"icon-180.png", "icon-192.png", "icon-512.png"}
    assert "noindex" in (dist / "index.html").read_text(encoding="utf-8") and "{{" not in (dist / "index.html").read_text(encoding="utf-8") + (dist / "sw.js").read_text(encoding="utf-8")
    listed = set(json.loads((dist / "sw.js").read_text(encoding="utf-8").split("FILES = ")[1].split("\n")[0])); assert listed == {n for n in names if not n.startswith(("data/facts-tcgdex-", "data/facts-moretcg-", "data/facts-bulbapediatcg-", "data/facts-pokewikitcg-", "data/facts-cardcorpus-", "reader/"))} - {"index.html", "sw.js", "_headers"} | {"./"}


def test_a_folder_with_other_things_in_it_is_left_alone(tmp_path):
    (tmp_path / "mine.txt").write_text("x")
    with pytest.raises(SystemExit): site.build(tmp_path)
    assert (tmp_path / "mine.txt").exists()


@node
def test_what_a_photo_says(): r = subprocess.run(["node", str(ROOT / "tests/clues_test.js")], capture_output=True, text=True, encoding="utf-8"); assert r.returncode == 0, r.stdout + r.stderr


def test_the_pc_app_serves_every_part_of_the_photo_reader():
    import app
    assert {"/" + f for f in ("clues.js", "scan.js", "reader.js", *(f"reader/{n}" for n in site.READER if not n.startswith("LICENSE")))} <= set(app.WEB) and all((ROOT / "web" / p[1:]).is_file() for p in app.WEB)
    assert "wasm-unsafe-eval" in app.POLICY and "wasm-unsafe-eval" in (ROOT / "web/site.html").read_text(encoding="utf-8")


def printed(turn=0):      # a drawn card with a name and a number in Japanese print
    from PIL import ImageDraw, ImageFont
    im = Image.new("RGB", (900, 1260), "#e8d9a0"); d = ImageDraw.Draw(im); f = lambda s: ImageFont.truetype(str(ROOT / "assets/ipag.ttf"), s); d.rectangle((60, 200, 840, 900), fill="#8fb7d8"); d.ellipse((250, 350, 650, 750), fill="#f2d33a")
    d.text((80, 70), "ピカチュウ", "#111", f(90)); d.text((620, 95), "No.025", "#111", f(56)); d.text((80, 960), "ねずみポケモン", "#111", f(50)); b = io.BytesIO(); im.rotate(turn).save(b, "JPEG", quality=90); return b.getvalue()


def has_browser(): return shutil.which("node") and not subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, cwd=ROOT).returncode


@pytest.mark.skipif(not has_browser(), reason="Playwright is not installed")
def test_in_a_real_browser(dist, tmp_path):
    """Saving, item addresses, offline use, Excel lists, backups, two open tabs, phone width and updates."""
    import zipfile
    pr = Profiles(tmp_path, ITEMS); pid = pr.all()[0]["id"]; pr.save(dict(id=pid, name="PC collection", colour="green")); ids = [i for i in ITEMS if i.startswith("topsun97-")][:60]; b = io.BytesIO(); Image.new("RGB", (600, 860), "#c33").save(b, "JPEG")
    pr.marks(dict(profile=pid, marks=[dict(item=i, owned={}) for i in ids])); pr.photo(dict(profile=pid, item=ids[0]), [b.getvalue()]); (tmp_path / "b.json").write_bytes(backup.make(pr)); (tmp_path / "p.jpg").write_bytes(b.getvalue()); (tmp_path / "scan.jpg").write_bytes(printed()); (tmp_path / "scan-turned.jpg").write_bytes(printed(180))
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    with zipfile.ZipFile(tmp_path / "l.xlsx", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Cards" r:id="r1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/sharedStrings.xml", f"<sst {ns}><si><t>Name</t></si><si><t>Topsun Charizard #6, blue back</t></si><si><r><t>漢</t></r><r><t>字</t></r><rPh><t>かんじ</t></rPh></si></sst>")
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {ns}><sheetData><row><c r="A1" t="s"><v>0</v></c><c r="C1" t="inlineStr"><is><t>Qty</t></is></c></row><row><c r="A2" t="s"><v>1</v></c><c r="C2"><v>2</v></c></row><row><c r="A3" t="s"><v>2</v></c></row></sheetData></worksheet>')
    r = subprocess.run(["node", str(ROOT / "tests/site_browser.js"), str(dist), str(tmp_path)], capture_output=True, text=True, encoding="utf-8", timeout=300); assert r.returncode == 0, r.stdout + r.stderr
    made = json.loads(next(tmp_path.glob("collection-backup-*.json")).read_text(encoding="utf-8")); pc = Profiles(tmp_path / "pc", ITEMS); pc.all(); got = backup.restore(pc, made)["add"]          # a file the website really made
    assert [p["id"] for p in got] == [p["id"] for p in made["profiles"]] and pc.all() == made["profiles"] and any((pc.photos / n).read_bytes()[:2] == b"\xff\xd8" for n in made["photos"])
