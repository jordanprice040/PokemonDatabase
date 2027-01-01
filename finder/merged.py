"""Entries that were merged into another, because both turned out to be the same item. Saved collections hold entry ids, so they follow this list.

data/merged.json maps each id that is gone to the one that took its place. web/store.js follows it in the same way.
"""
from __future__ import annotations
import json, re
from pathlib import Path

ID = re.compile(r"[a-z0-9][a-z0-9-]{0,199}")
COUNTS = ("title", "added", "qty", "keep", "priority")          # what two records of one item may differ in and still be added together
ONE_COPY = ("photo", "paid", "value")          # what belongs to particular copies, so adding two records together would lose or blur it


def check(to: dict, known) -> dict:
    """Every id with the entry it ends at, however often that one was merged again. A mistake stops the app and the build, before anyone's collection could follow it."""
    if not isinstance(to, dict): raise ValueError("merged.json must map old ids to new ones.")
    out = {}
    for old, new in to.items():
        if not ID.fullmatch(old) or old.startswith("own-") or old.isdigit(): raise ValueError(f"merged.json: {old!r} can't be an entry id.")
        if old in known: raise ValueError(f"merged.json: {old} is still in the catalogue. Take the entry out, or this line.")
        seen = {old}
        while isinstance(new, str) and new in to and new not in seen: seen.add(new); new = to[new]
        if not isinstance(new, str) or new in seen: raise ValueError(f"merged.json: {old} leads back to itself or nowhere.")
        if new not in known: raise ValueError(f"merged.json: {old} leads to {new}, which is not in the catalogue.")
        out[old] = new
    return out


def load(data: str | Path, known) -> dict: return check(json.loads((Path(data) / "merged.json").read_text(encoding="utf-8")), known)


def _join(k, a: dict, b: dict) -> dict | None:
    """Two records of one item as one, or None when that would lose anything the owner wrote, or say it of a copy it isn't about."""
    rest = lambda r: {x: v for x, v in r.items() if x not in COUNTS and v not in (None, "")}
    if rest(a) != rest(b) or k == "owned" and any(a.get(x) is not None for x in ONE_COPY): return None
    first = min(a["added"], b["added"])
    if k == "wanted": return a | dict(added=first, priority=min(a["priority"], b["priority"], key=["high", "normal", "low"].index))
    qty = (a.get("qty") or 1) + (b.get("qty") or 1); safe = lambda r: min(r.get("qty") or 1, r.get("keep") or 1)
    return None if qty > 9999 else a | dict(added=first, qty=qty, keep=safe(a) + safe(b))          # the copies that were spare before are the ones that are spare now


def follow(p: dict, to: dict, title) -> dict:
    """The profile with every merged id replaced. Nothing is ever dropped: when both entries are saved and their details differ, both records stay, the old one under its old id.

    title gives an entry's title, or None. The profile passed in is left alone."""
    if not to: return p
    p = dict(p)
    for k in ("owned", "wanted"):
        was, out = dict(p[k]), {}
        for i in list(was):
            new = to.get(i)
            if not new: out[i] = was[i]; continue
            there = out if new in out else was if new in was else None
            r = was[i] if there is None else _join(k, there[new], was[i])
            if r is None: out[i] = was[i]
            elif there is None: out[new] = r | dict(title=title(new) or r["title"])
            else: there[new] = r
        p[k] = out
    now = lambda i: i if i not in to or i in p["owned"] or i in p["wanted"] else to[i]
    def binder(b):
        b, have, slots = dict(b), {i for i in b["slots"] if i and now(i) == i}, []
        for i in b["slots"]:
            new = now(i) if i else None
            if new != i: new = None if new in have else new; have.add(new)          # the item already has a pocket here. This one is left empty, so the others stay where they are
            slots.append(new)
        while slots and slots[-1] is None: slots.pop()
        b |= dict(slots=slots, picks={d: now(i) for d, i in b["picks"].items()}) if "picks" in b else dict(slots=slots)
        if (b.get("look") or {}).get("front"): b["look"] = b["look"] | dict(front=now(b["look"]["front"]))
        return b
    p["binders"] = [binder(b) for b in p["binders"]]; return p
