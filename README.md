# Quizlet 4000 Essential English Words Builder

Automates building a Quizlet flashcard set for *4000 Essential English Words Book 1*. Every word gets an image (from the source site) and a Vietnamese translation (from an offline Wiktionary dump), then the full set is bulk-imported into Quizlet.

## How it works

| Phase | Script | What it does |
|-------|--------|--------------|
| 1 | `scraper.py` | Visits all 30 unit pages on essentialenglish.review, scrapes word text and images, saves to `data/words.json` + `data/images/` |
| 2 | `translator.py` | Re-visits unit pages to extract part-of-speech and definitions, then looks up Vietnamese translations from the offline kaikki.org dictionary dump, exports `data/words.csv` |
| 3 | `uploader.py` | Logs into Quizlet via browser automation, bulk-imports the word set |

All three scripts support **resume**: interrupt at any point and re-run — already-processed words are skipped.

## Prerequisites

- Python 3.10+
- Microsoft Edge (for uploader bot-detection bypass)
- A Quizlet account

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium msedge
```

## Setup

1. Copy `.env` (not committed) and fill in your credentials:

```
QUIZLET_EMAIL=you@example.com
QUIZLET_PASSWORD=yourpassword
```

2. Download the offline dictionary dumps (see section below) and place them in `data/`.

## Offline dictionary files

`translator.py` requires two large JSONL dumps from [kaikki.org](https://kaikki.org/dictionary/). These are **not committed** to the repo (~122 MB and ~77 MB).

Download and save to `data/`:

| File | Source |
|------|--------|
| `data/kaikki.org-dictionary-TiếngAnh.jsonl` | English→Vietnamese entries extracted from Vietnamese Wiktionary — contains Vietnamese glosses for English words keyed on `word` + `pos` |
| `data/kaikki.org-dictionary-Vietnamese.jsonl` | Vietnamese entries (supplementary reference) |

Direct download links from kaikki.org (select "English" language, "Vietnamese" Wiktionary edition):
```
https://kaikki.org/dictionary/Vietnamese/
```
Look for the `kaikki.org-dictionary-TiếngAnh.jsonl` download link on that page.

## Running

```bash
# Phase 1 — scrape words and images (~30 units, 1–2 s delay each)
python scraper.py

# Phase 2 — enrich with POS, definitions, and Vietnamese translations
python translator.py

# Phase 3 — upload to Quizlet (Edge must be fully closed first)
python uploader.py
```

Add `HEADED=1` to any command to watch the browser window:
```bash
HEADED=1 python scraper.py
```

## Data files

| File | Description | Committed |
|------|-------------|-----------|
| `data/words.json` | Accumulating word cache (scraper + translator output) | No |
| `data/words.csv` | Final export: word, translation, image_path, pos, definition | Yes |
| `data/quizlet_import.txt` | Bulk-import text generated for Quizlet | — |
| `data/images/` | Downloaded word images (PNG) | No |
| `data/kaikki.org-dictionary-TiếngAnh.jsonl` | Offline EN→VI dictionary dump (122 MB) | No — download manually |
| `data/kaikki.org-dictionary-Vietnamese.jsonl` | Offline VI dictionary dump (77 MB) | No — download manually |

## Notes

- `scraper.py` uses Playwright (Chromium) for JS-rendered pages; `uploader.py` uses Microsoft Edge with your real profile to bypass Quizlet's bot detection.
- `translator.py` loads the full kaikki dictionary into memory once (~600 MB RAM peak) then does O(1) lookups per word — no network calls in the translation pass.
- Hardcoded overrides in `translator.py` fix ~80 words where the dictionary's first gloss is wrong-sense or archaic.
