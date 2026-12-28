"""Line a photo up with a reference card, then compare them region by region.

SIFT finds matching points, a homography flattens the photo onto the reference, and every
later question ("is there a rarity symbol?") is asked of a known patch of card. Patches that
are cropped, too blurred or blown out return no answer instead of a guess.
"""
from __future__ import annotations
import io, re
from dataclasses import dataclass
import cv2, numpy as np
from PIL import Image, ImageOps
try:        # iPhones save HEIC by default
    from pillow_heif import register_heif_opener; register_heif_opener()
except ImportError: pass
from .layouts import RIM, boxes, regions

W, H = 590, 860
MIN_ART_INLIERS = 12
_sift = cv2.SIFT_create(nfeatures=2500, contrastThreshold=.02)
_ocr = None


def decode(data: bytes) -> np.ndarray:
    try: im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    except Exception as e: raise ValueError("One of the photos could not be opened. Save it as JPEG or PNG and try again.") from e
    im.thumbnail((1400, 1400))
    return np.asarray(im)[..., ::-1].copy()


@dataclass
class Ref:
    img: np.ndarray
    kp: np.ndarray
    des: np.ndarray
    in_art: np.ndarray


def make_ref(path, layout, face) -> Ref:
    img = cv2.resize(cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR), (W, H), interpolation=cv2.INTER_AREA)
    k, d = _sift.detectAndCompute(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), None)
    pts = np.float32([x.pt for x in k])
    l, t, r, b = boxes(regions(layout, face)["art" if face == "front" else "back"], W, H)[0]
    return Ref(img, pts, d, (pts[:, 0] > l) & (pts[:, 0] < r) & (pts[:, 1] > t) & (pts[:, 1] < b))


class Photo:
    def __init__(self, data: bytes, features=2500):
        self.img = decode(data); sift = _sift if features == 2500 else cv2.SIFT_create(nfeatures=features, contrastThreshold=.012)
        k, d = sift.detectAndCompute(cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY), None)
        self.kp, self.des = np.float32([x.pt for x in k]).reshape(-1, 2), d


@dataclass
class Registration:
    inliers: int            # matching points inside the artwork (or anywhere on a back)
    M: np.ndarray           # photo -> reference
    flat: np.ndarray        # photo flattened to the reference frame, float32
    seen: np.ndarray        # bool: this part of the card is in the photo and not washed out
    zoom: float             # photo pixels per reference pixel


def register(p: Photo, ref: Ref, ratio=.75) -> Registration | None:
    if p.des is None or len(p.kp) < 8:
        return None
    m = cv2.BFMatcher().knnMatch(ref.des, p.des, k=2)
    good = [a for a, b in (x for x in m if len(x) == 2) if a.distance < ratio * b.distance]
    if len(good) < 8:
        return None
    src = p.kp[[g.trainIdx for g in good]]; ri = np.array([g.queryIdx for g in good]); dst = ref.kp[ri]
    M, ok = cv2.findHomography(src, dst, cv2.USAC_MAGSAC, 4.0, maxIters=5000, confidence=.999)
    if M is None:
        return None
    ok = ok.ravel().astype(bool); inl = ok & ref.in_art[ri]
    n = len({tuple(q) for q in np.round(src[inl]).astype(int)})     # distinct points only
    if n < MIN_ART_INLIERS:
        return None
    try:
        q = cv2.perspectiveTransform(np.float32([[[0, 0], [W, 0], [W, H], [0, H]]]), np.linalg.inv(M))[0]
    except np.linalg.LinAlgError:
        return None
    area = cv2.contourArea(q)
    if not cv2.isContourConvex(q.astype(np.float32)) or area < 8000 or cv2.contourArea(q, oriented=True) < 0:
        return None
    return _flatten(p, M, n, area)


def _flatten(p, M, n, area):
    h, w = p.img.shape[:2]
    flat = cv2.warpPerspective(p.img, M, (W, H), flags=cv2.INTER_LINEAR).astype(np.float32)
    seen = cv2.warpPerspective(np.full((h, w), 255, np.uint8), M, (W, H), flags=cv2.INTER_NEAREST) > 0
    return Registration(n, M, flat, cv2.erode(seen.astype(np.uint8), np.ones((5, 5))) > 0, float(np.sqrt(area / (W * H))))


