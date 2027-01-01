"""Suggestions for the Scan page on this computer: catalogue pictures that look like the photo.

It compares a photo with every private picture, the display pictures included. That is allowed for suggestions only. Nothing
here reaches engine.py, so a display picture can never raise a verdict. The answer names entries whose drawing lines up, and the
person picks. Several entries can share one picture, and a back, stamp or foil is never looked at.
"""
from __future__ import annotations
import hashlib, os, sys, threading, uuid, zipfile
from concurrent.futures import ThreadPoolExecutor
import cv2, numpy as np
from . import files, library
from .vision import decode

SIDE, KEPT, PHOTO, ASKED = 400, 100, 640, 400      # longest side of a picture, its points kept; longest side of the photo, its points looked up
SHORTLIST, LEAST, SHARE = 12, 18, .5               # pictures lined up with the photo; points that must agree, and how near to the best a second one must come
BLOCK, SAVE = 200_000, 8000                        # OpenCV takes at most 262,144 points at a time; pictures between two saves


def _gray(data: bytes, side):
    im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE) if isinstance(data, bytes) else cv2.cvtColor(data, cv2.COLOR_BGR2GRAY)
    if im is None: raise ValueError("unreadable picture")
    s = side / max(im.shape); return cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im


def _points(im, most, sizes=6):
    d = cv2.ORB_create(most, 1.3, sizes, 15, 0, 2, 0, 31, 10).detectAndCompute(im, None)[1]
    return np.zeros((0, 32), np.uint8) if d is None else d[:most]


