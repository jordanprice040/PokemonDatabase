"""Profiles: what someone owns, what they want, and their binders. One JSON file each under private/profiles, on this computer only.

There are no passwords. A profile keeps two people's collections apart on one computer and is not a security boundary.
"""
from __future__ import annotations
import io, json, math, re, sys, uuid
from datetime import date
from pathlib import Path
from PIL import Image
from . import files
from .browse import KINDS, OTHER
from .merged import follow
from .names import EN
from .photos import Photos, named
from .vision import decode

COLOURS = ["blue", "red", "green", "gold", "violet", "slate", "teal", "pink", "brown", "black"]
LOOK = dict(pattern=["plain", "dots", "stripes", "checks", "rings", "band"], cover=["fan", "one", "title"], paper=["auto", "white", "cream", "black", "tint"], pocket=["soft", "line", "none"])      # the first of each is the default
SORTS = ["hand", "dex", "pokemon", "name", "number", "year", "kind", "set", "added"]
CURRENCIES = ["JPY", "USD", "EUR", "GBP"]
COLS = {4: 2, 9: 3, 12: 4}        # binders saved before the page size could be chosen freely
ANSWERS = ["", "own", "skip"]      # to the questions in data/unsure.json; "" is a note on its own
ID, OWN_ID = re.compile(r"[0-9a-f]{10}"), re.compile(r"own-[0-9a-f]{10}")
MAX_MARKS = 10_000
CHANGED = "That was changed in the meantime, so nothing was saved here. Check it and try again."
ASKED, MAX_REVIEWS = re.compile(r"[a-z0-9][a-z0-9-]{0,79}"), 1000


def _text(d, k, n): return str(d.get(k) or "").strip()[:n]
def _list(d, k, n, most=50):
    v = d.get(k) or []; return list(dict.fromkeys(str(x).strip()[:n] for x in (v if isinstance(v, list) else [v]) if x not in (None, "")))[:most]
def _same(a, b):
    """Two records, or two fields, that say the same. An item's title doesn't count, because the catalogue can correct it."""
    if isinstance(a, dict) and isinstance(b, dict): return all(k == "title" or _same(a.get(k), b.get(k)) for k in {*a, *b})
    return a == b or a in (None, "") and b in (None, "")
def _merge(now, was, new, over=False, exact=False):
    """What to save when a window that last saw was wants new, and now is what is saved. What that window left alone stays as it is now.

    When both changed the same thing nothing is saved, unless over says the new one was typed in just now. exact: now must be just what the window saw."""
    if _same(was, new): return now
    if not (now and was and new):
        if _same(now, was): return new
        raise ValueError(CHANGED)
    if exact and not _same(now, was): raise ValueError(CHANGED)
    out = dict(now)
    for k in {*now, *was, *new} - {"title"}:
        n = new.get(k)
        if _same(n, was.get(k)): continue
        if not over and not _same(now.get(k), was.get(k)) and not _same(now.get(k), n): raise ValueError(CHANGED)
        out[k] = n
    return out
def _pick(v, allowed, what):
    if v not in allowed: raise ValueError(f"Unknown {what}.")
    return v
def _int(v, lo, hi, what):
    if v in (None, ""): return None
    try: v = int(v)
    except (TypeError, ValueError, OverflowError): raise ValueError(f"The {what} must be a whole number.") from None
    if not lo <= v <= hi: raise ValueError(f"The {what} must be from {lo} to {hi}.")
    return v
def _money(d, k, what):
    if d.get(k) in (None, ""): return None
    try: v = float(d[k])
    except (TypeError, ValueError): raise ValueError(f"The {what} must be a number.") from None
    if not (math.isfinite(v) and v >= 0): raise ValueError(f"The {what} must be zero or more.")
    return v
def _day(d, k):
    if not d.get(k): return None
    try: v = date.fromisoformat(d[k])
    except (TypeError, ValueError): raise ValueError("The date must look like 2026-01-31.") from None
    if v > date.today(): raise ValueError("The date is in the future.")
    return v.isoformat()


