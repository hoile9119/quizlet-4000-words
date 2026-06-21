# Requirements: Quizlet 4000 Essential English Words Builder

**Defined:** 2026-06-21
**Core Value:** Every word from Book 1 becomes a Quizlet card with image and Vietnamese translation — zero manual effort.

## v1 Requirements

### Scraping

- [x] **SCRP-01**: Tool discovers all 30 unit URLs dynamically from the Book 1 index page (no hardcoded slugs)
- [x] **SCRP-02**: Tool extracts English word text and image URL for every vocabulary item in each unit
- [x] **SCRP-03**: Tool downloads each word's image to a local `data/images/` directory
- [x] **SCRP-04**: All scraped words are written to `data/words.json` incrementally so partial runs can resume without re-scraping
- [x] **SCRP-05**: Tool uses 1–2s polite delays between page loads and image downloads

### Translation

- [x] **TRAN-01**: Tool translates each English word to Vietnamese using deep-translator (Google Translate backend)
- [x] **TRAN-02**: Translations are written back to `data/words.json` per-word so partial translation runs resume correctly
- [x] **TRAN-03**: Translation uses batch requests with exponential backoff and retry on rate-limit errors

### Quizlet Upload

- [ ] **QUIZ-01**: Tool logs into Quizlet via browser automation (Playwright) using user credentials from `.env`
- [ ] **QUIZ-02**: Tool creates one Quizlet set named "4000 Essential English Words — Book 1"
- [ ] **QUIZ-03**: Each Quizlet card contains: English word as term, Vietnamese translation as definition, downloaded image attached
- [ ] **QUIZ-04**: Quizlet login session is persisted to `data/quizlet_session.json` so subsequent runs skip login
- [ ] **QUIZ-05**: Upload tracks per-card status so a failed run can resume without duplicating already-uploaded cards

### Output & Reliability

- [x] **OUTP-01**: Tool exports a CSV backup of all words (English, Vietnamese, image path) after scraping and translation complete
- [ ] **OUTP-02**: Tool is runnable end-to-end with a single command (`python main.py`)
- [ ] **OUTP-03**: Tool supports `--stage scrape|translate|upload` flag to run individual pipeline stages independently

## v2 Requirements

### Extended Card Content

- **EXTD-01**: Include English definition and example sentence in Quizlet card definition field
- **EXTD-02**: Include IPA pronunciation in card definition

### Multi-Book Support

- **BOOK-01**: Tool accepts `--book N` flag to run against Books 2–6 (URLs follow same pattern)

### Quality

- **QUAL-01**: Verify translation quality by cross-checking against a secondary source (DeepL or Cambridge)
- **QUAL-02**: Flag low-confidence translations for manual review

## Out of Scope

| Feature | Reason |
|---------|--------|
| Per-unit Quizlet sets | User wants one combined set; adds complexity for no stated benefit |
| Audio download | Not in scope for v1; site may or may not serve audio files |
| IPA / part of speech on cards | User explicitly excluded from card content |
| English definition on cards | User explicitly excluded from card content |
| Books 2–6 | Book 1 only for this run; re-runnable design enables future use |
| Anki export | User chose Quizlet; not needed |
| Web UI / dashboard | Personal CLI tool; no interface needed |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| SCRP-01 | Phase 1 | Complete |
| SCRP-02 | Phase 1 | Complete |
| SCRP-03 | Phase 1 | Complete |
| SCRP-04 | Phase 1 | Complete |
| SCRP-05 | Phase 1 | Complete |
| TRAN-01 | Phase 2 | Complete |
| TRAN-02 | Phase 2 | Complete |
| TRAN-03 | Phase 2 | Complete |
| QUIZ-01 | Phase 3 | Pending |
| QUIZ-02 | Phase 3 | Pending |
| QUIZ-03 | Phase 3 | Pending |
| QUIZ-04 | Phase 3 | Pending |
| QUIZ-05 | Phase 3 | Pending |
| OUTP-01 | Phase 2 | Complete |
| OUTP-02 | Phase 4 | Pending |
| OUTP-03 | Phase 4 | Pending |

**Coverage:**

- v1 requirements: 16 total
- Mapped to phases: 16
- Unmapped: 0 ✓

---
*Requirements defined: 2026-06-21*
*Last updated: 2026-06-21 after initial definition*
