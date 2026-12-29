"""One file with every profile and every photo in it, so a collection can move from this computer to the website. web/store.js reads it."""
from __future__ import annotations
import base64, json
from datetime import date
from .profiles import Profiles

FORMAT, VERSION = "collection-backup", 1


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
