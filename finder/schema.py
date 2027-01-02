"""Collectible, listing and evidence records.

Rule for every identity field: absent means unknown. Nothing downstream may treat an
unknown as a match or as a contradiction.
"""
from __future__ import annotations
import json, math
from dataclasses import dataclass, field, asdict
from datetime import date
from pathlib import Path

FIELDS = ["character", "franchise", "product", "set_name", "year", "copyright_year", "language",
          "card_number", "maker", "finish", "border", "back", "marks", "printing", "artwork", "size"]

OWN_WORDS = {"franchise"}      # the same for every entry, so its source says nothing

# How well a catalogue fact is sourced. "hand_checked" is read from a photo of a real item, and its source is OWNER instead of a link.
OWNER = "owner"
SOURCE_STATUS = ["hand_checked", "documented", "reported"]
SALE_STATUS = ["sold", "active", "ended_by_seller", "unknown"]


@dataclass
class Fact:
    value: str
    status: str            # one of SOURCE_STATUS
    source: str            # URL, or OWNER for a fact read from a real item
    also: list[str] = field(default_factory=list)          # other sources that say the same

    def __post_init__(self):
        if self.status not in SOURCE_STATUS:
            raise ValueError(f"bad source status {self.status!r}")

    def only_bulbapedia(self) -> bool: return all("bulbagarden.net" in s for s in [self.source, *self.also])


@dataclass
class Collectible:
    id: str
    title: str
    family: str                                  # items that share a layout and get compared with each other
    facts: dict[str, Fact] = field(default_factory=dict)
    images: dict[str, str] = field(default_factory=dict)   # face -> image path
    layout: str | None = None                    # named regions, see layouts.py
    notes: str = ""

    def get(self, name: str) -> str | None:
        f = self.facts.get(name)
        return f.value if f else None

    def unknown_fields(self) -> list[str]:
        return [f for f in FIELDS if f not in self.facts]

    def bulbapedia(self) -> str:
        """How far the entry rests on Bulbapedia, whose licence bars commercial use.
        "all": what the item is comes from nowhere else. "some": that is backed elsewhere, but other facts are not. "none": every fact is."""
        only = {k for k, f in self.facts.items() if f.only_bulbapedia() and k not in OWN_WORDS}
        what = next((k for k in ("character", "artwork", "product") if k in self.facts), None)
        return "none" if not only else "all" if what is None or what in only else "some"

    def to_dict(self):
        d = asdict(self) | {"unknown": self.unknown_fields(), "bulbapedia": self.bulbapedia()}
        for f in d["facts"].values(): f["also"] or f.pop("also")
        return d


@dataclass
class Listing:
    """A marketplace listing as a person saw it. The app never fetches the URL."""
    id: str
    title: str
    url: str = ""
    marketplace: str = ""
    images: list[str] = field(default_factory=list)
    price: float | None = None
    currency: str | None = None
    shipping: float | None = None                # None = not known, 0 = stated as free
    condition: str | None = None
    seller: str | None = None
    status: str = "unknown"
    sale_date: str | None = None                 # date sold or ended
    observed_at: str | None = None
    evidence: str = ""                           # what the status and price rest on
    is_fixture: bool = False

    def __post_init__(self):
        if self.status not in SALE_STATUS:
            raise ValueError(f"bad listing status {self.status!r}")
        for k in ("price", "shipping"):
            v = getattr(self, k)
            if v is not None and not (math.isfinite(v) and v >= 0): raise ValueError(f"The {k} must be zero or more.")
        if self.sale_date:
            try: d = date.fromisoformat(self.sale_date)
            except ValueError: raise ValueError("The sale date must look like 2026-01-31.") from None
            if d > date.today(): raise ValueError("The sale date is in the future.")
        if self.price is not None and not self.currency:
            raise ValueError("a price needs a currency")
        # "Sold" needs a date and something to back it, otherwise it is only a claim.
        if self.status == "sold" and not (self.sale_date and self.evidence):
            self.status = "unknown"


def load_catalog(path: str | Path) -> list[Collectible]:
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for r in rows:
        unknown = set(r["facts"]) - set(FIELDS)
        if unknown:
            raise ValueError(f"{r['id']}: unknown field names {unknown}")
        r["facts"] = {k: Fact(**v) for k, v in r["facts"].items()}
        out.append(Collectible(**r))
    if len({c.id for c in out}) != len(out):
        raise ValueError("duplicate catalogue ids")
    return out


def load_all(data: str | Path) -> list[Collectible]:
    """The entries with their own page of facts, then the checklists, then the official cards."""
    from .checklists import load
    from .tcg import cardcorpus, load as cards
    out = load_catalog(Path(data) / "catalog.json") + [c for n in ("checklists", "daiichi", "arcade", "toys") for c in load(Path(data) / f"{n}.txt")] + [c for n in ("tcg", "tcg_more") for c in cards(Path(data) / f"{n}.txt")] + [c for n in ("cardcorpus", "cardcorpus_en", "cardcorpus_more") for c in cardcorpus(Path(data) / f"{n}.txt")]
    if len({c.id for c in out}) != len(out): raise ValueError("duplicate catalogue ids")
    return out
