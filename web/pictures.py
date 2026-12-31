"""Which pictures a public build may hold.

The website has no pictures unless a build is asked for them (build_site.py --pictures FOLDER). FOLDER holds the picture files and
approvals.json, a list with one record for each picture that somebody checked and approved. A picture with no record, or with a record
that has a gap, stays out and is named in the build's output. Nothing in private/ is ever read, and no picture is approved by the app.

A record has two halves, because a photo and the thing in it have different owners:
  photo_*    who took the photo or made the scan, and on what ground it may be shown
  artwork_*  the artwork, characters and logos in it, and on what ground they may be shown

To take a permission back, add "withdrawn": true to its record, or add a second record with the same picture and "withdrawn": true. Either way
the picture stays out, whatever any other record says, until no record marks it as withdrawn. When a permission changes, change its record:
two records that say different things about one picture keep it out.
"""
from __future__ import annotations
import hashlib, io, json, re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

PHOTO = {"own photo", "written permission", "open licence", "public domain"}
ARTWORK = {"rights holder's permission", "no protected artwork", "accepted by the project owner"}
FORMATS = {"WEBP": "webp", "JPEG": "jpg", "PNG": "png"}
NEEDED = ("entry_id", "file", "sha256", "credit", "source", "photo_owner", "photo_ground", "photo_proof", "artwork_owner", "artwork_ground", "artwork_proof", "commercial_use", "approved_by", "approved_on")
MAX = 1_500_000


def link(u) -> bool:
    try: s = urlsplit(u); return s.scheme == "https" and bool(s.hostname) and not s.username and not re.search(r"[\s<>\"]", u)
    except (ValueError, TypeError, AttributeError): return False


def day(v):
    try: return date.fromisoformat(v)
    except (ValueError, TypeError): return None


def problem(r: dict, folder: Path, known, today: date):
    """Why this record can't let its picture in, or (None, bytes, ending)."""
    from PIL import Image
    for k in NEEDED:
        if not isinstance(r.get(k), str) or not r[k].strip(): return f"{k} is missing"
    if r["entry_id"] not in known: return "that entry is not in the catalogue"
    if r["photo_ground"] not in PHOTO: return f"photo_ground must be one of: {', '.join(sorted(PHOTO))}"
    if r["artwork_ground"] not in ARTWORK: return f"artwork_ground must be one of: {', '.join(sorted(ARTWORK))}"
    if r["photo_ground"] == "open licence" and not (link(r.get("licence")) and str(r.get("licence_name") or "").strip()): return "an open licence needs licence (its https address) and licence_name"
    if not link(r["source"]): return "source must be an https address"
    if r["commercial_use"] not in ("yes", "no"): return "commercial_use must be yes or no"
    on = day(r["approved_on"])
    if not on or on > today: return "approved_on must be a date that has passed"
    if r.get("ends_on") and (not day(r["ends_on"]) or day(r["ends_on"]) < today): return "the permission has ended"
    if r.get("withdrawn"): return "the approval was withdrawn"
    if not re.fullmatch(r"[\w-]{1,80}\.(webp|jpe?g|png)", r["file"], re.A): return "file must be a plain picture name in this folder"
    f = folder / r["file"]
    if f.is_symlink() or not f.is_file(): return "the file is not in this folder"
    b = f.read_bytes()
    if hashlib.sha256(b).hexdigest() != r["sha256"].lower(): return "the file is not the one that was approved"
    if len(b) > MAX: return "the file is larger than 1.5 MB"
    try:
        with Image.open(io.BytesIO(b)) as im:
            im.load()
            if im.format not in FORMATS: return "the file is not a WebP, JPEG or PNG picture"
            if len(im.getexif()) or any(k in im.info for k in ("exif", "xmp", "XML:com.adobe.xmp", "photoshop", "comment")): return "the file still holds camera data, which can include a place"
            return None, b, FORMATS[im.format]
    except Exception: return "the file can't be opened as a picture"


TERMS = [k for k in NEEDED if k not in ("entry_id", "file", "sha256")] + ["licence", "licence_name", "ends_on"]


def private(folder: Path) -> bool:
    """Whether the folder is private or photos, or anywhere inside one. A Mac keeps its own temporary files in /private/tmp and /private/var."""
    for p in (folder.absolute(), folder.resolve()):
        parts = [x.lower() for x in p.parts]
        if parts[1:3] in (["private", "tmp"], ["private", "var"]): parts = parts[2:]
        if {"private", "photos"} & set(parts): return True
    return False


def disputed(records: list) -> dict[int, str]:
    """Records that another record speaks against: the place in the list, and why. The order of the records makes no difference."""
    text = lambda r, k: str(r.get(k) or "").strip().lower(); out = {}; by = {}; gone = [r for r in records if r.get("withdrawn")]
    prints, names = {text(r, "sha256") for r in gone} - {""}, {text(r, "file") for r in gone if not text(r, "sha256")} - {""}
    entries = {text(r, "entry_id") for r in gone if not text(r, "sha256") and not text(r, "file")}
    for n, r in enumerate(records):
        if text(r, "sha256") in prints or text(r, "file") in names or text(r, "entry_id") in entries: out[n] = "the approval was withdrawn"
        elif text(r, "sha256"): by.setdefault(text(r, "sha256"), []).append(n)
    for at in by.values():
        if len({json.dumps([records[n].get(k) or None for k in TERMS]) for n in at}) > 1: out |= {n: "another record says something else about the same picture" for n in at}
    return out


def approved(folder: Path, known, commercial=False, today: date | None = None) -> tuple[dict, dict, list]:
    """What may go in: {entry id: what the page shows}, {address in the build: bytes}, and why the rest stays out."""
    folder = Path(folder); today = today or date.today()
    if private(folder): raise SystemExit("The folder of approved pictures must not be part of private or photos.")
    try: records = json.loads((folder / "approvals.json").read_text(encoding="utf-8-sig"))
    except FileNotFoundError: raise SystemExit(f"{folder} has no approvals.json, so no picture in it may be published.") from None
    except ValueError: raise SystemExit("approvals.json can't be read, so no picture may be published.") from None
    if not isinstance(records, list): raise SystemExit("approvals.json must be a list of records.")
    records = [r if isinstance(r, dict) else {} for r in records]; against = disputed(records); shown, files, out, named = {}, {}, [], set()
    for n, r in enumerate(records, 1):
        at = f"record {n} ({r.get('entry_id') or 'no entry'})"; named.add(r.get("file"))
        p = against.get(n - 1) or problem(r, folder, known, today)
        if isinstance(p, str): out.append(f"{at}: {p}"); continue
        if commercial and r["commercial_use"] != "yes": out.append(f"{at}: its permission doesn't cover commercial use"); continue
        if r["entry_id"] in shown: out.append(f"{at}: this entry already has an approved picture"); continue
        _, b, end = p; name = f"pictures/{hashlib.sha256(b).hexdigest()[:20]}.{end}"; files[name] = b
        shown[r["entry_id"]] = [r["credit"], r["source"], str(r.get("note") or ""), name, *([r["licence"], r["licence_name"]] if r["photo_ground"] == "open licence" else [])]
    out += [f"{f.name}: no approval record" for f in sorted(folder.iterdir()) if f.name != "approvals.json" and f.name not in named]
    return shown, files, out
