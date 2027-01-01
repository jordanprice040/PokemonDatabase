"""What the collector rejected, and why.

A rejection counts only for the photos it was made on. Add a photo and the item is judged afresh. Elsewhere it shows up as a reminder and changes nothing.
If the collector chooses "always check this", later matches to that item must show that detail in a photo before
they can be called exact. A correction can therefore ask for more proof, but never rule an item out by itself.
"""
from __future__ import annotations
import hashlib, json, sys, uuid
from datetime import datetime, timezone
from pathlib import Path
from . import files
from .engine import EXACT, ORDER, PROBABLE, name

REASONS = ["back", "border", "card_number", "printing", "marks", "finish", "language", "artwork", "cut", "condition", "other"]


def _parse(text: str) -> list[dict]:
    """One correction a line. With none left, _save writes an empty line, so that an empty file always means damage."""
    rows = [json.loads(l) for l in text.split("\n") if l.strip()]          # not splitlines, which also breaks at odd characters a pasted note can hold
    if not all(isinstance(r, dict) and {"id", "at", "item", "reason", "photos", "always_check"} <= r.keys() and r["reason"] in REASONS and isinstance(r["photos"], list) for r in rows): raise ValueError("not a list of corrections")
    return rows


def fingerprint(images: list[bytes]) -> list[str]: return sorted(hashlib.sha256(b).hexdigest()[:16] for b in images)


class Corrections:
    def __init__(self, path: Path, moved: dict | None = None): self.path, self.moved = path, moved or {}

    def all(self) -> list[dict]:
        rows = files.read_twice(self.path, _parse) or []; return [r | dict(item=self.moved.get(r["item"], r["item"])) for r in rows]

    def _save(self, rows):
        files.write_twice(self.path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows) or "\n")

    def spare(self): files.spare(self.path, _parse)

    def reject(self, item_id: str, reason: str, photos: list[str], note="", verdict="") -> dict:
        if reason not in REASONS: raise ValueError(f"unknown reason {reason!r}")
        if not photos: raise ValueError("a rejection needs the photos it was made on")
        r = dict(id=uuid.uuid4().hex[:10], at=datetime.now(timezone.utc).isoformat(timespec="seconds"), item=item_id, reason=reason, note=note[:500], photos=photos, verdict_shown=verdict, always_check=False)
        self._save(self.all() + [r]); return r

    def set_always_check(self, cid: str, on: bool):
        rows = self.all(); hit = [r for r in rows if r["id"] == cid]
        if not hit: raise KeyError(cid)
        hit[0]["always_check"] = bool(on); self._save(rows); return hit[0]

    def undo(self, cid: str): self._save([r for r in self.all() if r["id"] != cid])

    def apply(self, cands: list[dict], photos: list[str]) -> list[dict]:
        try: rows = self.all()
        except ValueError as e: rows = None; print(e, file=sys.stderr)          # a search still works without them, but is held back below
        for c in cands:
            c["rejected"], c["reminders"] = None, []
            if rows is None:
                if c["verdict"] == EXACT: c["verdict"] = PROBABLE; c["flags"].append("The file with your corrections is damaged, so the app can't tell whether you asked to check something on this item.")
                continue
            for r in (r for r in rows if r["item"] == c["id"]):
                if photos and set(photos) <= set(r["photos"]): c["rejected"] = r; continue       # new photos are new evidence
                c["reminders"].append(r)
                shown = any(s["field"] == r["reason"] and s["source"] == "photo" for s in c["signals"])
                if r["always_check"] and c["verdict"] == EXACT and not shown:
                    c["verdict"] = PROBABLE; c["flags"].append(f"You asked to always check the {name(r['reason'])} on this item, and no photo confirms it.")
        cands.sort(key=lambda c: (c["rejected"] is not None, ORDER[c["verdict"]], -c["strength"], c["id"]))
        return cands
