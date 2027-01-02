# Oddbinder

Checks which exact version of a Japanese Pokémon collectible a photo shows, and says so when the photo can't prove it. It runs on your computer. Photos are never sent anywhere, and the app never opens listing links.

**Status: prototype.** The bundled benchmark uses abstract drawings for 30 of the 114,366 entries. Private sticker references can identify designs. Catalogue thumbnails have no effect on identification scores; the Scan page may suggest entries by them. To recognise a real card, add a reference scan you have the right to use (see below).

## Desktop catalogue pictures

Choose **Filters → Catalogue pictures → With pictures** to browse illustrated entries. An item page credits the source of a display thumbnail. Check the physical item for the back colour, stamp, finish or release. Several versions may show the same design.

The desktop app reads `private/display/index.csv` on startup. Each row needs a known `entry_id`, a local `file` named with 64 lowercase hexadecimal characters and a .webp extension, an HTTPS `source` and a `credit`. Files sit beside the index. Restart the desktop app after updating it. Images load locally. Only following a source link opens an external site.

Personal photos take priority, then private recognition references, then display thumbnails. The picture filter counts the two catalogue libraries independently of personal collections. Keep display files out of `private/reference-images`, which feeds the matcher. Desktop thumbnails are excluded from profile backups, Git and the static website. Check permission before redistributing any image.

## Run it (Windows)

Needs Python 3.11 or 3.12 and about 340 MB. Keep the environment outside OneDrive, which would otherwise try to sync thousands of small files. In PowerShell, from this folder:

```
python -m venv "$env:LOCALAPPDATA\exact-card-finder\venv"
& "$env:LOCALAPPDATA\exact-card-finder\venv\Scripts\python.exe" -m pip install -r requirements.txt
& "$env:LOCALAPPDATA\exact-card-finder\venv\Scripts\python.exe" app.py
```

Your browser opens http://127.0.0.1:8765. After the first setup, double-click `Start Oddbinder.bat` instead. If the app is already running, it just opens the browser. Run the tests and the benchmark with that same `python.exe`. On Mac or Linux use `python3 -m venv .venv` and `.venv/bin/python` instead.

## Search, collection and binders

- **All, TCG or Non-TCG**: one switch above the results keeps official Trading Card Game cards apart from everything else.
- **Search** by Pokémon (English or Japanese name), item, set or number, and narrow it by Pokédex number, product type, brand, set, item number, year and language. `#25` means Pokédex number 25. A plain `25` also finds items numbered 25. Sort by any of these. Items that only Bulbapedia describes can be shown alone or left out. Items with no known year or number are listed last and counted, never guessed.
- **Profiles** keep separate collections on one computer. There are no passwords or online accounts.
- **Random**, beside the search results, opens an item picked at random, and "Another random item" shows the next. It picks from what your search finds, so with no filters that is the whole catalogue. Official TCG cards come up at most one time in four, because they are well over half of the entries.
- **Adding many items**: press "Select several" in the search results, or import a list from Excel (`.xlsx`, first sheet), CSV or pasted text. Only a match that fits every word is chosen for you. The other rows wait for your choice, and a batch can be undone.
- **Your own items**: add anything the catalogue lacks, with only the details you know. Those items work in search, the collection, the wishlist and binders, and stay in your profile.
- **Scan**: take or choose a photo, and the app reads the name and number printed on the item, in English or Japanese, and suggests entries that fit. You pick the right one and add it to the collection or wishlist, with the photo. Suggestions never count as a match. Reading happens on the device (`web/reader.js`, `web/reader/README.md`), and `web/clues.js` ranks the entries. On the PC, `finder/looks.py` also compares the photo with every picture in `private/display` and `private/reference-images` and lists the ones that look like it, which helps with items that have no print. It reads all pictures once in the background, some minutes for 46,000, and keeps what it learned outside the project folder (about 160 MB). Pictures added while the app is open are picked up by a later scan. The website doesn't have this part.
- **From a photo**: a match under "Identify a photo" can go straight to the collection or wishlist, with your photo as its picture.
- **Collection**: copies, condition, price paid, date, notes and your own photo for each item, and how much of each set you have. Prices are only the ones you type.
- **Wishlist**: priority, the most you'd pay, notes and your own photo. Tick an item to move it, with its photo, to the collection.
- **Duplicates**: say how many copies of an item you mean to keep. Anything above that counts as spare and is listed under "Duplicates".
- **Binders** fill and sort themselves from the collection, or hold only what you place. A binder can mix several brands, types, sets and Pokémon, with your own page size, and can show what you're missing as faded pockets. Presets cover products such as Topsun, Carddass and Meiji, and "One of every Pokémon" gives each Pokémon one pocket. Pages can break at each region, year, type or set, and wishlist items can show as dashed pockets. **Design** gives each binder its own cover, colour, page and pocket style.
- **Stats** on the collection page show totals, what you paid, your own estimates, and progress by region and set. Currencies are never added together, and no price comes from anywhere but you.
- **Export or print** saves the collection or wishlist as Excel or CSV, which can be imported again, or lays out a list with your photos to print or save as PDF.
- **Trade list** turns your spare copies and wishlist into text to copy, share, save or print for other collectors. You choose what goes in and see the exact text first. Prices, estimates, limits and notes are never included, and photos only go in the printed list if you tick the box.

