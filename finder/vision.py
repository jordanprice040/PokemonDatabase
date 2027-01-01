"""Line a photo up with a reference card, then compare them region by region.

SIFT finds matching points, a homography flattens the photo onto the reference, and every
later question ("is there a rarity symbol?") is asked of a known patch of card. Patches that
are cropped, too blurred or blown out return no answer instead of a guess.
"""
from __future__ import annotations
import io, re
from dataclasses import dataclass, field
import cv2, numpy as np
from PIL import Image, ImageOps
try:        # iPhones save HEIC by default
    from pillow_heif import register_heif_opener; register_heif_opener()
except ImportError: pass
from .layouts import RIM, boxes, regions

W, H = 590, 860
MIN_ART_INLIERS = 12
WINDOW = 11              # pixels of a flattened card at half size that are compared at a time
TINT = 36      # how far a plain part's colour may be from any light on the reference's colour. Shine on a real right card reached 30
PRINT = .005   # the smallest piece of print, as a share of the card, that tells two foil versions apart
PATTERN_POINTS, PATTERN_SHARE = 120, .65       # the best wrong picture out of 518 scored 235 points and a .56 share, and none passed both
INK = {"blue": (185, 260), "green": (90, 170)}  # hue in degrees, with a gap left between the two
_sift = cv2.SIFT_create(nfeatures=2500, contrastThreshold=.02)
_ocr = None


def decode(data: bytes, limit=1400) -> np.ndarray:
    try: im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    except Exception as e: raise ValueError("One of the photos could not be opened. Save it as JPEG or PNG and try again.") from e
    im.thumbnail((limit, limit))
    return np.asarray(im)[..., ::-1].copy()


@dataclass
class Ref:
    img: np.ndarray
    kp: np.ndarray
    des: np.ndarray
    in_art: np.ndarray
    shape: np.ndarray       # size and angle of each point
    blurred: dict = field(default_factory=dict)     # the same picture out of focus, made when a photo needs it


def make_ref(path, layout, face) -> Ref:
    return _ref(cv2.resize(cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR), (W, H), interpolation=cv2.INTER_AREA), layout, face)


def out_of_focus(ref: Ref, by: int, layout: str, face: str) -> Ref:
    if by not in ref.blurred: ref.blurred[by] = _ref(cv2.GaussianBlur(ref.img, (0, 0), by), layout, face)
    return ref.blurred[by]


def _ref(img, layout, face) -> Ref:
    k, d = _sift.detectAndCompute(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), None)
    pts = np.float32([x.pt for x in k])
    l, t, r, b = boxes(regions(layout, face)["art" if face == "front" else "back"], W, H)[0]
    return Ref(img, pts, d, (pts[:, 0] > l) & (pts[:, 0] < r) & (pts[:, 1] > t) & (pts[:, 1] < b), _shape(k))


def _shape(k): return np.float32([(x.size, x.angle) for x in k]).reshape(-1, 2)


class Photo:
    def __init__(self, data: bytes, features=2500):
        self.full = decode(data, 4200); h, w = self.full.shape[:2]; s = min(1., 1400 / max(h, w))      # full size is kept for reading tiny print
        self.img = cv2.resize(self.full, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else self.full; sift = _sift if features == 2500 else cv2.SIFT_create(nfeatures=features, contrastThreshold=.012)
        k, d = sift.detectAndCompute(cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY), None)
        self.kp, self.des = np.float32([x.pt for x in k]).reshape(-1, 2), d; self.shape = _shape(k)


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


