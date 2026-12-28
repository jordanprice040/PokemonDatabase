"""Draws the test cards and turns them into fake phone photos.

The art is abstract shapes made up here. It is not Pokémon artwork, and the layouts are
simplified. The point is to test telling near-identical versions apart, with known answers.
"""
from __future__ import annotations
import json, random, sys, zlib
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from finder.layouts import FRONT, RIM           # noqa: E402

W, H = 590, 860
COL = {"red": (196, 44, 48), "green": (46, 140, 76), "blue": (44, 82, 170), "white": (240, 240, 236), "yellow": (232, 196, 60),
       "gold": (190, 150, 60), "grey": (120, 122, 128)}


def font(px):
    for p in ("/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf", "C:/Windows/Fonts/msgothic.ttc"):
        if Path(p).exists():
            return ImageFont.truetype(p, px)
    return ImageFont.load_default(px)


def seed(s): return zlib.crc32(s.encode())


def art(name, w, h):
    r = random.Random(seed(name)); s = 2
    im = Image.new("RGB", (w * s, h * s), tuple(r.randint(90, 230) for _ in range(3))); d = ImageDraw.Draw(im)
    for _ in range(26):
        x, y, q = r.randint(0, w * s), r.randint(0, h * s), r.randint(20, 170)
        c = tuple(r.randint(20, 245) for _ in range(3))
        if r.random() < .45:
            d.ellipse((x - q, y - q * r.uniform(.4, 1), x + q, y + q * r.uniform(.4, 1)), fill=c, outline=(25, 25, 30), width=4)
        else:
            d.polygon([(x + r.randint(-q, q), y + r.randint(-q, q)) for _ in range(r.randint(3, 6))], fill=c, outline=(25, 25, 30))
    for _ in range(35):
        x, y = r.randint(0, w * s), r.randint(0, h * s)
        d.line((x, y, x + r.randint(-60, 60), y + r.randint(-60, 60)), fill=(20, 20, 25), width=r.randint(2, 6))
    return im.resize((w, h), Image.LANCZOS)


def foil(im, kind, rs):
    """A foil overlay. Drawn afresh for each photo, because real foil never catches light the same way twice."""
    if not kind: return im
    r = random.Random(rs); w, h = im.size; ov = Image.new("RGB", im.size, (128, 128, 128)); d = ImageDraw.Draw(ov)
    if kind == "prism square":
        q = r.choice((26, 30, 34)); ox, oy = r.randint(0, q), r.randint(0, q)
        for x in range(-q + ox, w, q):
            for y in range(-q + oy, h, q):
                v = r.randint(70, 215); d.rectangle((x, y, x + q, y + q), fill=(v, min(255, v + r.randint(0, 25)), min(255, v + r.randint(0, 40))))
    else:
        pts = np.array([[r.randint(0, w), r.randint(0, h)] for _ in range(260)], np.float32)
        yy, xx = np.mgrid[0:h:2, 0:w:2]
        lab = np.argmin((xx[..., None] - pts[:, 0]) ** 2 + (yy[..., None] - pts[:, 1]) ** 2, axis=2)
        v = np.array([r.randint(70, 215) for _ in pts], np.uint8)[lab]
        ov = Image.fromarray(cv2.resize(v, (w, h), interpolation=cv2.INTER_NEAREST)).convert("RGB")
    a = np.asarray(im).astype(np.int16); o = np.asarray(ov).astype(np.int16) - 128
    return Image.fromarray(np.clip(a + o * .55, 0, 255).astype(np.uint8))


KANA = {"Charizard": "リザードン", "Pikachu": "ピカチュウ", "Gengar": "ゲンガー", "Munchlax": "ゴンベ", "Celebi": "セレビィ", "Lugia": "ルギア", "Mewtwo": "ミュウツー"}
DIGITS = {"topsun": 23}       # real Topsun numbers are tiny


def spec_of(item):
    """What to draw for a catalogue row. Any key can be overridden to make a version the catalogue lacks."""
    f = {k: v["value"] for k, v in item["facts"].items()}
    ch = f.get("character")
    return dict(layout=item["layout"], artwork=f["artwork"], character=ch, language=f.get("language", "Japanese"), number=f.get("card_number"),
                border=f.get("border"), back=f.get("back"), finish=f.get("finish"), logo=f.get("marks") == "ride logo", family=item["family"],
                rarity={"rarity symbol": True}.get(f.get("printing"), False), extra_stamp=None,
                golden=f.get("printing") == "golden")