- **Photos for the catalogue** (first step, on this computer only): open an item and choose "Add a photo to the catalogue". See below.

Everything is saved in `private/profiles` and `private/collection-photos`, which Git ignores. To back it up, copy `private`. A replaced photo is kept while the version of the profile before the last save (`<id>.bak`) still shows it, and is deleted a day after nothing uses it any more. For that day the item's page offers “Put the earlier photo back”. Choosing to remove a photo deletes it at once, together with the one before it, from that earlier version too. Location and camera details are removed from your photos.

## Photos for the catalogue

A trial of how people could offer photos later. There are no accounts, nothing is sent anywhere, and the photo terms are a draft.

- **The form** asks for the sides that separate an item from its lookalikes. It finds the four corners of a card or sticker, straightens it, and lets you cover private details. Location and camera details are removed, and the uncovered picture is never saved.
- **The check**, under More > Photos, asks two things: is it fine to show, and does it prove the exact version? You tick only details a photo shows. While one known lookalike is still possible, the photo can't be shown. Where the catalogue doesn't record how two entries differ, it stays under "Version not certain".
- **Labels** say who checked it: its owner only, one person, or two. Profiles have no passwords, so this relies on people being honest about which profile they use.
- **Taking photos back** deletes them and keeps only the record of what was agreed.
- **Not connected to matching yet.** Photos are marked as test copies unless you untick that.

A contributor can take their photos back at any time; once their profile has been removed, anyone using the app can. Files are in `private/contributions`, which Git ignores and the backup file does not include. The size, blur and glare limits in `finder/contributions.py` are judgement and have only been tried on drawn cards.

## Sets and the version guide

- **Sets** has one page per product line: its history, how much of it you have, and how to tell its lookalikes apart. Every history note and tip names its source. A line without a source says so.
- **Which version?** asks a few questions about the item in your hand and shortens the list. It never rules an item out over a detail the catalogue doesn't record, and it says when it can't tell.
- The texts and question wording are in `data/guides.json`. A new history note or tip needs a source under `by`. `owner` means it was read from a real item, and has no link. The rules are in `web/guide.js`.

## The website

`web/build_site.py` turns the catalogue, search, collection, wishlist and binders into a website: plain files in `dist/` that any static host can serve. It isn't published anywhere yet. To try it:

```
& "$env:LOCALAPPDATA\exact-card-finder\venv\Scripts\python.exe" web/build_site.py --serve
```

- **It saves on the visitor's own device**, in the browser, with no account. `web/store.js` makes the same checks as `finder/profiles.py`, and `tests/test_site.py` runs both side by side.
- **Replaced photos**: the browser keeps a replaced photo for a day too, and an item offers to put it back. It has no copy of the whole profile from before the last save, as the PC app has in `<id>.bak`. The browser saves each change completely or not at all, so there is no half-written file to recover from, but an older state of a collection can only come from a backup file.
- **Backup**: one file with every profile and photo. To bring in a collection from the PC app, click your profile name in the app, choose Download a backup, then choose that file on the website's Backup page. Nothing already there is replaced. Every photo in the file is opened first: if one is damaged, or the file is cut short, nothing at all is brought in. The same goes for an item whose photo is not in the file: a photo already on this computer with the same name doesn't count, because it can be another picture. The app then names the item and offers to bring in the rest without the missing photos. A backup made while a photo is missing lists it under `lost`, and says so when it is brought in. Once an import is saved it is reported as done, even when tidying up afterwards fails. It works the other way too: save a backup on the website, then choose it under Bring in a backup in the PC app's profile window (files up to 1 GB).
- **Offline**: after the first visit the whole site works without a connection, and it can be installed on a phone or computer. That needs https, or localhost.
- **Item addresses**: `?item=<id>` opens one item. Shared links and saved collections both depend on the ids, so an id must never change once the site is public. An entry that turns out to be a duplicate is taken out with a line in `data/merged.json`, never just deleted.
- **Sources stay apart**: each source has its own catalogue file with its credit, and Bulbapedia's carries its CC BY-NC-SA licence. `--without bulbapedia` leaves one out.
- **Scanning**: the same Scan page as the app, from the print only. The first scan downloads the reader, about 20 MB, which then stays on the device and works offline.
- **Not included**: exact photo matching and marketplace listings. Pictures are left out unless you ask for approved ones (below). A test build asks search engines not to list it; `--public` removes that.

