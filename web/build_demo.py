"""Runs the real matcher on the examples and saves the answers: data/demo.json for the app, web/demo.html as one shareable page.

python web/build_demo.py --page   rebuilds only the page, from the answers already saved."""
import base64, io, json, sys, tempfile
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import render as R
from finder.browse import rows
from finder.schema import Listing
from finder.service import Service
D = {c["id"]: c for s in ("dev", "heldout", "heldout2") for c in json.loads((ROOT / f"bench/cases_{s}.json").read_text(encoding="utf-8"))}
EX = [("dev-01", "Front and back both clear"), ("dev-02", "Front only: two versions share it"), ("dev-08", "Tiny rarity symbol, and a wrong note"), ("dev-04", "Blurred, red or green version?"),
      ("held-09", "Border colour nobody has listed"), ("dev-13", "A stamp that isn't on the reference"), ("dev-12", "English reprint of Japanese art"), ("held-06", "Thumb over the number"), ("held2-03", "No number, shown in two front photos"), ("held2-10", "Two cards in one search"), ("dev-10", "Foil pattern, which it can't judge yet"), ("dev-15", "A miscut copy")]
P = lambda i, f, s, **k: dict(item=i, face=f, photo=dict(seed=s, **k)); T = "topsun-charizard-"
L = [("Topsun Charizard blue back 1997", [P(T + "blue", "front", 61), P(T + "blue", "back", 62)], dict(price=41000, shipping=800, status="sold", sale_date="2026-11-30", evidence="Sample sold page", condition="Light play", seller="sample-shop-a")),
     ("トップサン リザードン 青裏", [P(T + "nonum", "front", 63), P(T + "nonum", "back", 64)], dict(price=150000, shipping=None, status="sold", sale_date="2026-12-02", evidence="Sample sold page", condition="Near mint", seller="sample-shop-b")),
     ("Topsun Charizard #6", [P(T + "blue", "front", 65)], dict(price=38000, shipping=0, status="active", condition="Played", seller="sample-shop-c")),
     ("Charizard Topsun BLUE BACK rare!!", [P(T + "green", "front", 66), P(T + "green", "back", 67)], dict(price=60000, shipping=1200, status="active", condition="Near mint", seller="sample-shop-d")),
     ("Topsun Charizard blue back, clean", [P(T + "blue", "front", 68, warm=.15), P(T + "blue", "back", 69)], dict(price=52000, shipping=None, status="active", condition=None, seller="sample-shop-e")),
     ("Topsun Charizard blueback", [P(T + "blue", "front", 70), P(T + "blue", "back", 71)], dict(price=45000, shipping=800, status="ended_by_seller", sale_date="2026-12-10", condition="Light play", seller="sample-shop-f")),
     ("Topsun Charizard, sold for 90k", [P(T + "blue", "front", 72), P(T + "blue", "back", 73)], dict(price=90000, shipping=None, status="sold", condition=None, seller="sample-shop-g"))]


def small(b, w=520):
    im = Image.open(io.BytesIO(b)).convert("RGB"); im.thumbnail((w, 700)); o = io.BytesIO(); im.save(o, "JPEG", quality=80); return "data:image/jpeg;base64," + base64.b64encode(o.getvalue()).decode()


def sample_profile(s):
    """A made-up collection for the web demo, picked from real catalogue entries."""
    rows = s.catalog()["items"]; take = lambda pre, n, step=1: [r[0] for r in rows if r[0].startswith(pre)][:n * step:step]
    mine = take("topsun97-", 9, 14) + take("carddass96p1-", 8, 9) + take("merlin1-", 6, 11) + take("battrio01", 5, 4) + take("toppsmovie1-", 4, 12) + take("daiichi1-", 5, 3)
    mine += [r[0] for r in rows if r[5] == 4][:120:30] + [r[0] for r in rows if r[5] == 5][:120:40]; want = take("carddass96p2-", 5, 11) + ["topsun-charizard-blue", "topsun-charizard-green"]
    pr = s.profiles; pid = pr.save(dict(name="Sample collection"))["id"]
    for i, x in enumerate(mine): pr.mark(dict(profile=pid, item=x, owned=dict(qty=2 if i % 11 == 3 else 1) | (dict(paid=300 + i * 50, value=400 + i * 50, acquired=f"{2020 + i % 7}-05-01", note="Sample amounts, made up") if i % 3 == 0 else {})))
    for i, x in enumerate(want): pr.mark(dict(profile=pid, item=x, wanted=dict(priority="high" if i > 4 else "normal")))
    pr.binder(dict(profile=pid, binder=dict(name="Pokédex order", sort="dex", wanted=True, look=dict(pattern="rings", note="A sample binder")))); pr.binder(dict(profile=pid, binder=dict(name="One of every Pokémon", fill="dex", breaks=True, wanted=True, colour="red"))); pr.binder(dict(profile=pid, binder=dict(name="Topsun", sort="set", breaks=True, missing=True, colour="gold", look=dict(pattern="dots", paper="cream"), rule=dict(line=["Topsun"]))))
    pr.binder(dict(profile=pid, binder=dict(name="By year of release", sort="year", breaks=True, colour="teal", look=dict(pattern="stripes", paper="black", pocket="line", cover="one"))))
    return [pr.binder(dict(profile=pid, binder=dict(name="Carddass", sort="number", pockets=4, colour="green", rule=dict(line="Carddass"))))]


