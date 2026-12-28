import json, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
import render as R
from finder import claims, vision as V
from finder.corrections import Corrections
from finder.schema import Listing, load_catalog
from finder.service import Service, unpack
CAT = R.items(); T = "topsun-charizard-"


def shot(item, face="front", seed=1, spec=None, **ph): return R.render_view(CAT, dict(item=item, face=face, spec=spec or {}, photo=dict(seed=seed, **ph)))


@pytest.fixture(scope="session")
def eng(tmp_path_factory): return Service(tmp_path_factory.mktemp("s")).engine


@pytest.fixture
def svc(tmp_path, eng):
    s = Service.__new__(Service); s.dir, s.engine, s.corrections, s.book = tmp_path, eng, Corrections(tmp_path / "c.jsonl"), tmp_path / "l.json"; return s


def by_id(r): return {c["id"]: c for c in r["candidates"]}


def test_unknown_facts_stay_unknown():
    c = next(c for c in load_catalog(ROOT / "data/catalog.json") if c.id == "suica-pokemon-2006")
    assert c.get("card_number") is None and "card_number" in c.unknown_fields()


def test_every_fact_has_a_source(): assert all(f.source.startswith("https://") for c in load_catalog(ROOT / "data/catalog.json") for f in c.facts.values())


def test_sold_needs_date_and_evidence():
    assert Listing("a", "t", status="sold", price=1, currency="JPY").status == "unknown"
    assert Listing("a", "t", status="sold", sale_date="2026-01-01", evidence="sold page").status == "sold"
    with pytest.raises(ValueError): Listing("a", "t", price=5)


@pytest.mark.parametrize("raw,want", [("No. 006", "6"), ("004/009", "4/9"), ("043/PCG-P", "43/PCGP"), ("none printed", None), (None, None)])
def test_numbers(raw, want): assert V.norm_number(raw) == want


def test_claims():
    c = claims.parse("Topsun Charizard green back"); assert c["fields"] == {"back": "green"} and c["character"] == "Charizard" and c["family"] == "topsun"
    assert "back" not in claims.parse("blue back or green back?")["fields"]
    assert claims.parse("not miscut")["traits"] == [] and claims.parse("ERROR miscut")["traits"] == ["miscut"]


def test_front_alone_cannot_settle_the_back(svc):
    r = svc.search([shot(T + "blue")], ""); assert r["outcome"]["verdict"] == "insufficient" and "back" in r["outcome"]["text"]


def test_text_never_makes_an_exact_match(svc):
    r = svc.search([shot(T + "blue")], "topsun charizard blue back"); assert by_id(r)[T + "blue"]["verdict"] == "probable"
    assert by_id(svc.search([], "topsun charizard blue back"))[T + "blue"]["verdict"] == "insufficient"


def test_photo_beats_title(svc):
    r = by_id(svc.search([shot(T + "blue"), shot(T + "blue", "back", 2)], "green back")); assert r[T + "green"]["verdict"] == "lookalike" and r[T + "blue"]["verdict"] == "probable"


def test_unlisted_border_is_not_forced(svc): assert svc.search([shot("carddass96-pikachu-red", spec={"border": "blue"})], "")["outcome"]["verdict"] == "lookalike"


def test_not_a_card(svc):
    import cv2, numpy as np
    b = cv2.imencode(".jpg", np.random.default_rng(0).integers(0, 255, (600, 500, 3), np.uint8))[1].tobytes()
    assert svc.search([b], "")["candidates"] == []


def test_rejection_is_local_until_asked(svc):
    a, b = [shot("jbase-charizard-norarity", seed=3)], [shot("jbase-charizard-norarity", seed=4)]; i = "jbase-charizard-norarity"
    first = svc.search(a, ""); assert first["outcome"]["id"] == i
    c = svc.corrections.reject(i, "card_number", first["photo_ids"], "number is blurry")
    again = svc.search(a, ""); assert again["outcome"]["id"] is None and by_id(again)[i]["rejected"]["note"] == "number is blurry"
    other = by_id(svc.search(b, ""))[i]; assert other["verdict"] == "exact" and other["reminders"] and not other["rejected"]
    svc.corrections.set_always_check(c["id"], True); assert by_id(svc.search(b, ""))[i]["verdict"] == "probable"
    svc.corrections.undo(c["id"]); assert svc.search(a, "")["outcome"]["id"] == i


def test_listing_groups_and_comps(svc):
    im = [shot(T + "blue"), shot(T + "blue", "back", 2)]
    svc.add_listing(dict(title="blue back", price="100", currency="JPY", status="sold", sale_date="2026-01-01", evidence="sold page"), im)
    svc.add_listing(dict(title="blue back", price="999", currency="JPY", status="active"), im); svc.add_listing(dict(title="blue back", price="999", currency="JPY", status="sold"), im)
    svc.add_listing(dict(title="blue back", price="999", currency="JPY", status="ended_by_seller"), im)
    r = svc.compare(T + "blue"); assert [x["group"] for x in r] == ["sold", "active", "unverified", "ended"] and [x["counts_as_comp"] for x in r] == [True, False, False, False]
    assert r[0]["listing"]["shipping"] is None
    with pytest.raises(ValueError): svc.add_listing(dict(title="x", url="javascript:alert(1)"), [])
    svc.remove_listing(r[0]["listing"]["id"]); assert len(svc.compare(T + "blue")) == 3


def test_miscut_wanted(eng):
    v = dict(item="topsun-gengar-blue", face="front", photo=dict(seed=5)); back = shot("topsun-gengar-blue", "back", 6); l = Listing("x", "Topsun Gengar miscut")
    assert eng.check_listing("topsun-gengar-blue", l, [R.render_view(CAT, v), back], ["miscut"])["verdict"] == "lookalike"
    assert eng.check_listing("topsun-gengar-blue", l, [R.render_view(CAT, v | dict(miscut=[60, 8])), back], ["miscut"])["verdict"] in ("exact", "probable")


def test_bad_upload():
    with pytest.raises(ValueError): unpack(["data:image/png;base64,***"])