def refine(p: Photo, reg: Registration, ref: Ref) -> Registration:
    """Artwork points can sit in one half of the card, which lets the other half drift. Slide the whole card into place."""
    g = lambda a: cv2.GaussianBlur(cv2.resize(cv2.cvtColor(a.clip(0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY), (W // 2, H // 2), interpolation=cv2.INTER_AREA), (0, 0), 1.5)
    m = cv2.resize(reg.seen.astype(np.uint8), (W // 2, H // 2), interpolation=cv2.INTER_NEAREST) * 255
    try:
        cc, K = cv2.findTransformECC(g(ref.img), g(reg.flat), np.eye(3, dtype=np.float32), cv2.MOTION_HOMOGRAPHY, (3, 40, 1e-5), m, 1)
    except cv2.error:
        return reg
    S = np.diag([2., 2., 1.]); K = S @ K @ np.linalg.inv(S)
    q = cv2.perspectiveTransform(np.float32([[[0, 0], [W, 0], [W, H], [0, H]]]), K)[0]
    if np.abs(q - np.float32([[0, 0], [W, 0], [W, H], [0, H]])).max() > 45: return reg
    return _flatten(p, np.linalg.inv(K) @ reg.M, reg.inliers, reg.zoom ** 2 * W * H)


def hide_glare(reg: Registration, refs: list[Ref], blur: float):
    """Where ink that every version shares looks washed out, stop trusting blank-looking patches nearby."""
    R = [cv2.GaussianBlur(r.img, (0, 0), max(blur, .4)).astype(np.float32) for r in refs]
    dark = np.max([r.max(2) for r in R], 0) < 120; dark &= reg.seen
    if dark.sum() < 300: return
    haze = np.where(dark, reg.flat.min(2) - R[0].min(2), 0).astype(np.float32); w = dark.astype(np.float32)
    k = lambda a: cv2.GaussianBlur(a, (0, 0), 22)
    reg.seen &= ~(k(haze) / (k(w) + 1e-4) > 55)


def _light(q, ref, use):
    """Fit the photo's light where `use` is true: per channel, ref*(a+bx+cy)+d. Returns a function that relights any reference."""
    use = use & (q.max(2) < 250)        # a clipped channel says nothing about the light
    yy, xx = np.nonzero(use); k = max(1, len(yy) // 6000); yy, xx = yy[::k], xx[::k]
    gy, gx = np.mgrid[0:H, 0:W].astype(np.float32); gx, gy = gx / W - .5, gy / H - .5
    cos = []
    for c in range(3):
        r, t = ref[yy, xx, c], q[yy, xx, c]; A = np.stack([r, r * gx[yy, xx], r * gy[yy, xx], np.full_like(r, 40)], 1); w = np.ones_like(r)
        for _ in range(4):       # down-weight pixels the model cannot explain
            co = np.linalg.lstsq(A * w[:, None], t * w, rcond=None)[0]; e = np.abs(A @ co - t); w = np.sqrt(1 / (1 + (e / 12) ** 2))
        cos.append(co)
    return lambda im: np.stack([im[..., c] * (co[0] + co[1] * gx + co[2] * gy) + 40 * co[3] for c, co in enumerate(cos)], -1).clip(0, 255).astype(np.float32)


def blur_of(reg: Registration, ref: Ref) -> float:
    """How much the reference must be blurred to look like this photo."""
    best, bs = 1e9, 0.
    g = lambda a: cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
    q, r = g(reg.flat), g(ref.img); m = reg.seen
    if m.sum() < 5000: return 9.
    for s in (.4, .8, 1.2, 1.7, 2.3, 3, 4, 5.5, 7.5):
        b = cv2.GaussianBlur(r, (0, 0), s)[m]; co = np.polyfit(b, q[m], 1); e = np.mean(np.abs(np.polyval(co, b) - q[m]))
        if e < best: best, bs = e, s
    return bs


def _px(spec):
    m = np.zeros((H, W), bool)
    for l, t, r, b in boxes(spec, W, H): m[t:b, l:r] = True
    return m


def compare(reg: Registration, a: Ref, b: Ref, layout: str, face: str, blur: float, skip=()) -> dict[str, dict]:
    """Which of two references does the photo look like, in each region where they differ?

    Returns region -> {vote: 'a'|'b'|'neither'|'unclear'|'not_visible', t}. t is 0 at a, 1 at b.
    """
    A, B = (cv2.GaussianBlur(x.img, (0, 0), max(blur, .4)).astype(np.float32) for x in (a, b))
    diff = np.abs(A - B).max(2); same = (diff < 6) & reg.seen
    lit = (same & (reg.flat.max(2) < 250)).sum() > 4000
    LA, LB = A, B
    if lit:      # the light is fitted only where the two references agree, so it cannot hide the difference
        relight = _light(reg.flat, A, same); LA, LB = relight(A), relight(B)
    noise = float(np.median(np.abs(reg.flat - LA)[same])) if lit else 12.
    out = {}
    for name, spec in regions(layout, face).items():
        if name in skip: continue
        px = _px(spec); sharp = np.abs(a.img.astype(np.float32) - b.img).max(2)[px]
        if (sharp > 40).sum() < 60: continue                     # the references agree here
        if reg.seen[px].mean() < (.45 if spec == "rim" else .8):
            out[name] = dict(vote="not_visible"); continue
        act = px & reg.seen & (diff > 18)
        if act.sum() < 40 or diff[act].mean() < 14 + 2.5 * noise:
            out[name] = dict(vote="unclear", why="too blurred or low contrast"); continue
        best = None
        for dy in range(-3, 4, 1 if name != "back" else 3):       # small slips in alignment
            for dx in range(-3, 4, 1 if name != "back" else 3):
                M = np.float32([[1, 0, dx], [0, 1, dy]]); q = cv2.warpAffine(reg.flat, M, (W, H))[act]
                da, db = q - LA[act], q - LB[act]; ea, eb = np.abs(da).mean(), np.abs(db).mean()
                if best is None or min(ea, eb) < best[0]:
                    v = LB[act] - LA[act]; best = (min(ea, eb), ea, eb, float((da * v).sum() / (v * v).sum()), np.abs(v).mean(), np.abs((da if ea < eb else db).mean(0)).max())
        _, ea, eb, t, dn, off = best
        vote = "a" if t < .33 and ea < .6 * dn else "b" if t > .67 and eb < .6 * dn else "neither" if min(ea, eb) > .75 * dn else "unclear"
        # a border or back is a flat colour: being nearer to green than red does not make blue green
        if name in ("border", "back") and lit and off > 40: vote = "neither"
        out[name] = dict(vote=vote, t=round(t, 2), off=round(float(off)))
    return out


def unexplained(reg: Registration, ref: Ref, layout: str, blur: float, skip=()) -> list[str]:
    """Patches of the front that the reference does not account for: an unlisted stamp, a thumb, damage."""
    A = cv2.GaussianBlur(ref.img, (0, 0), max(blur, .4)).astype(np.float32)
    if (reg.seen & (reg.flat.max(2) < 250)).sum() < 4000: return []
    d = reg.flat - _light(reg.flat, A, reg.seen)(A); e = np.abs(d).max(2); e[~reg.seen] = 0
    e[(d.min(2) > 12) & (reg.flat.max(2) > 200)] = 0     # a white haze over everything is glare, not print
    for s in skip: e[_px(regions(layout, "front")[s])] = 0
    k = int(RIM * W * .5); e[:k] = e[-k:] = 0; e[:, :k] = e[:, -k:] = 0
    bad = (cv2.blur(e, (15, 15)) > 38).astype(np.uint8)
    n, _, st, ce = cv2.connectedComponentsWithStats(bad)
    out = []
    for i in range(1, n):
        if st[i][4] > .004 * W * H:
            x, y = ce[i]; out.append(f"{'upper' if y < H / 3 else 'lower' if y > 2 * H / 3 else 'middle'} {'left' if x < W / 3 else 'right' if x > 2 * W / 3 else 'centre'}")
    return out


def foil(reg: Registration) -> tuple[str | None, float]:
    """Square prisms put most edges along the card's axes, cracked ice spreads them over all angles."""
    l, t, r, b = int(.09 * W), int(.09 * H), int(.91 * W), int(.74 * H)
    if reg.seen[t:b, l:r].mean() < .5: return None, 0.
    g = cv2.GaussianBlur(cv2.cvtColor(reg.flat.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.2)[t:b, l:r]
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1); m = np.hypot(gx, gy); m[~reg.seen[t:b, l:r]] = 0
    keep = m > max(25., np.percentile(m, 60)); ang = np.degrees(np.arctan2(gy, gx)) % 90; on = np.minimum(ang, 90 - ang) < 8
    if keep.mean() < .05: return None, 0.
    f = float((on & keep).sum() / keep.sum())
    return ("prism square" if f > .5 else "cracked ice" if f < .36 else None), round(f, 2)


def cut_shift(p: Photo, reg: Registration) -> tuple[float | None, float | None] | None:
    """How far the print sits from where the blade should have cut, as fractions of the card. None if the edges are out of view."""
    g = .22; mx, my = int(g * W), int(g * H); T = np.float32([[1, 0, mx], [0, 1, my], [0, 0, 1]]); S = (W + 2 * mx, H + 2 * my)
    M = T @ reg.M
    lab = cv2.cvtColor(cv2.GaussianBlur(cv2.warpPerspective(p.img, M, S), (0, 0), 2), cv2.COLOR_BGR2LAB).astype(np.float32)
    seen = cv2.warpPerspective(np.full(p.img.shape[:2], 255, np.uint8), M, S, flags=cv2.INTER_NEAREST) > 0

    def edge(strip, vis, margin):
        # strip runs from outside the card inwards along axis 1
        n = int(margin * 2); strip, vis = strip[:, :n], vis[:, :n]; first = int(np.argmax(vis.mean(0) > .8))
        if vis.mean(0).max() <= .8 or first > margin * .7: return None
        bg = np.median(strip[:, first:first + 8].reshape(-1, 3), 0); d = np.median(np.linalg.norm(strip - bg, axis=2), 0)
        on = np.convolve(d > 20, np.ones(6), "valid") == 6; on[:first + 4] = False
        return None if not on.any() else (int(np.argmax(on)) - margin)
    ys, xs = slice(my + H // 5, my + 4 * H // 5), slice(mx + W // 5, mx + 4 * W // 5)
    L = edge(lab[ys], seen[ys], mx); R = edge(lab[ys, ::-1], seen[ys, ::-1], mx)
    Tt = edge(lab[:, xs].transpose(1, 0, 2), seen[:, xs].T, my); B = edge(lab[::-1, xs].transpose(1, 0, 2), seen[::-1, xs].T, my)

    def shift(a, b, size):      # the blades are a fixed distance apart, so both edges move together and either one is enough
        if a is not None and b is not None: return None if abs(a + b) > .05 * size else round((a - b) / 2 / size, 3)
        return round((a if a is not None else -b) / size, 3) if (a is not None or b is not None) else None
    dx, dy = shift(L, R, W), shift(Tt, B, H)
    return None if dx is None and dy is None else (dx, dy)


def _reader():
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    return _ocr


def read_text(img: np.ndarray) -> list[tuple[str, float]]:
    r, _ = _reader()(img)
    return [(x[1], float(x[2])) for x in r or []]


def read_number(reg: Registration, layout: str) -> tuple[str, float] | None:
    spec = regions(layout, "front").get("card_number")
    if not spec: return None
    l, t, r, b = boxes(spec, W, H)[0]
    if reg.seen[t:b, l:r].mean() < .9 or reg.zoom < .35: return None
    pad = 12; c = reg.flat[max(0, t - pad):b + pad, max(0, l - pad):r + pad].clip(0, 255).astype(np.uint8)
    c = cv2.copyMakeBorder(cv2.resize(c, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC), 40, 40, 40, 40, cv2.BORDER_REPLICATE)
    for text, conf in read_text(c):
        n = norm_number(text)
        if n: return n, conf
    return None


def norm_number(s: str | None) -> str | None:
    """'No. 006' -> '6', '004/009' -> '4/9', '43/PCG-P' -> '43/PCGP'."""
    m = re.search(r"(\d{1,3})\s*(?:/\s*(\d{1,3}|P?CG-?P))?", (s or "").upper())
    if not m: return None
    tail = m[2]
    return str(int(m[1])) + ("" if not tail else "/PCGP" if "CG" in tail else f"/{int(tail)}")


def check_regions(reg: Registration, ref: Ref, layout: str, blur: float, skip=("art", "border")) -> dict[str, dict]:
    """Does each named patch show what this one reference says it should? Works without any catalogued sibling.

    state: ok | hidden (cropped, washed out) | faint (too blurred to judge) | differs (expected print missing or changed) | extra (print where there should be none)
    """
    A = cv2.GaussianBlur(ref.img, (0, 0), max(blur, .4)).astype(np.float32); use = reg.seen & (reg.flat.max(2) < 250); out = {}
    if use.sum() < 4000: return {n: dict(state="hidden") for n in regions(layout, "front") if n not in skip}
    L = _light(reg.flat, A, use)(A).mean(2); Q = np.where(reg.seen, reg.flat.mean(2), L); noise = float(np.median(np.abs(Q - L)[use]))
    for name, spec in regions(layout, "front").items():
        if name in skip: continue
        l, t, r, b = boxes(spec, W, H)[0]; ok = reg.seen[t:b, l:r]
        if ok.mean() < .97: out[name] = dict(state="hidden"); continue
        a = L[t:b, l:r]; a0 = np.median(a); ink = np.abs(a - a0) > 14; best = None
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                q = Q[t + dy:b + dy, l + dx:r + dx]
                if q.shape != a.shape: continue
                e = np.abs(q - a).mean()
                if best is None or e < best[0]: best = (e, q)
        q = best[1]; near = cv2.dilate(ink.astype(np.uint8), np.ones((5, 5))) > 0
        d = q - a; lift = float(np.median(d[~near])) if (~near).sum() > 50 else 0.
        blob = float(np.abs(cv2.blur(np.where(near, 0, d - lift), (7, 7))).max())
        r_ = 1.
        if (np.abs(ref.img[t:b, l:r].astype(np.float32).mean(2) - np.median(ref.img[t:b, l:r].mean(2))) > 40).sum() > 60:      # print is expected here
            if ink.sum() < 40 or np.abs(a - a0)[ink].mean() < 12 + 2 * noise: out[name] = dict(state="faint"); continue
            x, y = (a - a0)[near], (q - np.median(q[~near]) if (~near).sum() > 50 else q - np.median(q))[near]
            r_ = float((x * y).sum() / (np.sqrt((x * x).sum() * (y * y).sum()) + 1e-6)); gain = float((x * y).sum() / (x * x).sum())
        else: gain = 1.
        state = "differs" if r_ < .8 or gain < .5 else "extra" if blob > 22 + 2 * noise else "hidden" if abs(lift) > 14 else "ok"
        out[name] = dict(state=state, r=round(r_, 3), blank=not ink.any())
    return out


def border_seen(reg: Registration, layout: str) -> bool: return bool(reg.seen[_px(regions(layout, "front")["border"])].mean() >= .45)


def is_blank(ref: Ref, layout: str, region: str) -> bool:
    l, t, r, b = boxes(regions(layout, "front")[region], W, H)[0]; g = ref.img[t:b, l:r].astype(np.float32).mean(2)
    return bool((np.abs(g - np.median(g)) > 40).sum() <= 60)


def outline(p: Photo, reg: Registration) -> np.ndarray:
    """The card's four corners as fractions of the photo."""
    q = cv2.perspectiveTransform(np.float32([[[0, 0], [W, 0], [W, H], [0, H]]]), np.linalg.inv(reg.M))[0]
    return q / np.float32([p.img.shape[1], p.img.shape[0]])
