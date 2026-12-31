"""What a public build may hold. Every picture here is drawn by the test; none is a real collectible."""
import hashlib, io, json, shutil, subprocess, sys
from datetime import date, timedelta
from pathlib import Path
import pytest
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "web")]
import build_site as site
import check_public as check
import pictures
A, B, LATE = "topsun-pikachu-green", "topsun-charizard-blue", "tcg-en-base1-1-holo-unlimited"
KNOWN = {A, B, LATE}


def drawn(colour, kind="WEBP", **k): b = io.BytesIO(); Image.new("RGB", (120, 168), colour).save(b, kind, **k); return b.getvalue()


def record(folder, item, name, data, **k):
    (folder / name).write_bytes(data)
    return dict(entry_id=item, file=name, sha256=hashlib.sha256(data).hexdigest(), credit="Drawn for a test", source="https://example.org/drawing", photo_owner="Test artist", photo_ground="own photo", photo_proof="SECRET-PROOF-1", artwork_owner="Test artist",
                artwork_ground="no protected artwork", artwork_proof="SECRET-PROOF-2", commercial_use="no", approved_by="SECRET-NAME", approved_on="2026-01-02") | k


@pytest.fixture
def folder(tmp_path): f = tmp_path / "approved"; f.mkdir(); return f


def write(folder, *records): (folder / "approvals.json").write_text(json.dumps(records), encoding="utf-8")


def test_a_complete_record_lets_one_picture_in(folder):
    b = drawn("teal"); write(folder, record(folder, A, "a.webp", b, note="Drawing, not a real card"))
    shown, files, out = pictures.approved(folder, KNOWN)
    assert out == [] and list(files.values()) == [b] and shown == {A: ["Drawn for a test", "https://example.org/drawing", "Drawing, not a real card", next(iter(files))]}


@pytest.mark.parametrize("change", [*[{k: None} for k in pictures.NEEDED], *[{k: "  "} for k in pictures.NEEDED], dict(entry_id="nope"), dict(photo_ground="found online"), dict(artwork_ground="fair use"), dict(photo_ground="open licence"),
    dict(photo_ground="open licence", licence="http://example.org", licence_name="x"), dict(source="http://example.org/"), dict(source="https://example.org/<x>"), dict(commercial_use="maybe"), dict(approved_on="soon"), dict(approved_on="2999-01-01"), dict(ends_on="2026-02-01"),
    dict(ends_on="later"), dict(withdrawn=True), dict(sha256="0" * 64), dict(file="../a.webp"), dict(file="missing.webp"), dict(file="a.svg")], ids=str)
def test_a_gap_in_the_record_keeps_the_picture_out(folder, change):
    write(folder, record(folder, A, "a.webp", drawn("teal")) | change)
    shown, files, out = pictures.approved(folder, KNOWN); assert not shown and not files and out


def test_files_that_are_not_clean_pictures_stay_out(folder):
    e = Image.Exif(); e[0x010F] = "Camera"
    write(folder, record(folder, A, "a.jpg", drawn("red", "JPEG", exif=e)), record(folder, B, "b.webp", b"RIFF not a picture"), record(folder, LATE, "c.png", drawn("red", "BMP")))
    shown, files, out = pictures.approved(folder, KNOWN); assert not shown and len(out) == 3 and "camera" in out[0]


def test_files_nobody_approved_are_named_and_left_out(folder):
    (folder / "candidate.webp").write_bytes(drawn("red")); write(folder)
    assert pictures.approved(folder, KNOWN) == ({}, {}, ["candidate.webp: no approval record"])
    for text in ("{}", "not json"):
        (folder / "approvals.json").write_text(text)
        with pytest.raises(SystemExit): pictures.approved(folder, KNOWN)
    (folder / "approvals.json").unlink()
    with pytest.raises(SystemExit): pictures.approved(folder, KNOWN)


