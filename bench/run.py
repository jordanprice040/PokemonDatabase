"""python bench/run.py [dev|heldout ...]   Scores the matcher and the text/OCR baseline on the same cases."""
import json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import render as R
from finder import baseline as B, vision as V
from finder.engine import Engine
from finder.schema import Listing, load_catalog
CLAIM = ("exact", "probable"); ENG = None


def start():
    global ENG
    cv2.setNumThreads(1); ENG = Engine(load_catalog(R.ROOT / "data/catalog.json"), R.ROOT)


def run_case(c):
    if c["kind"] == "listing" and not set(c["expect"]) & set(CLAIM): c = c | {"truth": None}     # nothing should be accepted
    cat = R.items(); imgs = [R.render_view(cat, v) for v in c["photos"]]; t = time.time()
    if c["kind"] == "listing":
        r = ENG.check_listing(c["target"], Listing("x", c["text"]), imgs, c.get("want", ())); verdict, got = r["verdict"], c["target"] if r["verdict"] in CLAIM else None
        claimed = {got: verdict} if got else {}; flags = r["flags"]; ask = r["ask"]
    else:
        r = ENG.identify(imgs, c["text"]); verdict, got = r["outcome"]["verdict"], r["outcome"]["id"]
        claimed = {x["id"]: x["verdict"] for x in r["candidates"] if x["verdict"] in CLAIM}; flags = r["candidates"][0]["flags"] if r["candidates"] else []; ask = r["outcome"]["text"]
    dt = time.time() - t; t = time.time()
    texts = [c["text"]] + [x for d in imgs for x, _ in V.read_text(V.decode(d))]; its = list(ENG.items.values()); b, bs = B.answer(its, texts), B.answer(its, texts, True)
    if c["kind"] == "listing": b, bs = (x if x == c["target"] else None for x in (b, bs))
    ok = verdict in c["expect"] and (got == c["truth"] if verdict in CLAIM and not c.get("never_exact") else True)
    return dict(id=c["id"], kind=c["kind"], tags=c["tags"], why=c["why"], truth=c["truth"], expect=c["expect"], lookalikes=c["lookalikes"], verdict=verdict, got=got, claimed=claimed, ok=ok,
                flags=flags, note=ask, seconds=round(dt, 1), baseline=b, baseline_strict=bs, baseline_seconds=round(time.time() - t, 1))


def score(rows):
    n = len(rows); known = [r for r in rows if r["truth"]]; none = [r for r in rows if not r["truth"]]; pairs = [(r, l) for r in rows for l in r["lookalikes"]]
    def told(r, ans): return bool(ans(r)) or (ans is mine and r["verdict"] == "lookalike")
    mine = lambda r: r["got"]
    def side(ans, lk):
        given = [r for r in rows if ans(r)]
        return dict(answered=len(given), right=sum(ans(r) == r["truth"] for r in given), found=sum(ans(r) == r["truth"] for r in known), of_known=len(known),
                    held_back=sum(ans(r) is None for r in none), of_none=len(none), lookalikes_accepted=sum(lk(r, l) for r, l in pairs), lookalike_pairs=len(pairs),
                    # staying silent is not the same as telling two versions apart, so the two are counted separately
                    lookalikes_rejected=sum(not lk(r, l) for r, l in pairs if told(r, ans)), pairs_where_it_answered=sum(told(r, ans) for r, _ in pairs))
    m = side(mine, lambda r, l: l in r["claimed"]); ex = [r for r in rows if r["verdict"] == "exact"]
    m |= dict(exact_claims=len(ex), exact_right=sum(r["got"] == r["truth"] for r in ex), verdict_as_expected=sum(r["ok"] for r in rows), seconds=round(sum(r["seconds"] for r in rows) / n, 1))
    return dict(cases=n, matcher=m, baseline=side(lambda r: r["baseline"], lambda r, l: r["baseline"] == l), baseline_strict=side(lambda r: r["baseline_strict"], lambda r, l: r["baseline_strict"] == l))


if __name__ == "__main__":
    out = {}
    for split in sys.argv[1:] or ["dev"]:
        cs = json.loads(Path(__file__).with_name(f"cases_{split}.json").read_text(encoding="utf-8"))
        with ProcessPoolExecutor(4, initializer=start) as ex: rows = list(ex.map(run_case, cs))
        out[split] = dict(summary=score(rows), rows=rows)
        for r in rows: print("ok  " if r["ok"] else "MISS", r["id"], r["verdict"], r["got"], "| want", r["expect"], r["truth"], "| base", r["baseline"], "/", r["baseline_strict"], "" if r["ok"] else r["flags"], r["seconds"])
        print(json.dumps(out[split]["summary"], indent=1))
        Path(__file__).with_name(f"results_{split}.json").write_text(json.dumps(out[split], ensure_ascii=False, indent=1), encoding="utf-8")
