# Contributing to Oddbinder

> **Draft, not open yet.** The project has no licence yet, so please don't send code or catalogue changes for now. This page shows how contributing is planned to work.

Oddbinder helps collectors work out exactly which version of a Pokémon collectible they have. It is an unofficial fan project, not connected to or approved by Nintendo, Creatures, GAME FREAK or The Pokémon Company.

You don't need to write code to help. The most useful things are:

- telling us about an entry that is wrong
- settling an item under "For your review" in the app (`data/unsure.json`)
- adding a source that agrees or disagrees with a fact
- adding an item or set that is missing

## Report a mistake or a missing item

Open an issue on GitHub with:

1. The entry's name or id, or a description of the missing item.
2. What is wrong or missing.
3. How you know: a link, or "I have it in my hands".

**Please don't attach photos to an issue or a pull request.** This repository is public, and its history keeps files even after they are deleted. Describe what the item shows instead, such as the back colour, the printed number and the maker's name.

## Photos

Photos aren't being accepted yet. The app has a trial form that saves only on your own computer, and its terms are a draft. The plan is:

- You keep ownership. You let Oddbinder store, resize, crop and show the photo, and use it to identify items and to test how well that works. This includes versions with ads or a paid plan.
- Your photo isn't given to other people to reuse, and it isn't used to train an AI model unless you choose that.
- You can take it back at any time. Copies other people have already saved can't be recalled.
- You must be 18 or older and have taken the photo yourself. Photos from listings, forums, grading companies or other sites can't be used.
- A person checks every photo before it is shown.

## Catalogue facts

### What counts as a source

- Use a public page that anyone can read, and whose terms allow the facts to be used. Link the exact page.
- Add a second source when you can.
- Don't use marketplace listings, private forum areas or Pokémon's own websites.
- Some sites don't allow their lists to be copied, or need written permission. Hidden Temple Collectibles and tcdb.com are two. Leave those out unless the project has permission.
- For a new entry, look for a source other than Bulbapedia. Its licence doesn't allow commercial use, and the project is trying to rely on it less.
- Never get around a login, a block or a "no robots" rule to read a page.
- Take facts, not writing. Put notes in your own words, and don't copy pictures or descriptions.
- If an AI tool helped you, open the source and check every fact yourself.

### Rules for an entry

- Leave out what you don't know. A blank is better than a guess.
- Give each real difference its own entry, such as a blue back and a green back.
- A copyright year is not a release year. Record it as `copyright_year`.
- If sources disagree, or only one collector reports something, say so in a `?` note.
- If you can't settle something, put it in `data/unsure.json` with an `id` of its own (lower case letters, digits and hyphens, never changed later), what is known, why it is unsure and what would settle it.
- **Never change or reuse an entry's id.** Saved collections and shared links depend on it. Ids are built from the set's key, the number, the name and the version, so changing any of those can change the id.

### Adding a set

Sets are short text blocks in these files:

| File | What it holds |
|---|---|
| `data/checklists.txt` | Cards, stickers, coins, figures and most other lines |
| `data/arcade.txt` | Arcade game pieces |
| `data/toys.txt` | Plush and toys |
| `data/daiichi.txt` | Daiichi Pan bread stickers |

`data/tcg.txt` is made by `data/build_tcg.py`, so don't edit it by hand.

The format is explained at the top of `data/checklists.txt`. A small example:

```
@ examplegum | topsun | https://example.com/gum-cards | Example gum card
= product Example gum cards; year 1997; language Japanese; maker Example
? The source doesn't say which version came first.
+ back blue | back green
1: Bulbasaur, Ivysaur, Venusaur
```

This makes six entries: three cards, each with a blue and a green back.

### Set histories and version tips

These are in `data/guides.json`. Each text needs its source under `by`, and none may rest on Bulbapedia alone.

## Code

The README explains how to install and run the app. Before you send a change:

1. Run the tests with `python -m pytest`. Tests that need Node.js or Playwright are skipped if you don't have them, so say which ones you ran.
2. For catalogue changes, `python -m pytest tests/test_checklists.py` is the quickest check. It catches repeated ids and lines that can't be read.
3. If you changed how matching works, run `python bench/run.py dev heldout heldout2 heldout3` and include the scores from before and after. A lower score is fine to report, but don't leave it out.
4. If you add a saved field in `finder/profiles.py`, add it to `web/store.js` too. The website and the PC app must follow the same rules.
5. If you take out an entry because it duplicates another, add `"old-id": "new-id"` to `data/merged.json`, so that saved collections follow.

Keep one change to one pull request, and say what you checked and what you couldn't.

Two rules come before any feature:

- **Never claim more than the photo proves.** "Not enough evidence" is a good answer.
- **Nothing leaves the user's device without their say.** Prices are only ever the ones a person typed.

## What must stay out of this repository

- photos of real cards or other items, and scans
- saved listings, sellers' names or anyone's private details
- pages, PDFs or pictures saved from other sites
- anything in `private/` or `photos/`, which Git already ignores

## How a change is reviewed

A maintainer checks the source links, looks for known lookalikes and runs the tests. If the source doesn't settle a fact, the item goes to "For your review" instead of the main catalogue.

## Still to be decided

- The licence for the code and for the catalogue.
- Whether contributors sign off their changes, and how.
- Who reviews changes, and how many people it takes.
- When photos open, and who is invited first.
- A contact address for private questions and removal requests.
