"""Draws the test photos, writes the page's cards, and records what the current matcher answers so the browser build can be held against it.

Run from the project folder: python trials/phone-matching/prepare.py   Everything it writes is ignored by git.
"""
import json, sys
from pathlib import Path
import cv2, numpy as np
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import render as R                      # noqa: E402
from finder import vision as V          # noqa: E402
SHOWN = ["dev-01-0", "dev-08-0", "dev-16-0", "held-09-0", "held2-04-0", "held2-11-0", "held3-04-0", "held3-10-0"]      # the eight the page matches when a person runs it

cat = {k: x for k, x in R.items().items() if x["images"]}; page = HERE / "page"; raw = HERE / "raw"; raw.mkdir(exist_ok=True); refs, cards, photos = {}, [], []
group = lambda k: cat[k]["family"] + "|" + (cat[k]["facts"].get("artwork") or {}).get("value", "")
save = lambda name, im: cv2.cvtColor(im, cv2.COLOR_BGR2RGBA).tofile(raw / f"{name}.rgba")
for k, x in cat.items():
    r = refs[k] = V.make_ref(ROOT / x["images"]["front"], x["layout"], "front"); save(f"ref-{k}", r.img)
    cv2.imwrite(str(page / f"ref-{k}.jpg"), r.img, [1, 92]); cards.append(dict(id=k, art=V.regions(x["layout"], "front")["art"], group=group(k)))
for s in ("dev", "heldout", "heldout2", "heldout3"):
    for c in json.loads((ROOT / f"bench/cases_{s}.json").read_text(encoding="utf-8")):
        for i, v in enumerate(c["photos"]):
            name = f"{c['id']}-{i}"; data = R.render_view(R.items(), v); (page / f"photo-{name}.jpg").write_bytes(data); p = V.Photo(data); save(name, p.img)
            regs = {k: g for k, r in refs.items() if (g := V.register(p, r))}; e = dict(name=name, w=p.img.shape[1], h=p.img.shape[0], inliers={k: g.inliers for k, g in regs.items()})
            if regs:
                b = max(regs, key=lambda k: regs[k].inliers); g = V.refine(p, regs[b], refs[b]); e.update(best=b, group=group(b), M=g.M.ravel().tolist())
            photos.append(e)
(HERE / "native.json").write_text(json.dumps(dict(refs={c["id"]: c for c in cards}, photos=photos)))
(page / "cards.json").write_text(json.dumps(dict(refs=cards, photos=[dict(name=p["name"], group=p["group"]) for p in photos if p["name"] in SHOWN])))
print(len(photos), "photos,", sum("best" in p for p in photos), "matched by the current matcher")
