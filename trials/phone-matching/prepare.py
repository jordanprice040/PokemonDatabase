"""Takes the rules' numbers, boxes and words out of finder/, draws the test photos, and records what the current matcher answers.

Run from the project folder: python trials/phone-matching/prepare.py            Everything it writes except ported.json is ignored by git.
                             python trials/phone-matching/prepare.py --ported   after copying a changed Python rule into page/engine.mjs, page/vision.mjs or match.cpp
"""
import base64, ast, hashlib, json, os, random, sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
import cv2, numpy as np
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import render as R                                                     # noqa: E402
from finder import claims as C, engine as E, layouts as L, names as N, vision as V          # noqa: E402
from finder.schema import Collectible, Fact, Listing, load_all                            # noqa: E402
NOT_PORTED = {"vision": {"decode", "make_ref", "_shape", "Ref", "_reader", "read_text", "read_number"}, "engine": {"Engine._from_library", "Engine._same_front", "Engine._apart", "Engine._settles", "Engine._whole", "Engine._word_score", "Engine._by_text"}}
PAGE, RAW, ENG = HERE / "page", HERE / "raw", None


def written_from():
    """A fingerprint of every Python function the phone version copies."""
    out = {}
    for mod in ("vision", "engine", "claims", "layouts"):
        src = (ROOT / f"finder/{mod}.py").read_text(encoding="utf-8"); skip = NOT_PORTED.get(mod, set())
        for n in ast.parse(src).body:
            for name, f in [(f"{n.name}.{f.name}", f) for f in n.body if isinstance(f, ast.FunctionDef)] + [(n.name, None)] if isinstance(n, ast.ClassDef) else [(n.name, n)] if isinstance(n, ast.FunctionDef) else []:
                if f is not None and name not in skip: out[f"{mod}.{name}"] = hashlib.sha256(ast.get_source_segment(src, f).encode()).hexdigest()[:12]
    return out


def changed():
    was, now = json.loads((HERE / "ported.json").read_text()) if (HERE / "ported.json").exists() else {}, written_from()
    return [k for k in sorted(was | now) if was.get(k) != now.get(k)]


def rules(cat, at=ROOT):
    num = lambda m: {k: v for k, v in vars(m).items() if k.isupper() and isinstance(v, (int, float))}; eng = E.Engine(cat, at)
    fields = {*E.ASK, "character", "artwork"}; item = lambda c: dict(id=c.id, title=c.title, family=c.family, who=sorted(eng.who[c.id]), facts={f: [c.get(f), c.facts[f].status] for f in sorted(fields) if c.get(f)})
    near = [s for s in eng.unpictured if any(s.family == c.family and eng.who[s.id] & eng.who[c.id] for c in eng.pictured)]
    blank = lambda c: [r for r in V.regions(c.layout, "front") if r not in ("border", "art") and V.is_blank(eng.refs[c.id, "front"], c.layout, r)] if (c.id, "front") in eng.refs else []
    return eng, dict(vision=num(V) | dict(INK=V.INK), engine=num(E) | dict(PLAIN=E.PLAIN, ASK=E.ASK), layouts=dict(FRONT=L.FRONT, BACK=L.BACK, PATTERN_BACK=sorted(L.PATTERN_BACK), RIM=L.RIM, LABEL=L.LABEL, REGION_FIELD=L.REGION_FIELD),
                     claims=dict(RULES=C.RULES, FAMILY=C.FAMILY, ALSO={k: sorted(v) for k, v in C.ALSO.items()}, TRAITS=C.TRAITS, NAMES=N._TO, NAME_RX=N._RX.pattern),
                     items=[item(c) | dict(layout=c.layout, faces=list(c.images), blank=blank(c)) for c in eng.pictured], unpictured=[item(c) for c in near])


