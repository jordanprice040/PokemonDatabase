"""Turns data/checklists.txt into catalogue entries. The format is explained at the top of that file.

These entries are facts with a link and no picture. They can be searched by text, and they warn that a photo match has unpictured neighbours,
but a photo can never be matched to them.
"""
from __future__ import annotations
import re
from pathlib import Path
from .names import EN, characters
from .schema import FIELDS, Collectible, Fact

NO_PHOTO = "No verified image, so photos cannot be matched to it."


def _facts(text: str) -> dict[str, str]:
    out = {}
    for part in filter(None, (p.strip() for p in text.split(";"))):
        k, _, v = part.partition(" ")
        if k not in FIELDS or not v.strip(): raise ValueError(f"bad fact {part!r}")
        out[k] = v.strip()
    return out


def _span(s: str) -> list[int]:
    a, _, b = s.strip().partition("-"); a, b = int(a), int(b or a)
    if b < a: raise ValueError(f"bad range {s!r}")
    return list(range(a, b + 1))


def _cards(line: str):
    """(printed number, name) for one card line."""
    if re.fullmatch(r"[\d\s=;,-]+", line):
        for part in filter(None, (p.strip() for p in line.split(";"))):
            left, right = part.split("="); nums = _span(left); dex = [n for r in right.split(",") for n in _span(r)]
            if len(nums) != len(dex): raise ValueError(f"{part!r}: {len(nums)} numbers for {len(dex)} Pokémon")
            yield from ((str(n), EN[d - 1]) for n, d in zip(nums, dex))
        return
    head, _, rest = line.partition(": "); names = [n.strip() for n in rest.split("|" if "|" in rest else ",")]
    m = re.fullmatch(r"(.*?)(\d+)([a-z]?)", head.strip())
    if not m and names != [""] and len(names) == 1: yield head.strip(), names[0]; return        # a number that can't be counted up, such as 07-★
    if not m or not all(names) or (m[3] and len(names) > 1): raise ValueError(f"cannot read line {line[:60]!r}")
    for i, n in enumerate(names): yield f"{m[1]}{int(m[2]) + i:0{len(m[2])}d}{m[3]}", n


def _slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower().replace("♀", "-f").replace("♂", "-m").replace("★", "-star").replace("☆", "-open-star")).strip("-")


def load(path: str | Path) -> list[Collectible]:
    out, st = [], None
    for ln, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"): continue
        try:
            if line[0] == "@":
                key, fam, url, title = (x.strip() for x in line[1:].split("|"))
                st = dict(key=key, fam=fam, url=url, title=title, base={}, notes=[], vers=[{}], extra={}, skip=set(), num="card", suffix="", status="documented"); continue
            c, rest = line[0], line[1:].strip()
            if c == "=": st["base"] = _facts(rest)
            elif c == "?": st["notes"].append(rest)
            elif c == "+": st["vers"] = [_facts(v) for v in rest.split("|")]
            elif c == "~": st["extra"] = _facts(rest)
            elif line.startswith("skip "): st["skip"] = {x.strip() for x in line[5:].split(",")}
            elif line.startswith("list "): st["num"] = line[5:].strip()
            elif line.startswith("suffix "): st["suffix"] = line[7:].strip()
            elif line.startswith("status "): st["status"] = line[7:].strip()
            else:
                for n, name in _cards(line):
                    if n not in st["skip"]: out += _entries(st, n, name)
        except (ValueError, IndexError, TypeError) as e: raise ValueError(f"{path}:{ln}: {e}") from None
    return out


def _entries(st, n, name):
    who = " / ".join(characters(name)); shown = name.replace("/", " / ")
    for v in st["vers"]:
        f = st["base"] | st["extra"] | v; notes = list(st["notes"])
        if who: f["character"] = who
        if shown != who: f.setdefault("artwork", shown)
        num = n + st["suffix"]
        if st["num"] == "card": f.setdefault("card_number", num)
        elif st["num"] == "index": notes.append(f"Number {n} in the published checklist.")
        tail = ", ".join(f[k] if k not in ("back", "border") else f"{f[k]} {k}" for k in list(v) + [k for k in st["extra"] if k in ("finish", "printing", "artwork", "marks")] if k not in ("card_number",) and not (k == "border" and "printing" in v))
        title = f"{st['title'].rstrip(',')} {shown}" + (f" {num}" if st["num"] == "card" else "") + (f" ({tail})" if tail else "")
        yield Collectible(id="-".join(filter(None, [st["key"], _slug(n if re.search(r"\d[a-z]?$", n) else f"{n} {name}"), _slug(st["extra"].get("finish", "")), *(_slug(x) for x in v.values())])), title=title, family=st["fam"],
                          facts={k: Fact(x, st["status"], st["url"]) for k, x in f.items()}, notes=" ".join([*notes, NO_PHOTO]))
