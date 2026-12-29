import json, re, shutil, subprocess, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from finder.browse import DETAILS, KINDS, LINES, details, rows
from finder.schema import load_all

G = json.loads((ROOT / "data/guides.json").read_text(encoding="utf-8")); ITEMS = load_all(ROOT / "data"); R = rows(ITEMS)


def texts():
    for name, l in G["lines"].items():
        for part in ("history", "tips"): yield from ((f"{name} {part}", t) for t in l[part])


def test_every_history_and_tip_names_a_source_that_was_read():
    for where, t in texts(): assert t["by"] and t["text"], where
    used = {k for _, t in texts() for k in t["by"]} | {k for l in G["lines"].values() for a in l.get("ask", {}).values() for k in a.get("by", [])}
    assert used == set(G["sources"]); assert all(u.startswith("https://") and "elitefourum" not in u and "hiddentemple" not in u for k, (_, u) in G["sources"].items() if k != "owner") and G["sources"]["owner"][1] is None          # "owner": read from a real item, as in the catalogue
    assert not [w for w, t in texts() if all("bulbagarden" in (G["sources"][k][1] or "") for k in t["by"])]          # its licence bars commercial use, see Collectible.bulbapedia()


def test_the_guide_only_speaks_of_lines_and_values_the_catalogue_has():
    assert set(G["lines"]) <= {n for n, _ in LINES.values()}; seen = {}
    for i in R["items"]:
        for k, v in R["details"][i[11]].items(): seen.setdefault((R["lines"][i[6]], k), set()).add(v)
    for name, l in G["lines"].items():
        for f, a in l.get("ask", {}).items():
            assert f in G["ask"] and a["q"].endswith("?"), (name, f)
            if f in DETAILS: assert set(a.get("labels", {})) <= seen[name, f], (name, f)
    assert {f for _, f in seen} - {"number"} == set(DETAILS)


def test_details_keep_unknown_apart_from_none():
    by = {c.id: c for c in ITEMS}; assert details(by["topsun-pikachu-nonum"])["number"] == "none" and "number" not in details(by["topsun-pikachu-green"])
    assert "finish" not in details(by["carddass96-pikachu-red"])          # not recorded, so the guide mustn't treat it as plain


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_a_truthful_answer_never_loses_the_item(tmp_path):
    (tmp_path / "rows.json").write_text(json.dumps(R, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["node", str(ROOT / "tests/guide_test.js"), str(tmp_path / "rows.json")], capture_output=True, text=True, encoding="utf-8"); assert r.returncode == 0, r.stderr
    print(r.stdout); assert json.loads(r.stdout)["tried"] > 800
