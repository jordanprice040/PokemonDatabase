import json
from pathlib import Path
P = lambda i, face="front", spec=None, miscut=None, **ph: {"item": i, "face": face} | ({"spec": spec} if spec else {}) | ({"miscut": miscut} if miscut else {}) | ({"photo": ph} if ph else {})
C = []
def case(tags, why, photos, truth, expect, look=(), text="", kind="identify", **kw):
    C.append(dict(id=f"dev-{len(C)+1:02d}", kind=kind, tags=tags, why=why, photos=photos, text=text, truth=truth, expect=expect, lookalikes=list(look), **kw))
T = "topsun-charizard-"; TL = [T + "blue", T + "green", T + "nonum"]; w = lambda l, x: [i for i in l if i != x]
case(["back"], "Front and back both clear", [P(T+"blue", seed=1), P(T+"blue", "back", seed=2)], T+"blue", ["exact"], w(TL, T+"blue"), "topsun charizard")
case(["incomplete", "back"], "Front only, but blue and green backs share this front", [P(T+"green", seed=3)], None, ["insufficient"], [T+"nonum"], "topsun charizard")
case(["error"], "No printed number, shown in one front photo only", [P(T+"nonum", seed=4), P(T+"nonum", "back", seed=5)], T+"nonum", ["probable"], w(TL, T+"nonum"), "topsun charizard no number")
case(["blurry", "border"], "Blurred red version", [P("carddass96-pikachu-red", seed=6, blur=2.6)], "carddass96-pikachu-red", ["exact"], ["carddass96-pikachu-green"], "carddass pikachu")
case(["warm light", "border"], "Green version under warm indoor light", [P("carddass96-charizard-green", seed=7, warm=.22, light=.5)], "carddass96-charizard-green", ["exact"], ["carddass96-charizard-red", "carddass97-charizard"], "carddass charizard")
case(["different art"], "Forest card, not the ride promo", [P("pokepark-forest-pikachu", seed=8, tilt=25)], "pokepark-forest-pikachu", ["exact"], ["pokepark-promo-pikachu"], "pokepark pikachu 2005")
case(["glare"], "Ride promo with glare", [P("pokepark-promo-munchlax", seed=9, glare=True)], "pokepark-promo-munchlax", ["exact", "probable"], ["pokepark-forest-munchlax"], "munchlax pokepark")
case(["small mark"], "Tiny rarity symbol is present", [P("jbase-charizard-rarity", seed=10, blur=1.2)], "jbase-charizard-rarity", ["exact", "probable"], ["jbase-charizard-norarity"], "japanese base set charizard no rarity?")
case(["cropped", "small mark"], "Corner with the symbol is cropped off", [P("jbase-charizard-norarity", seed=11, crop=[0, 0, 1, .72])], None, ["insufficient"], [], "japanese base set charizard")
case(["foil"], "Cracked-ice foil, white border", [P("meiji98-prism-cracked-white", seed=12)], "meiji98-prism-cracked-white", ["probable"], ["meiji98-prism-prism-white", "meiji98-prism-cracked-none", "meiji98-prism-prism-none"], "meiji 1998 prism")
case(["foil"], "Square-prism foil, no border", [P("meiji98-prism-prism-none", seed=13)], "meiji98-prism-prism-none", ["probable"], ["meiji98-prism-prism-white", "meiji98-prism-cracked-none", "meiji98-prism-cracked-white"], "meiji 1998 prism")
case(["language"], "English reprint sold on the PokéPark art", [P("english-reprint-lugia", seed=14)], "english-reprint-lugia", ["probable", "exact"], ["pokepark-blue-lugia"], "pokepark lugia")
case(["unlisted"], "A stamp the catalogue does not know", [P("pokepark-forest-celebi", spec={"extra_stamp": "WIN"}, seed=15)], None, ["probable", "lookalike", "insufficient"], ["pokepark-promo-celebi"], "pokepark celebi", never_exact=True)
case(["unlisted"], "No-number front with a green back, which the catalogue does not list", [P(T+"nonum", seed=16), P(T+"green", "back", seed=17)], None, ["lookalike"], TL, "topsun charizard")
case(["miscut"], "Collector wants a miscut, copy is one", [P("topsun-gengar-blue", miscut=[60, 8], seed=18), P("topsun-gengar-blue", "back", seed=19)], "topsun-gengar-blue", ["exact", "probable"], [], "Topsun Gengar miscut error", "listing", target="topsun-gengar-blue", want=["miscut"])
case(["miscut", "title lies"], "Title says miscut, card is only cut normally", [P("topsun-gengar-blue", seed=20), P("topsun-gengar-blue", "back", seed=21)], None, ["lookalike"], ["topsun-gengar-blue"], "RARE Topsun Gengar MISCUT", "listing", target="topsun-gengar-blue", want=["miscut"])
case(["title lies", "back"], "Title says green back, photo shows blue", [P(T+"blue", seed=22), P(T+"blue", "back", seed=23)], None, ["lookalike"], [T+"green"], "1995 Topsun Charizard green back", "listing", target=T+"green")
case(["blurry"], "So blurred that nothing small survives", [P("jbase-charizard-rarity", seed=24, blur=8, scale=.5)], None, ["insufficient"], [], "japanese charizard base set")
Path(__file__).with_name("cases_dev.json").write_text(json.dumps(C, ensure_ascii=False, indent=1), encoding="utf-8"); print(len(C))
