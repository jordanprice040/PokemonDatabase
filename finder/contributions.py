"""Photos offered to the catalogue: what the form asks for, the checks, and the review. Step 1 runs on this computer only.

Everything is under private/contributions/<id>/, which Git ignores: record.json, the photos, and a straightened copy of each flat side.
One submission is one physical copy of one item. Nothing here feeds the matcher yet.

Two questions are kept apart: may the photo be shown, and does it prove the exact version? The second is worked out here from what the
reviewer ticked, so a photo that leaves a lookalike standing can't be shown by mistake.
"""
from __future__ import annotations
import base64, json, re, sys, uuid
from datetime import datetime, timezone
from pathlib import Path
import cv2, numpy as np
from . import files
from .browse import ARCADE, CARD, DISC, STICKER, kind
from .names import characters
from .schema import Collectible
from .vision import decode

ID = re.compile(r"[0-9a-f]{10}")
TERMS = "draft-1"                 # change this whenever the wording in TERMS_TEXT changes. Old photos keep the version their owner agreed to
TERMS_TEXT = [
    ["Your photo stays yours.", "You let Oddbinder store it, resize and crop it, show it, and use it to identify items and to test how well identification works. This covers the website and apps, including versions with ads or a paid plan. You are not paid for it, and you can still use your photo anywhere else."],
    ["We won’t sell your photo by itself,", "give it to other people to reuse, or use it to train an AI model unless you tick the box below."],
    ["You can take it back at any time.", "We remove it from the website and apps and delete our copies. We can’t recall copies other people have already saved."],
    ["Details you type are free for anyone to use", "(CC0), so the catalogue can keep them."],
]
BOXES = {"took": "I took or scanned these photos myself, and I was allowed to photograph the item", "adult": "I am 18 or older", "terms": "I agree to the photo terms above"}
FACES = {"front": "Front", "back": "Back", "closeup": "Close-up", "tilted": "Tilted, to show the foil", "tag": "Tag", "ruler": "Next to a ruler"}
WAITING, FIX, REFUSED, UNSETTLED, SHOWN, WITHDRAWN = "waiting", "fix", "refused", "unsettled", "shown", "withdrawn"
KEEP, SHOW, SMALL, GOOD, MOST = 3000, 1000, 860, 1700, 6      # longest side kept and shown; pixels a flat item must fill, and should fill; photos per copy. SMALL and GOOD are judgement, not measured
# What can tell two versions apart in a photo. A release year can't, because the date on a card is a copyright date.
VISIBLE = {"card_number": "number", "back": "back", "border": "border", "marks": "stamp, logo or grade", "printing": "printing or symbol", "finish": "foil", "language": "language", "copyright_year": "copyright line",
           "artwork": "artwork", "size": "size", "set_name": "set", "maker": "maker"}
NEEDS = {"back": ("back",), "finish": ("tilted",), "size": ("ruler",), "border": ("front",)}      # any other detail can be read from any photo but a tilted one
PLAIN = ("front", "back", "closeup", "tag", "ruler")


def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def _norm(f, v): v = str(v).strip().lower(); return re.sub(r"^(no\.?\s*)?0*(?=.)", "", v) if f == "card_number" else v
def _text(v, n): return str(v or "").strip()[:n]
def _jpeg(im, q=90): return cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tobytes()
def _url(im, side=1200): return "data:image/jpeg;base64," + base64.b64encode(_jpeg(_fit(im, side), 82)).decode()
def _fit(im, side): s = side / max(im.shape[:2]); return cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im


# ---- the picture itself --------------------------------------------------------------------------
def order(q):
    """Top left, top right, bottom right, bottom left."""
    q = np.float32(q).reshape(4, 2); q = q[np.argsort(np.arctan2(*(q - q.mean(0)).T[::-1]))]; return np.roll(q, -int(np.argmin(q.sum(1))), axis=0)


