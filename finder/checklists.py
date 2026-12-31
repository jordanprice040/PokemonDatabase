"""Turns data/checklists.txt into catalogue entries. The format is explained at the top of that file.

These entries are facts with a link and no picture. They can be searched by text, and they warn that a photo match has unpictured neighbours,
but a photo can never be matched to them.
"""
from __future__ import annotations
import re
from pathlib import Path
from .names import EN, characters
from .schema import FIELDS, OWNER, Collectible, Fact

NO_PHOTO = "No verified image, so photos cannot be matched to it."


def _facts(text: str) -> dict[str, str]:
    out = {}
    for part in filter(None, (p.strip() for p in text.split(";"))):
        k, _, v = part.partition(" ")
        if k not in FIELDS or not v.strip(): raise ValueError(f"bad fact {part!r}")
        out[k] = v.strip()
    return out


def _backing(text: str) -> tuple:
    """(url, facts to back, facts to state, ranges) from "url | fact; fact value | 1-9, E1-E3"."""
    url, what, *rng = (x.strip() for x in text.split("|")); back, state = [], {}
    if url != OWNER and not url.startswith("https://"): raise ValueError(f"bad source {url!r}")
    for part in filter(None, (p.strip() for p in what.split(";"))):
        k, _, v = part.partition(" ")
        if k not in FIELDS and part != "name": raise ValueError(f"bad fact {part!r}")
        if v: state[k] = v.strip()
        else: back.append(k)
    ranges = []
    for r in filter(None, (x.strip() for x in (rng[0] if rng else "").split(","))):
        two = re.fullmatch(r"(?P<p>.*?)(\d+)-(?P=p)(\d+)", r)                                     # E1-E3, or 1-2-007-1-2-009
        m, n = (re.fullmatch(r"(.*?)(\d+)", x) for x in ((two["p"] + two[2], two["p"] + two[3]) if two else (r, r)))
        if not m or not two and re.fullmatch(r"\D*\d+-\D*\d+", r): raise ValueError(f"bad range {r!r}")
        ranges.append((m[1], int(m[2]), int(n[2])))
    return url, back, state, ranges


def _in(ranges, n):
    m = re.fullmatch(r"(.*?)(\d+)", n)
    return not ranges or bool(m) and any(m[1] == p and a <= int(m[2]) <= b for p, a, b in ranges)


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

    def close():                                                                                  # a source that backs nothing is a typing error
        for i, b in enumerate(st["backing"] if st else []):
            if i not in st["used"]: raise ValueError(f"{path}: {st['key']}: nothing in the set matches {b[0]} {b[1:]}")
    for ln, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"): continue
        try:
            if line[0] == "@":
                close()
                key, fam, url, title = (x.strip() for x in line[1:].split("|"))
                st = dict(key=key, fam=fam, url=url, title=title, base={}, notes=[], vers=[{}], extra={}, old="", skip=set(), num="card", suffix="", status="hand_checked" if url == OWNER else "documented", backing=[], used=set()); continue
            c, rest = line[0], line[1:].strip()
            if c == "=": st["base"] = _facts(rest)
            elif c == "?": st["notes"].append(rest)
            elif c == "+": st["vers"] = [_facts(v) for v in rest.split("|")]
            elif c == "&": st["backing"].append(_backing(rest))
            elif c == "~": st["extra"] = _facts(rest)
            elif line.startswith("skip "): st["skip"] = {x.strip() for x in line[5:].split(",")}
            elif line.startswith("list "): st["num"] = line[5:].strip()
            elif line.startswith("id "): st["old"] = line[3:].strip()
            elif line.startswith("suffix "): st["suffix"] = line[7:].strip()
            elif line.startswith("status "): st["status"] = line[7:].strip()
            else:
                for n, name in _cards(line):
                    if n not in st["skip"]: out += _entries(st, n, name)
        except (ValueError, IndexError, TypeError) as e: raise ValueError(f"{path}:{ln}: {e}") from None
    close()
    return out


def _entries(st, n, name):
    was = re.fullmatch(r"(.*\S) \{was (.+)\}", name); name, first = (was[1], was[2]) if was else (name, name)       # the id keeps the name it was first saved under
    who = " / ".join(characters(name)); shown = name.replace("/", " / ")
    for v in st["vers"]:
        f = st["base"] | st["extra"] | v; notes = list(st["notes"])
        if who: f["character"] = who
        if shown != who: f.setdefault("artwork", shown)
        num = n + st["suffix"]
        if st["num"] == "card": f.setdefault("card_number", num)
        elif st["num"] == "index": notes.append(f"Number {n} in the published checklist.")
        tail = ", ".join(f[k] if k not in ("back", "border") else f"{f[k]} {k}" for k in list(v) + [k for k in st["extra"] if k in ("finish", "printing", "artwork", "marks")] if k not in ("card_number",) and not (k == "border" and "printing" in v))
        facts = {k: Fact(x, st["status"], st["url"]) for k, x in f.items()}
        for i, (url, back, state, ranges) in enumerate(st["backing"]):
            state = {k: (str(EN.index(f["character"]) + 1).zfill(3) if x == "dex" and f.get("character") in EN else x) for k, x in state.items()}
            if "dex" in state.values() or not _in(ranges, n) or any(k in facts and facts[k].value != x for k, x in state.items()): continue
            st["used"].add(i)
            for k in (["character", "artwork"] if shown == f.get("artwork") else ["character"]) if "name" in back else []:
                if k in facts: facts[k].also.append(url)
            for k in [*back, *state]:
                if k in facts: facts[k].also.append(url)
                elif k in state: facts[k] = Fact(state[k], "hand_checked" if url == OWNER else "documented", url)
        title = f"{st['title'].rstrip(',')} {shown}" + (f" {num}" if st["num"] == "card" else "") + (f" ({tail})" if tail else "")
        yield Collectible(id="-".join(filter(None, [st["key"], _slug(n if re.search(r"\d[a-z]?$", n) else f"{n} {first}"), _slug(st["extra"].get("finish", "")), _slug(st["old"]), *(_slug(x) for x in v.values())])), title=title, family=st["fam"],
                          facts=facts, notes=" ".join([*notes, NO_PHOTO]))
