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
NOT_PORTED = {"vision": {"decode", "make_ref", "_shape", "Ref", "_reader", "read_text", "read_number", "onto"}, "engine": {"Engine._from_library", "Engine._same_front", "Engine.__init__", "Engine._move", "Engine._apart", "Engine._settles", "Engine._whole", "Engine._word_score", "Engine._by_text"}}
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
    moves = {f"{x.id}|{y.id}|{f}": T.ravel().tolist() for i, a in enumerate(eng.pictured) for b in eng.pictured[i + 1:] if a.family == b.family for f in a.images if f in b.images and not (f == "back" and a.layout in L.PATTERN_BACK) for x, y in ((a, b), (b, a)) if (T := eng._move(x.id, y.id, f)) is not None}
    return eng, dict(moves=moves, vision=num(V) | dict(INK=V.INK), engine=num(E) | dict(PLAIN=E.PLAIN, ASK=E.ASK, SOFT=E.SOFT, PRINTING=E.PRINTING, FITS=sorted(E.FITS)), layouts=dict(FRONT=L.FRONT, BACK=L.BACK, PATTERN_BACK=sorted(L.PATTERN_BACK), RIM=L.RIM, LABEL=L.LABEL, REGION_FIELD=L.REGION_FIELD),
                     claims=dict(RULES=C.RULES, FAMILY=C.FAMILY, ALSO={k: sorted(v) for k, v in C.ALSO.items()}, TRAITS=C.TRAITS, NAMES=N._TO, NAME_RX=N._RX.pattern),
                     items=[item(c) | dict(layout=c.layout, faces=list(c.images), blank=blank(c), same_front=sorted({o.id for o in eng._same_front(c)} & {s.id for s in near})) for c in eng.pictured], unpictured=[item(c) for c in near])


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
    sys.path.insert(0, str(ROOT / "tests")); import test_same_frame as T; L.FRONT["unmeasured"] = {"border": "rim", "art": (.06, .06, .94, .94)}; a, b = T.art(1), T.art(2); RAW.mkdir(exist_ok=True)
    green, violet = a.copy(), a.copy(); green[160:790, :480] = (120, 200, 140); violet[200:460, 180:440] = (200, 140, 150); brown = violet.copy(); brown[250:410, 230:390] = (120, 150, 180)       # plain parts, where only the colour can tell
    for k, im in dict(frame=a, green=green, violet=violet).items(): cv2.imwrite(str(RAW / f"{k}.png"), im)
    facts = dict(character="Xerneas", card_number="01"); make = lambda i, pic="frame", **f: Collectible(i, f"Seal 01 {i}", "seal", {k: Fact(v, "hand_checked", "t") for k, v in (facts | f).items()}, {"front": f"raw/{pic}.png"}, "unmeasured")
    shots = dict(right=[a], twice=[a, a], other=[b], both=[a, b], swapped=[T.swapped(a, b, 120, 200, 400)], glare=[T.spot(a, 360, 480, 300)], spot=[T.spot(a, 360, 480, 100)], glare2=[T.spot(a, 360, 480, 300), a], dark=[T.shade(a, .3)], shade=[T.shade(a, .6)], blurred=[cv2.GaussianBlur(a, (0, 0), 11)])
    num = a.copy(); cv2.putText(num, "No.25", (400, 740), 2, 1.8, (20, 20, 160), 5, cv2.LINE_AA); p = lambda *x, **k: T.photo(*x, **k); over = lambda im, *at: p(im, over=T.finger(*at)); fin, big = over(a), over(a, (150, 300), 70); soft = lambda im, s: cv2.GaussianBlur(im, (0, 0), s)          # small differences; p takes the light and the angle
    shots |= dict(small1=[T.swapped(a, T.art(41), 300, 400, 100)], small2=[p(T.swapped(a, T.art(42), 150, 620, 100), .45)], small3=[T.swapped(a, T.art(43), 480, 250, 130)], small4=[p(T.swapped(a, T.art(44), 220, 300, 130), .45)], **{"print": [num]}, print2=[num, p(num, .6, 40)],
                  finger=[fin], finger2=[fin, p(a, .7, 40)], finger3=[p(a, .7, 40), fin], finger4=[fin, p(a, .7)], halfdark=[T.shade(a, .45)])
    swap = T.swapped(a, T.art(41), 300, 400, 100); diagonal = a.astype(float); m = np.zeros(a.shape[:2], np.uint8); cv2.fillPoly(m, [np.int32([[0, 300], [720, 650], [720, 1000], [0, 1000]])], 255); diagonal[m > 0] *= .45
    shots |= dict(big=[big], big2=[big, p(a, .7, 40)], right2=[over(a, (560, 500), 45, (900, 480)), p(a, .7, 40)], bottom2=[p(a, .7, 40), over(a, (360, 860), 45, (340, 1180))], apart=[swap, p(a, .7, 40)], apart2=[a, p(num, .7, 40)], soft=[soft(a, 15)], soft2=[soft(swap, 15)], soft3=[soft(a, 15), a], softother=[soft(b, 15)], diagonal=[diagonal.astype(np.uint8)])
    for i, s in enumerate((5, 7)): shots[f"blurchange{i}"] = [soft(T.swapped(a, T.art(43), 480, 250, 130), s)]
    for i, (x, col) in enumerate((((0, 370, 170, 460), (40, 85, 160)), ((0, 370, 170, 460), (160, 85, 40)), ((300, 860, 460, 1000), (140, 170, 225)), ((0, 500, 80, 570), (90, 120, 180)))):       # printed stripes that end where the card does
        im = a.copy(); cv2.rectangle(im, x[:2], x[2:], col, -1); shots |= {f"stripe{i}": [im], f"stripe{i}b": [im, p(a, turn=18)], f"stripe{i}c": [soft(im, 11), p(a, turn=18)]}
    plain = {"frame-green": dict(right=[green], finger=[over(green, (150, 300), 45)], finger2=[over(green, (150, 300), 45), p(green, .7, 40)], finger3=[over(green, (130, 500), 60), p(green, .7, 40)], change=[a]), "frame-violet": dict(right=[violet], patch=[brown], patch2=[brown, p(violet, .7, 40)], spot=[T.spot(violet, 300, 330, 60), p(violet, .7, 40)])}
    pair, worn = T.art(61), T.swapped(T.art(61), T.art(64), 300, 400, 200); other = T.art(62)          # two entries in one frame, and a version known by its back alone
    for k, im in dict(one=pair, two=other, worn=worn).items(): cv2.imwrite(str(RAW / f"{k}.png"), im)
    bare = lambda i, **f: (lambda c: Collectible(c.id, c.title, c.family, c.facts))(make(i, **f))
    plain |= {"frame-two": dict(one=[pair], two=[other], third=[T.art(63)], mixed=[pair, p(other, turn=12)], same=[pair, p(pair, .7, 40)], small=[T.swapped(pair, T.art(65), 300, 400, 100)], large=[T.swapped(other, T.art(66), 120, 200, 400)], glare=[T.spot(pair, 360, 480, 300)], finger=[p(other, over=T.finger()), p(other, .7, 40)], soft=[soft(pair, 15)], dark=[T.shade(other, .45)]),
              "frame-worn": dict(one=[pair], worn=[worn]), "frame-backs": dict(front=[a], twice=[a, p(a, .7, 40)], other=[b]), "frame-nobacks": dict(front=[a])}
    import test_versions_apart as A; crops, known = {}, {c.id: c for c in load_all(ROOT / "data") if c.id in R.items()}; P = A.PIKACHU; J = ["jbase-charizard-norarity", "jbase-charizard-rarity"]          # versions cropped differently, versions not on file, and print on foil
    for n, ids in {"frame-crop": P, "frame-crop2": P[:2], "frame-crop3": P[1:2], "frame-crop4": J[:1], "frame-crop5": J[1:], "frame-crop6": J}.items():
        (RAW / n).mkdir(exist_ok=True); crops[n] = [Collectible(f"{n}-{c.id}", c.title, c.family, c.facts, {f: f"raw/{n}/{x}" for f, x in c.images.items()}, c.layout) for c in A.engine(known, RAW / n, ids).items.values()]
        plain[n] = {f"{k.split('-')[-1]}{'' if b else '-front'}": A.shots(k, b) for k in (P if ids[0] in P else J) for b in ((True, False) if ids[0] in P else (False,))}
    for k, s in (("gold", 1), ("plainname", 2)): cv2.imwrite(str(RAW / f"{k}.png"), A.sheen(A.sticker(k == "gold"), s))
    crops["frame-name"] = [make(k, k, character="Arcanine", finish="holo", printing=f"{k[:5]} name") for k in ("gold", "plainname")]; named, bare_ = A.sheen(A.sticker(True), 3), A.sheen(A.sticker(False), 4)
    plain["frame-name"] = dict(gold=[named], plain=[bare_], gold2=[named, p(A.sheen(A.sticker(True), 6), .7, 40)], both=[named, p(bare_, .7, 40)], blurred=[soft(named, 3)], finger=[p(named, over=T.finger())], dark=[T.shade(named, .45)])
    two = crops | {"frame-two": [make("xerneas", "one"), make("yveltal", "two", character="Yveltal", card_number="02")], "frame-worn": [make("fresh", "one"), make("used", "worn", printing="no number")],
           "frame-backs": [make("blueback", back="blue"), bare("greenback", back="green")], "frame-nobacks": [make("blueback2", back="blue"), bare("anyback")]}
    return two | {"frame": [make("plain")], "frame-foil": [make("holo", finish="holo")], "frame-green": [make("green", "green")], "frame-violet": [make("violet", "violet")]}, [dict(id=f"{n}-{k}", rules=n, kind="identify", photos=[x if isinstance(x, bytes) else T.photo(x) for x in v], text="", truth=None, expect=None) for n, s in (("frame", shots), ("frame-foil", shots), *plain.items()) for k, v in s.items()]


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
