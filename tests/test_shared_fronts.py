"""A front that several versions share never says which version it is, and browsing pictures never reach the matcher."""
import csv, io, itertools, sys
from pathlib import Path
import cv2, numpy as np, pytest
from PIL import ImageDraw
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import render                                       # noqa: E402
from finder import library as L                     # noqa: E402
from finder.engine import Engine                    # noqa: E402
from finder.schema import load_all                  # noqa: E402
from finder.service import Service                  # noqa: E402

CHARIZARD = ["tcg-en-base1-4-" + x for x in ("holo-unlimited", "holo-shadowless-stamp-1st-edition", "holo-shadowless", "holo-1999-2000-copyright")]
BUILT = {}


def front(): return render.art("a made up dragon card", 400, 560)


def marked():
    """The same front with something the first one lacks, as a stamp would be."""
    im = front(); d = ImageDraw.Draw(im); d.rectangle((30, 330, 130, 400), fill=(15, 15, 15)); d.text((40, 345), "STAMP", fill="white", font=render.font(26)); return im


def png(im): b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def photo(im):
    H = cv2.getPerspectiveTransform(np.float32([[0, 0], [400, 0], [400, 560], [0, 560]]), np.float32([[180, 110], [590, 140], [570, 700], [160, 680]]))
    o = cv2.warpPerspective(np.asarray(im.convert("RGB"))[..., ::-1], H, (780, 820), borderValue=(120, 125, 130)); return cv2.imencode(".jpg", o)[1].tobytes()


@pytest.fixture(scope="module")
def items(): return load_all(ROOT / "data")


def plain(items):
    """One engine for all of these. Building it takes seconds, and only the library differs."""
    if BUILT.get("items") is not items: BUILT.update(items=items, engine=Engine(items, ROOT))
    BUILT["engine"].library = None; return BUILT["engine"]


def matcher(items, home, ids, **other):
    """ids share one picture. other gives an item a picture of its own."""
    d = home / "reference-images/mine"; d.mkdir(parents=True); (d / "a.png").write_bytes(png(front()))
    for k, im in other.items(): (d / f"{k}.png").write_bytes(png(im) if im else b"not a picture")
    with open(d / "index.csv", "w", newline="", encoding="utf-8") as f: w = csv.writer(f); w.writerow(("entry_id", "file", "zip")); w.writerows((i, "a.png" if i.replace("-", "_") not in other else i.replace("-", "_") + ".png", "") for i in ids)
    e = plain(items); e.library = L.Library(home / "reference-images", {c.id for c in items}); return e


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch): monkeypatch.setattr(L, "_cache", lambda: tmp_path)


def test_one_front_for_four_charizards_leaves_all_four_open(items, tmp_path):
    e = matcher(items, tmp_path, CHARIZARD)
    for text in ("", "Charizard 4/102 Base Set 1st edition shadowless holo"):
        r = e.identify([photo(front())], text); assert r["outcome"]["verdict"] == "insufficient" and set(r["outcome"]["options"]) == set(CHARIZARD), r["outcome"]


@pytest.mark.parametrize("known", CHARIZARD)
def test_one_pictured_charizard_names_the_versions_it_cannot_rule_out(items, tmp_path, known):
    r = matcher(items, tmp_path, [known]).identify([photo(front())]); assert r["outcome"]["verdict"] == "insufficient" and set(r["outcome"]["options"]) == set(CHARIZARD), r["outcome"]
    top = r["candidates"][0]; assert {c["id"]: c["item"]["private_picture"] for c in r["candidates"]} == {i: i == known for i in CHARIZARD}
    assert set(top["unresolved"]) == set(CHARIZARD) - {top["id"]} or list(top["unresolved"]) == [known]
    assert "close-up" in r["outcome"]["text"], r["outcome"]


def test_text_alone_never_settles_a_charizard(items, tmp_path):
    e = matcher(items, tmp_path, [])
    for i in CHARIZARD: assert "exact" not in {c["verdict"] for c in e.identify([], e.items[i].title)["candidates"]}


