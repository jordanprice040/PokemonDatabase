"""Profiles: what someone owns, what they want, and their binders. One JSON file each under private/profiles, on this computer only.

There are no passwords. A profile keeps two people's collections apart on one computer and is not a security boundary.
"""
from __future__ import annotations
import io, json, math, re, uuid
from datetime import date
from pathlib import Path
from PIL import Image
from .vision import decode

COLOURS = ["blue", "red", "green", "gold", "violet", "slate"]
SORTS = ["hand", "dex", "pokemon", "name", "number", "year", "kind", "set", "added"]
CURRENCIES = ["JPY", "USD", "EUR", "GBP"]
POCKETS = [4, 9, 12]
ID = re.compile(r"[0-9a-f]{10}")


def _text(d, k, n): return str(d.get(k) or "").strip()[:n]
def _pick(v, allowed, what):
    if v not in allowed: raise ValueError(f"Unknown {what}.")
    return v
def _int(v, lo, hi, what):
    if v in (None, ""): return None
    try: v = int(v)
    except (TypeError, ValueError): raise ValueError(f"The {what} must be a whole number.") from None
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
    def __init__(self, folder: Path, items: dict): self.dir, self.items, self.photos = folder / "profiles", items, folder / "collection-photos"

    def _path(self, pid):
        if not ID.fullmatch(str(pid)): raise ValueError("Unknown profile.")
        return self.dir / f"{pid}.json"

    def _write(self, p: dict) -> dict:
        self.dir.mkdir(parents=True, exist_ok=True); f = self._path(p["id"]); tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8"); tmp.replace(f); return p

    def get(self, pid) -> dict:
        f = self._path(pid)
        if not f.exists(): raise ValueError("That profile no longer exists.")
        return json.loads(f.read_text(encoding="utf-8"))

    def all(self) -> list[dict]:
        """Every profile, oldest first. There is always one to add to."""
        out = [json.loads(f.read_text(encoding="utf-8")) for f in self.dir.glob("*.json")] or [self.save({"name": "My collection"})]
        return sorted(out, key=lambda p: (p["created"], p["id"]))

    def save(self, d: dict) -> dict:
        name = _text(d, "name", 60); colour = _pick(d.get("colour") or COLOURS[0], COLOURS, "colour")
        if not name: raise ValueError("Give the profile a name.")
        p = self.get(d["id"]) if d.get("id") else dict(id=uuid.uuid4().hex[:10], created=date.today().isoformat(), owned={}, wanted={}, binders=[])
        return self._write(p | dict(name=name, colour=colour))

    def remove(self, pid) -> list[dict]:
        """The file is set aside in private/profiles/removed, not erased."""
        self.get(pid); away = self.dir / "removed"; away.mkdir(exist_ok=True); self._path(pid).replace(away / f"{pid}.json"); return self.all()

    def mark(self, d: dict) -> dict:
        """Sets whether one item is owned and whether it is wanted, together, so moving it from the wishlist to the collection can't half happen."""
        p = self.get(d["profile"]); iid = str(d["item"]); old = {**p["wanted"].get(iid, {}), **p["owned"].get(iid, {})}
        if iid not in self.items and not old and (d.get("owned") is not None or d.get("wanted") is not None): raise ValueError("Unknown item.")
        base = dict(title=self.items[iid].title if iid in self.items else str(old.get("title", iid))[:300])       # still readable if the entry ever leaves the catalogue
        for k, clean in (("owned", self._owned), ("wanted", self._wanted)):
            if d.get(k) is not None: p[k][iid] = base | dict(added=_day(d[k], "added") or date.today().isoformat()) | clean(d[k])
            else: p[k].pop(iid, None)
        return self._write(p)

    def _owned(self, d):
        ph = d.get("photo")
        if ph and not (re.fullmatch(r"[0-9a-f]{32}\.jpg", str(ph)) and (self.photos / ph).is_file()): ph = None
        r = dict(qty=_int(d.get("qty"), 1, 9999, "number of copies") or 1, condition=_text(d, "condition", 60), paid=_money(d, "paid", "price"), currency=_pick(d.get("currency") or "JPY", CURRENCIES, "currency"),
                 acquired=_day(d, "acquired"), note=_text(d, "note", 1000), photo=ph)
        return r

    def _wanted(self, d):
        return dict(priority=_pick(d.get("priority") or "normal", ["high", "normal", "low"], "priority"), most=_money(d, "most", "price"), currency=_pick(d.get("currency") or "JPY", CURRENCIES, "currency"), note=_text(d, "note", 1000))

    def photo(self, d: dict, images: list[bytes]) -> dict:
        """Adds, replaces or removes the owner's photo. It is saved again as a plain JPEG, which drops the location and camera details."""
        p = self.get(d["profile"]); r = p["owned"].get(d["item"])
        if not r: raise ValueError("Add the item to the collection first.")
        old, r["photo"] = r.get("photo"), None
        if images:
            self.photos.mkdir(parents=True, exist_ok=True); r["photo"] = uuid.uuid4().hex + ".jpg"
            b = io.BytesIO(); Image.fromarray(decode(images[0], 1000)[..., ::-1]).save(b, "JPEG", quality=88); (self.photos / r["photo"]).write_bytes(b.getvalue())
        self._write(p)
        if old: (self.photos / Path(old).name).unlink(missing_ok=True)
        return p

    def binder(self, d: dict) -> dict:
        p = self.get(d["profile"]); b = d["binder"]; r = b.get("rule") or {}
        name = _text(b, "name", 60)
        if not name: raise ValueError("Give the binder a name.")
        slots = [None if s is None else str(s)[:200] for s in b.get("slots") or []][:20000]; used = [s for s in slots if s]
        if len(set(used)) != len(used): raise ValueError("An item can only be in one pocket of a binder.")
        while slots and slots[-1] is None: slots.pop()
        new = dict(id=b.get("id") or uuid.uuid4().hex[:10], name=name, colour=_pick(b.get("colour") or COLOURS[0], COLOURS, "colour"), pockets=_pick(b.get("pockets") or 9, POCKETS, "page size"),
                   fill=_pick(b.get("fill") or "auto", ["auto", "hand"], "way to fill a binder"), sort=_pick(b.get("sort") or "dex", SORTS, "order"), desc=bool(b.get("desc")), breaks=bool(b.get("breaks")), wanted=bool(b.get("wanted")),
                   rule=dict(kind=_text(r, "kind", 60), line=_text(r, "line", 60), set=_text(r, "set", 300), dex=_int(r.get("dex"), 1, 9999, "Pokédex number"), year_from=_int(r.get("year_from"), 1990, 2100, "year"), year_to=_int(r.get("year_to"), 1990, 2100, "year")),
                   slots=slots)
        at = next((i for i, x in enumerate(p["binders"]) if x["id"] == new["id"]), None)
        if at is None:
            if b.get("id") and not ID.fullmatch(str(b["id"])): raise ValueError("Unknown binder.")
            p["binders"].append(new)
        else: p["binders"][at] = new
        return self._write(p)

    def remove_binder(self, d: dict) -> dict:
        p = self.get(d["profile"]); p["binders"] = [b for b in p["binders"] if b["id"] != d["id"]]; return self._write(p)