### Pictures on the website

There are three ways to use pictures, and the first two never mix:

1. **Private**: the PC app shows everything in `private/display`. No build reads that folder.
2. **Public, not commercial**: `--pictures FOLDER` takes only pictures that somebody approved, one by one.
3. **Public and commercial**: `--pictures FOLDER --commercial` takes only those whose permission also covers commercial use, and leaves Bulbapedia's text out because its licence bars that.

`FOLDER` is one you make outside `private` and `photos`, with the files and an `approvals.json`. Each record names the owner, the ground and the proof twice: once for the photo, once for the artwork in it. The fields are at the top of `web/pictures.py`. A picture with no record, a gap in its record, an ended permission, other bytes than the approved ones, or camera data stays out, and the build says why. Nothing is approved by the app, and an approval record is not legal advice.

To take a permission back, add `"withdrawn": true` to its record. That wins over every other record of the same picture, wherever it stands in the list. Two records that say different things about one picture keep it out, so change the record instead of adding another.

Every build ends with `web/check_public.py`, which stops it when private pictures, a saved collection, an address on somebody's computer or an unknown file is in there. To check a finished build with pictures again, run `python web/check_public.py --pictures FOLDER`, and add `--commercial` for a commercial one: it holds each picture against the entry it was approved for. `python web/check_public.py --code FOLDER` does the same for code you mean to share.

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
| Blind round 3, first run | 24 | 18 | 4 of 4 |

The blind cases were written by a separate Claude agent that never saw the matcher. The matcher was changed between the rounds, so round 1 no longer counts as blind, and four of its cases now get a more cautious answer than its author expected. Ten right out of ten across the three first runs is still too few to claim a precision: it is consistent with anything above about 74% (95% confidence), and only for drawn cards.

In round 3 the six answers that differed from what the author expected were:

- Three clear photos got "probable" instead of "exact", because the catalogue now holds versions without a picture that the photo can't rule out.
- One got a correct "exact" where the author expected "probable".
- One front-only photo got "probable" because the title named the back colour. That is how the app is meant to work, but the author expected "not enough evidence".
- One card with an unlisted WIN stamp got "probable" with a warning. That is a real weakness.

A first private test on real cards showed that different cards sharing a frame or a logo, foil cards, and a card with a missing number could be taken for the one on file. These are now held back, and `tests/test_same_frame.py` covers them with drawn cards. How often a real card that is on file gets recognised has not been measured yet.

Small differences are compared too, such as another drawing in one corner or added print. One small difference gives "not enough evidence" and names the place to photograph again. A second photo from another angle clears it if it was only glare or a finger that reached in from the edge. If the spot shows print in one photo and not in the other, the two photos may show different cards, and it asks for photos of one card at a time. A photo too blurred to compare names the likely card and asks for a sharper one, and is never an answer. On 16 drawn cards not used for setting the limits, 476 of 480 tries with the right card were accepted (453 before), and 24 of 320 tries with a changed or different card were too (286 before). The misses are mostly changes smaller than about a tenth of the card's width, or ones that hardly alter the picture. These are drawings, so they say nothing about real cards yet.

`python bench/run.py dev heldout heldout2 heldout3` repeats it. The first runs are kept in `bench/results_*_first_run.json`. `python -m pytest` runs the tests. Two of them, `tests/site_browser.js` and `tests/contribute_browser.js`, try the website and the photo pages in a real browser. pytest starts them itself, and skips them when Playwright is missing: they were last run with Node 22 and Playwright 1.63 (`npm install --prefix <a folder of your own> playwright`, then `npx playwright install chromium` there, with `NODE_PATH` pointing at its `node_modules`).

A first private try on real photos (three Topsun Pikachu versions photographed by a collector, not included here) made no wrong call but often gave no answer. Fronts lined up well (236 to 268 matching points). The printed number was found on one of two cards and left unclear on the other. Topsun backs repeat one line of text and are cut at a different place on each card, so they can't be lined up point by point. The app now recognises that pattern and reads only its ink colour. The drawn cards also put the number in a different corner from the real ones.

