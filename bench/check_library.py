"""How well does the private picture library recognise its own pictures once they are tilted, blurred and tinted?

These are altered copies of the references, so the scores are a best case. Real photos will do worse.
Run: python bench/check_library.py [how many] [seed, for a different random set]
"""
import random, sys, time
from pathlib import Path
import cv2, numpy as np
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from finder.library import Library      # noqa: E402
from finder.schema import load_all      # noqa: E402
from finder.vision import Photo         # noqa: E402


def shoot(im, r):
    h, w = im.shape[:2]; S = 900; s = r.uniform(260, 560) / max(h, w); a = r.uniform(-.5, .5); R = np.float32([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    c = np.float32([[0, 0], [w, 0], [w, h], [0, h]]); j = np.float32([[r.uniform(-.06, .06) * s * max(h, w) for _ in "xy"] for _ in c])
    H = cv2.getPerspectiveTransform(c, np.float32(((c - [w / 2, h / 2]) * s + j) @ R.T + S / 2)); o = np.random.default_rng(r.randrange(9 ** 9)).integers(90, 140, (S, S, 3), np.uint8)
    m = cv2.warpPerspective(np.full((h, w), 255, np.uint8), H, (S, S)) > 0; o[m] = cv2.warpPerspective(im, H, (S, S))[m]
    o = cv2.GaussianBlur(o, (0, 0), r.uniform(.4, 2.2)).astype(np.float32) * np.float32([r.uniform(.7, 1.1) for _ in range(3)]) + r.uniform(-10, 15)
    return cv2.imencode(".jpg", o.clip(0, 255).astype(np.uint8), [1, 82])[1].tobytes()


def main(n=120, seed=1):
    items = {c.id: c for c in load_all(ROOT / "data")}; t = time.time(); L = Library(ROOT / "private/reference-images", set(items)).prepare(); print(f"{len(L)} pictures ready in {time.time() - t:.0f} s")
    r = random.Random(seed); ids = r.sample([x[0] for x in L.rows], min(n, len(L)))
    for title, held in (("the picture is in the library", False), ("the picture is taken out first, so any single answer is wrong", True)):
        got, took, off = dict(right=0, undecided_with_it=0, wrong=0, nothing=0), [], []
        for iid in ids if not held else ids[:n // 2]:
            L.skip = {iid} if held else set(); p = Photo(shoot(L.picture(iid), r)); t = time.time(); hits = L.find(p); took.append(time.time() - t)
            sole = [h for h in hits if len(h["beats"]) == len(hits) - 1]
            if sole and sole[0]["unlike"]: got["warned: may be another sticker"] = got.get("warned: may be another sticker", 0) + 1; continue
            k = "nothing" if not hits else ("right" if sole[0]["id"] == iid else "wrong") if sole else "undecided_with_it" if any(h["id"] == iid for h in hits) else "wrong" if len(hits) == 1 else "undecided_without_it"
            got[k] = got.get(k, 0) + 1
            if k == "right": off.append(sole[0]["off"])
            if k == "wrong": print("  wrong:", items[iid].title, "->", items[(sole or hits)[0]["id"]].title, (sole or hits)[0]["points"], "points,", (sole or hits)[0]["off"], "unlike")
        print(f"{title}: {got}, {np.mean(took):.1f} s each, slowest {max(took):.1f} s")
        if off: print("  share unlike the picture, right answers: middle, 90%, 97%, worst", *(round(float(np.percentile(off, q)), 3) for q in (50, 90, 97, 100)))


if __name__ == "__main__": main(*map(int, sys.argv[1:3]))