class Looks:
    def __init__(self, display, refs):
        """display: DisplayImages. refs: the Library of sticker pictures."""
        self._ids, self._read = {}, {}
        for iid, path in display.paths.items(): self._ids.setdefault(path.name, []).append(iid); self._read[path.name] = path.read_bytes
        for iid, folder, name, z in refs.rows:
            key = f"{folder.name}|{z}|{name}"
            if iid not in self._ids.setdefault(key, []): self._ids[key].append(iid)
            self._read[key] = lambda iid=iid: refs.raw(iid)
        self.names = sorted(self._ids); self.where = hashlib.sha256(str(refs.dir.resolve()).encode()).hexdigest()[:12]
        self.done, self.ready, self._lock, self._thread = 0, False, threading.Lock(), None

    def state(self) -> dict:
        """Asked by the page while it waits. The first time starts the work, which takes some minutes once and seconds afterwards."""
        with self._lock:
            if not self.ready and self.names and not (self._thread and self._thread.is_alive()): self._thread = threading.Thread(target=self.prepare, daemon=True); self._thread.start()
        return dict(ready=self.ready, done=self.done, of=len(self.names))

    # ---- the points of every picture, kept on this computer -----------------------------------------------
    def prepare(self):
        try: cache = library._cache() / f"looks-{self.where}.npz"
        except OSError as e: cache = self._unkept(e)
        have = self._kept(cache) if cache else {}; todo = [n for n in self.names if n not in have]; self.done = len(self.names) - len(todo); none = np.zeros((0, 32), np.uint8)
        with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 2))) as pool:
            for at in range(0, len(todo), SAVE):
                for name, d in zip(todo[at:at + SAVE], pool.map(self._one, todo[at:at + SAVE])):
                    self.done += 1
                    if d is not None: have[name] = d            # one that couldn't be read, perhaps still being copied, is tried again next time
                if cache and have: cache = self._keep(cache, have)
        self._own = np.repeat(np.arange(len(self.names), dtype=np.int32), [len(have.get(n, none)) for n in self.names]); des = np.concatenate([none] + [have[n] for n in self.names if n in have])
        self._des = [des[i:i + BLOCK] for i in range(0, len(des), BLOCK)]; self.ready = True
        return self

    def _one(self, name):
        try: return _points(_gray(self._read[name](), SIDE), KEPT, 5)
        except (ValueError, KeyError, OSError, zipfile.BadZipFile, cv2.error): return None       # one bad picture must not stop the rest

    def _kept(self, cache) -> dict:
        """Pictures that left the list stay in, so a list caught half written costs nothing."""
        try:
            with np.load(cache) as z: names, sizes, des = z["names"].tolist(), z["sizes"], z["des"]
        except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile): return {}
        if des.dtype != np.uint8 or des.ndim != 2 or des.shape[1] != 32 or len(names) != len(sizes) or sizes.sum() != len(des): return {}
        return {n: d for n, d in zip(names, np.split(des, np.cumsum(sizes)[:-1]))} if names else {}

    def _keep(self, cache, have):
        tmp = cache.with_name(f"{cache.stem}.{uuid.uuid4().hex[:8]}.tmp.npz")
        try: np.savez(tmp, names=np.array(list(have)), sizes=np.array([len(d) for d in have.values()]), des=np.concatenate(list(have.values()))); files.swap(tmp, cache); return cache
        except OSError as e: return self._unkept(e)
        finally:
            try: tmp.unlink(missing_ok=True)
            except OSError: pass

    @staticmethod
    def _unkept(e): print("What was learned from your pictures could not be kept, so the next start reads them again. Scanning still works.", e, file=sys.stderr)

    # ---- comparing -----------------------------------------------------------------------------------------
    def find(self, photo: bytes) -> list[dict]:
        """Entries whose picture lines up with the photo, best first: [{id, points}]."""
        if not self.ready or not self._des: return []
        im = _gray(decode(photo), PHOTO); asked = _points(im, ASKED)
        if len(asked) < 8: return []
        bf = cv2.BFMatcher(cv2.NORM_HAMMING); bf.add(self._des); votes = np.zeros(len(self.names))
        for m in bf.knnMatch(asked, k=5):       # a point votes for each picture that has it, less when many do
            near = {int(self._own[x.imgIdx * BLOCK + x.trainIdx]) for x in m if x.distance < 70 and x.distance <= m[0].distance + 6}
            for o in near: votes[o] += 1 / len(near)
        kp, des = cv2.SIFT_create(900, contrastThreshold=.015).detectAndCompute(im, None)
        if des is None or len(kp) < 8: return []
        at = np.float32([k.pt for k in kp]); hits = [(n, self.names[i]) for i in np.argsort(-votes)[:SHORTLIST] if votes[i] > 0 and (n := self._lines_up(at, des, im.shape, self.names[i]))]
        best, out = max(hits, default=(0,))[0], {}
        for n, name in sorted(hits, key=lambda h: -h[0]):
            if n >= SHARE * best:
                for iid in self._ids[name]: out.setdefault(iid, n)
        return [dict(id=i, points=n) for i, n in out.items()]

    def _lines_up(self, at, des, shape, name) -> int:
        """How many points of the picture lie in the photo as they would on one flat item, or 0 when it isn't that picture."""
        try: ref = _gray(self._read[name](), SIDE)
        except (ValueError, KeyError, OSError, zipfile.BadZipFile, cv2.error): return 0
        k, d = cv2.SIFT_create(500, contrastThreshold=.015).detectAndCompute(ref, None)
        if d is None or len(k) < 8: return 0
        good = [x[0] for x in cv2.BFMatcher().knnMatch(d, des, k=2) if len(x) == 2 and x[0].distance < .78 * x[1].distance]
        if len(good) < LEAST: return 0
        src, dst = np.float32([k[g.queryIdx].pt for g in good]), at[[g.trainIdx for g in good]]; M, ok = cv2.findHomography(src, dst, cv2.USAC_MAGSAC, 4.)
        if M is None: return 0
        on = ok.ravel().astype(bool); n = len({tuple(q) for q in np.round(dst[on]).astype(int)}); h, w = ref.shape
        q = cv2.perspectiveTransform(np.float32([[[0, 0], [w, 0], [w, h], [0, h]]]), M)[0]
        return n if n >= LEAST and n >= .4 * len(good) and cv2.isContourConvex(q) and cv2.contourArea(q, oriented=True) > .01 * shape[0] * shape[1] else 0
