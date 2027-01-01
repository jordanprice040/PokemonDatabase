"""What the collector rejected, and why.

A rejection counts only for the photos it was made on. Add a photo and the item is judged afresh. Elsewhere it shows up as a reminder and changes nothing.
If the collector chooses "always check this", later matches to that item must show that detail in a photo before
they can be called exact. A correction can therefore ask for more proof, but never rule an item out by itself.
"""
from __future__ import annotations
import hashlib, json, uuid
from datetime import datetime, timezone
from pathlib import Path
from . import files
from .engine import EXACT, ORDER, PROBABLE, name

REASONS = ["back", "border", "card_number", "printing", "marks", "finish", "language", "artwork", "cut", "condition", "other"]


def fingerprint(images: list[bytes]) -> list[str]: return sorted(hashlib.sha256(b).hexdigest()[:16] for b in images)


class Corrections:
    def __init__(self, path: Path, moved: dict | None = None): self.path, self.moved = path, moved or {}

    def all(self) -> list[dict]:
        if not self.path.exists(): return []
        rows = [json.loads(l) for l in self.path.read_text(encoding="utf-8").splitlines() if l.strip()]; return [r | dict(item=self.moved.get(r["item"], r["item"])) for r in rows]

    def _save(self, rows):
        files.write(self.path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))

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
        rows = self.all()
        for c in cands:
            c["rejected"], c["reminders"] = None, []
            for r in (r for r in rows if r["item"] == c["id"]):
                if photos and set(photos) <= set(r["photos"]): c["rejected"] = r; continue       # new photos are new evidence
                c["reminders"].append(r)
                shown = any(s["field"] == r["reason"] and s["source"] == "photo" for s in c["signals"])
                if r["always_check"] and c["verdict"] == EXACT and not shown:
                    c["verdict"] = PROBABLE; c["flags"].append(f"You asked to always check the {name(r['reason'])} on this item, and no photo confirms it.")
        cands.sort(key=lambda c: (c["rejected"] is not None, ORDER[c["verdict"]], -c["strength"], c["id"]))
        return cands
