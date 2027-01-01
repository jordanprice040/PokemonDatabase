"""The files with corrections and saved listings each have a spare copy, and a damaged file must not stop the app."""
import json, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
from finder import files
from finder.corrections import Corrections
from finder.engine import EXACT, LOOKALIKE, PROBABLE
from finder.service import Service
DAMAGE = {"cut short": lambda b: b[:len(b) // 2], "empty": lambda b: b"", "zeros": lambda b: bytes(len(b)), "not text": lambda b: b"\xff\xfe" + b, "another shape": lambda b: b'{"a": 1}', "gone": None}


@pytest.fixture
def fix(tmp_path): return Corrections(tmp_path / "corrections.jsonl")


@pytest.fixture
def svc(tmp_path): s = Service.__new__(Service); s.dir, s.book = tmp_path, tmp_path / "listings.json"; return s


def hurt(f, how): f.unlink() if DAMAGE[how] is None else f.write_bytes(DAMAGE[how](f.read_bytes()))


@pytest.mark.parametrize("how", DAMAGE)
def test_damaged_corrections_come_back_whole(fix, how):
    a, b = fix.reject("x", "back", ["p1"], "リザ\u2028ードン\x85"), fix.reject("y", "other", ["p2"]); hurt(fix.path, how); assert fix.all() == [a, b]
    c = fix.reject("z", "cut", ["p3"]); assert fix.all() == [a, b, c] and fix.path.read_bytes() == fix.path.with_suffix(".bak").read_bytes()


@pytest.mark.parametrize("how", DAMAGE)
def test_damaged_listings_come_back_whole(svc, how):
    a, b = svc.add_listing(dict(title="リザードン"), []), svc.add_listing(dict(title="two"), []); hurt(svc.book, how); assert svc._rows() == [a, b]
    svc.remove_listing(a["id"]); assert svc._rows() == [b] and json.loads(svc.book.with_suffix(".bak").read_text(encoding="utf-8")) == [b]


def test_an_undone_rejection_stays_undone(fix):
    """With none left, the spare must not bring the last one back."""
    a = fix.reject("x", "back", ["p1"]); fix.undo(a["id"]); assert fix.all() == []; hurt(fix.path, "empty"); assert fix.all() == []


def test_with_both_copies_damaged_nothing_is_overwritten(fix, svc):
    fix.reject("x", "back", ["p1"]); svc.add_listing(dict(title="one"), [])
    for f, save in ((fix.path, lambda: fix.reject("y", "back", ["p2"])), (svc.book, lambda: svc.add_listing(dict(title="two"), []))):
        for x in (f, f.with_suffix(".bak")): hurt(x, "zeros")
        was = f.read_bytes()
        with pytest.raises(ValueError, match="damaged"): save()
        assert f.read_bytes() == was


def test_a_search_goes_on_without_corrections_but_claims_nothing_exact(fix):
    fix.reject("x", "back", ["p1"])
    for x in (fix.path, fix.path.with_suffix(".bak")): hurt(x, "zeros")
    got = fix.apply([dict(id="x", verdict=EXACT, strength=2, flags=[], signals=[]), dict(id="y", verdict=LOOKALIKE, strength=1, flags=[], signals=[])], ["p9"])
    assert [(c["id"], c["verdict"], c["rejected"], c["reminders"]) for c in got] == [("x", PROBABLE, None, []), ("y", LOOKALIKE, None, [])] and "damaged" in got[0]["flags"][0] and not got[1]["flags"]


def test_a_save_counts_when_only_the_spare_fails(fix, monkeypatch, capsys):
    a = fix.reject("x", "back", ["p1"]); real = files.write
    def write(f, text, keep=False):
        if f.suffix == ".bak": raise OSError("in use")
        real(f, text, keep)
    monkeypatch.setattr(files, "write", write); b = fix.reject("y", "back", ["p2"]); assert fix.all() == [a, b] and "spare copy" in capsys.readouterr().err


def test_files_from_an_older_version_get_a_spare_at_the_start(tmp_path):
    for n, t in (("corrections.jsonl", '{"id": "1", "at": "2026-12-30", "item": "topsun-charizard-blue", "reason": "back", "photos": ["p"], "always_check": false}\n'), ("listings.json", '[{"id": "1", "title": "t", "images": []}]')): (tmp_path / n).write_text(t, encoding="utf-8")
    s = Service(tmp_path); want = s.corrections.all(), s._rows(); assert all(want)
    hurt(s.corrections.path, "zeros"); hurt(s.book, "zeros"); again = Service(tmp_path); assert (again.corrections.all(), again._rows()) == want


def test_an_older_file_left_empty_by_the_last_undo_is_not_damage(fix): fix.path.write_bytes(b""); fix.spare(); assert fix.all() == []