def onto(a: Ref, b: Ref) -> np.ndarray | None:
    """Moves picture b onto picture a, for two versions of one card whose pictures were not cropped at quite the same place. None if they already agree, or don't line up well enough to say."""
    if min(len(a.kp), len(b.kp)) < 8: return None
    good = [x for x, y in (m for m in cv2.BFMatcher().knnMatch(b.des, a.des, k=2) if len(m) == 2) if x.distance < .75 * y.distance]
    if len(good) < 2 * MIN_ART_INLIERS: return None
    T, ok = cv2.findHomography(b.kp[[g.queryIdx for g in good]], a.kp[[g.trainIdx for g in good]], cv2.USAC_MAGSAC, 3.0, maxIters=5000, confidence=.999)
    if T is None or ok.sum() < 2 * MIN_ART_INLIERS: return None
    q = np.float32([[[0, 0], [W, 0], [W, H], [0, H]]]); off = np.abs(cv2.perspectiveTransform(q, T) - q).max()
    return T if 1.5 < off < 45 else None


def moved(ref: Ref, T: np.ndarray | None) -> Ref:
    """The same picture in another one's place. Its points are left out, because only its print is compared."""
    return ref if T is None else Ref(cv2.warpPerspective(ref.img, T, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), ref.kp, ref.des, ref.in_art, ref.shape)


def shifted(p: Photo, reg: Registration, T: np.ndarray | None, n: int) -> Registration:
    """The photo laid on another version's picture, where T moves this one onto that."""
    if T is None: return Registration(n, reg.M, reg.flat, reg.seen, reg.zoom)
    x = _flatten(p, T @ reg.M, n, reg.zoom ** 2 * W * H); x.seen &= cv2.warpPerspective(reg.seen.astype(np.uint8), T, (W, H), flags=cv2.INTER_NEAREST) > 0
    return x


