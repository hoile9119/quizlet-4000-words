# Quizlet 4000 Essential English Words Builder

## What This Is

A Python automation tool that scrapes the "4000 Essential English Words Book 1" web app (essentialenglish.review), extracts all vocabulary words and their associated images across all units, fetches Vietnamese translations via Google Translate, and creates a single Quizlet flashcard set via browser automation. Each card contains the English word, its image, and the Vietnamese translation.

## Core Value

Every word from Book 1 becomes a Quizlet card with image and Vietnamese translation — zero manual effort.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Scrape all units from Book 1 (https://www.essentialenglish.review/apps/4000-essential-english-words-1/)
- [ ] Extract English word text and associated image for each vocabulary item
- [ ] Download images locally for each word
- [ ] Translate each word to Vietnamese using Google Translate API
- [ ] Create one Quizlet set containing all ~600 words via browser automation
- [ ] Each Quizlet card has: English word (term), Vietnamese translation (definition), image attached
- [ ] Persist scraped data to JSON/CSV so re-runs don't re-scrape unnecessarily

### Out of Scope

- Books 2–6 in this run — scope is Book 1 only; tool should be re-runnable for other books later
- Manual translation editing — translations are fully automated
- Per-unit Quizlet sets — one combined set only

## Context

- Target site: https://www.essentialenglish.review/apps/4000-essential-english-words-1/
- Site is a JavaScript-rendered web app — requires a browser automation library (Playwright) for scraping, not simple HTTP requests
- Book 1 has 30 units, approximately 20 words each (~600 words total)
- Quizlet's official public API was closed to new developers (~2020); programmatic set creation requires either browser automation (Playwright login) or an unofficial API approach
- Google Translate: the unofficial `googletrans` Python library is free but rate-limited; the official `google-cloud-translate` API requires billing setup
- Images live on the essentialenglish.review domain — must be downloaded before uploading to Quizlet (Quizlet does not accept external image URLs on cards)

## Constraints

- **Runtime**: Python 3.10+ — standard ecosystem for scraping/automation
- **Quizlet access**: Requires user's Quizlet credentials (email + password) for browser automation login
- **Google Translate**: Start with unofficial `googletrans` library; upgrade to official API if rate limits are hit
- **Images**: Must be downloaded locally before attaching to Quizlet cards
- **Reproducibility**: Scraped data must be cached so partial runs can resume without re-scraping

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Playwright for both scraping and Quizlet | One library handles both JS-rendered scraping and browser automation login | — Pending |
| One combined Quizlet set | User's preference; simpler to manage than 30 per-unit sets | — Pending |
| Cache scraped data as JSON | Avoid re-scraping on retry/resume; decouple scrape from translate/upload steps | — Pending |
| googletrans (unofficial) first | Zero cost, no billing setup; upgrade path to official API if needed | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-06-21 after initialization*