def test_the_private_library_cant_be_the_approved_folder(tmp_path):
    for name in ("private/display", "photos/staging"):
        f = tmp_path / name; f.mkdir(parents=True); write(f)
        with pytest.raises(SystemExit): pictures.approved(f, KNOWN)


def test_commercial_builds_need_a_permission_that_covers_it(folder):
    write(folder, record(folder, A, "a.webp", drawn("teal")), record(folder, B, "b.webp", drawn("red"), commercial_use="yes"))
    assert set(pictures.approved(folder, KNOWN)[0]) == {A, B} and set(pictures.approved(folder, KNOWN, commercial=True)[0]) == {B}


def test_a_commercial_build_leaves_bulbapedia_out(tmp_path, builds):
    """Its text may not be used commercially, so its entries can't be in such a build, whoever forgets --without."""
    r = site.build(tmp_path / "shop", commercial=True); every = builds["plain"][1]["sources"]
    assert {"bulbapedia", "bulbapediatcg"} <= set(every) and r["sources"] == {k: n for k, n in every.items() if not k.startswith("bulbapedia")}
    assert not any(b"creativecommons.org/licenses/by-nc" in p.read_bytes() for p in (tmp_path / "shop").rglob("*") if p.is_file())


def test_a_permission_ends_on_its_last_day(folder):
    write(folder, record(folder, A, "a.webp", drawn("teal"), ends_on="2026-06-30"))
    last = date(2026, 6, 30); assert pictures.approved(folder, KNOWN, today=last)[0] and not pictures.approved(folder, KNOWN, today=last + timedelta(1))[0]


@pytest.fixture(scope="module")
def builds(tmp_path_factory):
    top = tmp_path_factory.mktemp("publish"); f = top / "approved"; f.mkdir(); licence = dict(photo_ground="open licence", licence="https://creativecommons.org/licenses/by/4.0/", licence_name="CC BY 4.0")
    write(f, record(f, A, "a.webp", drawn("teal"), **licence), record(f, LATE, "late.png", drawn("gold", "PNG")), record(f, B, "b.webp", drawn("red"), photo_proof="")); (f / "candidate.webp").write_bytes(drawn("navy"))
    return dict(plain=(top / "plain", site.build(top / "plain")), some=(top / "some", site.build(top / "some", pictures=f)), approved=f)


def test_the_ordinary_website_has_no_pictures(builds):
    out, r = builds["plain"]; assert r["pictures"] == 0 and not (out / "pictures").exists() and not (out / "data/pictures.json").exists() and "pictures" not in json.loads((out / "data/index.json").read_text(encoding="utf-8")) and check.look(out) == []


def test_a_build_with_approved_pictures_holds_those_and_nothing_else(builds):
    out, r = builds["some"]; shown = json.loads((out / "data/pictures.json").read_text(encoding="utf-8"))
    assert r["pictures"] == 2 and set(shown) == {A, LATE} and {p.name for p in (out / "pictures").iterdir()} == {v[3].split("/")[1] for v in shown.values()} and len(r["kept_out"]) == 2
    everything = b"".join(p.read_bytes() for p in out.rglob("*") if p.is_file())
    for secret in (b"SECRET-PROOF", b"SECRET-NAME", b"candidate", drawn("navy"), drawn("red")): assert secret not in everything
    assert (out / "sw.js").read_text(encoding="utf-8").count('"pictures/"') == 1 and shown[A][4:] == ["https://creativecommons.org/licenses/by/4.0/", "CC BY 4.0"]


