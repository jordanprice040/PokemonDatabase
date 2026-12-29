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
