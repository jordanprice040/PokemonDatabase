"""One file with every profile and every photo in it, so a collection can move between this computer and the website. web/store.js reads and writes the same file."""
from __future__ import annotations
import base64, binascii, hashlib, json, re, sys, uuid
from datetime import date
from . import files
from .photos import opens
from .profiles import ID, MAX_REVIEWS, OWN_ID, Profiles, _day, _text

FORMAT, VERSION = "collection-backup", 1
PHOTO, FIELD = re.compile(r"[0-9a-f]{32}\.jpg"), re.compile(r"[a-z][a-z0-9_]{0,39}", re.I)
RESERVED = {"__proto__", "constructor", "hasOwnProperty", "isPrototypeOf", "propertyIsEnumerable", "toLocaleString", "toString", "valueOf", "__defineGetter__", "__defineSetter__", "__lookupGetter__", "__lookupSetter__"}      # names the page's own objects already have
DAMAGED = "That backup is damaged. Nothing was brought in."


class MissingPhotos(ValueError):
    """The backup names photos it doesn't hold. Bringing it in without them is only done when someone asks for exactly that."""
    code = "missing-photos"


def filename() -> str: return f"collection-backup-{date.today().isoformat()}.json"


def _pictured(p):
    """Every record that can have a photo."""
    return [*p["owned"].values(), *p["wanted"].values()]


def make(profiles: Profiles) -> bytes:
    """Photos a profile no longer uses are left out. One whose file has gone missing is dropped from the item, so the backup can still be read,
    and listed under "lost", so nobody takes the file for a complete one."""
    everyone, photos, lost = profiles.all(), {}, []
    for p in everyone:
        for r in _pictured(p):
            n = r.get("photo")
            if not n: continue
            f = profiles.photos / n
            if f.is_file(): photos[n] = base64.b64encode(f.read_bytes()).decode()
            else: r["photo"] = None; lost.append(dict(profile=p["name"], item=r.get("title", ""), photo=n))
    return json.dumps(dict(format=FORMAT, version=VERSION, made=date.today().isoformat(), profiles=everyone, photos=photos) | (dict(lost=lost) if lost else {}), ensure_ascii=False).encode()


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


def _absent(profiles, photos) -> list[tuple[str, str]]:
    """Items whose photo is not in the backup itself, as (profile, title). A file here with the same name proves nothing: it can be another picture."""
    return [(_text(_obj(x), "name", 60), _text(_obj(r), "title", 300) or str(i)[:200]) for x in profiles for k in ("owned", "wanted") for i, r in _obj(_obj(x).get(k)).items() if _obj(r).get("photo") and not (isinstance(r["photo"], str) and r["photo"] in photos)]


def _incomplete(gone) -> str:
    """The same words as in web/store.js."""
    more = f" and {len(gone) - 1} more {'photo is' if len(gone) == 2 else 'photos are'}" if len(gone) > 1 else " is"
    return f'That backup is incomplete: the photo of "{gone[0][1]}" in "{gone[0][0]}"{more} not in the file. Nothing was brought in. If you still have the collection it was made from, make a new backup there.'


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
            d = _obj(d); r = clean(d | dict(photo=None))          # which photo is decided by the backup alone, never by the files here
            if isinstance(d.get("photo"), str) and d["photo"] in photos: r["photo"] = d["photo"]
            out[_id(i)] = _plus(d, dict(title=ps.items[i].title if i in ps.items else _text(d, "title", 300) or i, added=_day(d, "added") or today) | r, "item", "photo")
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


def _settle(ps: Profiles, photos: dict) -> dict:
    """Old name to new for photos whose name is taken here by a different picture. The new name comes from the picture itself, so the same backup brought in twice lands on the same name."""
    out = {}
    for n, b in photos.items():
        new = n; k = 0
        while (f := ps.photos / new).exists() and f.read_bytes() != b: new = hashlib.sha256(b + b"." * k).hexdigest()[:32] + ".jpg"; k += 1
        if new != n: out[n] = new
    return out


