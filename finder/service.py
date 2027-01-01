"""Everything the page can ask for. Kept apart from HTTP so tests and the demo builder can call it."""
from __future__ import annotations
import base64, csv, json, sys, threading, time, uuid
from datetime import date
from functools import cached_property
from pathlib import Path
from . import files
from .browse import rows
from .contributions import Contributions
from .corrections import Corrections, fingerprint
from .merged import load as load_merged
from .engine import Engine, EXACT, PROBABLE, INSUFFICIENT
from .library import Library
from .looks import Looks
from .display import DisplayImages
from .profiles import Profiles
from .schema import Listing, load_all
from .vision import decode

ROOT = Path(__file__).resolve().parent.parent
MAX_IMAGES, MAX_BYTES = 6, 15_000_000
STILL = 5       # seconds without a change before a list of pictures counts as finished


def unpack(urls) -> list[bytes]:
    out = [base64.b64decode(u.split(",", 1)[-1], validate=True) for u in urls or []]
    if len(out) > MAX_IMAGES or any(len(b) > MAX_BYTES for b in out): raise ValueError("Use up to 6 photos of up to 15 MB each.")
    return out


class Service:
    looks = _next = _seen = None
    moved: dict = {}          # entries merged into another, see merged.py
    def __init__(self, private: Path | None = None):
        self.dir = private or ROOT / "private"; items = load_all(ROOT / "data"); ids = {c.id for c in items}; self.moved = load_merged(ROOT / "data", ids); self.library = Library(self.dir / "reference-images", ids, self.moved); self.engine = Engine(items, ROOT, self.library)
        if len(self.library): threading.Thread(target=self.library.prepare, daemon=True).start()        # the first start works out every picture's points
        self.corrections = Corrections(self.dir / "corrections.jsonl", self.moved); self.book = self.dir / "listings.json"; self.profiles = Profiles(self.dir, self.engine.items, self.moved)
        self.corrections.spare(); files.spare(self.book, self._parse)
        self.contributions = Contributions(self.dir, self.engine.items, self.library, self.profiles, self.moved)

    @cached_property
    def display(self):
        return DisplayImages(self.dir / "display", self.engine.items, self.moved)

    def _listed(self):
        """What the list of display pictures looked like when it was last read."""
        try: s = (self.dir / "display/index.csv").stat(); return s.st_mtime_ns, s.st_size
        except OSError: return None

    def looks_state(self) -> dict:
        """Starts reading the pictures. Others may add pictures while the app is open: a list that changed is read again once it has
        been still for a few seconds, and the earlier pictures keep answering until the new ones are ready."""
        now = self._listed()
        if self.looks is None: self._seen = now; self.looks = Looks(self.display, self.library)
        elif now and now != self._seen and not self._next and time.time() - now[0] / 1e9 > STILL:
            try: self.display = DisplayImages(self.dir / "display", self.engine.items, self.moved); self._next = Looks(self.display, self.library); self._seen = now
            except (OSError, ValueError, csv.Error) as e: print("The list of pictures could not be read just now. The earlier one is used.", e, file=sys.stderr)
        if self._next and (self._next.state()["ready"] or not self.looks.ready): self.looks, self._next = self._next, None
        return self.looks.state()

    def look(self, images: list[bytes]) -> list[dict]:
        """Pictures like the photo, for the Scan page. Suggestions only, see looks.py."""
        if len(images) != 1: raise ValueError("Use one photo.")
        return self.looks.find(images[0]) if self.looks else []

    def catalog(self) -> dict:
        """Short rows to search and sort by, see browse.py. The full facts of one entry come from item()."""
        return rows(self.engine.items.values()) | dict(private=[i for i in self.engine.items if i in (self.engine.library or ())], display=self.display.credits, merged=self.moved)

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
    @staticmethod
    def _parse(text: str) -> list[dict]:
        rows = json.loads(text)
        if not isinstance(rows, list) or not all(isinstance(r, dict) and {"id", "title", "images"} <= r.keys() and isinstance(r["images"], list) for r in rows): raise ValueError("not a list of listings")
        return rows

    def _rows(self): return files.read_twice(self.book, self._parse) or []

    def _write(self, rows):
        files.write_twice(self.book, json.dumps(rows, ensure_ascii=False, indent=1))

    def add_listing(self, d: dict, images: list[bytes]) -> dict:
        url = (d.get("url") or "").strip()
        if url and not url.lower().startswith(("https://", "http://")): raise ValueError("The link must start with http:// or https://.")
        num = lambda k: None if d.get(k) in (None, "") else float(d[k])
        l = Listing(id=uuid.uuid4().hex[:10], title=(d.get("title") or "").strip()[:300], url=url, marketplace=(d.get("marketplace") or "")[:60], price=num("price"), currency=(d.get("currency") or None),
                    shipping=num("shipping"), condition=d.get("condition") or None, seller=d.get("seller") or None, status=d.get("status") or "unknown", sale_date=d.get("sale_date") or None,
                    observed_at=date.today().isoformat(), evidence=(d.get("evidence") or "")[:300])
        if not l.title: raise ValueError("Add the listing title.")
        for b in images: decode(b)          # refuse an unreadable photo before anything is saved
        rows = self._rows()                 # and a damaged list, before its photos are
        (self.dir / "photos").mkdir(parents=True, exist_ok=True)
        for i, b in enumerate(images):
            p = self.dir / "photos" / f"{l.id}-{i}.img"; p.write_bytes(b); l.images.append(p.name)
        self._write(rows + [l.__dict__]); return l.__dict__

    def remove_listing(self, lid: str):
        """The list is saved first. The other way round, a save that fails would leave a listing without its photos."""
        rows = self._rows(); self._write([r for r in rows if r["id"] != lid])
        for n in (n for r in rows if r["id"] == lid for n in r["images"]):
            try: files.gone(self.dir / "photos" / Path(n).name)
            except OSError as e: print("The listing is gone. Its photo could not be deleted:", e, file=sys.stderr)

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