def find_corners(im) -> list | None:
    """The four corners of the largest card-like shape, as fractions of the photo. None when nothing stands out; the person then drags them."""
    s = _fit(im, 800); h, w = s.shape[:2]; best = None
    for ch in [*cv2.split(cv2.cvtColor(s, cv2.COLOR_BGR2LAB)), cv2.cvtColor(s, cv2.COLOR_BGR2HSV)[..., 1]]:
        g = cv2.GaussianBlur(ch, (5, 5), 0); mid = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        for m in (cv2.dilate(cv2.Canny(g, 40, 120), np.ones((3, 3))), mid, 255 - mid):
            for c in cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
                hull = cv2.convexHull(c); area = cv2.contourArea(hull)
                if not .08 * h * w < area < .97 * h * w or (best and area <= best[0]): continue
                q = next((q for e in (.02, .03, .05) if len(q := cv2.approxPolyDP(hull, e * cv2.arcLength(hull, True), True)) == 4), None)
                # a card is close to its own four-cornered outline; a hand or a shadow is not
                if q is not None and .93 < cv2.contourArea(q) / area < 1.07: best = (area, order(q))
    return None if best is None else (best[1] / [w, h]).clip(0, 1).round(4).tolist()


def _quad(im, corners):
    try: q = np.float32(corners).reshape(4, 2)
    except (TypeError, ValueError): raise ValueError("Mark all four corners.") from None
    if not np.isfinite(q).all() or q.min() < 0 or q.max() > 1: raise ValueError("The corners must be inside the photo.")
    q = order(q * [im.shape[1], im.shape[0]])
    if not cv2.isContourConvex(q) or cv2.contourArea(q) < .02 * im.shape[0] * im.shape[1]: raise ValueError("The four corners don’t make a card shape. Move them to the item’s corners.")
    return q


def _sides(q): d = lambda a, b: float(np.linalg.norm(q[a] - q[b])); return max(d(0, 1), d(3, 2)), max(d(0, 3), d(1, 2))


def straighten(im, corners):
    q = _quad(im, corners); w, h = (int(round(x)) for x in _sides(q))
    return cv2.warpPerspective(im, cv2.getPerspectiveTransform(q, np.float32([[0, 0], [w, 0], [w, h], [0, h]])), (w, h), flags=cv2.INTER_CUBIC)


def cover(im, rects):
    """Paints over private details for good. The uncovered picture is never saved."""
    im = im.copy(); h, w = im.shape[:2]
    for r in list(rects or [])[:20]:
        try: a, b, c, d = (float(x) for x in r)
        except (TypeError, ValueError): raise ValueError("A covered area could not be read.") from None
        x0, x1, y0, y1 = *sorted((a, c)), *sorted((b, d))
        if not (0 <= x0 <= x1 <= 1 and 0 <= y0 <= y1 <= 1): raise ValueError("A covered area is outside the photo.")
        im[int(y0 * h):int(np.ceil(y1 * h)), int(x0 * w):int(np.ceil(x1 * w))] = 40
    return im


def notes(im, flat, straight: bool) -> list[list[str]]:
    """[level, text]: stop refuses the photo, warn is for the person to judge, ok is fine."""
    out = []; long = max(flat.shape[:2])
    if straight:
        if long < SMALL: out.append(["stop", f"The item is only {long} pixels tall in this photo. Move closer, or use the original file. It needs at least {SMALL}."])
        elif long < GOOD: out.append(["warn", f"The item is {long} pixels tall. Small print may be hard to read. {GOOD} or more is better."])
        else: out.append(["ok", "Large enough to read small print"])
    elif long < SMALL: out.append(["stop", f"This photo is only {long} pixels across. Use the original file."])
    g = cv2.cvtColor(_fit(flat, 1000), cv2.COLOR_BGR2GRAY); sharp = cv2.Laplacian(g, cv2.CV_64F).var()
    out.append(["warn", "This looks blurred. Check that you can read the smallest print."] if sharp < 40 else ["ok", "Looks sharp"])
    # glare is a solid washed-out patch, not white card or paper, which keeps some texture and tint
    burnt = cv2.erode((_fit(flat, 1000).min(2) >= 254).astype(np.uint8), np.ones((15, 15))).mean()
    if burnt > .004: out.append(["warn", "There may be glare. Check that it doesn’t cover the picture or the number."])
    return out


