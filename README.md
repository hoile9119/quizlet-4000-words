# 4000 Essential English Words — Scraper

Scrapes *4000 Essential English Words Book 1* from
[essentialenglish.review](https://www.essentialenglish.review) and produces a
CSV of every word with its image, part of speech, and English definition.

Translation is **not** done here — the CSV ships with an empty `translation`
column for an external tool to fill in.

## How it works

| Script | What it does |
|--------|--------------|
| `scraper.py` | Visits all 30 unit pages, and for each word scrapes its text, image, part of speech, and English definition in a single pass. Downloads images to `data/images/`, checkpoints to `data/words.json`, and exports `data/words.csv`. |
| `recon.py` | Re-runnable DOM diagnostic that prints selector candidates for the site (used to confirm/repair selectors). Writes no files. |

`scraper.py` supports **resume**: interrupt at any point and re-run —
already-scraped words are skipped, and any existing translations in
`data/words.csv` are preserved on re-export.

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
# Scrape words, images, POS, and definitions (~30 units, 1–2 s delay each)
python scraper.py
```

Add `HEADED=1` to watch the browser window:

```bash
HEADED=1 python scraper.py
```

## Data files

| File | Description | Committed |
|------|-------------|-----------|
| `data/words.json` | Accumulating word cache (scraper checkpoint) | No |
| `data/words.csv` | Export: `word, translation, image_path, pos, definition`. `translation` is left for an external tool. | Yes |
| `data/images/` | Downloaded word images (PNG) | No |

## Notes

- `scraper.py` uses Playwright (Chromium) for the JS-rendered pages.
- The `translation` column is preserved across re-runs: an external translator
  can fill it in, and re-scraping will not overwrite existing translations.