EACH = 600          # about this many entries of each product line go into the page


def sample(full, items, keep):
    """A part of the catalogue, so the page stays well under the 16 MB a shared page may have however long the catalogue gets.
    Only whole sets go in, spread evenly over each product line, with every set that holds an entry in keep. So "how much of this set" is right for each set shown."""
    sets, lines = {}, {}
    for r in full["items"]: sets.setdefault(r[2], []).append(r[0]); lines.setdefault(r[6], {})[r[2]] = None
    use = {r[2] for r in full["items"] if r[0] in keep}
    for of in lines.values(): n = sum(len(sets[x]) for x in of); use |= set(list(of)[::max(1, round(n / EACH))])
    ids = {i for x in use for i in sets[x]}
    return full | rows(c for c in items if c.id in ids) | dict(merged={a: b for a, b in full["merged"].items() if b in ids})


def answers(s):
    cat = R.items(); ex = []
    for cid, label in EX:
        c = D[cid]; raw = [R.render_view(cat, v) for v in c["photos"]]; full = ["data:image/jpeg;base64," + base64.b64encode(b).decode() for b in raw]
        r = s.search(raw, c["text"]); ex.append(dict(label=label, text=c["text"], photos=full, result=r))
    rows = []
    for i, (t, ph, k) in enumerate(L):
        raw = [R.render_view(cat, v) for v in ph]; r = s.judge(T + "blue", Listing(id=f"s{i}", title=t, currency="JPY", observed_at="2026-12-28", is_fixture=True, marketplace="Sample market", **k), raw); r["listing"]["images"] = [small(raw[-1], 240)]; rows.append(r)
    demo = dict(examples=ex, listings={T + "blue": rows})
    (ROOT / "data/demo.json").write_text(json.dumps(demo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for e in ex: print(e["label"], "->", e["result"]["outcome"]["verdict"], e["result"]["outcome"]["text"], e["result"]["copy"]["cut"])
    for r in rows: print(r["listing"]["title"], r["group"], r["match"]["verdict"], r["counts_as_comp"])


if __name__ == "__main__":
    s = Service(Path(tempfile.mkdtemp()))
    if "--page" not in sys.argv: answers(s)
    demo = json.loads((ROOT / "data/demo.json").read_text(encoding="utf-8")); ex = demo["examples"]
    refs = {p.name: small(p.read_bytes(), 300) for p in (ROOT / "data/refs").glob("*.png")}
    for e in ex: e["photos"] = [small(base64.b64decode(u.split(",")[1])) for u in e["photos"]]
    full, mine = s.catalog(), sample_profile(s); cat = sample(full, s.engine.items.values(), {c.id for c in s.engine.pictured} | {i for p in mine for k in ("owned", "wanted") for i in p[k]})
    js = json.dumps(demo | dict(refs=refs, catalog=cat, unsure=s.unsure(), guides=json.loads((ROOT / "data/guides.json").read_text(encoding="utf-8")), profiles=mine, full={c.id: c.to_dict() for c in s.engine.pictured}), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    h = (ROOT / "web/index.html").read_text(encoding="utf-8")
    h = h.replace('<script src="/contribute.js"></script>\n', "")          # offering photos needs the PC app
    h = h.replace('<script src="/clues.js"></script><script src="/scan.js"></script>\n', "")          # one page can't hold the text reader
    for f in ("shell.js", "core.js", "library.js", "guide.js", "review.js"): h = h.replace(f'<script src="/{f}"></script>', "<script>\n" + (ROOT / "web" / f).read_text(encoding="utf-8") + "</script>")
    font = "data:font/woff2;base64," + base64.b64encode((ROOT / "web/fonts/gabarito.woff2").read_bytes()).decode()
    for f in ("look.css", "library.css", "guide.css"): h = h.replace(f'<link rel="stylesheet" href="/{f}">', "<style>\n" + (ROOT / "web" / f).read_text(encoding="utf-8").replace("fonts/gabarito.woff2", font) + "</style>")
    h = h.replace('<link rel="icon" href="/favicon.ico" sizes="any">\n', "")
    note = f'<p class="dim" style="margin:0 0 14px">This demo holds a sample: {len(cat["items"]):,} of the {len(full["items"]):,} entries in the catalogue.</p>\n'
    h = h.replace('<section id="search">', note + '<section id="search">')
    h = h.replace("/*DEMO*/", "window.DEMO=" + js).replace("<!--FONT-->", '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Zen+Kaku+Gothic+New:wght@400;700&display=swap">')
    (ROOT / "web/demo.html").write_text(h, encoding="utf-8")