def look_hash(im) -> str:
    """The same picture gives nearly the same code after resizing or saving again."""
    g = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (17, 16), interpolation=cv2.INTER_AREA); return f"{int(''.join('1' if x else '0' for x in (g[:, 1:] > g[:, :-1]).ravel()), 2):064x}"


class Contributions:
    def __init__(self, folder: Path, items: dict[str, Collectible], library=(), profiles=None, moved: dict | None = None):
        self.moved = moved or {}
        self.dir, self.items, self.library, self.profiles = folder / "contributions", items, library, profiles; self._groups = None
        for f in self.dir.glob("*/record.json"):          # a picture that was open somewhere when it was taken back
            try:
                if json.loads(f.read_text(encoding="utf-8")).get("status") == WITHDRAWN: self._clear(f.parent.name)
            except (OSError, ValueError, AttributeError) as e: print(f"{f.parent.name}: {e}", file=sys.stderr)

    # ---- lookalikes ------------------------------------------------------------------
    def _key(self, c):
        who = frozenset(characters(c.get("character") or c.get("artwork") or "")) or (c.get("character") or "").lower()
        if not who and c.family == "tcg": who = c.title.split(f", {c.get('set_name')}")[0].removesuffix(f" {c.get('card_number')}").lower()        # a Trainer or Energy card goes by its own name
        return c.family, c.get("product"), who

    def lookalikes(self, iid) -> list[Collectible]:
        """Every other entry of the same product that shows the same Pokémon."""
        if self._groups is None:
            g = {}
            for c in self.items.values(): g.setdefault(self._key(c), []).append(c)
            self._groups = g
        c = self.item(iid); return [o for o in self._groups[self._key(c)] if o.id != iid]

    def item(self, iid) -> Collectible:
        if iid not in self.items: raise ValueError("Only items in the catalogue can take a photo.")
        return self.items[iid]

    def _apart(self, c, o) -> set[str]:
        """The details that separate two entries. A detail that is missing from either one separates nothing."""
        out = {f for f in VISIBLE if c.get(f) and o.get(f) and _norm(f, c.get(f)) != _norm(f, o.get(f))}
        return out | ({"picture"} if c.id in self.library and o.id in self.library else set())

    def points(self, iid) -> dict:
        c = self.item(iid); kin = self.lookalikes(iid); apart = {o.id: self._apart(c, o) for o in kin}; kin.sort(key=lambda o: len(apart[o.id])); out = []        # the closest lookalikes come first
        for f in [*VISIBLE, "picture"]:
            other = [o for o in kin if f in apart[o.id]]
            if other: out.append(dict(field=f, name="picture, compared with your saved one" if f == "picture" else VISIBLE[f], value="" if f == "picture" else c.get(f), others=list(dict.fromkeys(o.get(f) for o in other))[:8] if f != "picture" else [], needs=list(NEEDS.get(f, PLAIN)), rules_out=[o.id for o in other]))
        return dict(points=out, kin=[dict(id=o.id, title=o.title) for o in kin], twins=[o.id for o in kin if not apart[o.id]])

    def plan(self, iid) -> dict:
        """What the form asks for: the usual sides, then only the shots that separate this item from its lookalikes."""
        c = self.item(iid); k = kind(c); p = self.points(iid); fields = {x["field"] for x in p["points"]}; flat = k in (CARD, STICKER)
        faces = ["front", "back"] if k in (CARD, STICKER, ARCADE, DISC) else ["front", "tag"]; why = {}
        def ask(face, f): faces.append(face) if face not in faces else None; why.setdefault(face, []).append(VISIBLE[f])
        for f in VISIBLE:
            if f not in fields or f in ("artwork", "set_name", "maker", "border"): continue
            if f in ("back", "finish", "size"): ask(NEEDS[f][0], f)
            else: ask("closeup", f)
        return dict(id=iid, title=c.title, shots=[dict(face=f, name=FACES[f], why=why.get(f, []), needed=f == "front", straight=flat and f in ("front", "back")) for f in faces][:MOST],
                    lookalikes=[x["title"] for x in p["kin"][:3]], more=max(0, len(p["kin"]) - 3), twins=len(p["twins"]), terms=TERMS_TEXT, boxes=BOXES, version=TERMS)

    # ---- the form --------------------------------------------------------------------------
    def _straight(self, iid, face): return kind(self.item(iid)) in (CARD, STICKER) and face in ("front", "back")

    def check(self, d, images) -> dict:
        """Looks at one photo without saving it. With corners it also gives back the straightened picture."""
        if len(images) != 1: raise ValueError("Check one photo at a time.")
        face = d.get("face")
        if face not in FACES: raise ValueError("Say which side the photo shows.")
        im = decode(images[0], KEEP); st = self._straight(d.get("item"), face); out = dict(straight=st)
        if d.get("corners") is None: out["preview"] = _url(im)
        if not st: return out | dict(notes=notes(im, im, False), corners=None, found=False)
        q = d.get("corners") or find_corners(im); out["found"] = bool(q); q = q or [[.05, .05], [.95, .05], [.95, .95], [.05, .95]]
        flat = straighten(im, q); return out | dict(corners=order(q).round(4).tolist(), flat=_url(flat, 700), notes=notes(im, flat, True))

    def submit(self, d, images) -> dict:
        iid = d.get("item"); c = self.item(iid); meta = d.get("photos") or []
        by = self._who(d.get("profile")); boxes = d.get("boxes") or {}
        if d.get("version") != TERMS: raise ValueError("The photo terms have changed. Open the form again to read them.")
        if any(boxes.get(k) is not True for k in BOXES): raise ValueError("Tick the three boxes to send your photos.")
        if not images or len(images) != len(meta) or len(images) > MOST: raise ValueError(f"Add from 1 to {MOST} photos.")
        faces = [m.get("face") for m in meta]
        if any(f not in FACES for f in faces) or len(set(faces)) != len(faces): raise ValueError("Each photo must show a different side.")
        if "front" not in faces: raise ValueError("Add a photo of the front.")
        old = self.get(d["replace"]) if d.get("replace") else None
        if old and (old["status"] not in (FIX, UNSETTLED) or old["by"]["id"] != by["id"] or old["item"] != iid): raise ValueError("Those photos can’t be replaced.")
        ready = []; have = self._hashes(old and old["id"])
        for m, b in zip(meta, images):              # everything is checked before anything is saved
            raw = decode(b, KEEP); h = look_hash(raw); im = cover(raw, m.get("covers")); st = self._straight(iid, m["face"]); flat = straighten(im, m.get("corners")) if st else im; n = notes(im, flat, st)
            stop = next((t for lv, t in n if lv == "stop"), None)
            if stop: raise ValueError(f"{FACES[m['face']]}: {stop}")
            twin = next((i for i, x in have if (int(h, 16) ^ int(x, 16)).bit_count() <= 10), None)
            if twin: n.append(["warn", f"Looks the same as a photo already sent for {self._title(twin)}."])
            ready.append((dict(face=m["face"], name=uuid.uuid4().hex, straight=st, hash=h, covered=bool(m.get("covers")), notes=[x for x in n if x[0] != "ok"]), im, flat))
        if any((int(a[0]["hash"], 16) ^ int(b[0]["hash"], 16)).bit_count() <= 10 for i, a in enumerate(ready) for b in ready[:i]): raise ValueError("The same photo is there twice.")
        sid = old["id"] if old else uuid.uuid4().hex[:10]; folder = self.dir / sid; folder.mkdir(parents=True, exist_ok=True)
        for p, im, flat in ready:
            (folder / f"{p['name']}.jpg").write_bytes(_jpeg(im, 92)); (folder / f"{p['name']}-show.jpg").write_bytes(_jpeg(_fit(flat, SHOW), 86))
            if p["straight"]: (folder / f"{p['name']}-flat.jpg").write_bytes(_jpeg(flat, 92))
        r = dict(id=sid, item=iid, title=c.title, by=by, credit=_text(d.get("credit"), 60), ai=boxes.get("ai") is True, note=_text(d.get("note"), 1000), sent=now(), status=WAITING, reason="",
                 agreed=dict(version=TERMS, at=now(), boxes=sorted(BOXES)), photos=[p for p, *_ in ready], reviews=[], test=old["test"] if old else True, history=(old["history"] + old["reviews"]) if old else [])
        self._write(r)
        try:
            for p in old["photos"] if old else (): self._erase(sid, p)
        except OSError as e: print("The new photos are saved. An earlier one could not be deleted:", e, file=sys.stderr)
        return self.view(r)

    # ---- the review ---------------------------------------------------------------------------
    def open(self, sid) -> dict:
        """One submission with everything a reviewer needs beside it."""
        r = self.get(sid)
        if r["status"] == WITHDRAWN: raise ValueError("Those photos were taken back.")
        p = self.points(r["item"]); c = self.items[r["item"]]; have = {x["face"] for x in r["photos"]}
        for x in p["points"]: x["can"] = bool(have & set(x["needs"])); x["ask"] = "" if x["can"] else FACES[x["needs"][0]]
        pics = lambda o: [f"/{v}" for v in o.images.values()] or ([f"/api/reference?id={o.id}"] if o.id in self.library else [])
        return self.view(r) | p | dict(refs=pics(c), kin=[k | dict(refs=pics(self.items[k["id"]])[:2]) for k in p["kin"]])

    def standing(self, r, ticks) -> list[str]:
        """Lookalikes the ticked details don't rule out. A detail can only be ticked if a photo that could show it is there."""
        p = self.points(r["item"]); have = {x["face"] for x in r["photos"]}; known = {x["field"]: x for x in p["points"]}
        for t in ticks:
            if t not in known: raise ValueError("That detail doesn’t separate this item from anything.")
            if not have & set(known[t]["needs"]): raise ValueError(f"No photo here can show the {known[t]['name']}.")
        gone = {i for t in ticks for i in known[t]["rules_out"]}; return [k["id"] for k in p["kin"] if k["id"] not in gone]

    def review(self, d) -> dict:
        r = self.get(d["id"]); me = self._who(d.get("profile")); act = d.get("action"); reason = _text(d.get("reason"), 500); ticks = sorted(set(d.get("ticks") or []))
        if act not in (SHOWN, UNSETTLED, FIX, REFUSED): raise ValueError("Choose what to do with these photos.")
        if r["status"] in (WITHDRAWN, REFUSED, FIX): raise ValueError("These photos are not waiting for a review.")
        if act == SHOWN:
            if d.get("fine") is not True: raise ValueError("First confirm that the photos are fine to show.")
            if r["status"] == SHOWN and any(x["who"]["id"] == me["id"] for x in r["reviews"]): raise ValueError("You already checked these. The second check has to be someone else.")
            left = self.standing(r, ticks)
            if left: raise ValueError(f"{len(left)} lookalike{'s are' if len(left) > 1 else ' is'} still possible, such as {self._title(left[0])}. Tick a detail that rules {'them' if len(left) > 1 else 'it'} out, or choose “Not sure which version”.")
        elif not reason: raise ValueError("Give a reason, so the person who sent it knows what to do.")
        x = dict(who=me, at=now(), action=act, ticks=ticks if act == SHOWN else [], reason=reason)
        if act == SHOWN: r["reviews"] = (r["reviews"] if r["status"] == SHOWN else []) + [x]
        else: r["history"] += r["reviews"] + [x]; r["reviews"] = []
        r["status"], r["reason"] = act, reason if act != SHOWN else ""
        if isinstance(d.get("test"), bool): r["test"] = d["test"]
        return self.view(self._write(r))

    def withdraw(self, d) -> dict:
        """Deletes the pictures. What was agreed, and that it ended, stays on record without them."""
        r = self.get(d["id"]); me = self._who(d.get("profile"))
        if r["by"]["id"] != me["id"] and self.profiles.has(r["by"]["id"]): raise ValueError("Only the person who sent these photos can take them back.")       # once that profile is removed, anyone here can, or the photos could never be deleted
        if r["status"] == WITHDRAWN: self._clear(r["id"]); return self.view(r)          # a picture that could not be deleted then goes now
        r = {k: r[k] for k in ("id", "item", "title", "by", "sent", "agreed", "ai")} | dict(status=WITHDRAWN, withdrawn=now(), photos=[], reviews=[], history=[], credit="", note="", reason="", test=False)
        self._write(r)
        self._clear(r["id"]); return self.view(r)

    def _clear(self, sid):
        try:
            for f in (self.dir / sid).glob("*.jpg"): files.gone(f)
        except OSError: raise ValueError("Those photos are taken back, but one is open in another program and could not be deleted yet. Close it and start Oddbinder again: it is deleted then.") from None

    # ---- records --------------------------------------------------------------------------------
    def all(self) -> list[dict]: return [self.view(r) for r in sorted(self._records(), key=lambda r: r["sent"], reverse=True)]

    def view(self, r) -> dict:
        n = len({x["who"]["id"] for x in r["reviews"]}); alone = n == 1 and r["reviews"][0]["who"]["id"] == r["by"]["id"]
        label = "" if r["status"] != SHOWN else "Checked by its owner only" if alone else "Checked by one person" if n == 1 else "Checked by two people" if n == 2 else f"Checked by {n} people"
        return {k: v for k, v in r.items() if k != "photos"} | dict(checked=n, label=label, matching=r["status"] == SHOWN and n > 1 and not r["test"], orphan=not self.profiles.has(r["by"]["id"]), photos=[{k: v for k, v in p.items() if k != "hash"} | dict(label=FACES[p["face"]]) for p in r["photos"]])

    def picture(self, sid, name) -> bytes:
        if not ID.fullmatch(sid) or not re.fullmatch(r"[0-9a-f]{32}(-show|-flat)?\.jpg", name): raise ValueError("not found")
        return (self.dir / sid / name).read_bytes()

    def get(self, sid) -> dict:
        f = self.dir / str(sid) / "record.json"
        if not ID.fullmatch(str(sid)) or not f.is_file(): raise ValueError("Those photos no longer exist.")
        return self._read(f)

    def _read(self, f): r = json.loads(f.read_text(encoding="utf-8")); return r | dict(item=self.moved.get(r["item"], r["item"]))
    def _records(self): return [self._read(f) for f in self.dir.glob("*/record.json")]
    def _hashes(self, skip=None): return [(r["item"], p["hash"]) for r in self._records() if r["id"] != skip for p in r["photos"]]
    def _title(self, iid): return self.items[iid].title if iid in self.items else iid

    def _who(self, pid):
        p = self.profiles.get(pid); return dict(id=p["id"], name=p["name"])

    def _write(self, r):
        files.write(self.dir / r["id"] / "record.json", json.dumps(r, ensure_ascii=False, indent=1)); return r

    def _erase(self, sid, p):
        for s in ("", "-show", "-flat"): (self.dir / sid / f"{p['name']}{s}.jpg").unlink(missing_ok=True)
