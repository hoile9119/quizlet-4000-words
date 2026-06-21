# Project Research Summary

**Project:** Quizlet 4000 Essential English Words Builder
**Domain:** Python scraping + translation pipeline + browser automation
**Researched:** 2026-06-21
**Confidence:** MEDIUM

## Executive Summary

This is a personal Python automation tool that connects three distinct technical challenges: scraping a JavaScript SPA, batch-translating ~600 English words to Vietnamese, and driving a React web app via browser automation to create flashcard content. The recommended approach is a sequential three-stage pipeline (Scraper → Translator → Uploader) with a `data/words.json` checkpoint file as the shared state bus. Each stage reads the checkpoint, does only the work not yet done, and writes results back — giving resumable, independently testable stages with no infrastructure overhead.

The highest-risk component is the Quizlet uploader. Quizlet's official API has been closed to new developers since ~2020, so the only viable creation path is Playwright browser automation against the React set editor. This is fragile: CSS class names in Quizlet are hashed and change with deployments, image upload requires a Quizlet Plus subscription (the project blocker if the account is free), and login can trigger bot detection if not handled carefully. These risks are all mitigable — semantic ARIA selectors, playwright-stealth, headed mode for first login — but the uploader must be built last after the data pipeline is proven stable.

There is one active conflict between researchers on the translation library: STACK.md recommends `googletrans==4.0.2` while PITFALLS.md warns against `googletrans` entirely and recommends `deep-translator`. The safe resolution is to use `deep-translator` (no dependency conflicts, supports batch translation) and treat `googletrans` as a fallback only if deep-translator proves unreliable during smoke testing.

## Key Findings

### Stack

- **Playwright 1.60.0** handles both scraping and Quizlet automation — one library for JS SPA rendering, file input uploads, session persistence, and bot-fingerprint patching.
- **Translation library is contested** — `googletrans==4.0.2` (STACK.md) vs `deep-translator` (PITFALLS.md); use `deep-translator` for batch support and no httpx pinning conflict; see Conflicting Recommendations.
- **`httpx` 0.27.x** for image downloads (streaming, actively maintained); `pydantic-settings` for `.env` config; JSONL/JSON for checkpoint storage with no extra dependencies.

Do not use: `selenium`, `beautifulsoup4`+`requests` alone, `pyquizlet`, `itscrystalline/quizlet-api` (read-only), `aiohttp`, `scrapy`, `requests-html` (abandoned).

### Site Structure (essentialenglish.review)

- The site is a JavaScript SPA; all vocabulary content is JS-injected — Playwright required, HTTP-only scraping returns an empty shell.
- Unit URLs follow `/apps/4000-essential-english-words-1/unit-N-[story-title]`; an index page at `/apps/4000-essential-english-words-1/index/` lists all 30 unit URLs — scrape the index first rather than hardcoding slugs.
- Images live at `/apps-data/4000-essential-english-words-1/images/flash-card/{number}.png`; `robots.txt` explicitly disallows `/apps-data` — use 1–2s delays, set a descriptive User-Agent, document the robots.txt status in code.

### Architecture

- Sequential pipeline: Stage 1 (Scraper) → Stage 2 (Translator) → Stage 3 (Uploader), all sharing `data/words.json` as the progressive state file. Field presence on each word entry signals stage completion.
- Three focused modules: `scraper/scraper.py` (Playwright sync), `translator/translator.py` (deep-translator with retry/backoff), `uploader/uploader.py` (Playwright Quizlet automation with session persistence); wired by `main.py --stage` using stdlib `argparse`.
- Playwright session persistence (`browser_context.storage_state()` → `data/quizlet_session.json`) means Quizlet login happens once; subsequent runs reload cookies, reducing CAPTCHA risk.

### Critical Pitfalls

