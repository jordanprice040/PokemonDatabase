"""The shareable demo page holds a sample of the catalogue, so it can't outgrow the 16 MB a shared page may have."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "web")]
import build_demo as B
from finder.browse import rows
from finder.merged import load
from finder.schema import load_all


def test_the_sample_is_whole_sets_from_every_line():
    items = load_all(ROOT / "data"); full = rows(items) | dict(merged=load(ROOT / "data", {c.id for c in items})); keep = {items[0].id, items[-1].id}; got = B.sample(full, items, keep)
    ids = {r[0] for r in got["items"]}; assert keep <= ids and len(ids) == len(got["items"]) < 25000 and got["lines"] == full["lines"] and set(got["merged"].values()) <= ids
    size = {s["name"]: s["count"] for s in full["sets"]}; assert all(s["count"] == size[s["name"]] for s in got["sets"])


def test_the_page_has_room_to_grow(): assert (ROOT / "web/demo.html").stat().st_size < 12_000_000