def front(sp, foil_seed=1, extend=0):
    """extend > 0 draws past the trim so a miscut can be cut from the sheet."""
    lay = FRONT[sp["layout"]]; fam = sp["family"]
    bc = {"topsun": "white", "pokepark": "yellow", "jbase": "yellow", "carddass": sp["border"] or "blue",
          "meiji": "gold" if sp["golden"] else ("white" if sp["border"] == "white" else "grey")}[fam]
    no_border = sp["border"] == "none"
    im = Image.new("RGB", (W, H), COL[bc]); d = ImageDraw.Draw(im); m = int(RIM * W)
    d.rectangle((m, m, W - m, H - m), fill=(246, 243, 232), outline=(60, 60, 60), width=2)
    box = lambda k: tuple(int(v * s) for v, s in zip(lay[k], (W, H, W, H)))
    x0, y0, x1, y1 = box("art"); im.paste(foil(art(sp["artwork"], x1 - x0, y1 - y0), sp["finish"], foil_seed), (x0, y0)); d.rectangle((x0, y0, x1, y1), outline=(30, 30, 30), width=3)
    if no_border:
        full = art(sp["artwork"] + " edge", W, H); mask = Image.new("L", (W, H), 0); ImageDraw.Draw(mask).rectangle((0, 0, W, H), fill=255); ImageDraw.Draw(mask).rectangle((m, m, W - m, H - m), fill=0)
        im.paste(full, (0, 0), mask)
    eng = sp["language"] == "English"; nm = sp["character"] or "Movie scene"
    x, y, *_ = box("name"); d.text((x, y), nm if eng else KANA.get(nm, "ポケモン"), font=font(34), fill=(20, 20, 20))
    if "card_number" in lay and sp["number"] and "none" not in sp["number"]:
        x, y, *_ = box("card_number"); d.text((x + 4, y + 8), sp["number"].zfill(3), font=font(DIGITS.get(fam, 27)), fill=(20, 20, 20))
    if "text" in lay:
        r = random.Random(seed(sp["artwork"] + sp["language"])); x, y, x2, y2 = box("text")
        for i in range(6):
            pool = "abcdefghiklmnoprstuvw " if eng else "アイウエオカキクケコサシスセソのをにはポケモン"
            d.text((x, y + i * 38), "".join(r.choice(pool) for _ in range(38 if eng else 20)), font=font(23), fill=(35, 35, 35))
    if sp["logo"]:
        x, y, x2, y2 = box("marks"); r = random.Random(seed("logo" + sp["artwork"])); c = tuple(r.randint(20, 160) for _ in range(3))
        d.ellipse((x + 6, y + 4, x2 - 6, y2 - 4), fill=c, outline=(20, 20, 20), width=3); d.text((x + 28, y + 24), "PARK", font=font(26), fill=(255, 255, 255))
    if sp["rarity"]:
        x, y, x2, y2 = box("printing"); cx, cy = (x + x2) // 2, (y + y2) // 2
        s = [(cx + (14 if i % 2 == 0 else 6) * np.sin(i * np.pi / 5), cy - (14 if i % 2 == 0 else 6) * np.cos(i * np.pi / 5)) for i in range(10)]; d.polygon(s, fill=(15, 15, 15))
    if sp["extra_stamp"]:
        d.ellipse((W * .62, H * .56, W * .87, H * .72), fill=(170, 30, 40), outline=(255, 255, 255), width=4); d.text((W * .655, H * .62), sp["extra_stamp"], font=font(30), fill=(255, 255, 255))
    return im


def back(sp, cut_seed=1):
    if sp["family"] == "topsun":       # tilted text all over, cut from the sheet at a different place on every copy
        r = random.Random(cut_seed); S = 1500; sheet = Image.new("RGB", (S, S), (238, 239, 240)); d = ImageDraw.Draw(sheet); y = -r.randint(0, 120); i = 0
        while y < S:
            d.text((-r.randint(0, 200) - 40 * i % 170, y), ("トップサン・" if i % 3 == 2 else "ポケモンカード・") * 14, font=font(33), fill=COL[sp["back"]], stroke_width=1, stroke_fill=COL[sp["back"]]); y += 50; i += 1
        a = (S - W) // 2; return sheet.rotate(27, Image.BICUBIC).crop((a, (S - H) // 2, a + W, (S - H) // 2 + H))
    c = COL[sp["back"]]; im = Image.new("RGB", (W, H), c); d = ImageDraw.Draw(im); r = random.Random(seed("back" + (sp["character"] or "")))
    d.rectangle((60, 90, W - 60, 420), fill=(245, 245, 240)); im.paste(art("back" + (sp["character"] or ""), 200, 260), (80, 120))
    for i in range(7): d.text((300, 120 + i * 38), "".join(r.choice("アイウエオカキクケコ0123456789") for _ in range(9)), font=font(24), fill=(20, 20, 20))
    for i in range(9): d.text((70, 460 + i * 38), "".join(r.choice("タチツテトナニヌネノハヒフヘホのをに") for _ in range(17)), font=font(25), fill=(250, 250, 250))
    return im


