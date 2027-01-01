"""Looks through a finished website build, or a folder of code meant for others, for anything that must stay private.

python web/check_public.py                             the build in dist/
python web/check_public.py --out FOLDER                another build
python web/check_public.py --pictures FOLDER           a build with pictures, held against the approval records in FOLDER
python web/check_public.py --pictures FOLDER --commercial    the same for a commercial build
python web/check_public.py --code FOLDER               a folder of code, such as a release candidate
Add --against FOLDER (more than once if needed) to compare every file with what is in FOLDER, for example private or photos.

build_site.py runs the same check on every build and stops if it finds something. It lists what it found and ends with 1.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT / "web")]
from icons import icons, is_ours

PLAIN = {"index.html", "favicon.ico", "icon-180.png", "icon-192.png", "icon-512.png", "manifest.webmanifest", "sw.js", "_headers", "data/index.json", "data/unsure.json", "data/guides.json", "data/pictures.json", "data/tcg-LICENSE.txt",
         "fonts/gabarito.woff2", "fonts/gabarito-LICENSE.txt", "shell.js", "core.js", "library.js", "guide.js", "review.js", "look.css", "library.css", "guide.css", "catalogue.js", "store.js", "xlsx.js", "site.js", "site.css",
         "clues.js", "scan.js", "reader.js", *(f"reader/{n}" for n in ("ort.wasm.min.js", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm", "find.onnx", "read.onnx", "letters.txt", "LICENSE-onnxruntime.txt", "LICENSE-paddleocr.txt"))}
PICTURE = (b"\x89PNG", b"\xff\xd8\xff", b"RIFF", b"GIF8", b"\0\0\1\0", b"BM", b"II*\0", b"MM\0*")
TEXT = {".html", ".js", ".css", ".json", ".txt", ".webmanifest", ".md", ".py", ".csv", ".bat", ".tsv", ".cjs", ""}
PRIVATE = {"a folder on somebody's computer": rb"[A-Za-z]:(?:\\\\?|/)Users(?:\\\\?|/)(?!you\b|name\b)\w|/(?:home|Users|mnt|sessions)/[a-z][\w-]+/|OneDrive[\\/]",
           "an email address": rb"[\w.+-]+@(?:gmail|outlook|hotmail|yahoo|icloud|proton(?:mail)?)\.\w+",
           "the name of a private picture file": rb"\b[0-9a-f]{64}\.webp\b",
           "a saved collection": rb'"owned"\s*:\s*\{\s*"[^"]+"\s*:\s*\{[^}]*"added"',
           "a backup file": rb'"format"\s*:\s*"collection-backup',
           "a picture written into the text": rb"data:image/(?:png|jpe?g|webp|gif);base64,[A-Za-z0-9+/]{400}",
           "source research notes": rb"what_would_resolve_it|replacement_priority|photo_proof|artwork_proof|rights_class"}
# What a few files of the code hold on purpose. The examples are drawn by web/build_demo.py from the drawn test cards, and pictures.py names its own fields.
MEANT = {("data/demo.json", "a picture written into the text"), ("web/demo.html", "a picture written into the text"), ("web/demo.html", "a saved collection"), ("web/pictures.py", "source research notes")}
ARCHIVE = {".zip", ".tgz", ".gz", ".7z", ".rar", ".tar", ".pdf", ".bak", ".old", ".part", ".tmp", ".log", ".sqlite", ".db"}


def seen(folders) -> dict:
    """The fingerprint of every file in the private folders. Small text files are left out: an empty or one-line file proves nothing."""
    out = {}
    for top in folders:
        for at, _, names in os.walk(top):
            for n in names:
                f = Path(at) / n
                try:
                    if f.stat().st_size >= 64: out[hashlib.sha256(f.read_bytes()).hexdigest()] = f"{Path(top).name}/{f.relative_to(top).as_posix()}"
                except OSError: raise SystemExit(f"{f} can't be read, so the check can't be trusted. Close whatever is using it and run it again.") from None
    return out


def look(folder: Path, build=True, against=(), pictures=None, shown=None, commercial=False) -> list[str]:
    """Everything wrong with a folder. pictures: the addresses in a build that approval records allow, with their fingerprints.
    shown: what the build must say about them, entry by entry. commercial: the build must leave out what bars commercial use."""
    folder = Path(folder); bad = []; private = seen(against); pictures = pictures or {}
    for f in sorted(p for p in folder.rglob("*") if not p.is_dir() or p.is_symlink()):
        name = f.relative_to(folder).as_posix()
        if f.is_symlink(): bad.append(f"{name}: a link to another place"); continue
        b = f.read_bytes(); h = hashlib.sha256(b).hexdigest(); allowed = pictures.get(name) == h
        if h in private and not allowed: bad.append(f"{name}: the same as the private file {private[h]}")
        if f.suffix.lower() in ARCHIVE: bad.append(f"{name}: a file of a kind that doesn't belong here")
        if build:
            if name.startswith("pictures/"):
                if not allowed: bad.append(f"{name}: a picture without an approval record")
            elif name not in PLAIN and not re.fullmatch(r"data/(?:facts-)?[a-z]+(?:-\d+)?\.json", name): bad.append(f"{name}: not a file the website is made of")
            elif name in icons(): bad += [] if b == icons()[name] else [f"{name}: not the website's own icon"]
            elif b.startswith(PICTURE): bad.append(f"{name}: a picture under another name")
            if commercial and re.fullmatch(r"data/(?:facts-)?bulbapedia[a-z]*(?:-\d+)?\.json", name): bad.append(f"{name}: its licence bars commercial use")
        elif re.search(r"(?:^|/)(?:private|photos|profiles|mine|display|reference-images|overnight|__pycache__|dist|\.git|\.venv|node_modules|Oddbinder-backups[^/]*|_to_delete)(?:/|$)", name): bad.append(f"{name}: a folder that stays on the owner's computer")
        elif name == "web/favicon.ico": bad += [] if is_ours(b) else [f"{name}: not the website's own icon"]
        elif b.startswith(PICTURE) and not name.startswith("data/refs/"): bad.append(f"{name}: a picture")
        if f.suffix.lower() in TEXT and name not in ("web/check_public.py",):
            for what, rule in PRIVATE.items():
                if not build and name.startswith("tests/"): continue     # tests make up examples of these
                if not build and (name, what) in MEANT: continue
                if m := re.search(rule, b): bad.append(f"{name}: {what} ({m[0][:60].decode('utf-8', 'replace')})")
    if build:
        want, got = shown or {}, {}
        try: got = json.loads((folder / "data/pictures.json").read_text(encoding="utf-8")) if (folder / "data/pictures.json").exists() else {}
        except ValueError: pass
        if not isinstance(got, dict): got = {}
        for k in sorted({*want, *got}):       # the right picture beside the wrong entry, or with another credit, is as wrong as an unknown one
            if k not in want: bad.append(f"data/pictures.json: {k} has a picture without an approval record")
            elif got.get(k) != want[k]: bad.append(f"data/pictures.json: {k} is not shown the way its approval record says" if k in got else f"data/pictures.json: the approved picture of {k} is missing")
        bad += [f"{n}: an approved picture that is missing from the build" for n in sorted(pictures) if not (folder / n).is_file()]
    return bad


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("--out", type=Path, default=ROOT / "dist"); a.add_argument("--code", type=Path); a.add_argument("--against", type=Path, action="append", default=[]); a.add_argument("--pictures", type=Path); a.add_argument("--commercial", action="store_true")
    a = a.parse_args(); where = a.code or a.out
    for f in (where, *a.against):
        if not f.is_dir(): raise SystemExit(f"{f} is not a folder.")
    allow, shown = {}, {}
    if a.pictures:
        sys.path[:0] = [str(ROOT)]
        from finder.schema import load_all
        from pictures import approved
        there = {k for f in (where / "data").glob("facts-*.json") for k in json.loads(f.read_text(encoding="utf-8"))["items"]}       # a build can leave sources out, and their entries with them
        shown, files, _ = approved(a.pictures, there & {c.id for c in load_all(ROOT / "data")}, a.commercial); allow = {n: hashlib.sha256(b).hexdigest() for n, b in files.items()}
    bad = look(where, not a.code, a.against, allow, shown, a.commercial)
    print(f"{sum(1 for p in where.rglob('*') if p.is_file()):,} files looked at in {where}. " + (f"{len(bad)} problems:" if bad else "Nothing private found.")); print("\n".join(bad)); sys.exit(bool(bad))