**Foil is switched off.** The foil check worked on drawn foil but called a real square-prism Carddass "cracked ice", so the app now says it can't judge foil and asks you to look. Two tuning cases that depended on it were changed to expect "not enough evidence". The first-run blind scores above are unchanged.

On foil, one thing is still used: a large piece of print that only one of two versions has, such as a gold name, rules the other version out. It never confirms an item, and print that isn't seen proves nothing, because foil print can vanish at some angles. Limits loose enough to confirm the real foil cards tried also let most altered copies through (`tests/test_versions_apart.py`).

Known failures: a missing logo is reported as "not visible, or missing" rather than as a contradiction; blurred foil photos often can't be lined up; the text reader can't read kana.

## Automatic tests

GitHub runs every test on Linux for each pull request that is no longer a draft (`.github/workflows/tests.yml`), and a newer push stops the run before it. Windows runs only when asked (`windows.yml`): press "Run workflow" on the Actions page, or put the label `windows` on a pull request.

This is free while the repository is public. A private one on GitHub's free plan gets $12 of computer time a month. At the prices of January 2027 that is 2,000 minutes on Linux or 1,200 on Windows. A full run took 15 minutes on Linux and 17 on Windows while the repository was public, and private ones get smaller machines, so expect fewer than 130 Linux runs a month. Without a payment method GitHub then stops the runs until the next month. With one it charges for more, unless the Actions budget in the account's billing settings is $0.

## Layout

