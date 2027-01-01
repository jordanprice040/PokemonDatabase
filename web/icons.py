"""The website's own icons, drawn here, so that a build never holds a picture file that somebody put in its place."""
from __future__ import annotations
import functools, io

SIZES = (180, 192, 512)
SMALL = (16, 32, 48)         # what favicon.ico holds
APART = 16                   # how far a colour of web/favicon.ico may be from the drawing (0 to 255), because it was made with another version of the drawing library


def drawing(size: int):
    """Nine binder pockets, one of them the odd one out. The same mark as in shell.js."""
    from PIL import Image, ImageDraw
    n = 1024; im = Image.new("RGB", (n, n), "#1b1d23"); d = ImageDraw.Draw(im); w, g = 158, 40; at = (n - 3 * w - 2 * g) // 2
    for i in range(9):
        x, y = at + i % 3 * (w + g), at + i // 3 * (w + g)
        if i != 5: d.rounded_rectangle((x, y, x + w, y + w), 32, fill="#ffffff")
        else:
            t = Image.new("RGBA", (w * 2, w * 2)); ImageDraw.Draw(t).rounded_rectangle((w // 2, w // 2, w * 3 // 2, w * 3 // 2), 32, fill="#ff8a1f"); t = t.rotate(-18, Image.BICUBIC); im.paste(t, (x - w // 2, y - w // 2), t)
    return im.resize((size, size), Image.LANCZOS)


def icon(size: int) -> bytes: b = io.BytesIO(); drawing(size).save(b, "PNG", optimize=True); return b.getvalue()


def favicon() -> bytes:
    b = io.BytesIO(); ims = [drawing(n) for n in SMALL]; ims[-1].save(b, "ICO", sizes=[(n, n) for n in SMALL], append_images=ims[:-1]); return b.getvalue()


@functools.cache
def icons() -> dict[str, bytes]: return {"favicon.ico": favicon(), **{f"icon-{n}.png": icon(n) for n in SIZES}}


def is_ours(b: bytes) -> bool:
    """Whether the favicon kept with the code, which only the app on a computer uses, is the drawing and nothing else."""
    from PIL import Image, ImageChops
    try:
        if len(b) > 2 * len(favicon()): return False
        with Image.open(io.BytesIO(b)) as im:
            if im.format != "ICO" or im.ico.sizes() != {(n, n) for n in SMALL}: return False
            return all(hi <= APART for n in SMALL for _, hi in ImageChops.difference(im.ico.getimage((n, n)).convert("RGB"), drawing(n)).getextrema())
    except Exception: return False