1. **Quizlet Plus required for image upload** — Free accounts cannot upload custom images; verify subscription manually before writing any uploader code. Fallback: text-only cards via tab-delimited import.
2. **Quizlet UI selectors break silently** — CSS class names are hashed and change with every deployment. Use only semantic selectors: `page.get_by_role('textbox', name='Term')`, ARIA labels, `data-testid`. Never reference CSS class names.
3. **`networkidle` hangs on this JS SPA** — Use `page.wait_for_selector('[card-selector]')` plus `.count()` assertion instead of `wait_for_load_state('networkidle')`.
4. **No cache = catastrophic restarts** — 30 Playwright scrapes + 600 translation calls + 600 card uploads lose all work without checkpointing. Design `data/words.json` first, before writing the scraping loop.
5. **googletrans dependency conflicts** — `googletrans==4.0.0rc1` pins `httpx==0.13.3`, breaking modern libraries. If using googletrans, pin to `4.0.2`. Safer choice is `deep-translator`.

## Implications for Roadmap

### Phase 1: Site Spike and Scraper

**Rationale:** Scraper is the critical path dependency — no `words.json`, no translation, no upload. Before writing the 30-unit loop, spend 30 minutes in a manual Playwright spike to confirm actual DOM selectors, image URL patterns, and whether vocabulary data is embedded in a `<script type="application/json">` tag (which would eliminate DOM scraping fragility entirely).

**Delivers:** `data/words.json` with all 600 words and image URLs; downloaded images in `data/images/`; verified selector strategy.

**Addresses:** Index page discovery, unit page scraping, image download, JSONL checkpoint.

**Avoids:** Building a 30-unit loop on unverified selectors (Pitfall 9); `networkidle` hangs (Pitfall 5); memory accumulation across 30 units (Pitfall 7); relative URL failures (Pitfall 14).

### Phase 2: Translation Module

**Rationale:** With `words.json` populated, translation is built in complete isolation from Quizlet. This is the easiest stage to iterate and the right place to validate `deep-translator` batch/backoff before the high-risk uploader.

**Delivers:** `data/words.json` with `translation` field populated for all 600 words; batch translate logic with exponential backoff and per-word cache writes.

**Uses:** `deep-translator` with `translate_batch()` in groups of 50–100; 2s inter-batch delay; retry up to 3× on `TooManyRequests`.

**Avoids:** 600 individual HTTP calls with no batching (Pitfall 10); catastrophic translation loss on failure (per-word cache write before moving to next word).

### Phase 3: Quizlet Uploader

**Rationale:** Built last — highest risk. Stable data pipeline means Quizlet debugging happens in isolation without risking scrape/translate work.

**Pre-build gate:** Manually verify the target Quizlet account has an active Plus subscription and can upload a custom image to a test card before writing any automation code.

**Delivers:** One Quizlet flashcard set with all ~600 cards (English term / Vietnamese definition / image); `data/upload_state.json` tracking per-card status.

**Avoids:** CSS selector fragility (ARIA-only from day one, Pitfall 4); bot detection on login (headed mode + playwright-stealth, Pitfall 3); session expiry on long runs (check for `/login` redirect every 50 cards, Pitfall 13); silent image upload failures (per-card thumbnail assertion + failure log, Pitfall 8).

### Phase 4: CLI Wiring and Polish

**Rationale:** `main.py` is a thin dispatcher — wire it after all three stages work independently.

**Delivers:** `python main.py`, `python main.py --stage scrape|translate|upload`, `--dry-run` flag, progress output, `--word [term]` for single-card retry.

### Phase Ordering Rationale

- Scraper first: produces the data all other stages consume.
- Translation second: no browser session complexity; validates data quality before risky Quizlet phase.
- Uploader third: stateful, externally gated (Quizlet Plus), most likely to need debugging time.
- CLI last: wires what already works; adds no new functionality.

### Pre-Build Gates

Before writing any code:

1. **Quizlet Plus verification** — Log into target account manually, attempt to attach a custom image to a test card. If paywall modal appears, redesign Phase 3 as text-only cards (tab-delimited import fallback).
2. **DOM structure spike** — Open unit-1 URL in a manual Playwright session. Confirm: vocabulary cards are in DOM, identify stable selector for word text and image URL, check for `<script type="application/json">` embedded data, confirm image src format (absolute vs relative).
3. **Translation smoke test** — Run `deep-translator` against a 10-word sample with 2s delays before building the 600-word loop.

### Build Order

```
1. Site spike (manual Playwright, 30 min) → confirm selectors
2. Scraper → data/words.json + data/images/
3. Translator → words.json + translation fields
4. Uploader → Quizlet set + upload_state.json
5. CLI wiring → main.py --stage flag + --dry-run
```