def undo_unfinished(ps: Profiles):
    """An import that was cut off, by a crash or a power cut, is taken out again in full. The note is deleted as the last step of every import that finishes."""
    note = ps.dir / "import.unfinished"
    if not note.exists(): return
    try: d = json.loads(note.read_text(encoding="utf-8"))
    except ValueError: d = {}
    d = _obj(d); ps.unfinished = {i for i in d.get("profiles", []) if ID.fullmatch(str(i))}          # not shown until they are gone, so nobody edits what is about to be taken out
    for pid in ps.unfinished:
        for f in (ps._path(pid), ps._path(pid).with_suffix(".bak")): files.gone(f)
    names = {n for n in d.get("photos", []) if PHOTO.fullmatch(str(n))}; held = ps.store.held() if names else set()
    if held is None: ps.store.release(names)
    else:
        for n in names - held: files.gone(ps.photos / n)
    _finish(note); ps.unfinished = set()


def _finish(note):
    """Without its note an import is finished. A note that can't be deleted, because another program holds it, is emptied instead, which says the same."""
    try: files.gone(note)
    except OSError: files.write(note, "{}")


def restore(ps: Profiles, d, without_missing=False) -> dict:
    """Nothing already here is replaced. A profile that differs from the one here comes in beside it. All of the file is saved or none of it.

    without_missing brings in a backup that lacks some photos, without them. It is never the file that asks for it, only the person.
    The import counts from the moment its note is gone. Anything after that is tidying up, and a problem there is no reason to say it failed."""
    if _obj(d).get("format") != FORMAT or not isinstance(d.get("profiles"), list): raise ValueError("That file is not a backup from this app.")
    if d.get("version") != VERSION: raise ValueError("That backup is from a newer version. Update the app and try again.")
    photos = {}
    for n, b in _obj(d.get("photos")).items():
        try: photos[n] = base64.b64decode(b, validate=True)
        except (TypeError, ValueError, binascii.Error): photos[n] = b""
        if not PHOTO.fullmatch(n) or not opens(photos[n]): raise ValueError("A photo in that backup is damaged. Nothing was brought in.")
    if (gone := _absent(d["profiles"], photos)) and not without_missing: raise MissingPhotos(_incomplete(gone))
    undo_unfinished(ps)          # one that failed earlier and could not be taken out then. If it still can't, this one doesn't start
    try:
        coming = [ps.now(_profile(ps, x, photos)) for x in d["profiles"]]; json.dumps(coming, ensure_ascii=False, allow_nan=False).encode()
    except (TypeError, AttributeError, RecursionError, UnicodeError): raise ValueError(DAMAGED) from None
    renamed = _settle(ps, photos)
    for p in coming:
        for r in _pictured(p):
            if r.get("photo") in renamed: r["photo"] = renamed[r["photo"]]
    photos = {renamed.get(n, n): b for n, b in photos.items()}
    here = ps.all(); add, already = [], 0
    for p in coming:
        beside = p["name"][:49] + " (imported)"; seen = here + add; same = next((h for h in seen if h["id"] == p["id"]), None)
        if any(_bare(h) in (_bare(p), _bare(p, beside)) for h in ([same] if same else []) + [h for h in seen if h["name"] == beside]): already += 1
        elif same: add.append(p | dict(id=uuid.uuid4().hex[:10], name=beside))
        elif ps.has(p["id"]): add.append(p | dict(id=uuid.uuid4().hex[:10]))              # a file here under that id can't be read. It is left as it is
        else: add.append(p)
    used = {r.get("photo") for p in coming for r in _pictured(p)}; new = sorted(n for n in used & set(photos) if not (ps.photos / n).exists())        # also puts back a photo that has gone missing here
    if add or new:
        note = ps.dir / "import.unfinished"; files.write(note, json.dumps(dict(profiles=[p["id"] for p in add], photos=new)))
        try:
            for n in new: files.write_bytes(ps.photos / n, photos[n])
            for p in add: ps._write(p)
            _finish(note)
        except BaseException:
            try: undo_unfinished(ps)
            except OSError as e: print("The import that failed is taken out at the next start:", e, file=sys.stderr)
            raise
    if add and len(here) == 1 and not any(here[0].get(k) for k in ("owned", "wanted", "custom", "binders", "reviews")):         # the empty profile a new copy of the app starts with
        try: ps.remove(here[0]["id"])
        except (OSError, ValueError) as e: print("The import is saved. The empty profile that was here could not be cleared away:", e, file=sys.stderr)
    return dict(add=[dict(id=p["id"], name=p["name"], items=len(p["owned"])) for p in add], already=already) | (dict(lost=lost) if (lost := len(gone) + (len(d["lost"]) if isinstance(d.get("lost"), list) else 0)) else {})
