# Phase 3: Quizlet Uploader - Context

**Gathered:** 2026-06-21
**Status:** Ready for planning

<domain>
## Phase Boundary

Log into Quizlet via Playwright using credentials from `.env`, create one set named "4000 Essential English Words — Book 1", bulk-import all ~600 term/definition pairs via Quizlet's Import feature, then attach a local image to each card in a second pass. A failed run resumes without duplicating already-uploaded images. Both passes run in a single script (`uploader.py`) within the same Playwright session.

</domain>

<decisions>
## Implementation Decisions

### Quizlet Plus / Image Upload
- **D-01:** User has Quizlet Plus — image upload via browser automation proceeds as planned. No text-only fallback needed.
- **D-02:** On per-card image upload failure (file dialog non-responsive, timeout, etc.): skip-and-log, continue uploading remaining cards. The card still lands in the set with term + definition — just no image. End-of-run summary lists all cards whose image upload failed (same skip-and-log pattern as Phases 1 & 2).

### Card Creation Approach
- **D-03:** Use Quizlet's built-in "Import from text" feature to create all 600 term/definition pairs in one operation. Paste a `word\ttranslation\n` delimited block — all 600 cards land in Quizlet in seconds. Do NOT automate the form field-by-field (too slow and fragile for 600 cards).
- **D-04:** After the import pass, a second image-upload pass iterates through the set editor card by card. For each card, click the image area and use Playwright's `page.expect_file_chooser()` to handle the local file chooser dialog, attaching the corresponding image from `data/images/`.
- **D-05:** Single script `uploader.py` runs both passes sequentially in the same Playwright session — no state handoff between scripts needed.

### Resume Tracking
- **D-06:** Track image upload status by adding an `uploaded_image: true` field to each word's entry in `data/words.json`. Follows the established field-presence-signals-completion pattern from Phases 1 & 2. On restart, skip any word that already has `uploaded_image: true`.
- **D-07:** Only the image-upload pass needs per-card resume tracking. The import pass is atomic (one paste creates all 600 cards) — if it fails, the existing-set logic (D-08) handles re-entry.

### Existing Set Handling
- **D-08:** At startup (after login), search the user's Quizlet sets page via Playwright for a set matching the exact name "4000 Essential English Words — Book 1". If found, capture its URL and skip the import pass entirely — go directly to the image-upload pass. Words without `uploaded_image: true` in `words.json` still get their images uploaded.
- **D-09:** If no matching set is found, run the full import pass first, then the image-upload pass.

### Session Persistence (from REQUIREMENTS.md QUIZ-04)
- **D-10:** After successful login, save Playwright's browser storage state to `data/quizlet_session.json`. On subsequent runs, load this file to skip the login step. If the session is expired (Quizlet redirects to login), re-authenticate and re-save.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements
- `.planning/REQUIREMENTS.md` — Phase 3 requirements: QUIZ-01 through QUIZ-05. These are the acceptance criteria. OUTP-02 and OUTP-03 are Phase 4.

### Project Context
- `.planning/ROADMAP.md` — Phase 3 success criteria (4 criteria: login + set creation, card content, session persistence, resume without duplication)
- `.planning/PROJECT.md` — Constraints: user's Quizlet credentials in `.env`, one combined set (not per-unit sets), images must be downloaded before uploading

### Prior Phase Patterns (integration points)
- `scraper.py` — `sync_playwright`, user-agent, `networkidle` wait, `polite_delay()`, `save_words()`, `load_existing_words()` patterns. Phase 3 follows the same Playwright setup conventions.
- `translator.py` — `load_existing_words()`, incremental `save_words()` after each operation, skip-and-log failure accumulation. Phase 3 follows the same patterns.
- `.planning/phases/01-scraper/01-CONTEXT.md` — D-05 (skip-and-log), D-09 (words.json field-presence semantics)
- `.planning/phases/02-translator/02-CONTEXT.md` — D-11/D-12 (two-pass resume via field presence), D-13 (incremental saves)

### Data Contracts
- `data/words.json` — 600 entries with `word`, `translation`, `image_path`, `pos`, `definition`. Phase 3 reads `word`, `translation`, `image_path` for card creation; adds `uploaded_image: true` after each image upload.
- `data/images/` — 600 local PNG files, named by word (e.g., `data/images/afraid.png`). Phase 3 reads these for image upload.
- `data/quizlet_session.json` — written by Phase 3 after first login; read on subsequent runs to skip login.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `scraper.py` — `WORDS_JSON`, `IMAGES_DIR`, `polite_delay()`, `save_words()`, `load_existing_words()`: import or copy directly. Do NOT duplicate the logic.
- `translator.py` — skip-and-log failure accumulation pattern (collect failures during loop, print end-of-run summary).
- `requirements.txt` — `playwright==1.60.0` already installed. Phase 3 adds no new dependencies. `.env` credentials loaded via `python-dotenv` (verify it's in requirements.txt; add if missing).

### Established Patterns
- **Field-presence resume**: check for key in word dict → skip if present. Phase 3 uses `uploaded_image` as the resume key.
- **Skip-and-log**: accumulate per-word failures, print summary at end of run.
- **Incremental JSON writes**: call `save_words()` after each successful image upload.
- **Playwright setup**: `sync_playwright`, headless by default, `HEADED=1` env var to show browser, 1–2s polite delays between page navigations.

### Integration Points
- `data/words.json` — shared state bus: Phase 3 adds `uploaded_image: true` field.
- `data/quizlet_session.json` — new file created by Phase 3 after first login.
- `data/images/` — Phase 1 wrote these; Phase 3 reads them for upload.

</code_context>

<specifics>
## Specific Ideas

- Script name: `uploader.py` (standalone, mirrors `scraper.py` and `translator.py`).
- Import text format: `word\ttranslation` per line, with Quizlet "Tab between term and definition, New line between cards" setting.
- Playwright file chooser: `with page.expect_file_chooser() as fc_info: page.click('[aria-label="Add image"]'); fc = fc_info.value; fc.set_files(str(image_path))` (exact selectors TBD during implementation — executor should inspect live Quizlet UI).
- `.env` keys: `QUIZLET_EMAIL` and `QUIZLET_PASSWORD`.
- Set name (exact): `"4000 Essential English Words — Book 1"` (em dash — not hyphen).
- `python-dotenv` for `.env` loading — add to `requirements.txt` if not already present.

</specifics>

<deferred>
## Deferred Ideas

- English definition on Quizlet cards — `definition` field is available in `words.json` but explicitly excluded from card content in REQUIREMENTS.md Out of Scope. Could be added in a v2 phase.
- IPA pronunciation on cards — also Out of Scope for v1.
- Books 2–6 — out of scope for this milestone; re-runnable design enables future use.

</deferred>

---

*Phase: 3-Quizlet-Uploader*
*Context gathered: 2026-06-21*