def more(drawn):
    """Cases nobody wrote an answer for. They only ask whether both versions say the same, where the benchmark's cases are thin: mixed-up photos, unlisted prints, covers, glare, crops."""
    out = []; ids = sorted(k for k, x in drawn.items() if x["images"]); alter = [dict(number="099"), dict(extra_stamp="STAFF"), dict(rarity=True), dict(rarity=False, number=None), dict(logo=True), dict(border="blue"), dict(language="English"), dict(artwork="somebody else")]
    for i in range(54):
        r = random.Random(7000 + i); k = r.choice(ids); hard = r.random(); spec = r.choice([a for a in alter if drawn[k]["layout"] == "tcg" or not {"rarity", "logo"} & set(a)]) if i % 3 == 0 else {}; views = []
        for face in ("front", "front", "back"):
            if face not in drawn[k]["images"] or face == "back" and r.random() < .5: continue
            who = r.choice(ids) if i % 6 == 1 and views else k
            if face not in drawn[who]["images"]: continue
            ph = dict(seed=r.randrange(10**6), blur=round(r.uniform(.4, 1.2 + 2 * hard), 2), tilt=r.choice((6, 15, 180)), persp=round(r.uniform(.02, .08), 3), scale=round(r.uniform(.5, 1), 2), light=round(r.uniform(0, .5), 2), warm=round(r.uniform(-.15, .15), 2), glare=r.random() < .3)
            if i % 6 == 4: a, b = r.uniform(0, .5), r.uniform(0, .6); ph["cover"] = [a, b, a + r.uniform(.2, .5), b + r.uniform(.15, .4)]
            if i % 6 == 5: ph["crop"] = [0, 0, round(r.uniform(.6, 1), 2), round(r.uniform(.6, 1), 2)]
            views.append(dict(item=who, face=face, photo=ph) | (dict(spec=spec) if spec and face == "front" else {}))
        out.append(dict(id=f"more-{i:02d}", kind="identify", photos=views, text=r.choice(("", "", drawn[k]["title"], "topsun no number blue back")), truth=None, expect=None))
    return out


def frame():
    """A card whose lettering nobody has measured, and other cards in its frame: the drawings of tests/test_same_frame.py."""
    sys.path.insert(0, str(ROOT / "tests")); import test_same_frame as T; L.FRONT["unmeasured"] = {"border": "rim", "art": (.06, .06, .94, .94)}; a, b = T.art(1), T.art(2); RAW.mkdir(exist_ok=True); cv2.imwrite(str(RAW / "frame.png"), a)
    facts = dict(character="Xerneas", card_number="01"); make = lambda i, **f: Collectible(i, f"Seal 01 {i}", "seal", {k: Fact(v, "hand_checked", "t") for k, v in (facts | f).items()}, {"front": "raw/frame.png"}, "unmeasured")
    shots = dict(right=[a], twice=[a, a], other=[b], both=[a, b], swapped=[T.swapped(a, b, 120, 200, 400)], glare=[T.spot(a, 360, 480, 300)], spot=[T.spot(a, 360, 480, 100)], glare2=[T.spot(a, 360, 480, 300), a], dark=[T.shade(a, .3)], shade=[T.shade(a, .6)], blurred=[cv2.GaussianBlur(a, (0, 0), 11)])
    num = a.copy(); cv2.putText(num, "No.25", (400, 740), 2, 1.8, (20, 20, 160), 5, cv2.LINE_AA); fin = T.finger(a); p = lambda *x: ("photo", *x)          # small differences; p names the light and the angle
    shots |= dict(small1=[T.swapped(a, T.art(41), 300, 400, 100)], small2=[p(T.swapped(a, T.art(42), 150, 620, 100), .45)], small3=[T.swapped(a, T.art(43), 480, 250, 130)], small4=[p(T.swapped(a, T.art(44), 220, 300, 130), .45)], **{"print": [num]}, print2=[num, p(num, .6, 40)],
                  finger=[fin], finger2=[fin, p(a, .7, 40)], finger3=[p(a, .7, 40), fin], finger4=[fin, p(a, .7)], halfdark=[T.shade(a, .45)])
    return {"frame": [make("plain")], "frame-foil": [make("holo", finish="holo")]}, [dict(id=f"{n}-{k}", rules=n, kind="identify", photos=[T.photo(*x[1:]) if isinstance(x, tuple) else T.photo(x) for x in v], text="", truth=None, expect=None) for n in ("frame", "frame-foil") for k, v in shots.items()]