- `finder/`: `vision.py` lines a photo up with a reference and compares it patch by patch, `engine.py` decides, `corrections.py` stores what you rejected, `schema.py` holds the records.
- `bench/real_photos.py`: tests the matcher on scans and photos of real cards kept in `private/photo-test`, which is never published. It counts right and wrong answers by how sure they were, how high the right card ranked, items that are not on file, and time, for each kind of card. `--rehearse` runs it on drawn cards.
- `finder/library.py`: matches photos against pictures you keep in `private/reference-images`, which is never published. Such a match is at best "probable", because it is held against artwork and not a printed copy. What it works out about your pictures is kept in a cache folder for the next start; when that folder can't be written it goes on from memory. `python bench/check_library.py` measures it on your own pictures.
- `data/build_catalog.py`: 38 items, 30 of them with drawn pictures, one source link per fact. Missing facts stay missing.
- `data/checklists.txt`, `data/daiichi.txt`, `data/arcade.txt` and `data/toys.txt`: about 42,000 more entries as short lists, each with a link to its source. They have no picture, so a photo is never matched to one. `finder/checklists.py` reads them, and the format is explained at the top of the first. `finder/names.tsv` holds Pokémon names in English and Japanese.
- `data/tcg.txt` and `data/tcg_more.txt`: 59,039 entries for official Pokémon Trading Card Game cards, one per known version (36,000 English, 23,000 Japanese). The second file holds 5,797 cards missing from the first: Japanese ones read from [Serebii.net](https://www.serebii.net/card/) lists and, for 16 sets and the end of Infinity Zone (1,326 cards), Bulbapedia, for DP2, DP3, DP6 and the end of S4 (353 cards) [PokéWiki](https://www.pokewiki.de/) (CC BY-SA), and for the ends of CP4 and Pt3 (52 cards) two other sites, whose versions are unknown, and 55 English alternates. For the first, names, numbers, sets, years and versions come from [TCGdex](https://github.com/tcgdex/cards-database) under the MIT licence in `data/tcg-LICENSE.txt`; card text and pictures were left out. `data/build_tcg.py` rebuilds it and `finder/tcg.py` reads both. TCGdex's Japanese names for 2000 to 2006 sets are machine translations, so those cards show the English name of their Pokédex number. `data/tcg_checked.txt` lists where the separate [Pokémon TCG Data](https://github.com/PokemonTCG/pokemon-tcg-data) project agrees (34,900 English entries); whether the two share a source isn't known.
- `data/tcg_ja_names.txt`: English names for about 2,800 Japanese Trainer and Energy cards that `tcg.txt` names only in Japanese or by a machine translation, from the same CardCorpus dataset.
- `data/cardcorpus.txt`: 9,938 entries for Japanese cards the two lists above lack: 203 decks, boxes and small sets from 1998 to 2026 (7,464 entries, each numbered set complete against the total printed on its cards), 77 cards missing from sets the other lists cover, and DPt-P, L-P, BW-P, XY-P, SM-P, P, T and PLAY promos, later S-P, SV-P and M-P numbers, the 1998 vending sheets, CoroCoro cards, trophy cards, Pokémon Illustrator and film packs. Names, numbers, years, versions and where each was given out come from the [CardCorpus dataset](https://github.com/cardcorpus/pokemon-card-dataset) by CardCorpus ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), rearranged; card text and pictures were left out. Serebii.net, PokéWiki or Bulbapedia give the same names for DPt-P 1-51, L-P 1-79, P 1-47, BW-P 1-24 and 32-236, XY-P 1-266, SM-P 1-15 and 17-292, vending sheets 1 and 2 and 180 of the 203 decks and sets; for 14 more the Traditional Chinese editions listed by TCGdex have the same card under every number. The rest has this one source, and it is not known whether CardCorpus drew on any of these lists. `data/build_cardcorpus.py` rebuilds it.
- `data/cardcorpus_en.txt`: 2,893 entries for English cards the lists above lack, from the same dataset: the 80 World Championships decks of 2004 to 2025 with the signature printed on each, Play! Pokémon Prize Packs one to nine, Trick or Trade, Holiday Calendars, Gym Series, Battle Academy, Pokémon TCG Classic, trophy cards, jumbo promos, box toppers and energy sets. A card that `tcg.txt` lists with the same stamp or signature isn't listed again, and a teaching deck's card is one entry that gives all its small order numbers. Second lists agree on every card of the nine prize packs (names, numbers), Trick or Trade (finishes too), Battle Academy and Classic. The names in 49 of the 52 World Championships decks since 2011 were compared with Bulbapedia's; for Ice Path FTW, Pikarom Judge and Psychic Elegance no second list could be read. TCGdex gives 78 of the signed cards as holo where CardCorpus says not holo; those entries say that their finish is doubtful. The other small sets have this one source.
- `data/cardcorpus_more.txt`: 150 entries for official cards in Simplified Chinese (112), Indonesian (13), Korean (9), Traditional Chinese (8) and Thai (8) whose picture came out in neither English nor Japanese, from the same dataset. Each was picked by hand in `data/build_cardcorpus.py`: the dataset knows no English or Japanese card with that picture, and for most of them Bulbapedia says the same. Cards that also came out in English or Japanese, and cards where this isn't clear, are left out for now.
- **Second sources:** a fact lists its source and any others that agree (`also`). An entry's `bulbapedia()` says how far it rests on Bulbapedia, whose licence bars commercial use: `all` (12,436 entries: nothing else says what the item is), `some` (6,249) or `none` (95,681). It tracks sources; it is not a legal clearance.
- `data/merged.json`: entries that were merged into another because both were the same item, as `"old-id": "new-id"`. Collections, wishlists, binders, older backups, private pictures and shared links follow it (`finder/merged.py`, and `follow` in `web/store.js`). When someone has saved both, plain records are added together; if the details differ, both stay and the app says so. The app and the build refuse a list with a mistake in it. It holds 35 so far: 31 Bandai Friends plush toys and 4 wind-up figures.
- `data/unsure.json`: things no source settles yet. The app and the website show them under "For your review", where you can say you own one, add a note or skip it (`web/review.js`). Answers are saved in your profile and never change the catalogue; copy them or save them as a file to send them on. Each item has an `id` that must not change, because answers are saved under it.
- `assets/`: the font used to draw the test cards, with its licence.
- `bench/`: the drawn cards, cases, scores and case format.
- `finder/browse.py`: Pokédex number, product type and year for each entry, worked out from its facts. `finder/profiles.py`: profiles, collections and binders. `finder/sheets.py`: reads Excel files. `finder/files.py`: how saved files are written. Each profile keeps the version before its last save as `<id>.bak`, which is used if the main file is ever damaged; removed profiles go to `private/profiles/removed`. Your corrections and saved listings (`private/corrections.jsonl` and `private/listings.json`) each have a spare copy of the last save beside them, `corrections.bak` and `listings.bak`, used in the same way.
- `web/`: the page. `core.js` holds the search, sorting and binder rules, and `library.js` draws those pages. `web/build_demo.py` rebuilds the examples, and `--page` rebuilds only the web demo. That page holds a sample of the catalogue, about 600 entries of each product line, because a shared page may be 16 MB at most.
- `finder/contributions.py` and `web/contribute.js`: photos offered to the catalogue, their checks and their review. The website doesn't include them.
- `private/`: your listings, photos and corrections. Git ignores it, and `photos/`.

## Adding a real reference

A checklist entry says that a card exists and what is known about it, nothing more. Entries marked "reported" come from collectors rather than a publisher or an encyclopedia.

To match photos, add the item in `data/build_catalog.py`, put a flat, straight scan of the front (and back) where its `images` entry points, and check the boxes for that kind of card in `finder/layouts.py`. They were measured for the drawn cards. Only use scans you own or have permission for, and keep them out of this public repository.
