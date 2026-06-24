# 4000 Essential English Words — Scraper

Scrapes the *4000 Essential English Words* series from
[essentialenglish.review](https://www.essentialenglish.review) and produces, per
book, a CSV of every word with its image, part of speech, and English
definition.

Translation is **not** done here — the CSV ships with an empty `translation`
column for an external tool to fill in.

## How it works

| Script | What it does |
|--------|--------------|
| `scraper.py` | Visits every unit page for a book and, in a single pass per word, scrapes text, image, part of speech, and English definition. Downloads images to `data/images/book_<N>/`, checkpoints to `data/book_<N>.json`, and exports `data/book_<N>.csv`. |
| `recon.py` | Re-runnable DOM diagnostic that prints selector candidates for a book's pages (used to confirm/repair selectors). Writes no files. |
| `common.py` | Shared constants, selectors, pure helpers, per-book paths, and CSV export. |

`scraper.py` supports **resume**: interrupt and re-run — fully-scraped words
(entry complete *and* image file present) are skipped, incomplete ones are
backfilled, and any existing translations in the CSV are preserved on re-export.

## Prerequisites

- Python 3.10+

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

## Running

```bash
# Scrape book 1 (default) — words, images, POS, definitions
python scraper.py

# Scrape another book
python scraper.py --book 2

# Watch the browser
python scraper.py --book 1 --headed     # or: HEADED=1 python scraper.py
```

Diagnose selectors for a book (writes nothing):

```bash
python recon.py --book 1
```

## Data files (per book N)

| File | Description | Committed |
|------|-------------|-----------|
| `data/book_<N>.json` | Accumulating word cache (scraper checkpoint) | No |
| `data/book_<N>.csv` | Export: `word, translation, image_path, pos, definition`. `translation` is left for an external tool. | Yes |
| `data/images/book_<N>/` | Downloaded word images | No |

## Development

```bash
pip install -r requirements-dev.txt
pytest
```

Tests cover the pure helpers in `common.py` (URL/filename/POS parsing, per-book
paths, CSV translation-preservation) and need no browser or network.

## Notes

- `scraper.py` uses Playwright (Chromium) for the JS-rendered pages.
- The `translation` column is preserved across re-runs, so an external
  translator can fill it without being overwritten by a re-scrape.