class Profiles:
    def __init__(self, folder: Path, items: dict, moved: dict | None = None):
        """moved: entries merged into another, old id to new. Profiles are read as if they always held the new one, and saved that way the next time something changes."""
        self.moved = moved or {}; self.dir, self.items, self.photos = folder / "profiles", items, folder / "collection-photos"; self.store = Photos(self.photos, self.dir); self.unfinished = set()
        from .backup import undo_unfinished          # backup.py needs this module first
        try: undo_unfinished(self)
        except OSError as e: print("An unfinished import could not be taken out yet:", e, file=sys.stderr)
        self.store.tidy()

    def _path(self, pid):
        if not ID.fullmatch(str(pid)): raise ValueError("Unknown profile.")
        return self.dir / f"{pid}.json"

    def _write(self, p: dict) -> dict:
        """The version before this one stays as <id>.bak, and so do the photos it shows. The photos of the version before that may go."""
        f = self._path(p["id"]); had = named(f.with_suffix(".bak")); text = json.dumps(p, ensure_ascii=False, indent=1); files.write(f, text, keep=True)
        self._let_go(had - named(f.with_suffix(".bak")) - named(f)); return p

    def _let_go(self, names):
        try:
            if names: self.store.release(names)
        except OSError as e: print("A photo no longer in use could not be noted:", e, file=sys.stderr)       # the save itself went through

    def get(self, pid) -> dict:
        f = self._path(pid)
        if not self.has(pid): raise ValueError("That profile no longer exists.")
        return self.now(files.read(f))

    def now(self, p: dict) -> dict: return follow(p, self.moved, lambda i: self.items[i].title if i in self.items else None)

    def has(self, pid) -> bool: f = self._path(pid); return f.exists() or f.with_suffix(".bak").exists()

    def all(self) -> list[dict]:
        """Every profile, oldest first. There is always one to add to."""
        out = []
        for pid in {f.stem for k in ("*.json", "*.bak") for f in self.dir.glob(k)}:
            if not ID.fullmatch(pid) or pid in self.unfinished: continue          # OneDrive leaves copies such as <id>-PCNAME.json beside the real file
            try: out.append(self.get(pid))
            except ValueError as e: print(e, file=sys.stderr)       # one damaged file must not hide the other profiles
        out = out or [self.save({"name": "My collection"})]; return sorted(out, key=lambda p: (p["created"], p["id"]))

    def colour(self, d): return _pick(d.get("colour") or COLOURS[0], COLOURS, "colour")

    def save(self, d: dict) -> dict:
        name = _text(d, "name", 60); colour = self.colour(d)
        if not name: raise ValueError("Give the profile a name.")
        p = self.get(d["id"]) if d.get("id") else dict(id=uuid.uuid4().hex[:10], created=date.today().isoformat(), owned={}, wanted={}, custom={}, binders=[])
        return self._write(p | dict(name=name, colour=colour))

    def remove(self, pid) -> list[dict]:
        """The file is set aside in private/profiles/removed, not erased."""
        p = self.get(pid); f = self._path(pid); had = named(f.with_suffix(".bak")); gone = self.dir / "removed" / f"{pid}.json"; files.write(gone, json.dumps(p, ensure_ascii=False, indent=1))
        f.unlink(missing_ok=True); f.with_suffix(".bak").unlink(missing_ok=True); self._let_go(had - named(gone)); return self.all()

    def mark(self, d: dict) -> dict:
        """Sets whether one item is owned and whether it is wanted, together, so moving it from the wishlist to the collection can't half happen."""
        return self.marks(dict(profile=d["profile"], marks=[d]))

    def marks(self, d: dict) -> dict:
        """The same for many items at once, along with items the owner describes. All of it is saved or none of it.

        custom maps an id to a description, or to None to delete that item everywhere. A mark can say how the item stood in the window that sends it, see _merge.
        binders puts back what a merged entry moved in them, each as it should be and as that window saw it.
        """
        p = self.get(d["profile"]); mine = p.setdefault("custom", {}); marks, custom = d.get("marks") or [], d.get("custom") or {}
        if len(marks) > MAX_MARKS or len(mine) + len(custom) > MAX_MARKS: raise ValueError(f"Add up to {MAX_MARKS:,} items at a time.")
        for iid, c in custom.items():
            if not OWN_ID.fullmatch(iid): raise ValueError("Unknown item.")
            if c is not None: mine[iid] = self._custom(c)
        for m in marks: self._mark(p, m)
        for b in d.get("binders") or []: self._put_binder(p, b)
        for iid, c in custom.items():
            if c is None:
                for k in ("custom", "owned", "wanted"): p[k].pop(iid, None)
        return self._write(self.now(p))

    def _mark(self, p, d):
        iid = str(d["item"]); w = d.get("was")
        if w: d = d | {k: _merge(p[k].get(iid), w.get(k), d.get(k), bool(d.get("over")), bool(d.get("exact"))) for k in ("owned", "wanted")}
        old = {**p["wanted"].get(iid, {}), **p["owned"].get(iid, {})}; own = p["custom"].get(iid)
        if iid in self.moved and not old: old = dict(title=_text(d.get("owned") or d.get("wanted") or {}, "title", 300) or iid)          # undoing the removal of a record that had stayed under its old id
        if iid not in self.items and not own and not old and (d.get("owned") is not None or d.get("wanted") is not None): raise ValueError("Unknown item.")
        base = dict(title=self.items[iid].title if iid in self.items else own["title"] if own else str(old.get("title", iid))[:300])       # still readable if the entry ever leaves the catalogue
        for k, clean in (("owned", self._owned), ("wanted", self._wanted)):
            if d.get(k) is not None: p[k][iid] = base | dict(added=_day(d[k], "added") or date.today().isoformat()) | clean(d[k], old.get("photo"))
            else: p[k].pop(iid, None)

    def _custom(self, d):
        """An item that isn't in the catalogue, as its owner describes it. It stays in their profile and is never treated as a checked fact."""
        r = dict(title=_text(d, "title", 300), kind=_pick(d.get("kind") or KINDS[OTHER], KINDS, "product type"), line=_text(d, "line", 60), set=_text(d, "set", 200), number=_text(d, "number", 60), year=_int(d.get("year"), 1990, date.today().year + 1, "year"),
                 lang=_text(d, "lang", 40), note=_text(d, "note", 1000), dex=[_int(x, 1, len(EN), "Pokédex number") for x in list(d.get("dex") or [])[:20]])
        if not r["title"]: raise ValueError("Give the item a name.")
        return r

    def _owned(self, d, had=None):
        """had: the photo this item already has. Its file can be away for a moment, while a folder syncs, and an edited note is no reason to forget it."""
        r = dict(qty=_int(d.get("qty"), 1, 9999, "number of copies") or 1, keep=_int(d.get("keep"), 1, 9999, "number of copies to keep") or 1, condition=_text(d, "condition", 60), paid=_money(d, "paid", "price"), value=_money(d, "value", "estimate"), currency=_pick(d.get("currency") or "JPY", CURRENCIES, "currency"),
                 acquired=_day(d, "acquired"), note=_text(d, "note", 1000), photo=self._pictured(d, had))
        return r

    def _pictured(self, d, had):
        ph = d.get("photo"); return ph if ph and (ph == had or re.fullmatch(r"[0-9a-f]{32}\.jpg", str(ph)) and (self.photos / ph).is_file()) else None

    def _wanted(self, d, had=None):
        """photo is only there when there is one, so a wish saved before wishes could have photos still equals its own backup."""
        ph = self._pictured(d, had); return (dict(photo=ph) if ph else {}) | dict(priority=_pick(d.get("priority") or "normal", ["high", "normal", "low"], "priority"), most=_money(d, "most", "price"), currency=_pick(d.get("currency") or "JPY", CURRENCIES, "currency"), note=_text(d, "note", 1000))

    def review(self, d: dict) -> dict:
        """Someone's answer to one question under "For your review". It is only kept here: the catalogue never reads it."""
        p = self.get(d["profile"]); iid, mine, new = str(d.get("id")), p.pop("reviews", {}), None
        new = self._review(_merge(mine.get(iid), d["was"], {k: d.get(k) for k in ("name", "answer", "note")}, True) | dict(id=d.get("id"), on=d.get("on")) if d.get("was") and mine.get(iid) else d); mine.pop(iid, None)
        if new["answer"] or new["note"]: mine[iid] = new
        if len(mine) > MAX_REVIEWS: raise ValueError("Unknown question.")
        return self._write(p | (dict(reviews=mine) if mine else {}))          # a profile without answers stays as it was before there were any

    def _review(self, d):
        if not ASKED.fullmatch(str(d.get("id"))): raise ValueError("Unknown question.")
        return dict(name=_text(d, "name", 300), answer=_pick(d.get("answer") or "", ANSWERS, "answer"), note=_text(d, "note", 1000), on=_day(d, "on") or date.today().isoformat())

    def photo(self, d: dict, images: list[bytes]) -> dict:
        """Adds, replaces or removes the owner's photo. It is saved again as a plain JPEG, which drops the location and camera details."""
        p = self.get(d["profile"]); r = p["owned"].get(d["item"]) or p["wanted"].get(d["item"])
        if not r: raise ValueError("Add the item to your collection or wishlist first.")
        old, r["photo"] = r.get("photo"), None
        if d.get("back"):
            r["photo"] = self.store.earlier(p["id"], d["item"])
            if not r["photo"]: raise ValueError("The earlier photo is no longer kept.")
        elif images:
            r["photo"] = uuid.uuid4().hex + ".jpg"; b = io.BytesIO(); Image.fromarray(decode(images[0], 1000)[..., ::-1]).save(b, "JPEG", quality=88); self.store.add(b.getvalue(), r["photo"])
        if not r["photo"] and d["item"] not in p["owned"]: del r["photo"]
        self._write(p)
        if not r.get("photo"):
            if first := self.store.earlier(p["id"], d["item"]): self._forget(p["id"], d["item"], first)
            if old: self._forget(p["id"], d["item"], old)
        self.store.remember(p["id"], d["item"], old if r.get("photo") else None)
        return p          # a photo that was replaced stays until the version that shows it is no longer the one before, and at least a day

    def earlier(self, d: dict) -> dict: return dict(photo=self.store.earlier(self.get(d["profile"])["id"], str(d["item"])))

    def _forget(self, pid, item, photo):
        """Taking a photo out means it should be gone, so the version kept for recovery loses it too. Replacing one keeps the old picture for that version."""
        f = self._path(pid).with_suffix(".bak")
        try:
            was = json.loads(f.read_text(encoding="utf-8")); rs = [r for k in ("owned", "wanted") for i, r in was[k].items() if self.moved.get(i, i) == item and r.get("photo") == photo]
            for r in rs: r["photo"] = None
            if rs: files.write(f, json.dumps(was, ensure_ascii=False, indent=1))
        except (OSError, ValueError, KeyError, AttributeError): pass
        self.store.erase(photo)

    def _look(self, d):
        """How a binder looks. front is the item on the cover when cover is "one"."""
        d = d if isinstance(d, dict) else {}
        return {k: _pick(d.get(k) or v[0], v, "binder design") for k, v in LOOK.items()} | dict(front=_text(d, "front", 200) or None, names=bool(d.get("names")), note=_text(d, "note", 120))

    def binder(self, d: dict) -> dict:
        p = self.get(d["profile"]); self._put_binder(p, d); return self._write(p)

    def _put_binder(self, p, d):
        new, was = d["binder"], d.get("was"); at = next((i for i, x in enumerate(p["binders"]) if x["id"] == new.get("id")), None)
        if was: new = _merge(None if at is None else p["binders"][at], was, new)
        new = self._binder(new)
        if at is None: p["binders"].append(new)
        else: p["binders"][at] = new

    def _binder(self, b: dict) -> dict:
        r = b.get("rule") or {}
        name = _text(b, "name", 60)
        if not name: raise ValueError("Give the binder a name.")
        if b.get("id") and not ID.fullmatch(str(b["id"])): raise ValueError("Unknown binder.")
        slots = [None if s is None else str(s)[:200] for s in b.get("slots") or []][:20000]; used = [s for s in slots if s]
        if len(set(used)) != len(used): raise ValueError("An item can only be in one pocket of a binder.")
        while slots and slots[-1] is None: slots.pop()
        pockets = _int(b.get("pockets"), 1, 36, "number of pockets") or 9; cols = _int(b.get("cols"), 1, 6, "number of columns") or COLS.get(pockets, 0)
        if not cols or pockets % cols or pockets // cols > 6: raise ValueError("A page can have up to 6 rows of 6 pockets.")
        last = len(EN); return dict(id=b.get("id") or uuid.uuid4().hex[:10], name=name, colour=_pick(b.get("colour") or COLOURS[0], COLOURS, "colour"), pockets=pockets, cols=cols,
                   fill=_pick(b.get("fill") or "auto", ["auto", "hand", "dex"], "way to fill a binder"), sort=_pick(b.get("sort") or "dex", SORTS, "order"), desc=bool(b.get("desc")), breaks=bool(b.get("breaks")), wanted=bool(b.get("wanted")), missing=bool(b.get("missing")),
                   picks={str(_int(k, 1, last, "Pokédex number")): str(v)[:200] for k, v in (b.get("picks") or {}).items() if v},
                   rule=dict(kind=_list(r, "kind", 60), line=_list(r, "line", 60), set=_list(r, "set", 300), lang=_list(r, "lang", 40), q=_text(r, "q", 200), spare=bool(r.get("spare")),
                             dex=[_int(x, 1, last, "Pokédex number") for x in _list(r, "dex", 5, last)], dex_from=_int(r.get("dex_from"), 1, last, "Pokédex number"), dex_to=_int(r.get("dex_to"), 1, last, "Pokédex number"), year_from=_int(r.get("year_from"), 1990, 2100, "year"), year_to=_int(r.get("year_to"), 1990, 2100, "year")),
                   look=self._look(b.get("look")), slots=slots)

    def remove_binder(self, d: dict) -> dict:
        p = self.get(d["profile"]); p["binders"] = [b for b in p["binders"] if b["id"] != d["id"]]; return self._write(p)
