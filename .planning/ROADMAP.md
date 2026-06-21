# Roadmap: Quizlet 4000 Essential English Words Builder

## Overview

A four-phase sequential pipeline: scrape all 600 words and images from essentialenglish.review, translate them to Vietnamese and export a CSV backup, automate Quizlet card creation with images via Playwright, then wire everything into a single CLI with a `--stage` flag. Each phase produces a persistent checkpoint so any phase can be re-run independently without repeating earlier work.

## Phases

**Phase Numbering:**

- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Scraper** - Discover all 30 units, extract words and images, write data/words.json checkpoint (completed 2026-06-21)
- [x] **Phase 2: Translator** - Batch translate to Vietnamese with backoff, export CSV backup (completed 2026-06-21)
- [ ] **Phase 3: Quizlet Uploader** - Playwright login + session persistence, create set, upload all cards with images
- [ ] **Phase 4: CLI Wiring** - main.py with --stage flag, end-to-end single command

## Phase Details

### Phase 1: Scraper

**Goal**: All 600 words and their images are available locally in a resumable checkpoint file
**Mode:** mvp
**Depends on**: Nothing (first phase)
**Requirements**: SCRP-01, SCRP-02, SCRP-03, SCRP-04, SCRP-05
**Success Criteria** (what must be TRUE):

  1. Running the scraper produces `data/words.json` containing ~600 entries, each with an English word and image URL
  2. Each word's image file exists on disk under `data/images/` and is a valid PNG
  3. Re-running the scraper skips already-scraped units without making new network requests
  4. The scraper discovers all 30 unit URLs from the index page — no hardcoded unit slugs exist in the code
  5. No more than 2 seconds elapse between consecutive page loads and image downloads

**Plans:** 2/2 plans complete
Plans:

- [x] 01-01-PLAN.md — Walking skeleton: scaffold + recon.py selector diagnostic + first-unit end-to-end scrape (discover index, words+images, words.json)
- [x] 01-02-PLAN.md — Scale to all 30 units: per-word resume, 1–2s polite delays, skip-and-log failure handling with end-of-run summary

### Phase 2: Translator

**Goal**: Every word in data/words.json has a Vietnamese translation and a CSV backup exists
**Mode:** mvp
**Depends on**: Phase 1
**Requirements**: TRAN-01, TRAN-02, TRAN-03, OUTP-01
**Success Criteria** (what must be TRUE):

  1. Running the translator populates a `translation` field on every entry in `data/words.json`
  2. Re-running the translator skips words that already have a `translation` field — no duplicate API calls
  3. `data/words.csv` exists after translation completes, with columns: English, Vietnamese, image path
  4. The translator retries on rate-limit errors with exponential backoff and does not crash on transient failures

**Plans:** 1/1 plans complete
Plans:

- [x] 02-01-PLAN.md — Site enrichment pass (pos + definition via Playwright), offline dictionary lookup (Vietnamese translation), CSV export

### Phase 3: Quizlet Uploader

**Goal**: One Quizlet set named "4000 Essential English Words — Book 1" exists with all ~600 cards, each containing the English word, Vietnamese translation, and attached image
**Mode:** mvp
**Depends on**: Phase 2
**Requirements**: QUIZ-01, QUIZ-02, QUIZ-03, QUIZ-04, QUIZ-05
**Success Criteria** (what must be TRUE):

  1. The uploader logs into Quizlet using credentials from `.env` and creates a set named "4000 Essential English Words — Book 1"
  2. Each card in the set has: English word as term, Vietnamese translation as definition, and the downloaded image attached
  3. `data/quizlet_session.json` is written after first login — a second run skips the login step entirely
  4. A failed upload run resumes from the last successful card without duplicating already-uploaded cards

**Plans:** 3 plans
**UI hint**: yes
Plans:

- [ ] 03-01-PLAN.md — Login + session persistence (python-dotenv, .gitignore session file, Playwright login, storage_state save/load)
- [ ] 03-02-PLAN.md — Set creation: existing-set detection + bulk import-from-text of all 600 word→translation cards
- [ ] 03-03-PLAN.md — Per-card image upload via file chooser, uploaded_image resume tracking, full end-to-end pipeline

### Phase 4: CLI Wiring

**Goal**: The entire pipeline runs end-to-end with a single command, and each stage can be invoked independently
**Mode:** mvp
**Depends on**: Phase 3
**Requirements**: OUTP-02, OUTP-03
**Success Criteria** (what must be TRUE):

  1. `python main.py` runs all three stages in sequence (scrape → translate → upload) without additional flags
  2. `python main.py --stage scrape` runs only the scraping stage; `--stage translate` runs only translation; `--stage upload` runs only upload
  3. Running `python main.py` on a fully-complete data directory completes without errors and without re-doing any work

**Plans**: TBD

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Scraper | 2/2 | Complete    | 2026-06-21 |
| 2. Translator | 1/1 | Complete    | 2026-06-21 |
| 3. Quizlet Uploader | 0/3 | Not started | - |
| 4. CLI Wiring | 0/TBD | Not started | - |
