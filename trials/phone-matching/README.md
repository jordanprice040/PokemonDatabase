# Trial: photo matching in a phone's browser

Not part of the app or the website. It asks whether the matcher in `finder/` can run on the website without sending photos anywhere. Measured 2026-12-29; decision rules added and measured 2027-01-01.

**Answer: yes for the technique and on an iPhone, unproven on real cards.** SIFT, which the ready-made browser OpenCV lacks, compiles into a build that downloads in about 1 MB and picks the same card as the current matcher.

## On an iPhone, 2027-01-01

The test page (8 drawn cards, 30 reference pictures) in Safari on the owner's iPhone, before the reference cards were prepared ahead of time:

| | |
|---|---|
| Answered as expected | 8 of 8 |
| One photo with all checks, middle time | 0.99 s |
| One card, slowest | 2.64 s |
| Search a list of 4,817 pictures | 0.10 s |
| Start the matcher | 2.53 s |
| Read the 30 reference cards | 12.26 s |
| Memory used by the matcher | 229 MB |

The 12 s were 30 pictures opened one after another, about 0.4 s each. Opening a picture again took 0.013 s, so nearly all of it was probably waiting for the download. It would also have grown with the list.

`prepare.py` now works out the shortlist points and puts them in `page/rules.json` (1.9 KB a picture, 2.6 KB as text). The phone loads that one file, then fetches only the pictures a photo may show, side by side. In desktop Chromium, with every file made to take 0.4 s to arrive, reading the cards took 12.9 s before, and loading the list takes 0.4 s now. The pictures a photo needs are now fetched when it is matched, and that wait counts in the photo and card times: 2.78 s a photo instead of 2.70 s, and 6.7 s instead of 5.9 s for the slowest card. The whole test took 33 s instead of 45 s. Answers agree with the current matcher as often as before (162 of 164 with phone settings). **The new version has not been timed on a phone.**

## Decision rules, 2027-01-01