def test_a_topsun_front_never_settles_the_back(items):
    e = plain(items); cat = render.items()
    for who in ("charizard", "gengar", "pikachu"):
        r = e.identify([render.render_view(cat, dict(item=f"topsun-{who}-blue", face="front", spec={}, photo=dict(seed=3)))])
        assert r["outcome"]["verdict"] != "exact" and {f"topsun-{who}-blue", f"topsun-{who}-green"} <= set(r["outcome"]["options"]) and "back" in r["outcome"]["text"], r["outcome"]


def test_browsing_pictures_never_reach_the_matcher(tmp_path):
    d = tmp_path / "display"; d.mkdir(); name = "b" * 64 + ".webp"; front().save(d / name, "WEBP")
    (d / "index.csv").write_text(f"entry_id,title,url,source,credit,file,note\n{CHARIZARD[0]},x,https://example.org/a,https://example.org/,Example,{name},Shared front\n", encoding="utf-8")
    s = Service(tmp_path); assert s.catalog()["display"] == {CHARIZARD[0]: ["Example", "https://example.org/", "Shared front"]}
    assert not s.catalog()["private"] and not len(s.library) and s.search([photo(front())], "")["outcome"]["id"] is None
    from finder import backup
    me = s.profiles.all()[0]["id"]; s.profiles.marks(dict(profile=me, marks=[dict(item=CHARIZARD[0], owned=dict(qty=1))])); out = backup.make(s.profiles)
    assert CHARIZARD[0].encode() in out and name.encode() not in out and b"example.org" not in out and b"UklGR" not in out        # UklGR starts every WebP in base64


def test_a_listed_picture_that_is_missing_or_a_link_is_left_out(tmp_path, items):
    from finder.display import DisplayImages
    good, gone, link = ("%064x.webp" % n for n in (1, 2, 3)); (tmp_path / good).write_bytes(b"x")
    try: (tmp_path / link).symlink_to(tmp_path / good)
    except OSError: pass
    (tmp_path / "index.csv").write_text("entry_id,file,source\n" + "".join(f"{i},{n},https://example.org/\n" for i, n in zip(CHARIZARD, (good, gone, link))), encoding="utf-8")
    assert set(DisplayImages(tmp_path, {c.id for c in items}).paths) == {CHARIZARD[0]}


SOME = [list(c) for n in range(1, 5) for c in itertools.combinations(CHARIZARD, n)]
TITLES = ["", "Charizard 4/102 Base Set 1st edition shadowless holo", "Charizard 4/102 Base Set unlimited", "Charizard 4/102 shadowless", "Pokemon card Charizard japanese"]


def all_four(r, asked=("1st edition", "shadow", "copyright")):
    o = r["outcome"]; assert o["verdict"] == "insufficient" and o["id"] is None and set(o["options"]) == set(CHARIZARD) and "sticker" not in o["text"].lower() and all(w in o["text"] for w in asked), o


@pytest.mark.parametrize("known", SOME, ids=lambda k: "+".join(x[21:] for x in k))
def test_any_set_of_references_with_one_picture_leaves_all_four(items, tmp_path, known):
    e = matcher(items, tmp_path, known)
    for t in TITLES[:4]: all_four(e.identify([photo(front())], t))
    all_four(e.identify([photo(front())] * 2)); assert not {"exact", "probable"} & {c["verdict"] for c in e.identify([photo(front())], TITLES[4])["candidates"]}


def test_an_unreadable_reference_does_not_count_as_ruled_out(items, tmp_path):
    a, b = CHARIZARD[:2]; all_four(matcher(items, tmp_path, [a, b], **{b.replace("-", "_"): None}).identify([photo(front())]))


