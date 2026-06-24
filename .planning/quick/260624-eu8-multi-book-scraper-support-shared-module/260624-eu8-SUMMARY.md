---
quick_id: 260624-eu8
description: "Multi-book scraper support + shared module + tests + robustness + doc realignment"
date: 2026-06-24
status: complete
---

# Quick Task 260624-eu8 — Summary

Implemented the review follow-ups the user approved.

## Changes

### Shared module
- New `common.py`: site constants, selectors, the unit-extraction JS, pure
  helpers (`index_url`, `resolve_url`, `safe_filename`, `parse_pos`,
  `ext_for_content_type`), `BookPaths` dataclass, CSV export (`export_csv` +
  `load_existing_translations`), and a lazy-Playwright `browser_page()` context
  manager. Pure helpers have zero third-party imports → unit-testable without a
  browser. Named `common` (not `site`) to avoid shadowing the stdlib `site`.
- `scraper.py` and `recon.py` rewritten to import from `common.py` — removed the
  duplicated `resolve_url`, user-agent, browser-launch boilerplate, and word JS.

### Multi-book support
- Both scripts take `--book N` (default 1) and `--headed` (env `HEADED=1` still
  works). URL derived as `…/4000-essential-english-words-<N>/`.
- Per-book outputs via `BookPaths`: `data/book_<N>.json`, `data/book_<N>.csv`,
  `data/images/book_<N>/`.
- Renamed `data/words.csv` → `data/book_1.csv` (git mv) to keep Book 1's fixed
  translations under the new scheme.

### Robustness
- Image download retries once with a backoff; extension follows `Content-Type`
  (`.png/.jpg/.webp/...`) instead of always `.png`.
- `scrape_unit` warns when `.en-word`/`.en-pron`/`.en-desc`/image counts differ
  (silent-misalignment guard); `recon.py` probes all four + a correlation check.
- Resume is correctness-gated: a word is skipped only if its entry is complete
  AND its image file exists; otherwise it is re-scraped/backfilled. Checkpoint is
  keyed by word so re-scrapes update in place.

### Tests + tooling
- `tests/test_common.py` — 31 tests over the pure helpers and CSV
  translation-preservation. `pyproject.toml` sets `pythonpath = ["."]`,
  `testpaths = ["tests"]`. `requirements-dev.txt` adds `pytest`.

### Cleanup & docs
- Stopped tracking `.DS_Store`; added it (+ `.pytest_cache/`) to `.gitignore`;
  `.gitignore` now ignores `data/book_*.json`.
- `README.md` rewritten for multi-book usage + a Development section.
- `.claude/CLAUDE.md` realigned within the GSD markers: Project, Constraints,
  Technology Stack, What NOT to Use, Risks, and now-populated Conventions and
  Architecture all describe the scrape-only multi-book tool.
- `.planning/STATE.md` updated: frontmatter (`current_phase` 01 / scrape-only /
  stable), a scope-pivot note, current position, blockers, and session
  continuity now match the code.

## Verification

- `python -m py_compile common.py scraper.py recon.py tests/test_common.py` → OK.
- `pytest` → **31 passed**.
- `data/book_1.csv` content byte-identical to the old `data/words.csv` (rename).
- No stale translation/Quizlet references remain in source code or README.

## Notes / not done

- `.planning/ROADMAP.md`, `PROJECT.md`, `REQUIREMENTS.md` still describe the old
  translation/upload phases. The user asked to realign CLAUDE.md + STATE.md only;
  STATE.md now flags ROADMAP as superseded. Refresh the rest via
  `/gsd-new-milestone` if a fully-consistent roadmap is wanted.
- Multi-book URL/markup for books 2–6 is assumed to follow Book 1's pattern;
  run `recon.py --book N` before a full scrape of a new book.