The phone version now gives a full answer, not only "same card": it has the glare, cut, border, unlisted-print and another-picture checks and every rule of `finder/engine.py` as of main at 87c3069, including PR 31 (fingers and shine are told from print, plain parts are compared by colour, and a very blurred photo only names the card), PR 35 (different Pokémon in one frame are told apart by their pictures, and a front photo doesn't choose between two backs) and PR 46 (each version is lined up with its own picture, missing or extra print asks for a close-up, and print on foil can rule a version out).

| Held against the current matcher with its text reader off | Same answer |
|---|---|
| 66 benchmark cases, full-size photos, every picture tried | 66 of 66 |
| 205 more: mixed-up photos, unlisted prints, crops, glare, small changes, fingers, printed stripes, heavy blur, other cards in the same frame, versions with the same front, unevenly cropped pictures and print on foil | 205 of 205 |
| 66 benchmark cases as a phone runs them (1000 px, ORB shortlist) | 65 of 66 |
| The 205 more at 1000 px (54 of them with the shortlist, the other 151 have at most three pictures to try) | 200 of 205 |

"Same answer" means the same verdict and the same card, before the cap below. At full size the reasons, warnings and requests are also the same word for word in 202 of the 271 cases. Nearly all the rest differ by a few matching points or a thousandth or two in the cut; 8 also differ in a warning.

With phone settings, two answers are more cautious: "needs another photo" for "probable" (held-03) and "probable" for "exact" (more-02). Four are less cautious: "exact" for "probable", on the right card (the blue and green Topsun Pikachu in frame-crop and frame-crop2). The cap below turns those into "probable" as well. The cause is the photo's size, not the port: given the same photos at 1000 px instead of 1200, the current matcher says "exact" too. At 1200 px it adds a borderline warning, "The language matches none of the known versions", on the right card.

The same warning explains six of the 8 wording differences. The phone uses picture offsets that `prepare.py` measured in catalogue order, and the current matcher measures each pair in the direction it first needs, then inverts it. The two differ by up to 0.28 px at a corner, which was enough to add the warning to a third version, but changed no verdict.

The same answers include the same mistakes. With the text reader off, the current matcher names a card in 28 of the 66 cases, and in 2 of them the photo shows a version that is not in the catalogue. One of those 2 was "exact", so the phone stops at "probable" (`cap` in `engine.mjs`).

In Chromium on one core of a 2.1 GHz server: 2 to 2.6 s a photo with all checks, of which the rules are 0.7 to 0.9 s a card, and 229 MB. The download is 1.14 MB (Brotli). The iPhone run above was before PRs 31, 35 and 46.

Left out: the text reader, the owner's private pictures (`_from_library`) and the search by words alone (`_by_text`), which the website has.

### Keeping it up to date

`page/engine.mjs` and `page/vision.mjs` mirror `finder/engine.py` and `finder/vision.py` function for function, and the pixel work is in `match.cpp` under the same names.

- Limits named in capitals in the Python (such as `DIFFERS` or `DETAIL`), region boxes, title patterns, catalogue entries and how far two versions' pictures are apart (`onto`) are read from `finder/` by `prepare.py`. Changing them needs no change here.
- When a rule itself changes, `prepare.py` lists the Python functions that differ from the ones this was written from. Copy those across, run `check.mjs`, then run `prepare.py --ported`.

## Options

| Option | Download (compressed) | Memory | Accuracy |
|---|---|---|---|
| **Own OpenCV build with SIFT** (this folder) | 0.97 MB | 388 MB with 1400 px photos, 191 MB with 1000 px | Same card as the current matcher on 90 of 90 drawn photos |
| Whole Python matcher through Pyodide 314.0.8 | about 21 MB | 553 MB | Same answers on the 11 cases tried, 10.5 s a photo, 27 s to start |
| Ready-made OpenCV.js 5.0 with ORB | 3.1 MB | not measured | Weaker on drawn cards, see below |

Download sizes are Brotli for the first and last rows. Pyodide's is gzip for its core plus its already compressed packages.

## Accuracy

Drawn cards, whole matcher in Python with only the point finder changed:

| | SIFT (current) | SIFT, photo shrunk to 1000 px | ORB |
|---|---|---|---|
| 66 benchmark cases, answer as expected | 53 | 53 | 51 |
| "Exact" answers that were right | 12 of 12 | 12 of 12 | 12 of 13 |
| 200 random cases (161 known cards): right version offered | 123 | 123 | 113 |
| Same 200: wrong version offered, or an unknown card claimed | 0 | 0 | 0 |

The text reader was off for the 200 random cases. Turning it off for the 66 cases gave 52 as expected and one wrong "exact" (12 of 13).

Sticker artwork, 4,817 private reference pictures, altered copies made and tested on the owner's PC. Nothing but these counts left it:

| | SIFT search as shipped | ORB search, 1000 photo points |
|---|---|---|
| Lightly altered, 80: right | 80 | 80 |
| Medium (more blur, tilt, some glare), 100: right | 90 | 99 |
| Heavy blur and glare, 160: right / flagged "may be another sticker" / nothing | 26 / 50 / 84 | 38 / 76 / 46 |
| Picture removed first, medium, 100: a single answer with no warning | 0 | 0 |
| Same 100: a different sticker offered with a warning | 11 | 17 |

With 400 photo points ORB got 98 of 100 on the medium set. So ORB is good at finding the picture in a long list, and SIFT is better at telling versions apart on the drawn cards.

## The combination

Measured 2026-12-29, before the rules were added.

ORB narrows the list, then SIFT confirms up to four pictures. In Chromium with 1000 px photos and 30 cards it found the same card as the current matcher on 63 of 65 photos and nothing on the other two. On the 25 photos where the current matcher finds no front, it also found none.

Times on one core of a 2.1 GHz server processor, in Chromium:

- About 2.3 s for a photo.
- 0.55 s more to search a list of 4,817 pictures with 400 points. With 1000 points: 1.2 s, or about 5 s slowed four times, and 4.9 s for 20,000 pictures.
- The list costs 1.9 KB a picture (60 points): 9 MB for 4,817 pictures.

## What this does not show

- **One phone, one run.** An iPhone in Safari ran the 8-card test page. The 271-case comparison ran on a computer. Heavily blurred photos were only tried with one or two pictures to compare, not with the shortlist. Older phones, Android and an iPhone's memory limit are untested.
- **No real card photos.** Drawn cards and altered copies of reference pictures are easier than photos.
- **Alignment is not identical.** Final alignment agreed within half a pixel on 61 of 65 photos. Two were off by 1.6 and 2.5 px, and two foil cards by 34 and 44 px. All four had few matching points (13 to 18).
- **No text reader.** The current one needs 13.7 MB of models plus a runtime. Without it the browser version never says "exact".
- The website has no real reference pictures it may publish, so there is nothing to match real cards against yet.

## Repeat it

```
OPENCV=/path/to/opencv bash trials/phone-matching/build.sh     # see the top of the file for what it needs
python trials/phone-matching/prepare.py                       # draws the photos and records the current answers, about 4 minutes
node trials/phone-matching/check.mjs                          # about 3 minutes; --phone for the way a phone runs it
python -m http.server -d trials/phone-matching/page 8790      # then open http://localhost:8790
```

The built files are not in git. OpenCV is under the Apache 2.0 licence, which has to go with the files wherever they are published.