def shortlist(eng, per=60):
    """The ORB points that narrow the list, worked out here so that the phone needn't open every picture first: 32 bytes a point, picture after picture, as base64 because some hosts refuse a .bin file."""
    orb = cv2.ORB_create(per, 1.2, 10, 31, 0, 2, cv2.ORB_HARRIS_SCORE, 31, 8); keys, data = [], b""
    for (k, face), r in eng.refs.items():
        if face == "back" and eng.items[k].layout in L.PATTERN_BACK: continue
        d = orb.detectAndCompute(cv2.cvtColor(r.img, cv2.COLOR_BGR2GRAY), None)[1]; d = d[:per] if d is not None else np.zeros((0, 32), np.uint8); keys.append([f"{k}|{face}", len(d)]); data += d.tobytes()
    return {"pictures": keys, "points": base64.b64encode(data).decode()}


def start():
    """The current matcher without the parts the phone version leaves out: the text reader and the search by words alone."""
    global ENG
    cv2.setNumThreads(1); V.read_number = lambda *a: None; E.Engine._by_text = lambda *a: ([], 0, 0); E.Engine._word_score = lambda *a: 0; ENG = {"": E.Engine(load_all(ROOT / "data"), ROOT)} | {k: E.Engine(v, HERE) for k, v in frame()[0].items()}


def answer(c):
    imgs = [(PAGE / f"photo-{c['id']}-{i}.jpg").read_bytes() for i in range(len(c["photos"]))]
    eng = ENG[c.get("rules", "")]; r = eng.check_listing(c["target"], Listing("x", c["text"]), imgs, c.get("want", ())) if c["kind"] == "listing" else eng.identify(imgs, c["text"])
    for x in [r, *r.get("candidates", [])]: x.pop("item", None)
    sizes = []
    for i, b in enumerate(imgs): p = V.decode(b, 4200); k = min(1, 1400 / max(p.shape[:2])); p = cv2.resize(p, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else p; save(f"{c['id']}-{i}", p); sizes.append([p.shape[1], p.shape[0]])
    return dict(id=c["id"], rules=c.get("rules", ""), kind=c["kind"], text=c["text"], target=c.get("target"), want=list(c.get("want", ())), truth=c["truth"], expect=c["expect"], never_exact=bool(c.get("never_exact")), sizes=sizes, python=r)


def save(name, im): cv2.cvtColor(im, cv2.COLOR_BGR2RGBA).tofile(RAW / f"{name}.rgba")


if __name__ == "__main__":
    if "--ported" in sys.argv: (HERE / "ported.json").write_text(json.dumps(written_from(), indent=0) + "\n"); sys.exit("Recorded the current finder/ as the one the phone version was written from.")
    RAW.mkdir(exist_ok=True); eng, rule = rules(load_all(ROOT / "data")); rule["shortlist"] = shortlist(eng); (PAGE / "rules.json").write_text(json.dumps(rule, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    sets, framed = frame(); odd = {k: rules(v, HERE) for k, v in sets.items()}; (HERE / "odd-rules.json").write_text(json.dumps({k: v for k, (_, v) in odd.items()}, ensure_ascii=False))
    for e, _ in odd.values():
        for (k, face), r in e.refs.items(): save(f"ref-{k}-{face}", r.img)
    for (k, face), r in eng.refs.items(): save(f"ref-{k}-{face}", r.img); cv2.imwrite(str(PAGE / f"ref-{k}-{face}.jpg"), r.img, [1, 92])
    cases = [c for s in ("dev", "heldout", "heldout2", "heldout3") for c in json.loads((ROOT / f"bench/cases_{s}.json").read_text(encoding="utf-8"))]; drawn = R.items(); extra = more(drawn) + framed
    for c in cases + extra:
        for i, v in enumerate(c["photos"]):
            if not (f := PAGE / f"photo-{c['id']}-{i}.jpg").exists() or "--redraw" in sys.argv: f.write_bytes(v if isinstance(v, bytes) else R.render_view(drawn, v))
    with ProcessPoolExecutor(os.cpu_count(), mp_context=get_context("spawn"), initializer=start) as ex: out = list(ex.map(answer, cases + extra))
    (HERE / "native.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    (PAGE / "cards.json").write_text(json.dumps([{k: c[k] for k in ("id", "kind", "text", "target", "want", "truth", "expect", "never_exact", "sizes")} for c in out if c["expect"]]))
    print(len(cases), "benchmark cases and", len(extra), "more,", len(rule["items"]), "pictured items,", len(rule["unpictured"]), "without a picture beside them")
    if gone := changed(): print("\nChanged in finder/ since the phone version was written, so copy these across, run check.mjs, then run this with --ported:\n  " + "\n  ".join(gone))