def test_a_picture_that_really_differs_rules_only_that_version_out(items, tmp_path):
    a, b = CHARIZARD[:2]; e = matcher(items, tmp_path, [a, b], **{b.replace("-", "_"): marked()}); by = lambda r: {c["id"]: c["verdict"] for c in r["candidates"]}
    r = e.identify([photo(front())]); assert by(r)[b] == "lookalike" and r["outcome"]["verdict"] == "insufficient" and set(r["outcome"]["options"]) == set(CHARIZARD) - {b}
    r = e.identify([photo(marked())]); assert by(r)[a] == "lookalike" and r["outcome"]["verdict"] == "insufficient" and set(r["outcome"]["options"]) == set(CHARIZARD) - {a}
    r = e.identify([photo(front()), photo(marked())]); assert r["outcome"]["verdict"] == "insufficient" and r["outcome"]["id"] is None and {a, b} <= set(r["outcome"]["options"])          # the photos contradict each other


def test_a_photo_of_something_else_is_no_charizard(items, tmp_path):
    r = matcher(items, tmp_path, CHARIZARD).identify([photo(render.art("another card", 400, 560))]); assert r["outcome"]["id"] is None and not r["outcome"]["options"]


@pytest.mark.parametrize("known,open_,words", [
    (["topsun97-1-blue"], {"topsun97-1-green"}, "back"), (["topsun97-60-green"], {"topsun97-60-blue"}, "back"), (["carddass96p1-1-red-red-version"], {"carddass96p1-1-green-green-version"}, "all four edges"),
    (["meiji98-1-cracked-ice"], {"meiji98-1-prism-square"}, "foil"), (["tcg-en-base4-63-normal"], {"tcg-en-base4-63-normal-stamp-wotc"}, "stamp"), (["topps2-hv3-no-foil"], {"topps2-hv3-silver-foil", "topps2-hv3-rainbow-foil"}, "foil"),
    (["flipzadv-r1-2003"], {"flipzadv-r1-2006"}, "copyright line")])
def test_other_families_with_one_front(items, tmp_path, known, open_, words):
    ids = {c.id for c in items}; assert set(known) | open_ <= ids, sorted(i for i in ids if i.startswith(known[0][:11]))[:6]
    o = matcher(items, tmp_path, known).identify([photo(front())])["outcome"]; assert o["verdict"] == "insufficient" and set(known) | open_ <= set(o["options"]) and words in o["text"] and "sticker" not in o["text"], o


def test_every_pair_of_versions_gets_a_request_that_fits_it(items):
    """No card is asked for a photo of a sticker, and nothing is left without a request."""
    e = plain(items); n = 0
    for c in items:
        for o in e._same_front(c):
            t = e._settles([c, o]); n += 1; assert t and "None" not in t and c.id != o.id
            assert "sticker" not in t or "ticker" in " ".join(str(c.get(f)) for f in ("product", "printing")) or c.family in ("amada", "sealgum", "sealdass"), (c.id, t)
    assert n > 20_000


def test_a_sticker_and_a_card_are_named_as_what_they_are(items):
    by = {c.id: c for c in items}; assert "sticker" in Engine._whole(next(c for c in items if c.id.startswith("daiichi"))) and "card" in Engine._whole(by[CHARIZARD[0]]) and "tag" in Engine._whole(next(c for c in items if c.family == "plush")) and "figure" in Engine._whole(next(c for c in items if c.family == "figure"))


def test_the_bread_stickers_are_not_mistaken_for_versions_of_each_other(items):
    """4,817 of them have a private picture. Several share a character and a set, and nothing on file says those are one design."""
    e = plain(items); assert not [c.id for c in items if c.id.startswith("daiichi") and e._same_front(c)]


def test_two_drawings_for_one_number_stay_apart_only_when_the_catalogue_says_so(items):
    e = plain(items); both = [(c, o) for c in items for o in e._same_front(c) if c.get("artwork") and o.get("artwork")]; assert both and all(c.get("artwork") == o.get("artwork") for c, o in both)
    a = "poker96g-2-of-diamonds-metapod"; assert [o.id for o in e._same_front(e.items[a])] == [a + "-other-version"]          # the source doesn't say how the two differ, so neither is ruled out
