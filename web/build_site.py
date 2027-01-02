"""Builds the website into dist/: plain files that any static host can serve.

python web/build_site.py                      a test build, which asks search engines not to list it
python web/build_site.py --serve              the same, then opens it at http://localhost:8770
python web/build_site.py --public             a build that search engines may list
python web/build_site.py --without bulbapedia,stickerpedia
python web/build_site.py --pictures FOLDER    with the pictures that have an approval record in FOLDER, and no others (see pictures.py)
python web/build_site.py --commercial         without Bulbapedia's entries, whose licence bars commercial use, and only pictures cleared for it

Without --pictures the website has no pictures. Nothing in private/ is ever read, and every build is checked for private things.
"""
from __future__ import annotations
import argparse, functools, hashlib, http.server, io, json, shutil, sys, webbrowser
from datetime import date
from pathlib import Path
from urllib.parse import urlparse
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from finder.browse import rows
from finder.merged import load as merged
from finder.names import EN, JA
from finder.schema import load_all
sys.path.insert(0, str(ROOT / "web"))
from check_public import look
from icons import icons
from pictures import approved

NAME = "Oddbinder"
# What the Scan page needs to read photos on the device. Sizes and origins are in web/reader/README.md.
READER = ("ort.wasm.min.js", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm", "find.onnx", "read.onnx", "letters.txt", "LICENSE-onnxruntime.txt", "LICENSE-paddleocr.txt")
CHUNK = 1000
# An entry goes with the first source here that any of its facts came from, so leaving a source out leaves out everything that relied on it.
# An entry first taken from Bulbapedia stays in its file even when another source now says the same (Collectible.bulbapedia() is "none"): the wording came from there.
SOURCES = [
    dict(key="bulbapedia", hosts=("bulbagarden.net",), name="Bulbapedia", url="https://bulbapedia.bulbagarden.net/", licence="https://creativecommons.org/licenses/by-nc-sa/2.5/", licence_name="CC BY-NC-SA 2.5",
         note="Facts gathered from articles by Bulbapedia's contributors, rearranged into short entries. This file is shared under the same licence, for non-commercial use only:"),
    dict(key="stickerpedia", hosts=("pokemonstickerpedia.com",), name="Pokémon Stickerpedia", url="https://www.pokemonstickerpedia.com/", note="Checklist facts, with thanks to its author."),
    dict(key="daiichi", hosts=("daiichipan.co.jp",), name="Daiichi Pan", url="https://www.daiichipan.co.jp/", note="Sticker names and numbers from the maker's own lists."),
    # late: the page opens without waiting for this file, and its facts are only kept offline once someone has looked at them.
    dict(key="tcgdex", hosts=("github.com",), path="/tcgdex/cards-database", late=True, name="TCGdex", url="https://github.com/tcgdex/cards-database", licence="data/tcg-LICENSE.txt", licence_name="MIT licence",
         note="Names, numbers, sets, years and versions of official trading card game cards, from its open database. Shared under the"),
    # Japanese promos, special cards, decks and boxes (data/cardcorpus.txt), English reprints, prize packs and trophy cards (data/cardcorpus_en.txt), and cards made only for other languages (data/cardcorpus_more.txt).
    dict(key="cardcorpus", hosts=("github.com",), path="/cardcorpus/pokemon-card-dataset", late=True, name="CardCorpus", url="https://github.com/cardcorpus/pokemon-card-dataset", licence="https://creativecommons.org/licenses/by/4.0/", licence_name="CC BY 4.0",
         note="Names, numbers, years, versions and origins of Japanese promo cards, decks and boxes, of English reprints, prize packs and trophy cards, and of cards made only for other languages, from the CardCorpus dataset, rearranged into short entries. Shared under the"),
    # Official cards TCGdex doesn't list yet (data/tcg_more.txt). Kept apart from TCGdex's, whose licence doesn't cover them.
    dict(key="moretcg", hosts=("serebii.net", "github.com", "samuraiswordtokyo.com", "pokebeach.com"), paths=("/card", "/PokemonTCG/pokemon-tcg-data", "/fr/pages", "/"), late=True, name="Other card lists", url="https://www.serebii.net/card/", note="Names and numbers of official cards that TCGdex doesn't list yet. Each entry links to the page it was read on."),
    # PokéWiki shares alike under its own licence, so its cards get a file of their own.
    dict(key="pokewikitcg", hosts=("pokewiki.de",), late=True, name="PokéWiki (official cards)", url="https://www.pokewiki.de/", licence="https://creativecommons.org/licenses/by-sa/3.0/de/", licence_name="CC BY-SA 3.0 DE",
         note="Names of official Japanese cards, from set pages by PokéWiki's contributors, with the German names turned into English. This file is shared under the same licence:"),
    # Bulbapedia's own share-alike file for cards, apart from its other entries only so that it can load late. Leaving out "bulbapedia" leaves out both.
    dict(key="bulbapediatcg", hosts=("bulbagarden.net",), late=True, name="Bulbapedia (official cards)", url="https://bulbapedia.bulbagarden.net/", licence="https://creativecommons.org/licenses/by-nc-sa/2.5/", licence_name="CC BY-NC-SA 2.5",
         note="Names of official cards that neither TCGdex nor Serebii.net lists, from set pages by Bulbapedia's contributors. This file is shared under the same licence, for non-commercial use only:"),
    dict(key="others", hosts=(), name="Other sources", note="Each entry links to its own source, or says that it was read from a real item."),
]


def source_of(c) -> str:
    links = {(u.hostname or "", u.path + "/") for u in (urlparse(f.source) for f in c.facts.values())}
    key = next(s["key"] for s in SOURCES if not s["hosts"] or any((h == x or h.endswith("." + x)) and p.startswith(tuple(x + "/" for x in s.get("paths", [s.get("path", "")]))) for h, p in links for x in s["hosts"]))
    return "bulbapediatcg" if key == "bulbapedia" and c.family == "tcg" else key


def facts_file(items) -> dict:
    """The facts of some entries, with repeated links, notes and field names stored once."""
    out = dict(fields=[], urls=[], notes=[], items={}); at = {k: {} for k in ("fields", "urls", "notes")}
    def ix(k, v):
        if v not in at[k]: at[k][v] = len(out[k]); out[k].append(v)
        return at[k][v]
    for c in items: out["items"][c.id] = [ix("notes", c.notes), [[ix("fields", k), f.value, ["documented", "reported", "hand_checked"].index(f.status), ix("urls", f.source), *([[ix("urls", u) for u in f.also]] if f.also else [])] for k, f in c.facts.items()]]
    return out


def build(out: Path, public=False, without=(), pictures: Path | None = None, commercial=False) -> dict:
    if commercial: without = {*without, "bulbapedia"}       # its licence bars commercial use
    without = {*without, *(["bulbapediatcg"] if "bulbapedia" in without else [])}; unknown = set(without) - {s["key"] for s in SOURCES}
    if unknown: raise SystemExit(f"Unknown source: {', '.join(sorted(unknown))}. Choose from {', '.join(s['key'] for s in SOURCES)}.")
    js = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode(); web = lambda n: (ROOT / "web" / n).read_text(encoding="utf-8")
    files: dict[str, bytes] = {}; groups = {s["key"]: [] for s in SOURCES}; sources = []; kinds = []; there = set()
    everything = load_all(ROOT / "data"); moved = merged(ROOT / "data", {c.id for c in everything})
    for c in everything: groups[source_of(c)].append(c)
    for s in SOURCES:
        items = groups[s["key"]]
        if s["key"] in without or not items: continue
        there |= {c.id for c in items}; r = rows(items); kinds = r["kinds"]; credit = {k: s[k] for k in ("key", "name", "url", "note", "licence", "licence_name", "late") if k in s}
        files[f"data/{s['key']}.json"] = js(dict(credit, chunk=CHUNK, **{k: r[k] for k in ("sets", "items", "lines", "languages", "details")})); sources.append(credit | dict(count=len(items)))
        if s.get("licence", "").startswith("data/"): files[s["licence"]] = (ROOT / s["licence"]).read_bytes()
        for i in range(0, len(items), CHUNK): files[f"data/facts-{s['key']}-{i // CHUNK}.json"] = js({k: credit[k] for k in ("name", "licence") if k in credit} | facts_file(items[i:i + CHUNK]))
    for n in ("shell.js", "core.js", "library.js", "guide.js", "review.js", "look.css", "library.css", "guide.css", "clues.js", "scan.js", "reader.js", "catalogue.js", "store.js", "xlsx.js", "site.js", "site.css"): files[n] = web(n).encode()
    reader = {f"reader/{n}": (ROOT / "web/reader" / n).read_bytes() for n in READER}; files.update(reader)
    files["data/unsure.json"] = js(json.loads((ROOT / "data/unsure.json").read_text(encoding="utf-8")))
    files["data/merged.json"] = js({a: b for a, b in moved.items() if b in there})
    files["data/guides.json"] = js(json.loads((ROOT / "data/guides.json").read_text(encoding="utf-8")))
    for n in ("gabarito.woff2", "gabarito-LICENSE.txt"): files[f"fonts/{n}"] = (ROOT / "web/fonts" / n).read_bytes()
    shown, pics, kept_out = approved(pictures, there, commercial) if pictures else ({}, {}, [])
    if shown: files.update(pics); files["data/pictures.json"] = js(shown)
    page = web("site.html").replace("{{NAME}}", NAME).replace("{{ROBOTS}}", "" if public else '\n<meta name="robots" content="noindex">')
    files["index.html"] = page.encode()
    files.update(icons())
    files["manifest.webmanifest"] = js(dict(name=NAME, short_name=NAME, id="./", start_url="./", scope="./", display="standalone", background_color="#ffffff", theme_color="#ffffff",
                                            icons=[dict(src=f"icon-{n}.png", sizes=f"{n}x{n}", type="image/png", purpose=p) for n in (192, 512) for p in ("any", "maskable")]))
    version = hashlib.sha256(b"".join(k.encode() + hashlib.sha256(v).digest() for k, v in sorted(files.items()))).hexdigest()[:12]
    files["data/index.json"] = js(dict(version=version, made=date.today().isoformat(), kinds=kinds, names=EN, names_ja=JA, sources=sources) | (dict(pictures=len(shown)) if shown else {}))
    late = (*(f"data/facts-{s['key']}-" for s in SOURCES if s.get("late")), *(["pictures/"] if shown else [])); offline = ["./"] + sorted(f for f in files if f != "index.html" and not f.startswith((*late, "reader/")))
    kept = hashlib.sha256(b"".join(hashlib.sha256(v).digest() for _, v in sorted(reader.items()))).hexdigest()[:12]
    files["sw.js"] = web("sw.js").replace("{{VERSION}}", version).replace("{{FILES}}", json.dumps(offline)).replace("{{LATER}}", json.dumps(late)).replace("{{READER}}", kept).encode()
    files["_headers"] = b"/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n  Content-Security-Policy: frame-ancestors 'none'\n/sw.js\n  Cache-Control: no-cache\n"
    if out.exists():
        if any(out.iterdir()) and not (out / "sw.js").exists(): raise SystemExit(f"{out} holds something else, so it was left alone.")
        shutil.rmtree(out)
    for n, b in files.items(): f = out / n; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
    if bad := look(out, pictures={n: hashlib.sha256(b).hexdigest() for n, b in pics.items()}, shown=shown, commercial=commercial):
        shutil.rmtree(out); raise SystemExit("The build was thrown away, because it held something private:\n" + "\n".join(bad))
    return dict(version=version, entries=sum(s["count"] for s in sources), sources={s["key"]: s["count"] for s in sources}, files=len(files), size=sum(map(len, files.values())), pictures=len(shown), kept_out=kept_out)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("--out", type=Path, default=ROOT / "dist"); a.add_argument("--public", action="store_true"); a.add_argument("--serve", action="store_true"); a.add_argument("--without", default=""); a.add_argument("--pictures", type=Path); a.add_argument("--commercial", action="store_true", help="leave out Bulbapedia's entries and pictures whose permission doesn't cover commercial use")
    a = a.parse_args(); r = build(a.out, a.public, [x.strip() for x in a.without.split(",") if x.strip()], a.pictures, a.commercial)
    print(f"{r['entries']:,} entries in {r['files']} files, {r['size'] / 1e6:.1f} MB, version {r['version']}, in {a.out}"); print(", ".join(f"{k} {v:,}" for k, v in r["sources"].items()))
    if a.pictures: print(f"{r['pictures']:,} approved pictures. Left out: {len(r['kept_out'])}"); print("\n".join("  " + x for x in r["kept_out"]))
    if a.serve:
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8770), functools.partial(http.server.SimpleHTTPRequestHandler, directory=a.out)); print("Open http://localhost:8770  (Ctrl+C to stop)"); webbrowser.open("http://localhost:8770"); srv.serve_forever()
