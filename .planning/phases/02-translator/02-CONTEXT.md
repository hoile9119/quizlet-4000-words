# Phase 2: Translator - Context

**Gathered:** 2026-06-21
**Updated:** 2026-06-21
**Status:** COMPLETE — Phase executed 2026-06-21

<domain>
## Phase Boundary

Enrich every entry in `data/words.json` with three new fields — `pos`, `definition`, and `translation` — then export `data/words.csv` as a backup. Phase 2 has two sub-steps:

1. **Site enrichment pass**: Re-visit each unit page via Playwright, extract part-of-speech and English definition from the `.en-word` element text (format: `word [phonetic] POS. definition`), write `pos` and `definition` back to `words.json`.
2. **Dictionary lookup**: For each word, look up its Vietnamese translation in `data/kaikki.org-dictionary-TiếngAnh.jsonl` using `pos` to select the right gloss. No network calls — fully offline.

Re-running must skip already-enriched words. This phase reads Phase 1's output and produces the enriched file that Phase 3 (Quizlet Uploader) consumes.

</domain>

<decisions>
## Implementation Decisions

### Translation Approach (LOCKED — replaces original deep-translator plan)
- **D-01:** Use `data/kaikki.org-dictionary-TiếngAnh.jsonl` for Vietnamese translations — a local offline dictionary (kaikki.org Wiktionary extract). No Google Translate, no `deep-translator`, no network calls during translation.
- **D-02:** Dictionary coverage is 599/600 words. The one missing word (`single`) is hardcoded as `"đơn lẻ"`.
- **D-03:** No rate limiting, no exponential backoff, no retry logic — dictionary lookups are deterministic and instantaneous.

### Site Enrichment Pass (NEW)
- **D-04:** Before translation, re-scrape all 30 unit pages with Playwright to extract `pos` and `definition` from each `.en-word` element. The element text has format: `word [phonetic] POS. First sentence definition.`
  - POS extraction: text after the closing `]`, before the first `.` → e.g. `v` from `v.`
  - Definition extraction: text after the POS abbreviation and `.` → e.g. `To agree is to say "yes" or to think the same way.`
- **D-05:** POS abbreviation mapping (site → dictionary `pos` field):
  - `v` → `verb`
  - `n` → `noun`
  - `adj` → `adj`
  - `adv` → `adv`
  - Unknown/missing → `noun` as fallback
- **D-06:** Resume key for enrichment pass: `pos` field presence — if a word already has `pos` in `words.json`, skip it (no re-scrape).
- **D-07:** Playwright reuses the same scraper.py patterns (user-agent, `networkidle` wait, polite 1–2s delays between page loads). No image downloads in this pass.

### Dictionary Gloss Selection (NEW)
- **D-08:** For each word, filter dictionary entries by matching `pos` value. Among matching entries, pick the first gloss that has no parenthetical qualifier (i.e., no `(...)` in the text). If all glosses have parentheticals, fall back to the first gloss regardless.
- **D-09:** Clean the selected gloss: take the first part before a semicolon `;`, strip trailing punctuation (`.`, `,`), strip leading/trailing whitespace.
- **D-10:** If no dictionary entry matches the word at all → log as a failure, leave `translation` field absent (same skip-and-log pattern as Phase 1 D-05).

### Resume / Idempotency
- **D-11:** Resume key for translation: `translation` field presence — if a word entry already has a `translation` field in `words.json`, skip it entirely. Follows Phase 1's field-presence-signals-completion pattern.
- **D-12:** Two-pass resume: enrichment pass checks for `pos`, translation pass checks for `translation`. A word with `pos` but no `translation` skips the enrichment pass and proceeds to dictionary lookup.

### Persistence
- **D-13:** Save `words.json` incrementally after each unit's enrichment (same as Phase 1's per-unit save approach). For the translation pass, save after every word (dictionary lookups are instant, so per-word saves add negligible overhead).

