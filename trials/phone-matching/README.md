# Trial: photo matching in a phone's browser

Not part of the app or the website. It asks whether the matcher in `finder/` can run on the website without sending photos anywhere. Measured 2026-12-29.

**Answer: yes for the technique, unproven on a real phone and on real cards.** SIFT, which the ready-made browser OpenCV lacks, compiles into a build that downloads in under 1 MB and picks the same card as the current matcher.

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

ORB narrows the list, then SIFT confirms up to four pictures. In Chromium with 1000 px photos and 30 cards it found the same card as the current matcher on 63 of 65 photos and nothing on the other two. On the 25 photos where the current matcher finds no front, it also found none.

Times on one core of a 2.1 GHz server processor, in Chromium:

- About 2.3 s for a photo.
- 0.55 s more to search a list of 4,817 pictures with 400 points. With 1000 points: 1.2 s, or about 5 s slowed four times, and 4.9 s for 20,000 pictures.
- The list costs 1.9 KB a picture (60 points): 9 MB for 4,817 pictures.

## What this does not show

- **No phone was used.** The "phone" was desktop Chromium. Safari, an iPhone's speed and its memory limit are untested.
- **No real card photos.** Drawn cards and altered copies of reference pictures are easier than photos.
- **Alignment is not identical.** Final alignment agreed within half a pixel on 61 of 65 photos. Two were off by 1.6 and 2.5 px, and two foil cards by 34 and 44 px. All four had few matching points (13 to 18).
- **Only the core is ported**: finding points, lining up, fine alignment and comparing one region between two versions. On 35 region comparisons it gave the same vote as Python. The decision rules, glare, cut and unknown-print checks are not ported.
- **No text reader.** The current one needs 13.7 MB of models plus a runtime. Without it a browser version should never say "exact".
- The website has no real reference pictures it may publish, so there is nothing to match real cards against yet.

## Repeat it

```
OPENCV=/path/to/opencv bash trials/phone-matching/build.sh     # see the top of the file for what it needs
python trials/phone-matching/prepare.py                       # draws the photos and records the current answers
node trials/phone-matching/check.mjs                          # about 3 minutes
python -m http.server -d trials/phone-matching/page 8790      # then open http://localhost:8790
```

The built files are not in git. OpenCV is under the Apache 2.0 licence, which has to go with the files wherever they are published.
