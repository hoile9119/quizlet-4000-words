# Phase 1: Scraper - Context

**Gathered:** 2026-06-21
**Status:** Ready for planning

<domain>
## Phase Boundary

Discover all 30 unit URLs dynamically from the Book 1 index page, extract ~600 English words and their image URLs, download images to `data/images/`, and write a resumable per-word checkpoint to `data/words.json`. Re-running must skip already-scraped words without new network requests.

</domain>

<decisions>
## Implementation Decisions

### Selector Discovery
- **D-01:** Include a standalone `recon.py` script as part of Phase 1. It launches Playwright, loads one unit page, and prints the DOM structure to confirm selectors before the full 30-unit loop is built.
- **D-02:** `recon.py` is a re-runnable diagnostic — not a one-time setup step. If the site structure changes, `recon.py` can be re-run to re-confirm selectors.

### Resumption Granularity
- **D-03:** Resume at the per-word level. On restart, the scraper loads `data/words.json`, builds a set of already-scraped word keys (word text), and skips words that already have entries.
- **D-04:** Deduplication key is word text alone — words do not repeat across units in Book 1, so a composite key is not needed.

### Error Handling
- **D-05:** On page load or image download failure: skip-and-log, continue scraping. Do not stop the run.
- **D-06:** At the end of the run, print a console summary of all failed words (word text + unit + error reason). No extra log file — console output is sufficient for a personal interactive tool.

### Browser Visibility
- **D-07:** Run Playwright headless by default (`headless=True`). Support a `HEADED=1` environment variable (or equivalent) to show the browser window for selector debugging.

### Locked Decisions (from initialization)
- **D-08:** Playwright for scraping (locked — same library handles Phase 3 Quizlet automation).
- **D-09:** Output: `data/words.json` with per-word entries, incremental writes (field presence signals stage completion — shared state bus for Phases 2 and 3).
- **D-10:** Images stored under `data/images/` as downloaded (no processing).
- **D-11:** 1–2s polite delay between consecutive page loads and image downloads (SCRP-05).
- **D-12:** Unit URLs discovered dynamically from index page — no hardcoded unit slugs (SCRP-01).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements
- `.planning/REQUIREMENTS.md` — Phase 1 requirements: SCRP-01 through SCRP-05 (scraping), plus success criteria

### Project Context
- `.planning/PROJECT.md` — Core decisions table, constraints, and technology stack rationale
- `.planning/ROADMAP.md` — Phase 1 success criteria (5 criteria, including valid PNG check and re-run idempotency)

### Target Site
- Target URL: `https://www.essentialenglish.review/apps/4000-essential-english-words-1/` — JS-rendered SPA; requires Playwright, not plain HTTP

No external ADRs or design docs — all decisions captured above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- None — fresh project with no existing code.

### Established Patterns
- None yet — Phase 1 sets the patterns that later phases follow.

### Integration Points
- `data/words.json`: Phase 1 writes it; Phase 2 (Translator) reads and enriches it; Phase 3 (Quizlet Uploader) reads it to create cards.
- `data/images/`: Phase 1 downloads images here; Phase 3 reads them for card uploads.

</code_context>

<specifics>
## Specific Ideas

- `recon.py` should print the full DOM tree (or a structured excerpt) for one unit page — enough to identify selectors for: unit title, word list container, individual word text, and image element.
- `data/words.json` structure: list of objects, each with at minimum `word` (str), `image_url` (str), `image_path` (str). Phase 2 adds `translation`. Phase 3 adds `uploaded` flag.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 1-Scraper*
*Context gathered: 2026-06-21*
