"""The test for photos of real cards, on two drawn ones. The photos themselves are private."""
import csv, json, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import real_photos as R                                               # noqa: E402


def test_scans_become_references_and_the_first_run_is_kept(tmp_path):
    R.rehearse(tmp_path); rows = list(csv.reader((tmp_path / "cards.csv").open(encoding="utf-8"))); keep = [rows[0], *(r for r in rows if r[0].startswith("carddass96"))]
    csv.writer((tmp_path / "cards.csv").open("w", newline="", encoding="utf-8")).writerows(keep)
    summary, out = R.run(tmp_path); assert summary["all photos"] == {"right": 2, "held back": 0, "wrong": 0} and summary["one photo"]["wrong"] == 0
    assert summary["own scan removed"] == {"right": 0, "held back": 2, "wrong": 0}      # a green card is not "probably" the red one just because only the red one is on file
    (tmp_path / "results_first.json").write_text("first"); (tmp_path / "results.json").unlink(); (tmp_path / "carddass96-pikachu-red_photo1.jpg").unlink(); (tmp_path / "carddass96-pikachu-red_photo2.jpg").unlink()
    with pytest.raises(SystemExit, match="has no photos"): R.run(tmp_path)


def test_photos_stay_out_of_the_repository():
    assert "private/" in (ROOT / ".gitignore").read_text(encoding="utf-8").split()


def test_an_item_that_is_not_on_file_must_be_held_back_and_a_scan_is_not_a_test_photo(tmp_path):
    """One card has no reference on purpose. The counts tell exact from probable, right from wrong, and known from unknown."""
    R.rehearse(tmp_path); path = tmp_path / "cards.csv"; rows = list(csv.DictReader(path.open(encoding="utf-8"))); keep = [r for r in rows if r["id"].startswith("carddass96")]
    def write():
        with path.open("w", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, [*rows[0], "absent", "family"]); w.writeheader(); w.writerows(keep)
    green, red = sorted(keep, key=lambda r: r["id"]); red.update(absent="yes", family="unlisted"); write()
    with pytest.raises(SystemExit, match="marked absent"): R.run(tmp_path)
    (tmp_path / f"{red['id']}_scan.jpg").unlink(); _, out = R.run(tmp_path); saved = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))["metrics"]; m = saved["all"]
    assert all(r["truth"] is None for r in out if r["card"] == red["id"]) and saved["by family"]["unlisted"] == R.metrics([r for r in out if r["card"] == red["id"]])
    assert m["exact_wrong"] == m["probable_wrong"] == 0 and m["unknown"] == m["unknown_held_back"] == 4 and m["known"] == 3 == m["exact_right"] + m["probable_right"] + m["held_back"] and m["ranked_first"] == 3
    assert m["median_seconds"] > 0
    (tmp_path / f"{green['id']}_photo1.jpg").write_bytes((tmp_path / f"{green['id']}_scan.jpg").read_bytes())
    with pytest.raises(SystemExit, match="same file as"): R.run(tmp_path)


def test_a_wrong_claim_is_counted_by_how_sure_it_was():
    row = lambda truth, level, result, rank=0: dict(truth=truth, level=level, result=result, rank=rank, seconds=1.0)
    m = R.metrics([row("a", "exact", "wrong", 2), row("a", "probable", "right", 1), row(None, "probable", "wrong"), row("a", "insufficient", "held back", 4)])
    assert (m["exact_wrong"], m["probable_wrong"], m["probable_right"], m["held_back"], m["ranked_first"], m["ranked_top_3"], m["unknown_held_back"]) == (1, 1, 1, 1, 1, 2, 0)
