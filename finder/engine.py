"""Decides what a photo can and cannot prove.

A candidate is EXACT only when the photos rule out every lookalike in the catalogue by a clear margin, and every
named part of the card is visible and agrees with the reference. A part that is merely absent (no rarity symbol)
must be seen absent in two photos, because a glare spot or a finger can hide it in one.
If one lookalike is still standing, the answer is INSUFFICIENT and names the photo that would settle it.
"""
from __future__ import annotations
from pathlib import Path
from . import claims as C, vision as V
from .names import characters
from .layouts import LABEL, PATTERN_BACK, REGION_FIELD
from .schema import Collectible, Listing
import re

EXACT, PROBABLE, LOOKALIKE, INSUFFICIENT, UNRELATED = "exact", "probable", "lookalike", "insufficient", "unrelated"
FIRM = .2        # how near one version a patch must sit (0 = this one, 1 = the other) to be more than a close call
BORDER_OFF = 60  # a border this far from the reference colour (0 to 255) is another colour, not another light
SHOWN = 40       # unpictured entries listed at once for a text search
FEW = {"the", "and", "with", "for", "card", "cards", "sticker", "stickers", "pokemon", "pokémon", "japanese", "vintage", "rare", "version", "from", "set"}
WORD = re.compile(r"[a-z0-9é'♀♂]+|[ぁ-んァ-ヶー一-龠]{2,}")
ORDER = {EXACT: 0, PROBABLE: 1, INSUFFICIENT: 2, LOOKALIKE: 3, UNRELATED: 4}
ASK = {"back": "a photo of the back", "border": "a photo showing all four edges", "card_number": "a sharp close-up of the card number",
       "printing": "a sharp close-up of the lower right corner", "marks": "a sharp close-up of the lower left corner",
       "finish": "your own check of the foil pattern, which this app can't judge yet", "language": "a sharp photo of the text"}


def name(field): return {"card_number": "card number", "printing": "printing", "marks": "stamp or logo", "finish": "foil pattern", "border": "border",
                         "back": "back", "language": "language", "artwork": "artwork"}.get(field, field)


