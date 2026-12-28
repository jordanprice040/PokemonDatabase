# Exact card finder

Checks which exact version of a Japanese Pokémon collectible a photo shows, and says so when the photo can't prove it. It runs on your computer. Photos are never sent anywhere, and the app never opens listing links.

**Status: prototype.** Its scores come from drawn stand-in cards, not from photos of real cards. The catalogue facts are real and link to their sources; the pictures in `data/refs` are abstract drawings, so **a photo of a real card will not match yet**. To use it on real cards, add a reference scan you have the right to use (see below).

## Run it (Windows)

Needs Python 3.11 or newer.

```
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python app.py
```

Your browser opens http://127.0.0.1:8765. On Mac or Linux use `python3 -m venv .venv` and `.venv/bin/` instead.

## The four answers

| Answer | Meaning |
|---|---|
| Exact match | The photos rule out every known lookalike by a clear margin, and every named part of the card is visible and agrees. |
| Probable match | It fits, but something is unproven: a detail comes only from the text, a part is hidden, the call is close, or the reference is a collector report. |
| Not enough evidence | At least one lookalike is still possible. The app names the photo that would settle it. |
| Lookalike | Something in the photo contradicts this version. The app says what. |

Text can raise a doubt or support a guess. It can never make a match exact. A listing counts as a sale of the card only if it is marked sold, has a date and proof, and its photos are an exact match.

## Benchmark

| Set | Cases | Answer as expected | "Exact" answers that were right |
|---|---|---|---|
| Tuning cases (seen while building) | 18 | 18 | 4 of 4 |
| Blind round 1, first run | 12 | 10 | 2 of 2 |
| Blind round 2, first run | 12 | 10 | 4 of 4 |

The blind cases were written by a separate Claude agent that never saw the matcher. The matcher was changed between the rounds, so round 1 no longer counts as blind, and four of its cases now get a more cautious answer than its author expected. Six right out of six is too few to claim a precision: it is consistent with anything above about 61% (95% confidence).

`python bench/run.py dev heldout heldout2` repeats it. The first runs are kept in `bench/results_*_first_run.json`. `python -m pytest` runs the tests.

A first private try on real photos (three Topsun Pikachu versions photographed by a collector, not included here) made no wrong call but often gave no answer. Fronts lined up well (236 to 268 matching points). The printed number was found on one of two cards and left unclear on the other. The backs failed: Topsun backs repeat one line of text and are cut at a different place on each card, so they can't be lined up point by point. They will need a check on ink colour instead. On those three backs, ink colour did separate blue from green. The drawn cards also put the number in a different corner from the real ones.

**Foil is switched off.** The foil check worked on drawn foil but called a real square-prism Carddass "cracked ice", so the app now says it can't judge foil and asks you to look. Two tuning cases that depended on it were changed to expect "not enough evidence". The first-run blind scores above are unchanged.

Known failures: a missing logo is reported as "not visible, or missing" rather than as a contradiction; blurred foil photos often can't be lined up; the text reader can't read kana.

## Layout

- `finder/`: `vision.py` lines a photo up with a reference and compares it patch by patch, `engine.py` decides, `corrections.py` stores what you rejected, `schema.py` holds the records.
- `data/build_catalog.py`: the catalogue, one source link per fact. Missing facts stay missing.
- `bench/`: the drawn cards, cases, scores and case format.
- `web/`: the page. `web/build_demo.py` rebuilds the examples.
- `private/`: your listings, photos and corrections. Git ignores it, and `photos/`.

## Adding a real reference

Add the item in `data/build_catalog.py`, put a flat, straight scan of the front (and back) where its `images` entry points, and check the boxes for that kind of card in `finder/layouts.py`. They were measured for the drawn cards. Only use scans you own or have permission for, and keep them out of this public repository.
