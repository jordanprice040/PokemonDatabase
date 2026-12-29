"""Everything the page can ask for. Kept apart from HTTP so tests and the demo builder can call it."""
from __future__ import annotations
import base64, json, threading, uuid
from datetime import date
from pathlib import Path
from .corrections import Corrections, fingerprint
from .engine import Engine, EXACT, PROBABLE, INSUFFICIENT
from .library import Library
from .schema import Listing, load_all
from .vision import decode

ROOT = Path(__file__).resolve().parent.parent
MAX_IMAGES, MAX_BYTES = 6, 15_000_000


def unpack(urls) -> list[bytes]:
    out = [base64.b64decode(u.split(",", 1)[-1], validate=True) for u in urls or []]
    if len(out) > MAX_IMAGES or any(len(b) > MAX_BYTES for b in out): raise ValueError("Use up to 6 photos of up to 15 MB each.")
    return out


class Service:
    def __init__(self, private: Path | None = None):
        self.dir = private or ROOT / "private"; items = load_all(ROOT / "data"); self.library = Library(self.dir / "reference-images", {c.id for c in items}); self.engine = Engine(items, ROOT, self.library)
        if len(self.library): threading.Thread(target=self.library.prepare, daemon=True).start()        # the first start works out every picture's points
        self.corrections = Corrections(self.dir / "corrections.jsonl"); self.book = self.dir / "listings.json"

    def catalog(self) -> dict:
        """Titles only, as short rows: id, title, set, has a picture. The full facts of one entry come from item()."""
        sets, at, rows = [], {}, []
        for c in self.engine.items.values():
            f = next(iter(c.facts.values())); name = c.get("product") or c.title
            if c.get("set_name") and c.get("set_name") not in name: name += ", " + c.get("set_name")
            if c.get("year") and str(c.get("year")) not in name: name += f" ({c.get('year')})"
            if name not in at: at[name] = len(sets); sets.append(dict(name=name, url=f.source, reported=f.status == "reported", notes=c.notes, count=0))
            sets[at[name]]["count"] += 1; rows.append([c.id, c.title, at[name], int(bool(c.images))])
        return dict(sets=sets, items=rows)

    def unsure(self): return json.loads((ROOT / "data/unsure.json").read_text(encoding="utf-8"))

    def item(self, iid: str) -> dict:
        if iid not in self.engine.items: raise ValueError("Unknown item.")
        return self.engine.items[iid].to_dict()

    def search(self, images: list[bytes], text: str) -> dict:
        r = self.engine.identify(images, text); fp = fingerprint(images); r["candidates"] = self.corrections.apply(r["candidates"], fp); r["photo_ids"] = fp
        live = [c for c in r["candidates"] if not c["rejected"]]
        if len(live) != len(r["candidates"]) or (r["outcome"]["verdict"] == EXACT and live and live[0]["verdict"] != EXACT):
            r["outcome"] = self.engine._outcome(live, images, True, r["more"], r["part"])
            if len(live) != len(r["candidates"]) and r["outcome"]["verdict"] == "lookalike": r["outcome"]["text"] = "You rejected the match, and no other known version fits."
        return r

    # ---- listings the person has saved -------------------------------------------------
    def _rows(self): return json.loads(self.book.read_text(encoding="utf-8")) if self.book.exists() else []

    def _write(self, rows):
        self.dir.mkdir(parents=True, exist_ok=True); tmp = self.book.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8"); tmp.replace(self.book)

    def add_listing(self, d: dict, images: list[bytes]) -> dict:
        url = (d.get("url") or "").strip()
        if url and not url.lower().startswith(("https://", "http://")): raise ValueError("The link must start with http:// or https://.")
        num = lambda k: None if d.get(k) in (None, "") else float(d[k])
        l = Listing(id=uuid.uuid4().hex[:10], title=(d.get("title") or "").strip()[:300], url=url, marketplace=(d.get("marketplace") or "")[:60], price=num("price"), currency=(d.get("currency") or None),
                    shipping=num("shipping"), condition=d.get("condition") or None, seller=d.get("seller") or None, status=d.get("status") or "unknown", sale_date=d.get("sale_date") or None,
                    observed_at=date.today().isoformat(), evidence=(d.get("evidence") or "")[:300])
        if not l.title: raise ValueError("Add the listing title.")
        for b in images: decode(b)          # refuse an unreadable photo before anything is saved
        (self.dir / "photos").mkdir(parents=True, exist_ok=True)
        for i, b in enumerate(images):
            p = self.dir / "photos" / f"{l.id}-{i}.img"; p.write_bytes(b); l.images.append(p.name)
        self._write(self._rows() + [l.__dict__]); return l.__dict__

    def remove_listing(self, lid: str):
        rows = self._rows()
        for r in rows:
            if r["id"] == lid:
                for n in r["images"]: (self.dir / "photos" / Path(n).name).unlink(missing_ok=True)
        self._write([r for r in rows if r["id"] != lid])

    def compare(self, target: str, want=()) -> list[dict]:
        if target not in self.engine.items: raise ValueError("Unknown item.")
        return [self._judge_saved(target, r, want) for r in self._rows()]

    def _judge_saved(self, target, r, want):
        """One damaged listing must not take the others down with it."""
        l = Listing(**r)
        try: return self.judge(target, l, [(self.dir / "photos" / n).read_bytes() for n in r["images"]], want)
        except (ValueError, OSError):
            row = self.engine.check_listing(target, l, [], want); row["flags"].append("A saved photo could not be opened, so nothing was checked. Remove this listing and add it again.")
            row["verdict"] = INSUFFICIENT; row.update(rejected=None, reminders=[])
            return dict(listing=l.__dict__, group="unverified", match=row, counts_as_comp=False, photo_ids=[])

    def judge(self, target, listing, images, want=()):
        row = self.engine.check_listing(target, listing, images, want); self.corrections.apply([row], fingerprint(images))
        group = {"sold": "sold", "active": "active", "ended_by_seller": "ended"}.get(listing.status, "unverified")
        return dict(listing=listing.__dict__, group=group, match=row, counts_as_comp=group == "sold" and row["verdict"] == EXACT and not row["rejected"], photo_ids=fingerprint(images))
