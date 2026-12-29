"""Reads the first sheet of an .xlsx file as rows of text, with nothing beyond the standard library."""
from __future__ import annotations
import io, re, zipfile
from posixpath import join, normpath
from xml.etree import ElementTree as ET

M, R = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}", "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
MAX_PART, MAX_ROWS, MAX_COLS = 60_000_000, 5000, 60


def _text(e) -> str:          # skips the reading aids (rPh) that Japanese spreadsheets keep beside kanji
    return "".join(t.text or "" for x in e for t in ([x] if x.tag == M + "t" else x.findall(M + "t") if x.tag == M + "r" else []))


def read(data: bytes) -> dict:
    try:
        z = zipfile.ZipFile(io.BytesIO(data)); names = set(z.namelist())
        def part(n):
            if z.getinfo(n).file_size > MAX_PART: raise ValueError("That spreadsheet is too large.")
            return ET.fromstring(z.read(n))
        sheet = part("xl/workbook.xml").find(f"{M}sheets/{M}sheet"); rels = {r.get("Id"): r.get("Target") for r in part("xl/_rels/workbook.xml.rels")}
        target = rels[sheet.get(R + "id")]; path = target.lstrip("/") if target.startswith("/") else normpath(join("xl", target))
        shared = [_text(s) for s in part("xl/sharedStrings.xml").findall(M + "si")] if "xl/sharedStrings.xml" in names else []; rows = []
        for r in part(path).iter(M + "row"):
            out = []
            for c in r.findall(M + "c"):
                at = 0
                for ch in re.match(r"[A-Z]+", c.get("r") or "")[0] if c.get("r") else "": at = at * 26 + ord(ch) - 64
                at = at - 1 if at else len(out)
                if at >= MAX_COLS: continue
                v = c.find(M + "v"); kind = c.get("t"); s = _text(c.find(M + "is")) if kind == "inlineStr" else "" if v is None or kind == "e" else shared[int(v.text)] if kind == "s" else v.text or ""
                out += [""] * (at + 1 - len(out)); out[at] = s.strip()
            if any(out): rows.append(out)
            if len(rows) > MAX_ROWS: raise ValueError(f"Import up to {MAX_ROWS:,} rows at a time.")
        return dict(sheet=sheet.get("name"), rows=rows)
    except (zipfile.BadZipFile, KeyError, AttributeError, IndexError, TypeError, ET.ParseError) as e: raise ValueError("That file could not be read. Save it as .xlsx or CSV and try again.") from e
