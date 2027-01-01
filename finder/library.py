"""Real reference pictures the owner keeps privately, for recognising thousands of small stickers.

Folder: private/reference-images/<any name>/index.csv with the columns entry_id, file, zip (zip may be empty for loose files).
It is never published. The pictures are maker's artwork, not scans of a printed copy, so a match says which design it is and is
capped at "probable": nothing here can check print, foil, back or condition.
"""
from __future__ import annotations
import csv, hashlib, io, os, sys, threading, uuid, zipfile
from pathlib import Path
import cv2, numpy as np
from . import files

SIDE, COARSE, FINE = 400, 150, 900      # longest side of a reference, points kept in the index, points used to confirm
SHORTLIST, MIN_POINTS = 25, 18
SAME_ART = .4                           # another picture explaining this share of the points shows the same artwork


def _line(x, y, at):
    """Brightness and contrast that turn x into y, applied to `at`. A flat patch has no contrast to measure, so it only shifts."""
    mx, my = x.mean(), y.mean(); dx = x - mx; v = float(np.mean(dx * dx)); return my + (float(np.mean(dx * (y - my))) / v if v > 4 else 1.) * (at - mx)


def _cache() -> Path:
    """Outside the project folder, which may be synced to a cloud drive."""
    d = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "exact-card-finder"; d.mkdir(parents=True, exist_ok=True); return d


def _gray(im): return cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)


UNLIKE, WEAK = .06, 30        # above this share of the sticker looking different, the picture is the same drawing on another sticker, or glare hides too much. Half that with fewer than WEAK matching points