### CSV Export
- **D-14:** Write `data/words.csv` once at the end of the translation pass. Columns: `word`, `translation`, `image_path` (as required by OUTP-01). Also include `pos` and `definition` columns as bonus data.

### No longer applicable
- ~~`deep-translator`~~ — replaced by offline dictionary
- ~~Exponential backoff / retry~~ — no network calls in translation step
- ~~Batch size tuning~~ — dictionary lookup is per-word, instant

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements
- `.planning/REQUIREMENTS.md` — Phase 2 requirements: TRAN-01, TRAN-02, TRAN-03, OUTP-01. Note: TRAN-03 (backoff/retry) is satisfied by the enrichment pass's polite delays; translation itself needs no retry since it's offline.

### Project Context
- `.planning/ROADMAP.md` — Phase 2 success criteria (4 criteria: translation field on all entries, resume skip, CSV exists, retry without crash)

### Phase 1 Patterns (integration points)
- `scraper.py` — reuse `sync_playwright`, user-agent, `networkidle` wait, `polite_delay()`, `save_words()`, `load_existing_words()` patterns directly. Do NOT duplicate — import or copy as needed.
- `.planning/phases/01-scraper/01-CONTEXT.md` — D-05 (skip-and-log), D-06 (end-of-run summary), D-09 (words.json as shared state bus with field-presence semantics).

### Dictionary
- `data/kaikki.org-dictionary-TiếngAnh.jsonl` — 133,178 entries, English words with Vietnamese glosses. Fields used: `word`, `pos`, `senses[].glosses[]`.

### Data Contract
- `data/words.json` — 600 entries currently with `word`, `image_url`, `image_path`. Phase 2 adds `pos`, `definition`, `translation`. Phase 3 reads `word`, `translation`, `image_path`.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `scraper.py` — `WORDS_JSON`, `IMAGES_DIR`, `polite_delay()`, `save_words()`, `load_existing_words()`, `discover_unit_urls()`, `scrape_unit()` all reusable. Phase 2 adds a new `scrape_unit_meta()` function that extracts `pos` and `definition` from `.en-word` text instead of word+image.
- `requirements.txt` — lists `playwright==1.60.0` and `httpx==0.28.1`. Phase 2 adds NO new dependencies — the dictionary is a plain JSONL file read with the stdlib `json` module.

### Established Patterns
- **Field-presence resume**: check for key presence in the entry dict, skip if present.
- **Skip-and-log**: catch per-word failures, accumulate, print summary at end.
- **Incremental JSON writes**: call `save_words()` after each unit / each word.

### Integration Points
- `data/words.json` — shared state bus; Phase 2 enriches in-place.
- `data/words.csv` — new file, human-readable backup only.
- `data/kaikki.org-dictionary-TiếngAnh.jsonl` — read once on startup, build an in-memory lookup dict `{word_lower: [{pos, glosses}]}`.

</code_context>

<specifics>
## Specific Ideas

- Script name: `translator.py` (standalone, mirrors `scraper.py`).
- Dictionary loading: read entire JSONL on startup into `dict[str, list[dict]]` keyed by lowercase word. ~133k entries load in <1s.
- `.en-word` text parsing example:
  - Full text: `agree [əˈɡriː] v. To agree is to say "yes" or to think the same way.`
  - Regex: `^(?P<word>[^\[]+)\s*\[(?P<phonetic>[^\]]*)\]\s*(?P<pos_abbr>\w+)\.\s*(?P<definition>.+)$`
- CSV columns: `word`, `translation`, `image_path`, `pos`, `definition`
- The word `single` (not in dictionary) → hardcode `translation: "đơn lẻ"`.

</specifics>

<deferred>
## Deferred Ideas

- English definition on Quizlet cards — captured in `words.json` but not shown on cards in v1. Revisit in Phase 3.

</deferred>

---

*Phase: 2-Translator*
*Context gathered: 2026-06-21, updated 2026-06-21 (switched to offline dictionary + site enrichment pass)*