class Engine:
    def __init__(self, catalog: list[Collectible], root: Path, library=None):
        self.library = library          # the owner's private pictures, see library.py
        self.items = {c.id: c for c in catalog}; self.refs = {}
        self.pictured = [c for c in catalog if c.images]; self.unpictured = [c for c in catalog if not c.images]
        self.who = {c.id: set(characters(c.get("character") or c.get("artwork") or "")) for c in catalog}
        self.words = {c.id: set(WORD.findall(" ".join([c.title, *(f.value for f in c.facts.values())]).lower())) for c in catalog}
        for c in catalog:
            for face, p in c.images.items(): self.refs[c.id, face] = V.make_ref(root / p, c.layout, face)

    # ---- what each photo shows -------------------------------------------------
    def look(self, data: bytes) -> dict:
        p = V.Photo(data); regs = {}; plain = {k: r for k, r in self.refs.items() if k[1] == "front" or self.items[k[0]].layout not in PATTERN_BACK}
        for key, ref in plain.items():
            r = V.register(p, ref)
            if r: regs[key] = r
        if not regs and (back := self._pattern_back(p)): return back
        if not regs:            # foil and heavy blur hide points, so try once more with looser matching
            p = V.Photo(data, features=6000)
            regs = {key: r for key, ref in plain.items() if (r := V.register(p, ref, ratio=.85))}
            if not regs and (back := self._pattern_back(p)): return back
        if not regs: return dict(photo=p, face=None, regs={})
        best = max(regs, key=lambda k: regs[k].inliers); face = best[1]
        # only references that explain the picture about as well as the best one share its artwork
        regs = {k[0]: r for k, r in regs.items() if k[1] == face and r.inliers >= .5 * regs[best].inliers}
        c = self.items[best[0]]; ref = self.refs[best]; art = c.get("artwork") if face == "front" else None
        flat = V.refine(p, regs[best[0]], ref); blur = V.blur_of(flat, ref)
        # every catalogued version of this card must be considered, even one whose own points matched poorly
        same = (lambda o: o.get("artwork") == art) if face == "front" else (lambda o: o.get("character") == c.get("character"))
        kin = [k for k, o in self.items.items() if (k, face) in self.refs and o.family == c.family and (k == best[0] or same(o))]
        V.hide_glare(flat, [self.refs[k, face] for k in kin], blur)
        for k in kin:       # versions of one card share a layout, so they share one alignment
            regs[k] = V.Registration(regs[k].inliers if k in regs else V.MIN_ART_INLIERS, flat.M, flat.flat, flat.seen, flat.zoom)
        out = dict(photo=p, face=face, regs=regs, best=best[0], blur=blur, layout=c.layout, number=None, shift=None)
        if face == "front":
            out["number"] = V.read_number(regs[best[0]], c.layout, p) if blur < 3 else None
            out["shift"] = V.cut_shift(p, regs[best[0]])
        return out

    def _pattern_back(self, p):
        """A back that is the same text pattern on every card of the family. It gives the ink colour and nothing about the character."""
        for lay in sorted(PATTERN_BACK):
            ids = [k for k, c in self.items.items() if c.layout == lay and (k, "back") in self.refs]
            hit = next((h for k in ids[:1] if (h := V.text_pattern(p, self.refs[k, "back"]))), None)
            if hit:
                ink, info = V.ink_colour(p, hit[1]); reg = V.Registration(0, None, None, None, 0.)
                return dict(photo=p, face="back", regs={k: reg for k in ids}, best=ids[0], blur=0., layout=lay, number=None, shift=None, ink=ink, ink_info=info)

    def _pair(self, view, a: Collectible, b: Collectible) -> dict:
        """field -> 'a' | 'b' | 'neither' | 'unclear' | 'not_visible' for one photo. Each pair is measured once, so both sides agree."""
        memo = view.setdefault("pairs", {})
        if (b.id, a.id) in memo: return {f: {"a": "b", "b": "a"}.get(x, x) for f, x in memo[b.id, a.id].items()}
        if (a.id, b.id) not in memo: memo[a.id, b.id] = self._measure(view, a, b)
        return memo[a.id, b.id]

    def _measure(self, view, a, b):
        face = view["face"]
        if (a.id, face) not in self.refs or (b.id, face) not in self.refs or a.id not in view["regs"]: return {}
        if "ink" in view:
            x, y = a.get("back"), b.get("back")
            if x == y: return {}         # _judge holds the ink against each item on its own
            out = "a" if view["ink"] == x else "b" if view["ink"] == y else view["ink"]
            if out in ("a", "b"): view.setdefault("firm", {}).setdefault(frozenset((a.id, b.id)), set()).add("back")
            return {"back": "neither" if out not in ("a", "b", "unclear") else out}
        foil = bool(a.get("finish") or b.get("finish"))
        res = V.compare(view["regs"][a.id], self.refs[a.id, face], self.refs[b.id, face], a.layout, face, view["blur"], skip=("art",) if foil else ())
        got: dict[str, set] = {}; firm = view.setdefault("firm", {}).setdefault(frozenset((a.id, b.id)), set())
        for r, v in res.items():
            if r not in REGION_FIELD: continue
            got.setdefault(REGION_FIELD[r], set()).add(v["vote"])
            if v["vote"] in "ab" and not FIRM < v["t"] < 1 - FIRM: firm.add(REGION_FIELD[r])
        out = {f: "unclear" if {"a", "b"} <= x else next(k for k in ("a", "b", "neither", "unclear", "not_visible") if k in x) for f, x in got.items()}
        if face == "front" and a.get("finish") and b.get("finish") and a.get("finish") != b.get("finish"):
            out["finish"] = "unclear"       # a check tuned on drawn foil called real square-prism foil cracked ice, so none is used
        if face == "front" and view["number"]:       # OCR is a second opinion on the number
            n, conf = view["number"]; na, nb = V.norm_number(a.get("card_number")), V.norm_number(b.get("card_number"))
            if na != nb and conf > .6 and n in (na, nb):
                o = "a" if n == na else "b"; p = out.get("card_number")
                out["card_number"] = o if p in (None, o, "unclear", "not_visible") else "unclear"
        return out

    # ---- verdicts ----------------------------------------------------------------
    def identify(self, images: list[bytes], text: str = "") -> dict:
        views = [self.look(d) for d in images]; said = C.parse(text); used = [v for v in views if v["face"]]
        fronts = [v for v in used if v["face"] == "front"]
        cands = []
        for c in self.pictured:
            r = self._judge(c, used, fronts, said, bool(images))
            if r: cands.append(r)
        near = self._neighbours(cands, fronts) if fronts else []
        cands.sort(key=lambda r: (ORDER[r["verdict"]], -r["strength"], r["id"])); more = part = 0
        private = self._from_library(views, said) if images and not used and self.library else []
        if private: cands = private
        elif not fronts and not any("ink" not in v for v in used):
            rows, more, part = self._by_text(text, said, bool(images)); words = set(WORD.findall((text or "").lower())) - FEW
            for r in cands:          # scored like the entries without a picture, so the two kinds share one order
                if not r["strength"]: r["strength"] = self._word_score(self.items[r["id"]], words, said)
            cands = sorted(cands + rows, key=lambda r: (ORDER[r["verdict"]], -r["strength"]))
        shifts = [v["shift"] for v in fronts if v["shift"]]
        return dict(candidates=cands, outcome=self._outcome(cands, images, used, more, part), more=more, part=part, unpictured=near, copy=self._copy(shifts), said=said,
                    photos=[dict(face=v["face"] or ("front" if v.get("private") else None), blur=v.get("blur"), number_read=(v.get("number") or [None])[0]) for v in views])

    def _from_library(self, views, said):
        """Photos that no card reference explains, held against the owner's private pictures. Never better than probable."""
        won, open_, lost, unlike = {}, {}, {}, {}
        for v in views:
            hits = self.library.find(v["photo"]); v["private"] = bool(hits)
            for h in hits:
                rivals = [o for o in hits if o is not h and o["id"] not in h["beats"]]; beaten = next((o for o in hits if h["id"] in o["beats"]), None)
                if beaten: lost.setdefault(h["id"], (h["points"], beaten["id"]))
                elif rivals: open_.setdefault(h["id"], (h["points"], rivals[0]["id"]))
                else: won[h["id"]] = max(won.get(h["id"], 0), h["points"]); unlike[h["id"]] = unlike.get(h["id"], True) and h["unlike"]
        rows = []; mixed = {"mixed": dict(item="", fields=["artwork"], ask="photos of one card at a time")} if len(won) > 1 else {}
        for iid, n in won.items():
            c = self.items[iid]; flags = ["Matched to the maker's picture of the design, not to a printed copy. Print, foil, back and condition were not checked."]; contra = []
            need = dict(mixed)
            if unlike[iid]: need["other_version"] = dict(item="", fields=["artwork"], ask="a sharp photo without glare, and compare the background and name label with the picture"); flags.insert(0, "Parts of the photo don't look like this picture. The same drawing is often reused in another series, so this may be a different sticker.")
            if said["character"] and self.who[iid] and said["character"] not in self.who[iid]: flags.append(f"The text names {said['character']}, but the photo shows {c.get('character')}.")
            for f, x in said["fields"].items():
                if c.get(f) and self._differs(f, c.get(f), x): contra.append(dict(field=f, text=f"The text says {x}; this item is {c.get(f)}.", source="text"))
            rows.append(self._row(c, LOOKALIKE if contra else INSUFFICIENT if need else PROBABLE, n, [dict(field="artwork", text=f"Artwork lines up with the maker's picture ({n} matching points).", source="photo")], contra, need, flags))
        for iid, (n, other) in open_.items():
            if iid not in won: rows.append(self._row(self.items[iid], INSUFFICIENT, n, [dict(field="artwork", text=f"Artwork lines up with the maker's picture ({n} matching points).", source="photo")], [],
                                                     {other: dict(item=self.items[other].title, fields=["artwork"], ask="a sharp, straight photo of the whole sticker")}))
        for iid, (n, other) in lost.items():
            if iid not in won and iid not in open_: rows.append(self._row(self.items[iid], LOOKALIKE, n, [], [dict(field="artwork", text=f"Same or similar artwork, but the photo looks more like {self.items[other].title}.", source="photo")], {}))
        for r in rows: r["item"]["private_picture"] = True
        return sorted(rows, key=lambda r: (ORDER[r["verdict"]], -r["strength"], r["id"]))

    def _neighbours(self, cands, fronts):
        """Entries with no picture that a photo match can't rule out. An exact claim must not hide them."""
        near = []
        for r in cands:
            if r["verdict"] not in (EXACT, PROBABLE): continue
            c = self.items[r["id"]]; read = not any(LABEL["card_number"] in f or "number was read" in f for f in r["flags"]) and "card_number" in V.regions(c.layout, "front")
            for s in self.unpictured:
                if s.family != c.family or not self.who[s.id] & self.who[c.id]: continue
                if s.get("artwork") and c.get("artwork") and s.get("artwork") != c.get("artwork"): continue
                if read and s.get("card_number") and c.get("card_number") and self._differs("card_number", s.get("card_number"), c.get("card_number")): continue
                if any(s.get(f) and c.get(f) and s.get(f) != c.get(f) for f in ("border", "back") if any(k["field"] == f and k["source"] == "photo" for k in r["signals"])): continue
                near.append(dict(id=s.id, title=s.title, beside=c.id))
            mine = [n for n in near if n["beside"] == c.id]
            if mine:
                r["flags"].append(f"{mine[0]['title']} is also on file without a picture" + (f", and so are {len(mine) - 1} more like it" if len(mine) > 1 else "") + ", so this photo can't rule that out.")
                r["verdict"] = PROBABLE
        return near

    def _word_score(self, c, words, said):
        n = V.norm_number(said["number"])
        return 3 * len(words & self.words[c.id]) + 3 * bool(n and V.norm_number(c.get("card_number"))) + 3 * sum(c.get(f) == v for f, v in said["fields"].items()) + 3 * (c.family == said["family"]) + (len(self.who[c.id]) == 1)

    def _by_text(self, text, said, had_photo):
        """Entries without a picture, ranked by how many of the typed words they contain."""
        words = set(WORD.findall((text or "").lower())) - FEW; n = V.norm_number(said["number"]); hits = []
        if not words: return [], 0, 0
        for i, c in enumerate(self.unpictured):
            if said["family"] and c.family != said["family"] and c.family not in C.ALSO.get(said["family"], ()): continue
            if said["character"] and said["character"] not in self.who[c.id]: continue
            own = V.norm_number(c.get("card_number"))
            if n and own and n != own and n.split("/")[0] != own or n and not own and c.get("card_number"): continue
            if any(c.get(f) and self._differs(f, c.get(f), v) for f, v in said["fields"].items() if f in ("back", "border", "language", "printing")): continue
            common = words & self.words[c.id]
            if not said["character"] and not said["family"] and len(common) * 2 <= len(words): continue
            hits.append((self._word_score(c, words, said), i, c, len(common) == len(words)))
        full = [h for h in hits if h[3]]; part = len(hits) - len(full) if full else 0; hits = sorted(full or hits, key=lambda h: (-h[0], h[1]))
        why = {"photo": "There is no verified reference image for this item yet."}
        return [self._row(c, INSUFFICIENT, s, [], [], dict(why)) for s, _, c, _ in hits[:SHOWN]], max(0, len(hits) - SHOWN), part

    def _judge(self, c, used, fronts, said, had_photo):
        sig, contra, need = [], [], {}
        seen = [v for v in used if c.id in v["regs"]]; strength = sum(v["regs"][c.id].inliers for v in seen)
        same_char = said["character"] and said["character"] == c.get("character"); same_fam = c.family in {said["family"], *C.ALSO.get(said["family"], ())} if said["family"] else None
        if fronts and not any(c.id in v["regs"] for v in fronts):
            # the front matches somebody else's artwork
            o = self.items[fronts[0]["best"]]
            if o.family == c.family and o.get("character") == c.get("character") and o.get("character"):
                return self._row(c, LOOKALIKE, 0, [], [dict(field="artwork", text=f"Same character, different artwork. The photo shows the art of {o.title}.", source="photo")], {})
            return None
        if not seen:
            if not (same_char or (same_fam and not said["character"])) or same_fam is False: return None
            why = "No clear photo was matched to a reference image." if had_photo else "No photo was given, only text."
            for f, v in said["fields"].items():
                if c.get(f) and self._differs(f, c.get(f), v): contra.append(dict(field=f, text=f"The text says {v}; this item is {c.get(f)}.", source="text"))
            n = V.norm_number(said["number"])
            if n and V.norm_number(c.get("card_number")) and n != V.norm_number(c.get("card_number")):
                contra.append(dict(field="card_number", text=f"The text gives number {said['number']}; this item is {c.get('card_number')}.", source="text"))
            return self._row(c, LOOKALIKE if contra else INSUFFICIENT, 0, [], contra, {"photo": why})
        if any(v["face"] == "front" for v in seen): sig.append(dict(field="artwork", text=f"Artwork lines up with the reference ({strength} matching points).", source="photo"))
        else: sig.append(dict(field="back", text="The back has the text pattern this set shares. It does not say which character is on the front." if all("ink" in v for v in seen)
                              else f"Back lines up with the reference ({strength} matching points).", source="photo"))
        by_text, neither, flags, once = False, set(), [], set()
        for ink in sorted({v["ink"] for v in seen if "ink" in v} - {"unclear", c.get("back")}):
            contra.append(dict(field="back", text="The photo shows a back colour that matches none of the known versions." if ink == "neither" else f"The photo shows a {ink} back. This item has {self._val(c, 'back')}.", source="photo"))
        pics = self._distinct([v for v in seen if v["face"] == "front"], c.id)
        for s in self.pictured:
            if s.id == c.id or s.family != c.family or not any(s.id in v["regs"] for v in seen): continue
            if fronts and not any(s.id in v["regs"] for v in fronts): continue       # a shared back does not make another character a rival
            votes: dict[str, set] = {}
            for v in seen:
                for f, x in self._pair(v, c, s).items():
                    if c.get(f) != s.get(f) or x == "neither" and c.get(f): votes.setdefault(f, set()).add(x)      # a difference between two pictures of the same printed fact is wear or light
            wins = [f for f, x in votes.items() if "a" in x and "b" not in x]; loses = [f for f, x in votes.items() if "b" in x and "a" not in x]
            sure = {f for v in seen for f in v.get("firm", {}).get(frozenset((c.id, s.id)), ()) if self._pair(v, c, s).get(f) in ("a", "b")}
            close = [f for f in loses if f not in sure]; loses = [f for f in loses if f in sure]
            neither |= {f for f, x in votes.items() if x == {"neither"}}
            for f in {"border", "back"} & neither - {k["field"] for k in contra}:       # nothing can hide a whole border or back
                contra.append(dict(field=f, text=f"The photo shows a {f} colour that matches none of the known versions.", source="photo"))
            for f in loses:
                if not any(k["field"] == f for k in contra):
                    contra.append(dict(field=f, text=f"The photo shows {self._val(s, f)}. This item has {self._val(c, f)}.", source="photo"))
            for f in wins:
                if not any(k["field"] == f for k in sig): sig.append(dict(field=f, text=f"{name(f).capitalize()} matches: {self._val(c, f)}.", source="photo", rules_out=[s.id]))
                else: next(k for k in sig if k["field"] == f).setdefault("rules_out", []).append(s.id)
            clear = {(f, x) for v in seen for f, x in self._pair(v, c, s).items() if f in v.get("firm", {}).get(frozenset((c.id, s.id)), ())}
            if any((f, "a") in clear and (f, "b") in clear for f, _ in clear):       # one photo clearly shows this version, another clearly shows the other
                need["mixed"] = dict(item=s.title, fields=["artwork"], ask="photos of one card at a time"); continue
            if loses: continue
            if wins:
                if not set(wins) & sure: flags.append(f"Close call: the {name(wins[0])} only just looks more like this version than {s.title}.")
                elif len(pics) < 2 and all(self._absent(c, f) for f in wins if f in sure): once.add(next(f for f in wins if f in sure))
                continue
            if close: need[s.id] = dict(item=s.title, fields=close, ask=ASK.get(close[0], "another photo")); continue
            diff = [f for f in ASK if (c.get(f) or s.get(f)) and self._differs(f, c.get(f), s.get(f))] or ["artwork"]
            hint = [f for f in diff if f in said["fields"] and c.get(f) == said["fields"][f] and s.get(f)]
            if hint:
                by_text = True; sig.append(dict(field=hint[0], text=f"The text says {name(hint[0])} is {c.get(hint[0])}. Not confirmed by a photo.", source="text"))
            else:
                knowable = [f for f in diff if f in votes] or [f for f in diff if f == "back"] or diff
                need[s.id] = dict(item=s.title, fields=knowable, ask=ASK.get(knowable[0], "another photo"))
        for f in once: flags.append(f"Only one photo shows that the {dict(printing='rarity symbol').get(f, name(f))} is missing, and glare or a finger can hide it. Add a second photo from another angle.")
        for f, v in said["fields"].items():
            if c.get(f) and self._differs(f, c.get(f), v):
                if any(k["field"] == f and k["source"] == "photo" for k in sig): flags.append(f"The text says {name(f)} is {v}, but the photo shows {c.get(f)}.")
                else: contra.append(dict(field=f, text=f"The text says {v}; this item is {c.get(f)}.", source="text"))
        if not contra: self._check_front(c, pics, contra, flags, need)
        for v in seen:
            if v["face"] == "front":
                odd = V.unexplained(v["regs"][c.id], self.refs[c.id, "front"], c.layout, v["blur"], skip=("art",) if c.get("finish") else ())
                if odd: flags.append("Something in the " + " and ".join(sorted(set(odd))) + " is not on the reference: possibly an unlisted stamp or version, or something covering the card.")
        for f in neither - {"border", "back"}: flags.append(f"The {name(f)} matches none of the known versions.")
        soft = [f for f, k in ((k["field"], k) for k in sig) if c.facts.get(f) and c.facts[f].status == "reported" and k.get("rules_out")]
        if soft: flags.append(f"The reference for {', '.join(name(f) for f in soft)} comes from collector reports, not a published checklist.")
        if not c.get("card_number") and not c.get("printing") and not soft: flags.append("The catalogue entry is incomplete, with no number or printing recorded.")
        front = bool(pics); other = [v for v in used if v not in seen and (c.id, v["face"]) in self.refs]
        if other and not contra: need["mixed"] = dict(item="", fields=["artwork"], ask="photos of one card at a time")
        if contra: verdict = LOOKALIKE
        elif need or not front: verdict = INSUFFICIENT
        elif flags or by_text: verdict = PROBABLE
        else: verdict = EXACT
        if not front and not contra: need.setdefault("front", dict(item="", fields=["artwork"], ask="a photo of the front"))
        return self._row(c, verdict, strength, sig, contra, need, flags)

    def _check_front(self, c, pics, contra, flags, need):
        """Hold every named part of the front against this item's own reference, whether or not a lookalike is on file."""
        seen: dict[str, list] = {}; offs = []; own = V.norm_number(c.get("card_number"))
        for v in pics:
            res = V.check_regions(v["regs"][c.id], self.refs[c.id, "front"], c.layout, v["blur"])
            for r, x in res.items(): seen.setdefault(r, []).append(x["state"])
            if c.get("border") and (off := V.border_off(v["regs"][c.id], self.refs[c.id, "front"], c.layout, v["blur"])) is not None: offs.append(off)
            seen.setdefault("border", []).append("ok" if V.border_seen(v["regs"][c.id], c.layout) else "hidden")
            if v["number"] and v["number"][1] > .5 and v["number"][0] != own and c.get("card_number"):       # with no number on file there is nothing to disagree with
                n = v["number"][0]; x = res.get("card_number", {})
                if own and n == own.split("/")[0]: continue           # half a number is not a different number
                if own and x.get("r", 1) < .97: contra.append(dict(field="card_number", text=f"The photo shows number {n}. This item has {self._val(c, 'card_number')}.", source="photo")); return
                flags.append(f"The number was read as {n}, but this item has {self._val(c, 'card_number')}.")
        if offs and min(offs) > BORDER_OFF:
            contra.append(dict(field="border", text=f"The photo's border is a different colour. This item has {self._val(c, 'border')}.", source="photo")); return
        for r, x in seen.items():
            if len(x) > 1 and len(set(x)) == 1 and x[0] in ("extra", "differs"):       # two photos agree that this part is not as it should be
                need["part"] = dict(item="", fields=[REGION_FIELD.get(r, "artwork")], ask=f"a sharp close-up of the {LABEL[r]}, which doesn't match any version on file")
            if "extra" in x: flags.append(f"There is print or a mark in the {LABEL[r]} that this version should not have.")
            elif "differs" in x: flags.append(f"The {LABEL[r]} does not look like the reference.")
            elif "ok" not in x: flags.append(f"The {LABEL[r]} is {'too blurred to check' if 'faint' in x else 'not visible, or missing from the card'}.")

    @staticmethod
    def _distinct(fronts, cid):
        """The same picture uploaded twice is one piece of evidence."""
        out, at = [], []
        for v in fronts:
            q = V.outline(v["photo"], v["regs"][cid])
            if all(abs(q - o).max() > .01 for o in at): out.append(v); at.append(q)
        return out

    def _absent(self, c, field):
        """True if this item is told apart by something that is not there."""
        if (c.id, "front") not in self.refs or field in ("back", "border", "finish"): return False
        r = [k for k, f in REGION_FIELD.items() if f == field and k in V.regions(c.layout, "front")]
        return bool(r) and all(V.is_blank(self.refs[c.id, "front"], c.layout, k) for k in r)

    @staticmethod
    def _differs(f, a, b):
        if a is None or b is None: return a is not b
        return V.norm_number(a) != V.norm_number(b) if f == "card_number" else a != b

    @staticmethod
    def _val(c, f):
        if f == "card_number" and c.get(f) == "none printed": return "no printed number"
        if not c.get(f): return f"a {name(f)} the catalogue has no record of"
        return {"back": "a {} back", "border": "a {} border", "card_number": "number {}"}.get(f, "{}").format(c.get(f))

    @staticmethod
    def _row(c, verdict, strength, sig, contra, need, flags=()):
        return dict(id=c.id, title=c.title, family=c.family, verdict=verdict, strength=strength, signals=sig, contradictions=contra, flags=list(flags),
                    unresolved=need, ask=next((n["ask"] for n in need.values() if isinstance(n, dict)), None), item=c.to_dict())

    @staticmethod
    def _outcome(cands, images, used, more=0, part=0):
        top = cands[0]["verdict"] if cands else None
        if top not in (EXACT, PROBABLE) and any("mixed" in c["unresolved"] for c in cands):
            return dict(verdict=INSUFFICIENT, id=None, options=[c["id"] for c in cands if "mixed" in c["unresolved"]], text="These photos show more than one card. Search one card at a time.")
        if top in (EXACT, PROBABLE): return dict(verdict=top, id=cands[0]["id"], text=cands[0]["title"])
        open_ = [c for c in cands if c["verdict"] == INSUFFICIENT]
        if open_:
            ask = next((c["ask"] for c in open_ if c["ask"]), None)
            return dict(verdict=INSUFFICIENT, id=None, options=[c["id"] for c in open_], text=f"Could be {len(open_) + more} different item{'s' if len(open_) + more > 1 else ''}. " + (f"Add {ask} to settle it." if ask else "A clear photo is needed.") + (f" {part} other{'s' if part > 1 else ''} fit only part of what you typed." if part else ""))
        if cands: return dict(verdict=LOOKALIKE, id=None, text="Close, but every known version is contradicted. This may be a version that is not in the catalogue.")
        return dict(verdict=INSUFFICIENT, id=None, options=[], text="Nothing in the catalogue matches." if used or not images else "The photo could not be matched to any reference.")

    @staticmethod
    def _copy(shifts):
        """Traits of this one copy, kept apart from which card it is."""
        known = [[abs(x) for x in s if x is not None] for s in shifts]; m = max((max(k) for k in known if k), default=0)
        full = any(len(k) == 2 for k in known)      # "normal" needs both directions measured, a miscut needs only one
        cut = "miscut" if m > .055 else "not measurable" if not full else "off-centre" if m > .025 else "normal"
        return dict(cut=cut, shift=max(shifts, key=lambda s: max(abs(x or 0) for x in s)) if shifts else None)

    # ---- is this listing the one I want? --------------------------------------------
    def check_listing(self, target_id: str, listing: Listing, images: list[bytes], want_traits=()) -> dict:
        res = self.identify(images, listing.title); row = next((r for r in res["candidates"] if r["id"] == target_id), None)
        t = self.items[target_id]
        if row is None and not t.images and not res["outcome"].get("id") and (not res["said"]["character"] or not self.who[t.id] or res["said"]["character"] in self.who[t.id]):
            row = self._row(t, INSUFFICIENT, 0, [], [], {"photo": "There is no verified reference image for this item yet."}, ["There is no picture of this item on file, so a photo can't confirm it."])
        if row is None:
            row = self._row(t, UNRELATED, 0, [], [], {}); shown = res["outcome"].get("id")
            row["flags"].append(f"The photo looks like {self.items[shown].title}." if shown else "Nothing in this listing matches the item you want.")
        for tr in want_traits:
            cut = res["copy"]["cut"]
            if tr != "miscut" or row["verdict"] in (LOOKALIKE, UNRELATED): continue
            if cut == "miscut": row["signals"].append(dict(field="cut", text="The print is shifted past the border, so this copy is miscut.", source="photo"))
            elif cut in ("normal", "off-centre"):
                row["verdict"] = LOOKALIKE; row["contradictions"].append(dict(field="cut", text=f"You want a miscut. This copy's cut looks {cut}.", source="photo"))
            else:
                row["verdict"] = INSUFFICIENT; row["unresolved"]["cut"] = dict(item="", fields=["cut"], ask="a photo with all four edges in view"); row["ask"] = row["ask"] or "a photo with all four edges in view"
        if "miscut" in res["said"]["traits"] and res["copy"]["cut"] == "normal": row["flags"].append("The title says miscut, but the photo shows a normal cut.")
        return row | dict(copy=res["copy"], photos=res["photos"])
