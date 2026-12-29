# Benchmark cases

Each case is drawn by `render.py`, so the right answer is known. Cases live in `cases_dev.json` (used while tuning)
and `cases_heldout.json` (written by a reviewer who did not see the matching code, run after it was frozen).

A case:

```json
{"id": "dev-01", "kind": "identify", "tags": ["same-front"], "why": "one line on what makes it hard",
 "photos": [{"item": "topsun-charizard-blue", "face": "front", "photo": {"blur": 1.0}}],
 "text": "", "truth": "topsun-charizard-blue", "expect": ["exact"], "lookalikes": ["topsun-charizard-green"]}
```

- `kind: identify` asks "what is this?". `truth` is a catalogue id, or null when the photos cannot settle it or the item is not in the catalogue.
- `kind: listing` asks "is this listing the one I want?". It adds `target` (catalogue id), optional `want: ["miscut"]`, and `text` is the seller's title.
- What the tool promises, so expectations are fair: `exact` needs clear photos of every named part of the front (border, name, number, logo, symbol area), and the back when versions differ only there. If a version is told apart only by something *missing* (no number, no rarity symbol), one front photo gives at most `probable`; two different front photos can give `exact`. Entries whose deciding fact comes from collector reports, or with neither a number nor a printing recorded, give at most `probable`. So do entries with an unpictured neighbour in `data/checklists.txt` that the photo can't rule out. Photos of two different cards give `insufficient`.
- `expect` lists the acceptable verdicts: `exact`, `probable`, `insufficient`, `lookalike`, and for listings also `unrelated`.
- `lookalikes` lists the wrong versions that must not be offered as exact or probable.

A photo (`item` and `face` say what is drawn; `face` is `front` or `back`, and only Topsun has backs):

- `spec`: overrides that draw a version the catalogue lacks, e.g. `{"extra_stamp": "WIN"}`, `{"back": "red"}`, `{"border": "blue"}`, `{"number": "7"}`, `{"logo": false}`, `{"rarity": true}`, `{"artwork": "some new art"}`.
- `miscut`: `[dx, dy]` pixels the print is shifted on a 590 x 860 card. About 33 or more on one axis is a miscut by the definition used here (the border is cut away).
- `photo`: `seed` int, `blur` 0 to 6, `noise` 0 to 15, `crop` [left, top, right, bottom] kept, as card fractions, `cover` same, hidden by a thumb, `tilt` degrees up to 180, `persp` 0 to 0.12, `scale` 0.25 to 1, `light` 0 to 0.7, `warm` -0.3 to 0.3, `glare` bool, `jpeg` 20 to 95.
