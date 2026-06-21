# Walking Skeleton — Quizlet 4000 Essential English Words Builder

**Phase:** 1
**Generated:** 2026-06-21

## Capability Proven End-to-End

A user runs `python scraper.py` and the tool dynamically discovers a Book 1 unit URL from the live index page, scrapes that unit's English words and image URLs with Playwright, downloads each image to `data/images/`, and writes per-word entries to `data/words.json` — proving the full discover → render → extract → download → persist pipeline works against the real site.

## Architectural Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Language / runtime | Python 3.10+ | Standard ecosystem for scraping/automation (CLAUDE.md constraint) |
| Scraping / browser library | Playwright (sync API) 1.60.x | One library handles JS-rendered SPA scraping now AND Quizlet automation in Phase 3 (D-08) |
| Image download | `httpx` (sync) | Streams bytes to disk, modern requests-compatible API (CLAUDE.md stack) |
| Data persistence | `data/words.json` — JSON array of per-word objects, rewritten atomically after each unit | Shared state bus across phases; field presence signals stage completion (D-09). Note: CLAUDE.md mentions JSONL, but the project state bus + Phase 2/3 enrichment of per-word fields requires a re-readable/re-writable JSON array, so `words.json` is the locked contract (D-09). |
| Image storage | `data/images/<word>.png` — downloaded as-is, no processing | No Pillow / no image processing (D-10, CLAUDE.md) |
| Browser visibility | `headless=True` by default; `HEADED=1` env var shows the window | Headless for normal runs, headed for selector debugging (D-07) |
| Selector confirmation | Standalone re-runnable `recon.py` diagnostic | Confirm DOM selectors before/after building the 30-unit loop (D-01, D-02) |
| Directory layout | Flat top-level scripts (`scraper.py`, `recon.py`) + `data/` outputs + `requirements.txt` | Single-purpose ~600-word personal CLI tool; no package overhead |
| Execution command | `python scraper.py` (scrape) / `python recon.py` (selector diagnostic) | Phase 4 wraps these behind `python main.py --stage scrape` |

## Stack Touched in Phase 1

- [x] Project scaffold — `requirements.txt` (playwright, httpx), `.gitignore`, `data/` dir
- [x] Browser automation — Playwright launches Chromium, loads the live index + a real unit page
- [x] Network read — dynamic index discovery returns all 30 unit URLs (no hardcoded slugs)
- [x] Data write — `data/words.json` written with real scraped entries; images written to `data/images/`
- [x] Execution — `python scraper.py` runs the full pipeline locally

## Out of Scope (Deferred to Later Slices)

- Vietnamese translation and `data/words.csv` export — Phase 2
- Quizlet login, set creation, card upload — Phase 3
- `main.py` CLI wrapper and `--stage` flag — Phase 4
- Audio download, IPA, English definitions on cards — out of scope for v1 (REQUIREMENTS.md)
- Books 2–6 — Book 1 only for this run

## Subsequent Slice Plan

Each later phase adds one vertical slice on top of this skeleton without altering its architectural decisions:

- **Phase 2 (Translator):** Read `data/words.json`, add a `translation` field per word via deep-translator with backoff, export `data/words.csv`.
- **Phase 3 (Quizlet Uploader):** Read `data/words.json` + `data/images/`, log into Quizlet via Playwright (reusing the Phase 1 browser pattern), create one set, upload all cards with images, track `uploaded` per word.
- **Phase 4 (CLI Wiring):** `main.py` orchestrates scrape → translate → upload behind a `--stage` flag; running on a complete `data/` dir is a no-op.
