"""Tests the matcher on photos of real cards. The photos stay in private/, which is never published.

python bench/real_photos.py [folder]        default folder: private/photo-test
python bench/real_photos.py --rehearse      the same steps on drawn cards, to check that everything runs

The folder holds:
- cards.csv: id, version, pair, layout, title, then any catalogue fields (card_number, back, border, marks, printing, ...).
  Two copies of the same version share a `version`. The first one's scan is the reference and the other copy only supplies photos.
  `absent` = yes, optional: an item that has no reference on purpose. It needs photos and no scan, and any claim about it is wrong.
  `family`, optional: how the results are grouped. Without it they are grouped by layout.
- <id>_scan.jpg and, if the back matters, <id>_scan_back.jpg
- <id>_photo1.jpg, <id>_photo2.jpg and so on; backs are <id>_photo_back.jpg
- layouts.json, optional: where to look on a real card of each kind, as in finder/layouts.py. Measured on the scans only.
- corners.json, optional: the four corners of a scan as fractions, for scans whose edges can't be found.

What it asks of each card: one photo at a time, all its photos together, and all its photos with its own scan taken away.
In the last one any claim is wrong, because only lookalikes are left.
A photo that is also a scan stops the run, so a card is never tested on the picture it is compared with.
The first full run is kept as results_first.json and never replaced: changes made after it have seen the answers.
"""
import csv, hashlib, json, statistics, sys, tempfile, time
from datetime import datetime
from pathlib import Path
import cv2, numpy as np
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
from finder import layouts, vision as V                              # noqa: E402
from finder.contributions import find_corners, straighten             # noqa: E402
from finder.engine import Engine                                      # noqa: E402
from finder.schema import FIELDS, Collectible, Fact                   # noqa: E402
CLAIM = ("exact", "probable"); PICTURES = {".jpg", ".jpeg", ".png", ".heic", ".webp", ".tif", ".tiff"}
PLAIN = {"border": "rim", "art": (.06, .06, .94, .94)}               # a kind of card nobody has measured: picture and border only


def pictures(d, stem): return sorted(p for p in d.iterdir() if p.suffix.lower() in PICTURES and (p.stem == stem or stem.endswith("*") and p.stem.startswith(stem[:-1])))


def read(d):
    """The cards, their straightened scans and their photos. Says everything that is missing at once."""
    rows = list(csv.DictReader((d / "cards.csv").read_text(encoding="utf-8-sig").splitlines())); bad = []
    corners = json.loads(f.read_text(encoding="utf-8")) if (f := d / "corners.json").exists() else {}
    if (f := d / "layouts.json").exists():
        for k, regs in json.loads(f.read_text(encoding="utf-8")).items(): layouts.FRONT[k] = {n: v if v == "rim" else tuple(v) for n, v in regs.items()}
    (d / "prepared").mkdir(exist_ok=True); refs, shots = {}, []
    if len({r["id"] for r in rows}) != len(rows): bad.append("cards.csv uses an id twice")
    for r in rows:
        i, ver = r["id"], r.get("version") or r["id"]; absent = (r.get("absent") or "").strip().lower() in ("yes", "true", "1")
        if r["layout"] not in layouts.FRONT: layouts.FRONT[r["layout"]] = PLAIN; print(f"note: no measured layout for {r['layout']}, so only the picture and border are compared")
        if absent and (pictures(d, f"{i}_scan") or r.get("version")): bad.append(f"{i} is marked absent, so it can't have a scan or a version")
        if not absent and ver not in refs:
            images = {}
            for face, stem in (("front", f"{i}_scan"), ("back", f"{i}_scan_back")):
                p = next(iter(pictures(d, stem)), None)
                if p is None:
                    if face == "front": bad.append(f"{stem} is missing")
                    continue
                im = V.decode(p.read_bytes(), 6000); q = corners.get(p.name) or find_corners(im)
                if q is None: bad.append(f"{p.name}: the card's edges were not found, so give its corners in corners.json"); continue
                flat = straighten(im, q)
                if min(flat.shape[:2]) < 500: bad.append(f"{p.name}: the card is only {max(flat.shape[:2])} pixels tall")
                cv2.imencode(".png", flat)[1].tofile(str(d / "prepared" / f"{ver}_{face}.png")); images[face] = f"prepared/{ver}_{face}.png"
            facts = {k: Fact(r[k].strip(), "hand_checked", "owner") for k in FIELDS if (r.get(k) or "").strip()}
            refs[ver] = Collectible(ver, r["title"], r["layout"], facts, images, r["layout"])
        ps = [p for p in pictures(d, f"{i}_photo*")]
        if not ps: bad.append(f"{i} has no photos")
        shots.append(dict(id=i, version=None if absent else ver, family=(r.get("family") or "").strip() or r["layout"], pair=r.get("pair", ""), copy=i if any(s["version"] == ver for s in shots) else "", photos=ps))
    scans = {hashlib.sha256(p.read_bytes()).digest(): p.name for p in d.iterdir() if p.suffix.lower() in PICTURES and p.stem.endswith(("_scan", "_scan_back"))}
    bad += [f"{p.name} is the same file as {scans[h]}. Take a separate photo" for s in shots for p in s["photos"] if (h := hashlib.sha256(p.read_bytes()).digest()) in scans]
    if bad: raise SystemExit("Fix these first:\n- " + "\n- ".join(bad))
    return refs, shots