def text_pattern(p: Photo, ref: Ref) -> tuple[int, np.ndarray] | None:
    """Is this the repeated-text back? Every letter occurs many times, so look for many points that agree on one size and angle, not on one position."""
    if p.des is None or len(p.kp) < 60: return None
    m = [x for x in cv2.BFMatcher().match(p.des, ref.des) if x.distance < 260]
    if len(m) < 60: return None
    q, r = [x.queryIdx for x in m], [x.trainIdx for x in m]
    ds = np.log2(p.shape[q, 0] / ref.shape[r, 0]); da = (p.shape[q, 1] - ref.shape[r, 1]) % 360
    H_ = np.zeros((32, 36)); i = np.floor((ds + 4) * 4).astype(int); j = (da // 10).astype(int) % 36; ok = (i >= 0) & (i < 32)
    np.add.at(H_, (i[ok], j[ok]), 1)
    S = sum(np.roll(np.roll(H_, a, 0), b, 1) for a in (0, 1) for b in (0, 1)); a, b = np.unravel_index(S.argmax(), S.shape); n = int(S.max())
    if n < PATTERN_POINTS or n < PATTERN_SHARE * len(m): return None
    keep = np.isin(i, (a, a - 1)) & np.isin(j, (b, (b - 1) % 36))
    return n, p.kp[np.array(q)[keep]]


def ink_colour(p: Photo, pts: np.ndarray) -> tuple[str, dict]:
    """Blue or green print on white card. Each patch of ink is divided by the paper beside it, which takes out the colour of the light."""
    mask = np.zeros(p.img.shape[:2], np.uint8); cv2.fillConvexPoly(mask, cv2.convexHull(pts.astype(np.int32)), 1)
    im = p.img.astype(np.float32); step = max(24, int(np.sqrt(mask.sum()) / 10)); hues = []
    for y in range(0, im.shape[0] - step + 1, step):
        for x in range(0, im.shape[1] - step + 1, step):
            if mask[y:y + step, x:x + step].mean() < .95: continue
            t = im[y:y + step, x:x + step].reshape(-1, 3); g = t.mean(1); paper = np.median(t[g >= np.percentile(g, 70)], 0); ink = np.median(t[g <= np.percentile(g, 10)], 0)
            if paper.min() < 25: continue                                  # too dark to have a colour
            c = np.clip(ink / paper, 0, 1)
            if c.max() - c.min() < (.3 if paper.max() > 252 else .12): continue      # washed-out paper needs strong ink
            hues.append(float(cv2.cvtColor(c[None, None].astype(np.float32), cv2.COLOR_BGR2HSV)[0, 0, 0]))
    if len(hues) < 8: return "unclear", dict(patches=len(hues))
    h = np.array(hues); share = {k: float(((h >= a) & (h < b)).mean()) for k, (a, b) in INK.items()}; best = max(share, key=share.get)
    info = dict(patches=len(h), hue=round(float(np.median(h))), share=round(share[best], 2))
    if share[best] >= .75: return best, info
    return ("neither" if sum(share.values()) < .25 else "unclear"), info


def refine(p: Photo, reg: Registration, ref: Ref) -> Registration:
    """Artwork points can sit in one half of the card, which lets the other half drift. Slide the whole card into place.

    Done once by brightness and once by fine detail alone, because a shadow over half a card pulls the first one aside. What lines up best is kept."""
    grey = lambda a: cv2.GaussianBlur(cv2.resize(cv2.cvtColor(a.clip(0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY), (W // 2, H // 2), interpolation=cv2.INTER_AREA), (0, 0), 1.5)
    def detail(a): a = grey(a).astype(np.float32); d = a - cv2.GaussianBlur(a, (0, 0), 6); return d / (np.sqrt(cv2.GaussianBlur(d * d, (0, 0), 6)) + 4)
    m = cv2.resize(reg.seen.astype(np.uint8), (W // 2, H // 2), interpolation=cv2.INTER_NEAREST) * 255; r = detail(ref.img); best, top = reg, None
    def fit(x): on = cv2.resize(x.seen.astype(np.uint8), (W // 2, H // 2), interpolation=cv2.INTER_NEAREST) > 0; return float((detail(x.flat) * r)[on].mean()) if on.any() else -1.
    for look in (grey, detail):
        try: cc, K = cv2.findTransformECC(look(ref.img), look(reg.flat), np.eye(3, dtype=np.float32), cv2.MOTION_HOMOGRAPHY, (3, 40, 1e-5), m, 1)
        except cv2.error: continue
        S = np.diag([2., 2., 1.]); K = S @ K @ np.linalg.inv(S)
        q = cv2.perspectiveTransform(np.float32([[[0, 0], [W, 0], [W, H], [0, H]]]), K)[0]
        if np.abs(q - np.float32([[0, 0], [W, 0], [W, H], [0, H]])).max() > 45: continue
        x = _flatten(p, np.linalg.inv(K) @ reg.M, reg.inliers, reg.zoom ** 2 * W * H); f = fit(x)
        if top is None or f > top + .01: best, top = x, f
    return best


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


def likeness(reg: Registration, ref: Ref, blur: float) -> float:
    """How alike the fine detail of the whole front is, 1 for the same print. Shared frames and logos line up between different cards, but the rest of the front doesn't."""
    g = lambda im: cv2.GaussianBlur(im.astype(np.float32).mean(2), (0, 0), max(blur, 1.2)); d = lambda x: x - cv2.GaussianBlur(x, (0, 0), 12)
    x, y = d(g(reg.flat))[reg.seen], d(g(ref.img))[reg.seen]
    return float((x * y).sum() / (np.sqrt((x * x).sum() * (y * y).sum()) + 1e-6)) if len(x) else 0.


@dataclass
class Held:
    other: np.ndarray       # where the photo shows something else, at half size
    cover: np.ndarray       # the part of that which looks like a finger from the edge or a shine on top, not like print
    differs: float          # the largest part that looks like print, as a share of what can be seen
    covered: float          # the largest part that looks like a cover
    unseen: float           # the share of the front with nothing to compare: under glare, in the dark, or outside the photo
    seen: np.ndarray        # where there was something to compare


def _comes_from_outside(p: Photo, reg: Registration, part, light) -> bool:
    """Does this plain part go on past the card's edge? A finger does. A printed stripe stops where the card does, and so can't be told from a finger when the photo ends there too."""
    h, w = part.shape; z = 24; to = np.float32([[.5, 0, z], [0, .5, z], [0, 0, 1]]) @ reg.M; size = (w + 2 * z, h + 2 * z); like = lambda a, b: np.linalg.norm(a - b) < 30 * light
    im = cv2.GaussianBlur(cv2.warpPerspective(p.img, to, size, flags=cv2.INTER_AREA), (0, 0), 1.5).astype(np.float32); on = cv2.warpPerspective(np.full(p.img.shape[:2], 255, np.uint8), to, size, flags=cv2.INTER_NEAREST) > 0
    for turn in range(4):       # each edge in turn is the left one
        a, i, o = np.rot90(part, turn), np.rot90(im, turn), np.rot90(on, turn); first = int(np.flatnonzero(a.any(0))[0])
        if first > 36: continue         # the colour check leaves the outer strip out
        at = np.flatnonzero(a[:, first:first + 8].any(1)); at = at[len(at) // 4:len(at) - len(at) // 4] + z; off = slice(z - 16, z - 5); tone = lambda rows, cols: np.median(i[rows, cols].reshape(-1, 3), 0)
        if len(at) < 4 or o[at][:, off].mean() < .9: continue
        wide = at[-1] - at[0] + 24; rows = np.r_[z:max(at[0] - wide, z), min(at[-1] + wide, len(a) + z):len(a) + z]; skin, beside = tone(at, slice(z + first + 2, z + first + 12)), tone(at, off)
        # The same colour all the way from the part to outside the card, and not simply the colour of what the card lies on.
        if len(rows) > 20 and like(skin, beside) and all(like(skin, tone(at, slice(x, x + 6))) for x in range(z + 2, z + first, 6)) and not like(beside, tone(rows, off)): return True
    return False


def held_against(p: Photo, reg: Registration, ref: Ref, layout: str | None = None, skip=()) -> Held:
    """The whole front against the reference, one small window at a time, so that a shared frame can't make up for another picture.

    A window agrees if some light turns the reference into the photo: any brightness, as in a shadow, and any even haze on top, as from shine.
    Each is tried a few pixels aside too, because cards bend. So a shadow or a sheen is no difference, and another drawing is one even where it is small.

    skip names parts to leave out.
    """
    w, h = W // 2, H // 2; small = lambda a: cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32); soft = lambda a, s: cv2.GaussianBlur(a, (0, 0), s)
    on = cv2.resize(cv2.warpPerspective(np.full(p.img.shape[:2], 255, np.uint8), reg.M, (W, H), flags=cv2.INTER_NEAREST), (w, h), interpolation=cv2.INTER_NEAREST) > 0
    k = int(RIM * W * .25) + 2; inside = np.zeros((h, w), bool); inside[k:-k, k:-k] = True; whole = float(inside.sum()); o = on.astype(np.float32)[..., None]
    box = lambda a, z=WINDOW: cv2.boxFilter(a, -1, (z, z)); n = box(o) + 1e-6; n = n[..., None] if n.ndim == 2 else n; inside &= on & (n[..., 0] > .6)
    no = np.zeros((h, w), bool)
    if inside.sum() < 1250: return Held(no, no, 0., 0., 1., inside)
    q = small(reg.flat); grey = q.mean(2); best = None
    for s in (.4, 1.2, 2.3, 4, 5.5, 7.5):       # as blurred as the photo is, judged by the detail that does agree
        r = small(soft(ref.img, s)); g = r.mean(2); x, y = grey - box(grey), g - box(g); yy = np.maximum(box(y * y), 0); c = (box(x * y) / (np.sqrt(np.maximum(box(x * x), 0) * yy) + 1))[inside & (yy > 25)]
        fit = float(np.median(c)) if len(c) else 0.
        if best is None or fit > best[0] + .002: best = fit, r, s
    q, r = soft(q, .6), soft(best[1], .6); use = inside & (q.min(2) < 232) & (r.min(2) > 25); use = use if use.sum() > 500 else inside
    ratio = q[use].mean(1) / (r[use].mean(1) + 1e-3); light = max(float(np.median(ratio)), .05); bright = max(light, float(np.percentile(ratio, 75)))      # bright: the lit part, when a shadow covers the rest
    r = r * np.float32([np.median(q[use][:, c] / (r[use][:, c] + 1e-3) / (ratio + 1e-3)) for c in range(3)])       # the colour of the light
    mq = box(q * o) / n; ms = mq.mean(2); vq = np.maximum(box(q * q * o) / n - mq * mq, 0).mean(2); off, tint = np.full((h, w), 1e9, np.float32), np.full((h, w), 1e9, np.float32); cq = mq - ms[..., None]
    for dx, dy in [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), *((x, y) for x in (-2, 0, 2) for y in (-2, 0, 2) if x or y)]:
        t = np.roll(r, (dy, dx), (0, 1)); mr = box(t * o) / n; rs = mr.mean(2); vr = np.maximum(box(t * t * o) / n - mr * mr, 0).mean(2); cv = (box(q * t * o) / n - mq * mr).mean(2)
        mean = (ms + 4) / (rs + 4); a = np.clip((cv + (mq * mr).mean(2) - ms * rs + 30 * mean) / (vr + (mr * mr).mean(2) - rs * rs + 30), .3 * mean, 1.3 * mean)
        d = mq - a[..., None] * mr; d = np.maximum(np.abs(d - d.mean(2, keepdims=True)) - 14 * light, 0)         # shine has a little colour of its own
        off = np.minimum(off, np.maximum(vq - 2 * a * cv + a * a * vr, 0) + (d * d).mean(2))
        cr = mr - rs[..., None]; a = np.clip((cq * cr).sum(2) / ((cr * cr).sum(2) + 30), .3 * mean, 1.3 * mean); tint = np.minimum(tint, np.linalg.norm(cq - a[..., None] * cr, axis=2))        # colour alone, where there is no drawing to compare
    # White where the card is white is no glare. Print that is missing there is caught as blank below.
    even = (vq + mq.var(2) < 80) & (box(q.max(2) - q.min(2)) < 22); low = box(q.min(2)); wide = np.ones((WINDOW + 4, WINDOW + 4))
    glare = cv2.dilate(((q.min(2) > 232) & (r.min(2) * bright < 215)).astype(np.uint8), np.ones((WINDOW, WINDOW))) | cv2.dilate((even & (low > 120) & (low > 1.25 * bright * box(r.mean(2)))).astype(np.uint8), wide)
    left_out = np.zeros((h, w), np.uint8)
    for z in skip: left_out |= cv2.dilate(_px(regions(layout, "front")[z])[::2, ::2].astype(np.uint8), np.ones((WINDOW, WINDOW)))
    limit = 20 if best[2] < 3 else 12        # blur softens a difference too. In a sharp photo, shine on real cards already comes close to 17
    inside &= glare == 0; tint[:28] = tint[-28:] = tint[:, :28] = tint[:, -28:] = 0        # on a miscut the border shows here
    other = (((np.sqrt(off) > limit * light) | (tint > TINT * light)) & inside & (left_out == 0)).astype(np.uint8); other = cv2.morphologyEx(other, cv2.MORPH_OPEN, np.ones((WINDOW + 2, WINDOW + 2)))      # a thinner strip is the edge of a shadow
    spread = lambda a, z=2 * WINDOW - 7: np.sqrt(np.maximum(box(a * a, z) - box(a, z) ** 2, 0)); blank = (spread(r.mean(2)) > 9) & (spread(grey) <= .25 * spread(r.mean(2))) & (other == 0)
    num, lab, st, _ = cv2.connectedComponentsWithStats(other); seen = max(float(inside.sum()), 1.)
    rough = np.sqrt(np.maximum(box(grey * grey, 5) - box(grey, 5) ** 2, 0)); gap = 255 - r * bright; over = q - r * bright
    lift = np.clip((over * gap).sum(2) / ((gap * gap).sum(2) + 1), 0, 1); rest = np.abs(over - lift[..., None] * gap).mean(2)
    near = cv2.connectedComponents(cv2.dilate(other, np.ones((25, 25))))[1]; fingers, shines, bare = set(), set(), {}
    for n_ in range(1, num):
        x, y, a, b, _ = st[n_]; part = cv2.erode((lab == n_).astype(np.uint8), np.ones((5, 5))) > 0; part = part if part.any() else lab == n_; bare[n_] = np.median(rough[part]) / light, near[part][0]
        if bare[n_][0] < 5 and _comes_from_outside(p, reg, lab == n_, light): fingers.add(n_)
        if np.percentile(lift[part], 10) > .05 and np.percentile(rest[part], 75) < 9 * light: shines.add(n_)       # every colour moved the same way towards white
    beside = {bare[f][1] for f in fingers}; tops = {n_ for n_, (m, g) in bare.items() if g in beside and m < 10}       # the nail, or a tip that the middle of the finger doesn't join because it happens to match
    covers = fingers | shines | tops; cover = np.isin(lab, list(covers)) if covers else no
    print_, covers = ([int(st[n_][4]) for n_ in range(1, num) if (n_ in covers) == c] + [0] for c in (False, True))
    return Held(other > 0, cover, max(print_) / seen, max(covers) / seen, 1 - float((inside & ~blank).sum()) / whole, inside & ~blank)


def foil_against(p: Photo, reg: Registration, ref: Ref) -> float:
    """The largest connected part that shows other detail, as a share of what the photo shows. For foil, whose colours and light change with every angle.

    Only the detail of each patch counts, so this misses differences that held_against finds on a plain card."""
    on = (cv2.warpPerspective(np.full(p.img.shape[:2], 255, np.uint8), reg.M, (W, H), flags=cv2.INTER_NEAREST) > 0).astype(np.float32)
    soft = lambda im, s: cv2.GaussianBlur(im, (0, 0), s); box = lambda a: cv2.boxFilter(a, -1, (31, 31)); n = box(on) + 1e-6
    def spread(a): m = box(a * on) / n; return m, np.sqrt(np.maximum(box(a * a * on) / n - m * m, 0))
    k = int(RIM * W * .5); inside = np.zeros((H, W), bool); inside[k:-k, k:-k] = True; inside &= (on > 0) & (n > .6)
    if inside.sum() < 5000: return 0.
    q0, r0 = (im.astype(np.float32).mean(2) for im in (reg.flat, ref.img)); q = soft(q0, 1.2); mq, sq = spread(q); best = None
    for s in (.4, .8, 1.2, 1.7, 2.3, 3, 4, 5.5, 7.5):       # as blurred as the photo is, judged by the detail that does agree
        r = soft(r0, float(np.hypot(s, 1.2))); mr, sr = spread(r); c = (box(q * r * on) / n - mq * mr) / (sq * sr + 1e-3); use = inside & (sr > 5)
        fit = float(np.median(c[use])) if use.sum() > 2000 else 0.
        if best is None or fit > best[0] + .002: best = fit, c, sr
    _, c, sr = best; blank = inside & (sr > 9) & (sq <= .25 * sr); near = cv2.dilate(blank.astype(np.uint8), np.ones((31, 31))) > 0
    other = inside & (sq > 7) & (c < .5); other &= ~near          # the rim of a glare spot is part of the spot
    other = cv2.morphologyEx(other.astype(np.uint8), cv2.MORPH_OPEN, np.ones((41, 41)))         # a strip one patch wide is only the edge of a shadow
    _, _, st, _ = cv2.connectedComponentsWithStats(other)
    return max((int(x[4]) for x in st[1:]), default=0) / float(inside.sum())


def _detail_match(q, r, z=15):
    """How well the fine detail of each patch agrees, at half size, and how much detail each of the two has there. Foil can turn light print dark, so the reverse counts as agreeing too."""
    def even(a): a = cv2.resize(a.astype(np.float32).mean(2), (W // 2, H // 2), interpolation=cv2.INTER_AREA); d = cv2.GaussianBlur(a, (0, 0), .8) - cv2.GaussianBlur(a, (0, 0), 9); return d / (np.sqrt(cv2.GaussianBlur(d * d, (0, 0), 12)) + 6)
    def spread(a): m = box(a); return m, np.sqrt(np.maximum(box(a * a) - m * m, 1e-6))
    box = lambda a: cv2.boxFilter(a, -1, (z, z)); q, r = even(q), even(r); (mq, sq), (_, sr) = spread(q), spread(r); best = np.full(q.shape, -1, np.float32)
    for dx in range(-2, 3):
        for dy in range(-2, 3): t = np.roll(r, (dy, dx), (0, 1)); mt, st = spread(t); best = np.maximum(best, np.abs((box(q * t) - mq * mt) / (sq * st + .05)))
    return best, sq, sr


def print_apart(reg: Registration, a: Ref, b: Ref) -> str | None:
    """For foil, where colours prove nothing: does the photo show a large piece of print that only one of two references has? 'a', 'b' or None.

    It speaks only for print that is there. Print that isn't there may just not catch the light, so that is never an answer."""
    small = lambda m: cv2.resize(m, (W // 2, H // 2), interpolation=cv2.INTER_NEAREST); (ca, _, sa), (cb, _, sb), (same, _, _) = _detail_match(reg.flat, a.img), _detail_match(reg.flat, b.img), _detail_match(a.img, b.img)
    on = small(reg.seen.astype(np.uint8)) > 0; on[:14] = on[-14:] = on[:, :14] = on[:, -14:] = False; found = set()
    for who, mine, other, s, ref in (("a", ca, cb, sa, b), ("b", cb, ca, sb, a)):
        m = cv2.morphologyEx((on & (same < .35) & (s > .35) & (mine > .6) & (other < .35)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7))); n, lab, st, _ = cv2.connectedComponentsWithStats(m); pale = small(ref.img).min(2) > 150
        for i in range(1, n):       # two photos of one real card differed by .0009 at most, the gold name on a sticker was .0078 or more. A pale patch may be shine on the other reference
            at = lab == i
            if st[i][4] >= PRINT * m.size and np.median(mine[at]) > .8 and np.median(other[at]) < .3 and pale[at].mean() < .05: found.add(who)
    return found.pop() if len(found) == 1 else None


def parts(mask: np.ndarray): return cv2.connectedComponents(mask.astype(np.uint8))


def widened(mask: np.ndarray) -> np.ndarray: return cv2.dilate(mask.astype(np.uint8), np.ones((WINDOW, WINDOW))) > 0


def spots(mask: np.ndarray) -> list[str]:
    """Where on the front the marked parts are, in words."""
    h, w = mask.shape; n, _, st, ce = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    return list(dict.fromkeys(_where(x / w, y / h) for (x, y), s in sorted(zip(ce[1:], st[1:]), key=lambda k: -k[1][4])))


def _where(x, y): return f"{'upper' if y < 1 / 3 else 'lower' if y > 2 / 3 else 'middle'} {'left' if x < 1 / 3 else 'right' if x > 2 / 3 else 'centre'}"


def _strange(reg: Registration, ref: Ref, layout: str, blur: float, skip=()) -> np.ndarray | None:
    """Where the front has something the reference does not account for. None when too little of it can be seen."""
    A = cv2.GaussianBlur(ref.img, (0, 0), max(blur, .4)).astype(np.float32)
    if (reg.seen & (reg.flat.max(2) < 250)).sum() < 4000: return None
    d = reg.flat - _light(reg.flat, A, reg.seen)(A); e = np.abs(d).max(2); e[~reg.seen] = 0
    e[(d.min(2) > 12) & (reg.flat.max(2) > 200)] = 0     # a white haze over everything is glare, not print
    for s in skip: e[_px(regions(layout, "front")[s])] = 0
    k = int(RIM * W * .5); e[:k] = e[-k:] = 0; e[:, :k] = e[:, -k:] = 0
    return cv2.blur(e, (15, 15)) > 38


def unexplained(reg: Registration, ref: Ref, layout: str, blur: float, skip=()) -> list[str]:
    """Patches of the front that the reference does not account for: an unlisted stamp, a thumb, damage."""
    bad = _strange(reg, ref, layout, blur, skip)
    if bad is None: return []
    bad = bad.astype(np.uint8)
    n, _, st, ce = cv2.connectedComponentsWithStats(bad)
    out = []
    for i in range(1, n):
        if st[i][4] > .004 * W * H:
            out.append(_where(ce[i][0] / W, ce[i][1] / H))
    return out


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


def read_number(reg: Registration, layout: str, p: Photo) -> tuple[str, float] | None:
    spec = regions(layout, "front").get("card_number")
    if not spec: return None
    l, t, r, b = boxes(spec, W, H)[0]
    if reg.seen[t:b, l:r].mean() < .9 or reg.zoom < .35: return None
    pad = 12; x0, y0 = max(0, l - pad), max(0, t - pad); small = b - t < 60; k = p.img.shape[1] / p.full.shape[1]
    for z in ((4, 3) if small else (2,)):         # tiny digits are cut from the full-size photo
        M = np.float32([[z, 0, -z * x0], [0, z, -z * y0], [0, 0, 1]]) @ reg.M @ np.diag([k, k, 1.])
        c = cv2.warpPerspective(p.full, M, (int((r + pad - x0) * z), int((b + pad - y0) * z)), flags=cv2.INTER_CUBIC if k > .5 else cv2.INTER_AREA)
        c = cv2.copyMakeBorder(c, 40, 40, 40, 40, cv2.BORDER_REPLICATE)
        for text, conf in read_text(c):
            n = norm_number(text)
            if n: return n, conf
    return None


def norm_number(s: str | None) -> str | None:
    """'No. 006' -> '6', '004/009' -> '4/9', '43/PCG-P' -> '43/PCGP'."""
    m = re.search(r"(\d{1,3})\s*(?:/\s*(\d{1,3}|(?:P?CG|ADV|DP)-?P))?", (s or "").upper())
    if not m: return None
    tail = m[2]
    return str(int(m[1])) + ("" if not tail else "/PCGP" if "CG" in tail else f"/{int(tail)}" if tail.isdigit() else "/" + tail.replace("-", ""))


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


def border_off(reg: Registration, ref: Ref, layout: str, blur: float) -> float | None:
    """How far the border's colour is from this reference's, with the light fitted on the rest of the card. None if it can't be judged."""
    px = _px(regions(layout, "front")["border"]); A = cv2.GaussianBlur(ref.img, (0, 0), max(blur, .4)).astype(np.float32)
    ok = reg.seen & (reg.flat.max(2) < 250); rest = ok & ~cv2.dilate(px.astype(np.uint8), np.ones((9, 9))).astype(bool); rim = ok & px
    if rest.sum() < 4000 or rim.sum() < .45 * px.sum(): return None
    return float(np.abs(np.median((reg.flat - _light(reg.flat, A, rest)(A))[rim], 0)).max())


def is_blank(ref: Ref, layout: str, region: str) -> bool:
    l, t, r, b = boxes(regions(layout, "front")[region], W, H)[0]; g = ref.img[t:b, l:r].astype(np.float32).mean(2)
    return bool((np.abs(g - np.median(g)) > 40).sum() <= 60)


def outline(p: Photo, reg: Registration) -> np.ndarray:
    """The card's four corners as fractions of the photo."""
    q = cv2.perspectiveTransform(np.float32([[[0, 0], [W, 0], [W, H], [0, H]]]), np.linalg.inv(reg.M))[0]
    return q / np.float32([p.img.shape[1], p.img.shape[0]])
