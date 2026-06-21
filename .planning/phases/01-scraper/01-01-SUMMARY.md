---
phase: 01-scraper
plan: 01
subsystem: scraper
tags: [playwright, httpx, web-scraping, python, walking-skeleton]
status: complete

dependencies:
  requires: []
  provides:
    - scraper.py::discover_unit_urls
    - scraper.py::scrape_unit
    - scraper.py::download_image
    - scraper.py::save_words
    - data/words.json (first-unit checkpoint)
    - data/images/*.png (first-unit images)
  affects:
    - Phase 2 (Translator) reads data/words.json
    - Phase 3 (Quizlet Uploader) reads data/words.json + data/images/

tech_stack:
  added:
    - playwright==1.60.0 (Chromium browser automation, sync API)
    - httpx==0.28.1 (image download via streaming)
  patterns:
    - domcontentloaded + wait_for_selector('.en-word') for SPA hash-URL pages
    - Absolute URL resolution for relative image src attributes
    - Path-traversal-safe filename sanitization (T-01-01)

key_files:
  created:
    - requirements.txt (Task 1)
    - .gitignore (Task 1)
    - recon.py (Task 2)
    - scraper.py (Task 3)
    - data/words.json (Task 3 — runtime artifact, gitignored)
    - data/images/*.png (Task 3 — runtime artifacts, gitignored)
  modified: []

decisions:
  - Use domcontentloaded + wait_for_selector over networkidle: networkidle timed out on hash-fragment SPA URLs (#unit-N); explicit selector wait is more reliable and faster
  - Resolve relative image srcs with SITE_ROOT prefix: the live site returns relative paths like /apps-data/...; resolve_url() handles both relative and absolute srcs
  - Path-traversal guard in download_image: dest.resolve().relative_to(IMAGES_DIR.resolve()) rejects any path that escapes data/images/ (T-01-01 mitigation)

metrics:
  duration_minutes: 3
  tasks_completed: 3
  files_created: 6
  completed_date: "2026-06-21"
---

# Phase 01 Plan 01: Walking Skeleton Summary

**One-liner:** Playwright-powered scraper with dynamic index discovery, first-unit extract, httpx image streaming, and JSON checkpoint — full discover-render-extract-download-persist pipeline proven end-to-end against the live site.

## What Was Built

Plan 01 established the Walking Skeleton: a Python project scaffold plus a working end-to-end scrape pipeline that:

1. **Discovers** all 30 unit URLs dynamically from the essentialenglish.review Book 1 index (no hardcoded slugs).
2. **Scrapes** the first unit's 20 English words and image URLs using confirmed selectors (`.en-word`, `.wordlist-image img`).
3. **Downloads** all 20 images to `data/images/` via httpx streaming.
4. **Persists** 20 `{word, image_url, image_path}` entries to `data/words.json`.

A standalone `recon.py` diagnostic was also built to confirm DOM selectors and verified by the user before the scraper was written.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Scaffold (requirements.txt, .gitignore) | 7ffdf85 | requirements.txt, .gitignore |
| 2 | recon.py DOM diagnostic | d6df636 | recon.py |
| CP | Checkpoint: selectors confirmed | — | (human verified) |
| 3 | scraper.py — pipeline + words.json | 2078992 | scraper.py |

## Verification Results

```
scrape ok 20 entries
All fields + files present: True
Sample words: ['afraid', 'agree', 'angry', 'arrive', 'attack']
Sample image_path: data/images/afraid.png
Image files on disk: 20
Hardcoded unit slugs: NONE
Functions: discover_unit_urls, scrape_unit, download_image, save_words — all PRESENT
```

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Relative image URLs causing download failures**
- **Found during:** Task 3 (first run)
- **Issue:** The site returns image srcs as relative paths (e.g. `/apps-data/4000-essential-english-words-1/data/unit-1/wordlist/21986.jpg`). httpx rejected these with "missing http:// or https:// protocol" — all 20 downloads failed.
- **Fix:** Applied `resolve_url()` to each image src inside `scrape_unit()` before returning entries. `resolve_url()` already existed from `recon.py`; it prepends `SITE_ROOT` for root-relative paths.
- **Files modified:** scraper.py
- **Commit:** 2078992 (included in the same commit)

**2. [Rule 1 - Bug] Unit page timeout with `networkidle` on hash-fragment SPA URLs**
- **Found during:** Task 3 (second run after URL fix)
- **Issue:** The discovered unit URLs include a hash fragment (e.g. `#0`). `networkidle` timed out at 30s because the SPA never fully quiesces on fragment navigation.
- **Fix:** Changed `wait_until` to `"domcontentloaded"` and added `page.wait_for_selector(".en-word", timeout=15_000)` to wait for the word elements to render — matches the recon.py behavior and is more reliable.
- **Files modified:** scraper.py
- **Commit:** 2078992 (included in the same commit)

## Threat Mitigations Applied

| ID | Mitigation | Status |
|----|-----------|--------|
| T-01-01 | `safe_filename()` strips path separators and restricts to safe chars; `dest.resolve().relative_to()` guard rejects any escape from `data/images/` | Applied in `download_image()` |
| T-01-02 | Plan 01 scopes to first unit only — no loop hammering | Accepted by design; Plan 02 adds delays |
| T-01-03 | `.gitignore` excludes `data/images/`, `data/words.json`, `.env` | Applied in Task 1 |

## Data Contract for Downstream Phases

`data/words.json` format (per entry):
```json
{
  "word": "afraid",
  "image_url": "https://www.essentialenglish.review/apps-data/.../21986.jpg",
  "image_path": "data/images/afraid.png"
}
```

Phase 2 (Translator) adds: `"translation": "sợ hãi"`
Phase 3 (Quizlet Uploader) adds: `"uploaded": true`

## Self-Check: PASSED

- scraper.py exists: FOUND
- recon.py exists: FOUND
- requirements.txt exists: FOUND
- .gitignore exists: FOUND
- Commits 7ffdf85, d6df636, 2078992 all present: FOUND
- data/words.json has 20 entries with all required fields: VERIFIED
- data/images/ has 20 PNG files: VERIFIED
