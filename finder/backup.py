"""One file with every profile and every photo in it, so a collection can move between this computer and the website. web/store.js reads and writes the same file."""
from __future__ import annotations
import base64, binascii, json, re, uuid
from datetime import date
from .profiles import ID, MAX_REVIEWS, OWN_ID, Profiles, _day, _text

FORMAT, VERSION = "collection-backup", 1
PHOTO, FIELD = re.compile(r"[0-9a-f]{32}\.jpg"), re.compile(r"[a-z][a-z0-9_]{0,39}", re.I)
RESERVED = {"__proto__", "constructor", "hasOwnProperty", "isPrototypeOf", "propertyIsEnumerable", "toLocaleString", "toString", "valueOf", "__defineGetter__", "__defineSetter__", "__lookupGetter__", "__lookupSetter__"}      # names the page's own objects already have
DAMAGED = "That backup is damaged. Nothing was brought in."


def filename() -> str: return f"collection-backup-{date.today().isoformat()}.json"


def make(profiles: Profiles) -> bytes:
    """Photos a profile no longer uses are left out. One whose file has gone missing is dropped from the item, so the backup can still be read."""
    everyone, photos = profiles.all(), {}
    for p in everyone:
        for r in p["owned"].values():
            n = r.get("photo")
            if not n: continue
            f = profiles.photos / n
            if f.is_file(): photos[n] = base64.b64encode(f.read_bytes()).decode()
            else: r["photo"] = None
    return json.dumps(dict(format=FORMAT, version=VERSION, made=date.today().isoformat(), profiles=everyone, photos=photos), ensure_ascii=False).encode()


# ---- bringing one in. A backup is a file from outside, so every part of it goes through the same checks as something typed in. ----
def _obj(x) -> dict: return x if isinstance(x, dict) else {}


def _plus(raw, clean: dict, *skip) -> dict:
    """A field this version doesn't know may come from a newer one, so it is kept as it is. It has to be small, and it never replaces a checked field."""
    def small(v):
        try: return len(json.dumps(v, allow_nan=False)) <= 100_000
        except ValueError: return False
    return {k: v for k, v in _obj(raw).items() if k not in clean and k not in skip and FIELD.fullmatch(k) and k not in RESERVED and small(v)} | clean


def _id(i: str) -> str:
    if len(i) > 200 or i in RESERVED: raise ValueError("Unknown item.")
    return i


def _profile(ps: Profiles, x, photos) -> dict:
    x = _obj(x); name = _text(x, "name", 60); today = date.today().isoformat(); own, binders = {}, []
    if not name: raise ValueError("Give the profile a name.")
    try: made = _day(x, "created") or today
    except ValueError: made = today
    for i, d in _obj(x.get("custom")).items():
        if not OWN_ID.fullmatch(i): raise ValueError("Unknown item.")
        own[i] = _plus(d, ps._custom(_obj(d)))
    def kept(k, clean):
        out = {}
        for i, d in _obj(x.get(k)).items():
            d = _obj(d); r = clean(d)
            if k == "owned" and str(d.get("photo")) in photos: r["photo"] = d["photo"]
            out[_id(i)] = _plus(d, dict(title=ps.items[i].title if i in ps.items else _text(d, "title", 300) or i, added=_day(d, "added") or today) | r, "item")
        return out
    for b in x["binders"] if isinstance(x.get("binders"), list) else []:
        b = _obj(b) | dict(rule=_obj(_obj(b).get("rule")), picks=_obj(_obj(b).get("picks")), slots=[s or None for s in b["slots"]] if isinstance(_obj(b).get("slots"), list) else []); c = ps._binder(b)
        binders.append(_plus(b, c | dict(rule=_plus(b["rule"], c["rule"]), look=_plus(b.get("look"), c["look"]))))
    if len({b["id"] for b in binders}) != len(binders): raise ValueError("Unknown binder.")
    said = {i: _plus(d, ps._review(_obj(d) | dict(id=i)), "id") for i, d in _obj(x.get("reviews")).items()}
    if len(said) > MAX_REVIEWS: raise ValueError("Unknown question.")
    pid = str(x.get("id")); return _plus(x, (dict(reviews=said) if said else {}) | dict(id=pid if ID.fullmatch(pid) else uuid.uuid4().hex[:10], created=made, name=name, colour=ps.colour(x), owned=kept("owned", ps._owned), wanted=kept("wanted", ps._wanted), custom=own, binders=binders), "reviews")


def _bare(p, name=None):
    """What makes two copies of a profile the same one: not its id, nor how the catalogue words an item's title, which can be corrected."""
    return {k: v for k, v in p.items() if k not in ("id", "owned", "wanted")} | dict(name=name or p["name"], custom=p.get("custom") or {}) | {k: {i: {a: b for a, b in r.items() if a != "title"} for i, r in p[k].items()} for k in ("owned", "wanted")}


def restore(ps: Profiles, d) -> dict:
    """Nothing already here is replaced. A profile that differs from the one here comes in beside it. All of the file is saved or none of it."""
    if _obj(d).get("format") != FORMAT or not isinstance(d.get("profiles"), list): raise ValueError("That file is not a backup from this app.")
    if d.get("version") != VERSION: raise ValueError("That backup is from a newer version. Update the app and try again.")
    photos = {}
    for n, b in _obj(d.get("photos")).items():
        try: photos[n] = base64.b64decode(b, validate=True)
        except (TypeError, ValueError, binascii.Error): photos[n] = b""
        if not PHOTO.fullmatch(n) or not photos[n].startswith(b"\xff\xd8"): raise ValueError("A photo in that backup is damaged. Nothing was brought in.")
    try:
        coming = [_profile(ps, x, photos) for x in d["profiles"]]; json.dumps(coming, ensure_ascii=False, allow_nan=False).encode()
    except (TypeError, AttributeError, RecursionError, UnicodeError): raise ValueError(DAMAGED) from None
    here = ps.all(); add, already = [], 0
    for p in coming:
        beside = p["name"][:49] + " (imported)"; seen = here + add; same = next((h for h in seen if h["id"] == p["id"]), None)
        if any(_bare(h) in (_bare(p), _bare(p, beside)) for h in ([same] if same else []) + [h for h in seen if h["name"] == beside]): already += 1
        elif same: add.append(p | dict(id=uuid.uuid4().hex[:10], name=beside))
        else: add.append(p)
    used = {r.get("photo") for p in add for r in p["owned"].values()}; made = []
    try:
        for n in used & set(photos):
            f = ps.photos / n
            if f.exists(): continue
            ps.photos.mkdir(parents=True, exist_ok=True); made.append(f); f.write_bytes(photos[n])
        for p in add: made.append(ps._path(p["id"])); ps._write(p)
    except OSError:
        for f in made: f.unlink(missing_ok=True)
        raise
    if add and len(here) == 1 and not any(here[0].get(k) for k in ("owned", "wanted", "custom", "binders", "reviews")): ps.remove(here[0]["id"])         # the empty profile a new copy of the app starts with
    return dict(add=[dict(id=p["id"], name=p["name"], items=len(p["owned"])) for p in add], already=already)
