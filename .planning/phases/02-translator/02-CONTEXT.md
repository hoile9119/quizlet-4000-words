# Phase 2: Translator - Context

**Gathered:** 2026-06-21
**Status:** Ready for planning

<domain>
## Phase Boundary

Enrich every entry in `data/words.json` with a Vietnamese `translation` field using `deep-translator` (Google Translate backend), then export `data/words.csv` as a backup. Re-running must skip already-translated words. This phase reads Phase 1's output and produces the enriched file that Phase 3 (Quizlet Uploader) consumes.

</domain>

<decisions>
## Implementation Decisions

### Request Pacing
- **D-01:** Fire translation requests at full speed — no proactive sleep between calls. Do NOT mirror Phase 1's 1-2s polite delays. Translation calls should be as fast as possible (network-bound, not rate-limit-conservative).
- **D-02:** Exponential backoff kicks in reactively only when Google Translate returns an error (429 or similar). No pre-emptive throttling.

### Retry Strategy
- **D-03:** Retry up to 3 times with exponential backoff: 2s → 4s → 8s between attempts. After 3 failed retries, skip-and-log the word (follow Phase 1's D-05 skip-and-log pattern).
- **D-04:** A skipped word receives no `translation` field (or an empty/null value). The end-of-run console summary lists all words that failed translation — same pattern as Phase 1's D-06.

### Resume / Idempotency
- **D-05:** Resume key is `translation` field presence — if a word entry already has a `translation` field in `words.json`, skip it entirely (no re-translation, no API call). Follows Phase 1's field-presence-signals-completion pattern.

### Persistence (Claude's Discretion)
- Save translations back to `words.json` incrementally (per-batch or per-word). Claude chooses the granularity that balances crash-safety with I/O overhead, consistent with Phase 1's per-unit save approach.

### CSV Export (Claude's Discretion)
- Write `data/words.csv` at the end of the translation run. Claude decides whether to write once on completion or overwrite progressively — as long as the file exists and is complete when the run succeeds.

### Claude's Discretion
- Batch size for `translate_batch()` calls: Claude chooses based on what works reliably with `deep-translator`'s Google Translate backend.
- Save frequency (per-word vs. per-batch): Claude picks to balance crash-safety and I/O.
- CSV write timing: once at end or progressive — Claude decides.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements
- `.planning/REQUIREMENTS.md` — Phase 2 requirements: TRAN-01, TRAN-02, TRAN-03, OUTP-01 (batch translate, per-word resume, backoff+retry, CSV export)

### Project Context
- `.planning/PROJECT.md` — Core decisions table; confirms `deep-translator` (not `googletrans`) is the locked library choice; constraints on runtime and translation approach
- `.planning/ROADMAP.md` — Phase 2 success criteria (4 criteria: translation field on all entries, resume skip, CSV exists, retry without crash)

### Phase 1 Patterns (integration points)
- `.planning/phases/01-scraper/01-CONTEXT.md` — D-05 (skip-and-log), D-06 (end-of-run summary), D-09 (words.json as shared state bus with field-presence semantics). Phase 2 MUST follow these patterns for consistency.

### Data Contract
- `data/words.json` — 600 entries, each with `word`, `image_url`, `image_path`. Phase 2 adds `translation` field. Phase 3 reads `word`, `translation`, `image_path`.

No external ADRs or design docs — all decisions captured above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `scraper.py` — established `WORDS_JSON = Path("data/words.json")` path constant and JSON load/save pattern. Phase 2 should follow the same file path conventions.
- `requirements.txt` — currently lists `playwright==1.60.0` and `httpx==0.28.1`. Phase 2 must add `deep-translator` (version to be confirmed during research).

### Established Patterns
- **Field-presence resume**: Phase 1 built a set of already-scraped word keys from `words.json` on startup and skipped them. Phase 2 uses the same approach — check for `translation` key presence, skip if present.
- **Skip-and-log**: Phase 1 catches per-word failures, logs them, and prints a console summary at the end. Phase 2 must follow the same pattern for failed translations.
- **Incremental JSON writes**: Phase 1 appended/updated `words.json` during the run (not just at the end). Phase 2 should do the same to protect against mid-run crashes.

### Integration Points
- `data/words.json` — Phase 2 reads and enriches this file. Phase 3 reads it. The shared state bus pattern (field presence = stage complete) must be preserved.
- `data/words.csv` — new file created by Phase 2; not consumed by Phase 3 (it's a human-readable backup).
- `requirements.txt` — Phase 2 adds `deep-translator` to this file.

</code_context>

<specifics>
## Specific Ideas

- Translation should be a standalone `translator.py` script (following `scraper.py`'s pattern as a self-contained phase script).
- CSV columns: `word` (English), `translation` (Vietnamese), `image_path` — exactly as specified in REQUIREMENTS.md OUTP-01.
- `deep-translator` usage: `GoogleTranslator(source='en', target='vi').translate(word)` for single words, or `translate_batch([...])` for batches.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 2-Translator*
*Context gathered: 2026-06-21*