class Library:
    def __init__(self, folder: Path, known: set[str], moved: dict | None = None):
        self.rows = []; self._flann = None; self._lock = threading.Lock(); self.skip = set(); self._zips = {}; self.dir = folder
        late = []
        for f in sorted(folder.glob("*/index.csv")):
            for r in csv.DictReader(io.StringIO(f.read_text(encoding="utf-8-sig"))):
                if r.get("entry_id") in known: self.rows.append((r["entry_id"], f.parent, r["file"], r.get("zip") or ""))
                elif r.get("entry_id") in (moved or {}): late.append((moved[r["entry_id"]], f.parent, r["file"], r.get("zip") or ""))
        for r in late:          # the picture of an entry that was merged into another, unless that one has its own
            if r[0] not in {x[0] for x in self.rows}: self.rows.append(r)
        self.at = {r[0]: r for r in self.rows}

    def __contains__(self, iid): return iid in self.at
    def __len__(self): return len(self.rows)

    def raw(self, iid) -> bytes:
        _, d, name, z = self.at[iid]
        if not z:
            p = (d / name).resolve()
            if d.resolve() not in p.parents: raise ValueError("A reference picture is outside its folder.")
            return p.read_bytes()
        if (d, z) not in self._zips: self._zips[d, z] = zipfile.ZipFile(d / Path(z).name).read
        return self._zips[d, z](name)

    def picture(self, iid):
        im = cv2.imdecode(np.frombuffer(self.raw(iid), np.uint8), cv2.IMREAD_COLOR)
        if im is None: raise ValueError("unreadable picture")
        s = SIDE / max(im.shape[:2]); return cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im

    # ---- index -------------------------------------------------------------------
    def _load(self):
        """The points of every picture. Worked out once (a few minutes for thousands), then kept on this computer."""
        key = hashlib.sha256(repr([(r[0], r[2], r[3]) for r in self.rows] + [SIDE, COARSE]).encode()).hexdigest()[:16]
        try: cache = _cache() / f"points-{key}.npz"
        except OSError as e: cache = self._no_cache(e)
        if cache and (had := self._cached(cache)): return had
        des, own, sift = [], [], cv2.SIFT_create(nfeatures=COARSE, contrastThreshold=.02)
        for i, r in enumerate(self.rows):
            try: d = sift.detectAndCompute(_gray(self.picture(r[0])), None)[1]
            except (ValueError, KeyError, OSError, zipfile.BadZipFile, cv2.error): continue       # one bad picture must not stop the rest
            if d is not None: des.append(d[:COARSE].astype(np.uint8)); own.append(np.full(len(des[-1]), i, np.int32))
        des, own = (np.concatenate(des), np.concatenate(own)) if des else (np.zeros((0, 128), np.uint8), np.zeros(0, np.int32))
        if cache: self._keep(cache, des, own)
        return des, own

    def _cached(self, cache):
        """The points kept earlier, or None when there are none or the file is damaged. They are then worked out again."""
        try:
            with np.load(cache) as z: des, own = z["des"], z["own"]
        except FileNotFoundError: return None
        except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile): return None
        return (des, own) if des.dtype == np.uint8 and des.ndim == 2 and des.shape[1] == 128 and own.shape == (len(des),) and (not len(own) or 0 <= own.min() and own.max() < len(self.rows)) else None

    def _keep(self, cache, des, own):
        """Each writer has a temporary file of its own. When nothing can be kept, matching goes on from memory and only the next start is slower."""
        tmp = cache.with_name(f"{cache.stem}.{uuid.uuid4().hex[:8]}.tmp.npz")
        try: np.savez(tmp, des=des, own=own); files.swap(tmp, cache)
        except OSError as e: self._no_cache(e)
        finally:
            try: tmp.unlink(missing_ok=True)
            except OSError: pass

    @staticmethod
    def _no_cache(e): print("The points of your reference pictures could not be kept, so the next start works them out again. Matching still works.", e, file=sys.stderr)

    def prepare(self):
        with self._lock:
            if self._flann is not None or not self.rows: return self
            des, self._own = self._load(); self._des = des.astype(np.float32)
            self._flann = cv2.flann_Index(self._des, dict(algorithm=1, trees=4)) if len(des) >= 8 else False
        return self

    # ---- matching ----------------------------------------------------------------
    def find(self, photo) -> list[dict]:
        """Pictures that line up with this photo, best first. `beats` names the same-art pictures the photo clearly tells apart from this one."""
        if not self.rows or photo.des is None or len(photo.kp) < 8: return []
        self.prepare()
        if self._flann is False: return []
        idx, dist = self._flann.knnSearch(photo.des, 6, params=dict(checks=64)); votes = np.zeros(len(self.rows))
        for j, d in zip(idx, dist):         # a point votes for each picture that has it, less when many do
            near = {int(self._own[a]) for a, b in zip(j, d) if b <= 1.35 * d[0] + 1 and b < 90_000}
            for o in near: votes[o] += 1 / len(near)
        hits = [h for i in np.argsort(-votes)[:SHORTLIST] if votes[i] >= 3 and self.rows[i][0] not in self.skip and (h := self._confirm(photo, self.rows[i][0]))]
        if not hits: return []
        hits.sort(key=lambda h: -h["points"]); hits = [h for h in hits if h["points"] >= SAME_ART * hits[0]["points"]]
        for h in hits: h["beats"] = set()
        for a in hits:
            for b in hits:
                if a is not b and self._closer(a, b): a["beats"].add(b["id"])
        return sorted(hits, key=lambda h: (-len(h["beats"]), -h["points"]))

    def _confirm(self, p, iid):
        ref = self.picture(iid); k, d = cv2.SIFT_create(nfeatures=FINE, contrastThreshold=.015).detectAndCompute(_gray(ref), None)
        if d is None or len(k) < 8: return None
        good = [x[0] for x in cv2.BFMatcher().knnMatch(d, p.des, k=2) if len(x) == 2 and x[0].distance < .78 * x[1].distance]
        if len(good) < MIN_POINTS: return None
        src, dst = p.kp[[g.trainIdx for g in good]], np.float32([k[g.queryIdx].pt for g in good])
        M, ok = cv2.findHomography(src, dst, cv2.USAC_MAGSAC, 3., maxIters=4000, confidence=.999)
        if M is None or abs(np.linalg.det(M)) < 1e-12: return None
        on = ok.ravel().astype(bool); n = len({tuple(q) for q in np.round(src[on]).astype(int)}); h, w = ref.shape[:2]
        q = cv2.perspectiveTransform(np.float32([[[0, 0], [w, 0], [w, h], [0, h]]]), np.linalg.inv(M))[0]; area = cv2.contourArea(q)
        if n < MIN_POINTS or n < .25 * len(good) or not cv2.isContourConvex(q) or area < 2500 or cv2.contourArea(q, oriented=True) < 0: return None
        spread = cv2.contourArea(cv2.convexHull(dst[on])) / (w * h)
        if spread < .08: return None                                   # one shared logo is not the whole sticker
        fit = self._fit(p, M, ref); return dict(id=iid, points=n, M=M, ref=ref, spread=round(float(spread), 2), fit=fit[:3], off=(off := round(self._off(*fit), 3)), unlike=off > (UNLIKE if n >= WEAK else UNLIKE / 2))

    @staticmethod
    def _fit(p, M, ref):
        """The photo flattened onto the reference, what is in view, and how blurred the reference must be to look like it."""
        h, w = ref.shape[:2]; flat = cv2.warpPerspective(p.img, M, (w, h)).astype(np.float32)
        seen = cv2.erode(cv2.warpPerspective(np.full(p.img.shape[:2], 255, np.uint8), M, (w, h), flags=cv2.INTER_NEAREST), np.ones((9, 9))) > 0; best = None
        if seen.sum() < 2000: return flat, seen, 9., flat
        for s in (.6, 1.2, 2., 3.2, 5.):
            A = cv2.GaussianBlur(ref, (0, 0), s).astype(np.float32)
            lit = np.stack([_line(A[..., c][seen], flat[..., c][seen], A[..., c]) for c in range(3)], -1); e = np.abs(lit - flat)[seen].mean()
            if best is None or e < best[0]: best = (e, s, lit)
        return flat, seen, best[1], best[2]

    @staticmethod
    def _off(flat, seen, _, lit) -> float:
        """Share of the sticker that looks unlike the picture. Makers reuse one drawing on new backgrounds, and matching points alone don't notice."""
        return 1. if seen.sum() < 2000 else float((cv2.erode(np.abs(flat - lit).max(2), np.ones((3, 3)))[seen] > 45).mean())

    @staticmethod
    def _closer(a, b) -> bool:
        """True when, where the two pictures differ, the photo clearly looks like a."""
        h, w = a["ref"].shape[:2]; flat, seen, blur = a["fit"]
        M = a["M"] @ np.linalg.inv(b["M"]); other = cv2.warpPerspective(b["ref"], M, (w, h)); hb, wb = b["ref"].shape[:2]
        seen = seen & (cv2.erode(cv2.warpPerspective(np.full((hb, wb), 255, np.uint8), M, (w, h), flags=cv2.INTER_NEAREST), np.ones((9, 9))) > 0)
        A, B = (cv2.GaussianBlur(x, (0, 0), blur).astype(np.float32) for x in (a["ref"], other)); gap = np.abs(A - B).max(2)
        gap = cv2.erode(gap, np.ones((3, 3))); act = seen & (gap > 25); same = seen & (np.abs(A - B).max(2) < 10)       # the erosion drops thin edges left by a small slip
        if act.sum() < 80 or same.sum() < 2000: return False
        lit = np.stack([_line(A[..., c][same], flat[..., c][same], x[..., c]) for x in (A, B) for c in range(3)], -1)
        ea, eb = np.abs(flat - lit[..., :3])[act].mean(), np.abs(flat - lit[..., 3:])[act].mean()
        return bool(ea < .6 * eb)