def ask(eng, how, s, ps, truth):
    data = [p.read_bytes() for p in ps]; began = time.perf_counter(); r = eng.identify(data); took = time.perf_counter() - began; o = r["outcome"]
    claims = {c["id"]: c["verdict"] for c in r["candidates"] if c["verdict"] in CLAIM}
    kind = "wrong" if set(claims) - {truth} else "right" if claims else "held back"
    top = next((c for c in r["candidates"] if c["id"] == truth), None); level = "exact" if "exact" in claims.values() else "probable" if claims else "insufficient"
    return dict(card=s["id"], pair=s["pair"], family=s["family"], how=how, level=level, rank=r["candidates"].index(top) + 1 if top else 0, seconds=round(took, 2), photos=[p.name for p in ps], truth=truth, result=kind, claims=claims, says=o["text"],
                found_picture=[x["face"] for x in r["photos"]], number_read=[x["number_read"] for x in r["photos"]], points=top["strength"] if top else 0, flags=top["flags"] if top else [])


def metrics(rows):
    """The counts to judge the matcher by. `known` had its own reference on file, `unknown` had not, so for those holding back is the right answer."""
    known, un = [r for r in rows if r["truth"]], [r for r in rows if not r["truth"]]; n = lambda rs, level, kind: sum(r["level"] == level and r["result"] == kind for r in rs)
    return dict(known=len(known), exact_right=n(known, "exact", "right"), probable_right=n(known, "probable", "right"), exact_wrong=n(rows, "exact", "wrong"), probable_wrong=n(rows, "probable", "wrong"), held_back=n(known, "insufficient", "held back"),
                ranked_first=sum(r["rank"] == 1 for r in known), ranked_top_3=sum(0 < r["rank"] <= 3 for r in known), unknown=len(un), unknown_held_back=n(un, "insufficient", "held back"), median_seconds=statistics.median(r["seconds"] for r in rows) if rows else 0)


def run(d):
    refs, shots = read(d); eng = Engine(list(refs.values()), d); rows = []
    for s in shots:
        for p in s["photos"]:
            if not p.stem.endswith("_back"): rows.append(ask(eng, "one photo", s, [p], s["version"]))
        rows.append(ask(eng, "all photos", s, s["photos"], s["version"]))
    for s in shots:
        if s["version"]: rows.append(ask(Engine([c for c in refs.values() if c.id != s["version"]], d), "own scan removed", s, s["photos"], None))
    for r in rows: print(f"{r['result']:9} {r['how']:16} {r['card']:14} {r['claims'] or '-'}  {r['says'][:110]}")
    summary = {h: {k: sum(r["how"] == h and r["result"] == k for r in rows) for k in ("right", "held back", "wrong")} for h in ("one photo", "all photos", "own scan removed")}
    measured = {"all": metrics(rows), "by family": {f: metrics([r for r in rows if r["family"] == f]) for f in sorted({r["family"] for r in rows})}}
    print(json.dumps(summary, indent=1)); print(json.dumps(measured, indent=1)); print(f"{len(refs)} versions in the test. The app's full catalogue holds many more, so it will answer 'exact' less often than this.")
    out = json.dumps(dict(at=datetime.now().isoformat(timespec="seconds"), versions=len(refs), summary=summary, metrics=measured, rows=rows), ensure_ascii=False, indent=1)
    (d / "results.json").write_text(out, encoding="utf-8")
    if not (d / "results_first.json").exists(): (d / "results_first.json").write_text(out, encoding="utf-8")
    return summary, rows


def rehearse(d):
    """Drawn cards on a pale scanner lid, and drawn phone photos of them."""
    import render as R
    cat = R.items(); ids = ["topsun-charizard-blue", "topsun-charizard-green", "carddass96-pikachu-green", "carddass96-pikachu-red", "jbase-charizard-rarity", "jbase-charizard-norarity"]
    fields = ["character", "artwork", "card_number", "border", "back", "printing", "marks"]
    with open(d / "cards.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["id", "version", "pair", "layout", "title", *fields])
        for n, i in enumerate(ids): w.writerow([i, "", n // 2 + 1, cat[i]["layout"], cat[i]["title"], *(cat[i]["facts"].get(k, {}).get("value", "") for k in fields)])
        w.writerow(["second-copy", ids[2], 2, cat[ids[2]]["layout"], cat[ids[2]]["title"], *(cat[ids[2]]["facts"].get(k, {}).get("value", "") for k in fields)])
    for i in [*ids, "second-copy"]:
        sp = R.spec_of(cat[ids[2] if i == "second-copy" else i]); faces = ["front"] + ["back"] * (sp["family"] == "topsun")
        for face in faces:
            tail = "_back" if face == "back" else ""; draw = lambda s: R.back(sp, s) if face == "back" else R.front(sp, s)
            if i != "second-copy":
                im = cv2.resize(np.asarray(draw(1))[..., ::-1], None, fx=2, fy=2); bed = np.full((im.shape[0] + 500, im.shape[1] + 600, 3), 252, np.uint8)
                bed[200:200 + im.shape[0], 250:250 + im.shape[1]] = im; cv2.rectangle(bed, (249, 199), (250 + im.shape[1], 200 + im.shape[0]), (150, 150, 150), 3); cv2.imwrite(str(d / f"{i}_scan{tail}.jpg"), bed)
            for n in (1, 2) if face == "front" else ("",):
                (d / f"{i}_photo{n}{tail}.jpg").write_bytes(R.photo(draw(5), R.seed(i) % 999 + (n or 7), tilt=4 if n == 1 else 16))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--rehearse"]:
        with tempfile.TemporaryDirectory() as t: rehearse(Path(t)); run(Path(t))
    else: run(Path(a[0]) if a else ROOT / "private/photo-test")