PLANTED = {
    "a personal photo": ("photos/me.jpg", drawn("red", "JPEG")), "a private display picture": ("pictures/" + "a" * 20 + ".webp", drawn("red")), "a picture named like a script": ("site.js", drawn("red", "PNG")),
    "a recognition reference": ("data/refs.zip", b"PK\3\4" + b"x" * 100), "a path on a computer": ("data/unsure.json", b'{"at": "C:\\\\Users\\\\sam\\\\OneDrive\\\\x"}'), "a unix path": ("data/unsure.json", b'{"at": "/home/sam/cards/x"}'),
    "a collection": ("data/unsure.json", b'{"owned": {"x": {"qty": 1, "added": "2026-01-01"}}}'), "a backup": ("oddbinder-backup.json", b"{}"), "an archive": ("old.tgz", b"\x1f\x8b" + b"x" * 80),
    "research notes": ("data/unsure.json", b"entry_id,reason,what_would_resolve_it"), "the private index": ("data/unsure.json", b"x," + b"a" * 64 + b".webp,"), "an address": ("data/unsure.json", b"sam.example@gmail.com"),
    "a picture inside text": ("data/unsure.json", b"data:image/png;base64," + b"A" * 500), "an unknown file": ("data/notes.md", b"hello"), "approval records": ("approvals.json", b"[]")}


@pytest.mark.parametrize("what", PLANTED)
def test_the_check_finds_what_was_planted(builds, tmp_path, what):
    out = tmp_path / "copy"; shutil.copytree(builds["plain"][0], out); name, data = PLANTED[what]; f = out / name; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(data)
    assert any(x.startswith(name) for x in check.look(out)), what
    r = subprocess.run([sys.executable, str(ROOT / "web/check_public.py"), "--out", str(out)], capture_output=True, text=True, encoding="utf-8"); assert r.returncode == 1 and name in r.stdout


def test_files_equal_to_private_ones_are_found_under_any_name(builds, tmp_path):
    out = tmp_path / "copy"; shutil.copytree(builds["plain"][0], out); private = tmp_path / "private"; private.mkdir(); data = b'{"harmless looking": "' + b"x" * 80 + b'"}'
    (private / "profile.json").write_bytes(data); (out / "data/unsure.json").write_bytes(data)
    assert check.look(out) == [] and check.look(out, against=[private]) == ["data/unsure.json: the same as the private file private/profile.json"]


def test_a_build_that_would_hold_something_private_is_thrown_away(monkeypatch, tmp_path):
    monkeypatch.setitem(site.SOURCES[0], "note", r"Read at C:\Users\sam\notes")
    with pytest.raises(SystemExit, match="thrown away"): site.build(tmp_path / "bad")
    assert not (tmp_path / "bad").exists()


def test_a_folder_of_code_is_checked_too(tmp_path):
    (tmp_path / "finder").mkdir(); (tmp_path / "finder/a.py").write_text("x = 1\n"); assert check.look(tmp_path, build=False) == []
    (tmp_path / "private").mkdir(); (tmp_path / "private/x.json").write_text("{}"); (tmp_path / "notes.zip").write_bytes(b"PK"); (tmp_path / "finder/b.py").write_text(r'P = "C:\Users\sam\x"')
    assert len(check.look(tmp_path, build=False)) == 3
    (tmp_path / "web").mkdir(); (tmp_path / "web/card.jpg").write_bytes(drawn("red", "JPEG")); (tmp_path / "web/demo.html").write_text('{"owned": {"x": {"qty": 1, "added": "2026-01-01"}}}'); (tmp_path / "web/other.html").write_text('{"owned": {"x": {"qty": 1, "added": "2026-01-01"}}}')
    assert {x.split(":")[0] for x in check.look(tmp_path, build=False)} - {"private/x.json", "notes.zip", "finder/b.py"} == {"web/card.jpg", "web/other.html"}      # only the drawn examples may show a collection


def test_the_code_itself_passes_its_own_check(tmp_path):
    """What a pull request would hold: everything here that Git doesn't ignore."""
    import shutil
    shutil.copytree(ROOT, tmp_path / "code", ignore=shutil.ignore_patterns("private", "photos", "dist", "__pycache__", ".*", "node_modules", "_to_delete", "*.tgz", "*.zip", "*.bak"))
    assert check.look(tmp_path / "code", build=False) == []
