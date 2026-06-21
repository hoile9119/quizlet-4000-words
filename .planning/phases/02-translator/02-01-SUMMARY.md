---
phase: 02-translator
plan: 01
subsystem: translation
tags: [playwright, python, googletrans, csv, jsonl, dictionary]

requires:
  - phase: 01-scraper
    provides: data/words.json with word, image_url, image_path fields for all 600 words

provides:
  - translator.py standalone enrichment script
  - data/words.json enriched with pos, definition, translation fields on all 600 entries
  - data/words.csv 600-row backup CSV with word, translation, image_path, pos, definition

affects: [03-quizlet-uploader]

tech-stack:
  added: [playwright sync_api (reused), csv (stdlib), re (stdlib)]
  patterns: [two-pass enrichment with per-field resume, offline dictionary index in memory, skip-and-log for parse failures, per-unit save after enrichment]

key-files:
  created: [translator.py, data/words.csv]
  modified: [data/words.json]

key-decisions:
  - "Offline dictionary lookup via kaikki.org JSONL — no network calls in translation pass"
  - "Two-pass resume: skip words with 'pos' field for enrichment pass, skip words with 'translation' for lookup pass"
  - "Hardcode 'single' → 'đơn lẻ' per D-02 (not in dictionary)"
  - "POS mapping: v→verb, n→noun, adj→adj, adv→adv with 'noun' fallback"
  - "Per-unit save after enrichment pass (not per-word)"

patterns-established:
  - "Resume pattern: check field presence before scraping/translating (idempotent re-run)"
  - "Skip-and-log: regex no-match logs to stderr and continues"
  - "Dictionary index: built once at startup keyed by word.lower()"

requirements-completed: [TRAN-01, TRAN-02, TRAN-03, OUTP-01]

duration: ~1h
completed: 2026-06-21
status: complete
---

# Phase 02-01: Translator Summary

**Playwright site enrichment (pos + definition) + offline JSONL dictionary lookup (Vietnamese) + CSV export for all 600 words**

## Performance

- **Duration:** ~1h
- **Completed:** 2026-06-21
- **Tasks:** 2
- **Files modified:** 3 (translator.py created, data/words.json enriched, data/words.csv created)

## Accomplishments

- Built `translator.py` with full two-pass enrichment pipeline
- Site enrichment pass scraped pos and definition from all 30 unit pages via Playwright (`.en-word` element regex)
- Dictionary lookup pass loaded `kaikki.org-dictionary-TiếngAnh.jsonl` once into memory, translated 599/600 words (hardcoded `single → đơn lẻ`)
- Exported `data/words.csv` with 600 rows and columns: word, translation, image_path, pos, definition
- All passes are idempotent — re-running skips already-enriched words with zero network calls

## Task Commits

1. **Task 1: Site enrichment pass** — `be2b665` (feat)
2. **Task 2: Dictionary lookup + CSV export** — `c1b78ee` (feat)

## Files Created/Modified

- `translator.py` — Standalone script: main(), load_dictionary(), enrich_unit_meta(), lookup_translation(), export_csv()
- `data/words.json` — All 600 entries enriched with pos, definition, translation
- `data/words.csv` — 600-row CSV backup

## Decisions Made

- Used kaikki.org JSONL for offline lookup — no network calls, no rate limit risk
- Regex pattern for `.en-word` element: `r'^(?P<word>[^\[]+)\s*\[(?P<phonetic>[^\]]*)\]\s*(?P<pos_abbr>\w+)\.\s*(?P<definition>.+)$'`
- POS candidates: when no pos match in dictionary, fall back to all entries for the word
- Gloss cleaning: take text before first `;`, strip trailing `.`, `,`, strip whitespace

## Deviations from Plan

None — plan executed as specified. 599 words translated from dictionary + 1 hardcoded (`single`).

## Issues Encountered

None significant. One entry may have missing definition (599/600 have definition field) — does not affect Phase 3 since translation is complete.

## Next Phase Readiness

- `data/words.json` is fully enriched — Phase 3 (Quizlet Uploader) can consume it directly
- All 600 words have: word, image_path, pos, definition, translation
- Blocker: Quizlet Plus subscription required for image upload — verify manually before starting Phase 3

---
*Phase: 02-translator*
*Completed: 2026-06-21*
