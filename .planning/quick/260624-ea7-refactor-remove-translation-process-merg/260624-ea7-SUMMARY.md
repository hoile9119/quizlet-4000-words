---
quick_id: 260624-ea7
description: "Refactor: remove translation process, fold enrichment + CSV export into scraper.py, drop uploader"
date: 2026-06-24
status: complete
---

# Quick Task 260624-ea7 — Summary

## What changed

Slimmed the project to a **scrape-only** tool. Translation will be handled by an
external tool, so the in-house translation process was removed.

### `scraper.py` — now a single-pass scraper + exporter
- `scrape_unit()` rewritten to read `word`, `image_url`, `pos`, and `definition`
  from each unit page in **one visit** (the four DOM element sets are parallel),
  replacing the old two-script flow that visited every page twice.
- Folded in from `translator.py`: `POS_MAP`, the `_PRON_POS_RE` POS parser
  (now `_parse_pos()`), and `export_csv()`.
- `main()` writes the CSV at end of run via `export_csv()`.
- `export_csv()` writes `word, translation, image_path, pos, definition`. The
  `translation` column is **not populated** — new `load_existing_translations()`
  merges any translations already in `data/words.csv` by word, leaving the rest
  empty for the external tool. Re-running never clobbers existing translations.
- Removed entirely: dictionary index build, `lookup_translation`, `_clean_gloss`,
  the `_HARDCODED` overrides, the kaikki dictionary — all translation logic.

### Deletions
- `translator.py` — deleted (its keepers moved into `scraper.py`).
- `uploader.py` — deleted (project is scrape-only now).

### Metadata cleanup
- `requirements.txt`: dropped `python-dotenv` (only `uploader.py` used it).
- `.gitignore`: dropped `quizlet_session.json` and both kaikki dictionary dumps.
- `README.md`: rewritten for the scrape-only pipeline — removed translation,
  upload, dictionary-download, and `.env`/credentials sections.

## Verification

- `python -m py_compile scraper.py` → OK.
- `translator.py`, `uploader.py` gone; `scraper.py`, `recon.py` remain.
- No stale `dotenv` / `kaikki` / `uploader` / `googletrans` references in
  `*.py`, `README.md`, `requirements.txt`, or `.gitignore`.
- `data/words.csv` **byte-identical** to pre-task state (left alone per decision;
  exporter preserves it on any future run).

## Follow-ups (not done — out of scope)

- `.claude/CLAUDE.md` and `.planning/` (PROJECT.md, ROADMAP.md, REQUIREMENTS.md,
  STATE.md) still describe the translation + Quizlet-upload phases. These are
  GSD-managed planning docs; update them via the GSD workflow if you want the
  recorded plan to match the new scrape-only scope.