def miscut(im, dx, dy):
    """Shift the print under the blade. What slides in is the neighbouring card on the sheet."""
    a = np.asarray(im); sheet = np.concatenate([a, a, a], 1); sheet = np.concatenate([sheet, sheet, sheet], 0)
    return Image.fromarray(sheet[H + dy:2 * H + dy, W + dx:2 * W + dx])


def photo(im, seed_, blur=0., noise=4., crop=None, tilt=8, persp=.05, scale=1., light=.25, warm=0., glare=False, cover=None, jpeg=85):
    """crop = (l,t,r,b) fractions of the card kept in frame. cover = same, hidden by a thumb."""
    r = np.random.default_rng(seed_); a = np.asarray(im).copy()
    if cover:
        l, t, rr, b = [int(v * s) for v, s in zip(cover, (W, H, W, H))]; cv2.ellipse(a, ((l + rr) // 2, (t + b) // 2), ((rr - l) // 2, (b - t) // 2), 0, 0, 360, (205, 160, 135), -1)
    CW, CH = 900, 1200; bg = cv2.resize(r.integers(95, 135, (30, 22, 3), dtype=np.uint8), (CW, CH), interpolation=cv2.INTER_CUBIC); bg = (bg * np.array(r.uniform(.45, 1.1, 3))).clip(0, 255).astype(np.uint8)
    s = min(CW / W, CH / H) * .84; ang = np.deg2rad(r.uniform(-tilt, tilt)); pts = np.array([[-W, -H], [W, -H], [W, H], [-W, H]], np.float32) / 2 * s
    R = np.array([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]]); pts = pts @ R.T + r.uniform(-persp, persp, (4, 2)) * W + [CW / 2, CH / 2]
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [W, 0], [W, H], [0, H]]), np.float32(pts))
    out = cv2.warpPerspective(a, M, (CW, CH), dst=bg.copy(), borderMode=cv2.BORDER_TRANSPARENT, flags=cv2.INTER_AREA)
    yy, xx = np.mgrid[0:CH, 0:CW]; g = 1 - light * (((xx / CW) * np.cos(seed_) + (yy / CH) * np.sin(seed_)) * .5 + .5 * r.uniform(0, 1))
    f = out.astype(np.float32) * g[..., None].astype(np.float32); f *= np.float32([1 + warm, 1, 1 - warm])
    if glare:
        cx, cy = pts.mean(0) + r.uniform(-120, 120, 2); f += (np.exp(-(((xx - cx) / 90) ** 2 + ((yy - cy) / 190) ** 2)) * 230)[..., None].astype(np.float32)
    if blur: f = cv2.GaussianBlur(f, (0, 0), blur)
    f += r.normal(0, noise, f.shape).astype(np.float32); out = f.clip(0, 255).astype(np.uint8)
    if crop:
        l, t, rr, b = crop; q = cv2.perspectiveTransform(np.float32([[[l * W, t * H], [rr * W, t * H], [rr * W, b * H], [l * W, b * H]]]), M)[0]
        x0, y0 = np.maximum(q.min(0), 0).astype(int); x1, y1 = q.max(0).astype(int); out = out[y0:y1, x0:x1]
    if scale != 1: out = cv2.resize(out, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ok, e = cv2.imencode(".jpg", out[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, jpeg]); return e.tobytes()


def items(): return {r["id"]: r for r in json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"))}


def render_refs():
    (ROOT / "data/refs").mkdir(exist_ok=True)
    for it in items().values():
        for face, p in it["images"].items():
            (front(spec_of(it)) if face == "front" else back(spec_of(it))).save(ROOT / p)


def render_view(cat, v):
    """v: {item, face, spec?: overrides, miscut?: [dx,dy], photo?: photo() options}"""
    sp = spec_of(cat[v["item"]]) | v.get("spec", {}); ph = dict(v.get("photo", {})); sd = ph.pop("seed", seed(json.dumps(v, sort_keys=True)) % 9999)
    im = back(sp, cut_seed=sd + 7) if v["face"] == "back" else front(sp, foil_seed=sd + 7)
    if v.get("miscut"): im = miscut(im, *v["miscut"])
    return photo(im, sd, **ph)


if __name__ == "__main__":
    render_refs(); print("references drawn")