### Research Flags

Phases needing deeper research during planning:

- **Phase 3 (Uploader):** Quizlet's React SPA DOM structure must be inspected live with Playwright before writing selectors. The set editor UI, file chooser behavior, and save flow need empirical validation.
- **Phase 1 (Scraper):** Exact CSS selectors for word text and image URLs on essentialenglish.review are unconfirmed. Image numbering scheme (sequential 1–600 vs per-unit) needs verification.

Phases with standard patterns (skip research-phase):

- **Phase 2 (Translation):** deep-translator + `translate_batch()` + exponential backoff + JSONL caching is well-documented.
- **Phase 4 (CLI):** `argparse` + progress bars are standard Python patterns.

## Conflicting Recommendations

### Translation Library: googletrans vs deep-translator

| | STACK.md | PITFALLS.md |
|---|---|---|
| Recommendation | `googletrans==4.0.2` | `deep-translator` |
| Rationale | Jan 2025 release fixed httpx pinning; free, no API key | googletrans fragile; dependency conflicts; deep-translator maintained, has `translate_batch()` |
| Against the other | deep-translator stale (last release June 2023) | Never import googletrans |

**Resolution:** Use `deep-translator`. The PITFALLS argument is stronger: no httpx pinning conflict, `translate_batch()` is directly useful for rate-limit mitigation, and the google-cloud-translate upgrade path works from either library. The "stale" argument against deep-translator may be based on a single PyPI release date check. If deep-translator's Google backend fails during Phase 2 smoke testing, switch to `googletrans==4.0.2` at that point — both are drop-in replacements.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | MEDIUM | Playwright choice is HIGH confidence; translation library is contested; Quizlet automation requires empirical validation |
| Features | HIGH | Site structure, 600 words, 30 units, card structure, Quizlet Plus constraint confirmed from official sources |
| Architecture | MEDIUM | Pipeline pattern is well-established; specific Quizlet DOM selectors and essentialenglish.review DOM structure are unverified assumptions |
| Pitfalls | HIGH | Critical pitfalls confirmed from official Quizlet docs, GitHub issues, Playwright docs |

**Overall confidence:** MEDIUM

### Gaps to Address

- **essentialenglish.review exact DOM selectors:** Unknown until Phase 1 spike. Could be standard DOM scraping or JSON-in-script-tag (which would simplify everything).
- **Quizlet set editor current DOM structure:** Must be inspected live at Phase 3 start. All ARIA labels and data-testid attributes need live validation.
- **Image numbering scheme:** Whether images are globally sequential (1–600) or per-unit sequential needs confirmation in Phase 1 spike.
- **Audio availability:** FEATURES.md notes TTS audio URLs "may exist" but this is unconfirmed. Not in scope for v1.

## Sources

### Primary (HIGH confidence)

- [Quizlet Help: Adding your own images to sets](https://help.quizlet.com/hc/en-us/articles/360030154311-Adding-your-own-images-to-sets) — Plus requirement confirmed
- [Playwright Python docs](https://playwright.dev/python/docs/) — sync API, storage state, file input, wait_for_selector
- [essentialenglish.review robots.txt](https://www.essentialenglish.review/robots.txt) — `/apps-data` disallow confirmed

### Secondary (MEDIUM confidence)

- [googletrans PyPI](https://pypi.org/project/googletrans/) — v4.0.2 Jan 2025
- [deep-translator PyPI](https://pypi.org/project/deep-translator/) — maintenance status
- [TESL-EJ series review](https://tesl-ej.org/wordpress/issues/volume14/ej53/ej53r2/) — 20 words/unit, 30 units/book
- [Playwright vs Selenium — Apify](https://blog.apify.com/playwright-vs-selenium/) — performance benchmarks
- [pydantic-settings docs](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)

### Tertiary (LOW confidence — needs empirical validation)

- essentialenglish.review DOM structure and selectors — inferred from site type; confirm with Phase 1 spike
- Quizlet set editor ARIA labels — referenced in pitfalls but must be verified against live UI
- Image numbering scheme — inferred from observed `600.png` on main page; unconfirmed

---
*Research completed: 2026-06-21*
*Ready for roadmap: yes*
