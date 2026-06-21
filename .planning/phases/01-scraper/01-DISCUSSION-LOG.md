# Phase 1: Scraper - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-21
**Phase:** 1-Scraper
**Areas discussed:** Selector discovery, Resumption granularity, Error handling posture, Browser visibility mode

---

## Selector Discovery

| Option | Description | Selected |
|--------|-------------|----------|
| Recon script first | Phase 1 includes a recon step: launch Playwright, load one unit page, confirm selectors before the full loop | ✓ |
| Best-guess and iterate | Build with reasonable selectors, debug reactively on failure | |
| Hardcode from inspection | Inspect site manually in browser now, hardcode selectors | |

**User's choice:** Recon script first

| Option | Description | Selected |
|--------|-------------|----------|
| Standalone recon.py | Dedicated re-runnable script for DOM inspection | ✓ |
| Inline --recon flag | Add --recon flag to main.py | |

**User's choice:** Standalone recon.py
**Notes:** User wants a script they can re-run if the site structure changes later.

---

## Resumption Granularity

| Option | Description | Selected |
|--------|-------------|----------|
| Per-word | Check if word entry exists in words.json, skip if so | ✓ |
| Per-unit | Track completed units; re-scrape partial units on resume | |

**User's choice:** Per-word

| Option | Description | Selected |
|--------|-------------|----------|
| unit_id + word text | Composite key for deduplication | |
| Word text only | Simple key — words don't repeat across units | ✓ |

**User's choice:** Word text only
**Notes:** User confirmed words do not repeat across units in Book 1, so word text alone is a sufficient deduplication key.

---

## Error Handling Posture

| Option | Description | Selected |
|--------|-------------|----------|
| Skip-and-log, continue | Log failure, skip word, continue scraping; summary at end | ✓ |
| Retry then skip | Up to 3 retries with backoff, then skip-and-log | |
| Fail fast and stop | Stop entire run on first failure | |

**User's choice:** Skip-and-log, continue

| Option | Description | Selected |
|--------|-------------|----------|
| Console summary at end of run | Print failed words to stdout at the end | ✓ |
| data/failed.json log file | Write failures to a JSON file for programmatic retry | |

**User's choice:** Console summary at end of run
**Notes:** Personal interactive tool — console output is sufficient, no extra files needed.

---

## Browser Visibility Mode

| Option | Description | Selected |
|--------|-------------|----------|
| Headless by default, env toggle | headless=True by default; HEADED=1 env var to show browser | ✓ |
| Headed always | Browser window always visible | |
| Headless always | Always headless, no toggle | |

**User's choice:** Headless by default, env toggle

---

## Claude's Discretion

None — user made explicit choices for all areas.

## Deferred Ideas

None — discussion stayed within phase scope.
