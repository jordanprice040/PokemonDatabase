"""The simple alternative: OCR the photo, add the typed text, pick the catalogue row sharing the most words."""
from . import claims as C, vision as V


def rank(items, texts: list[str]):
    blob = " ".join(texts); said = C.parse(blob); nums = {V.norm_number(t) for t in texts if any(c.isdigit() for c in t)} | {V.norm_number(said["number"])}; nums.discard(None)
    rows = []
    for c in items:
        s = 3 * (said["character"] is not None and said["character"] == c.get("character")) + 2 * (said["family"] == c.family)
        s += 3 * (V.norm_number(c.get("card_number")) in nums) + sum(c.get(f) == v for f, v in said["fields"].items())
        rows.append((s, c.id))
    return sorted(rows, key=lambda r: -r[0])       # stable, so ties keep catalogue order


def answer(items, texts, strict=False):
    r = rank(items, texts)
    if r[0][0] == 0 or (strict and r[0][0] == r[1][0]): return None
    return r[0][1]
