# Features Research

**Project:** Quizlet 4000 Essential English Words Builder
**Researched:** 2026-06-21
**Domain:** Vocabulary scraper + translation + Quizlet automation

---

## Site Structure (essentialenglish.review)

### What the site is

The `/apps/4000-essential-english-words-1/` path is a JavaScript Single-Page Application (SPA). The static HTML shell contains only navigation chrome; all word data and card rendering is loaded dynamically by JavaScript. Standard HTTP fetching returns an empty shell — Playwright (full browser) is required.

### Unit URL pattern

Units follow this exact pattern, confirmed via search index:

```
https://www.essentialenglish.review/apps/4000-essential-english-words-1/unit-1-the-lion-and-the-rabbit
https://www.essentialenglish.review/apps/4000-essential-english-words-1/unit-2-[story-title]
...
https://www.essentialenglish.review/apps/4000-essential-english-words-1/unit-30-[story-title]
```

An index page exists at `/apps/4000-essential-english-words-1/index/` that lists all 30 unit URLs. This is the canonical entry point for discovering all unit slugs — scrape it first.

### Per-unit structure

- 30 units per book
- 20 words per unit (confirmed by multiple sources including the official series description)
- ~600 words total in Book 1
- Each unit is named after its concluding short story (e.g. "The Lion and the Rabbit")

### Image URL pattern

Images are served from the path:

```
/apps-data/4000-essential-english-words-1/images/flash-card/{number}.png
```

The number appears to be a sequential global card ID (e.g., `600.png` was observed on the main entry page). The image numbering likely runs 1–600 across all units in order, though this must be confirmed via Playwright inspection of the rendered DOM.

### robots.txt — CRITICAL

The site's `robots.txt` explicitly disallows `/apps-data` for all crawlers:

```
Disallow: /apps-data
```

This is the directory that contains all word images. The disallow applies to automated crawlers/scrapers. The main unit pages (`/apps/...`) are not disallowed. This is a personal-use tool, not a commercial crawler, but the builder should:
1. Add configurable delays between requests (1–2 seconds per page minimum)
2. Set a descriptive User-Agent string
3. Document the robots.txt status in a comment in the code

### Anti-scraping posture

No Cloudflare protection was detected on the surface. No crawl-delay directive in robots.txt. The site does not appear to use heavy anti-bot middleware. The main risk is IP-level rate limiting if 30 unit pages are fetched too quickly. A 1–2 second delay between units is sufficient for a polite single-run scrape.

---

## Per-Word Data Available

Each word entry in the 4000 Essential English Words series contains the following fields, confirmed from multiple independent sources (word list PDFs, Scribd uploads, TESL-EJ academic review):

| Field | Available | Format |
|-------|-----------|--------|
| English word (headword) | Yes | Plain text, e.g. "agree" |
| Part of speech | Yes | n, v, adj, adv |
| Phonetic transcription | Yes | IPA, e.g. /əˈɡriː/ |
| English definition (sentence form) | Yes | Simple sentence, e.g. "To agree is to say yes or to think the same way" |
| Example sentence | Yes | One sentence in context |
| Illustration / image | Yes | PNG at `/apps-data/.../flash-card/{n}.png` |
| Audio pronunciation | Unconfirmed | TTS URLs exist in some Quizlet wrappers for this content; site may serve audio but requires Playwright DOM inspection to confirm |

The PROJECT.md scope captures: English word + image + Vietnamese translation. Definition and example sentence are available but the project has explicitly scoped them out of the Quizlet card for v1.

---

## Table Stakes Features

These must work or the tool does not function at all.

| Feature | Why Essential | Complexity |
|---------|---------------|------------|
| Index page scraper — discover all 30 unit URLs | Without this, units must be hardcoded and break when slugs change | Low |
| Playwright-based unit page scraper | Site is a JS SPA; HTTP-only approaches return empty content | Medium |
| Extract word text per card | Core data — no word, no card | Low (once DOM is understood) |
| Extract image URL per word | Required for Quizlet card images; images live at predictable `/apps-data/` paths | Low |
| Download images locally to disk | Quizlet does not accept external image URLs; files must be uploaded | Low |
| JSON cache of scraped data | Allows resume on failure; prevents re-scraping 600 words on retry; decouples scrape from translate/upload | Low |
| Vietnamese translation per word | Core value of the tool — without this it's just a word list | Medium |
| Quizlet set creation via Playwright | Official API is closed; browser automation is the only viable path | High |
| Quizlet card creation: term (English word) + definition (Vietnamese) + image upload | The target card structure per PROJECT.md | High |
| Quizlet Plus subscription (user-side) | Custom image upload to Quizlet cards requires Quizlet Plus — free accounts cannot upload their own images | Constraint, not a code feature |

### On Quizlet image upload — subscription requirement

Quizlet requires a **Quizlet Plus** subscription to upload custom images to flashcard sets. Free accounts can only use Quizlet's built-in image gallery. Since the tool uploads scraped images from essentialenglish.review, the user must have Quizlet Plus. This is a hard external constraint that must be documented prominently in the README.

Image constraints (Quizlet Plus):
- Images go on the **definition side only** (not term side) — this means the card layout will be: term = English word, definition = Vietnamese translation + image
- Supported formats: JPG, GIF, PNG up to 3MB
- One image per card

---

## Differentiators

Nice-to-have improvements that increase quality or robustness. Build after table stakes work.

| Feature | Value | Complexity | Notes |
|---------|-------|------------|-------|
| Include English definition in Quizlet card definition field | Adds context alongside Vietnamese — "agree / đồng ý / To say yes or think the same way" | Low | Trade-off: clutters the card; see pedagogy note below |
| Include example sentence in card | Strongest pedagogical value per SLA research (keyword + sentence context) | Low | Clutters card for mobile use |
| Part of speech tag in card | Helps learners know verb vs noun vs adj | Low | Can prepend to Vietnamese: "[v] đồng ý" |
| Audio scraping if available | Pronunciation support; Quizlet has TTS but custom audio would be richer | High | Unconfirmed if site serves audio files |
| Progress bar / rich CLI output | Shows which unit/word is being processed; makes long runs observable | Low | Use `rich` or `tqdm` |
| Dry-run mode | Scrape + translate but don't create Quizlet set; useful for validation | Low | Flag: `--dry-run` |
| Per-unit Quizlet sets as an option | Some users prefer studying one unit at a time | Medium | Out of scope for v1 per PROJECT.md |
| Configurable delay between requests | Allows tuning for polite scraping vs speed | Low | Default 1.5s; expose as CLI flag |
| Image deduplication check | Skip re-downloading images already on disk | Low | Check file existence before fetch |

### Pedagogy note on card design

SLA research (keyword method, spaced repetition studies) consistently shows that:
1. **Image + L1 translation** is effective for concrete nouns; the image provides the semantic anchor
2. **Adding the L2 definition sentence** improves retention over 6 weeks vs translation-only
3. For a Quizlet card where the term is the English word and the definition side carries Vietnamese + image, adding the English definition sentence to the definition field provides a significant retention boost at zero additional scraping cost

**Recommendation:** Make definition-in-card opt-in via a `--include-definition` flag. Default off to match PROJECT.md intent, but easy to enable.

---

## Anti-Features (v1 scope)

Explicitly out of scope for v1. Build time is better spent elsewhere.

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| Books 2–6 support | Not in this milestone; adds complexity before core flow is proven | Design the scraper with `BOOK_SLUG` as a parameter so it's trivially extensible later |
| Per-unit Quizlet sets (30 sets) | User explicitly wants one combined set; 30 sets × automation = much longer runtime and higher failure surface | Stick to one set |
| Custom Quizlet API integration | The official Quizlet API is closed to new developers since ~2020; unofficial wrappers (pyquizlet, quizlet-api) are unmaintained or read-only | Use Playwright browser automation against the Quizlet web UI |
| Translation editing UI | Adds significant scope; translations are good enough from Google Translate for this use case | Run automated; user can edit in Quizlet after creation |
| Definition scraping for 2nd Edition content | 2nd Edition has different URL structure (`4000-essential-english-words-1-2nd-edition`) | Scope to 1st Edition app only for v1 |
| Headless-mode anti-detection hardening | The site does not appear to use advanced anti-bot tech; investing in stealth proxies, JA3 spoofing is premature | Add basic delays and a reasonable User-Agent; revisit only if blocked |
| Audio download and upload | Audio-to-Quizlet pipeline is complex; Quizlet has built-in TTS anyway | Skip; Quizlet's own TTS covers pronunciation |
| Spaced repetition scheduling export | Anki/CSV export is a different product | Out of scope |
| Browser extension approach | More complex than a standalone script; requires extension development | Playwright script is simpler and more portable |

---

## Quizlet Card Structure

### Fields on a Quizlet flashcard

| Field | Side | Free Account | Plus Account | Notes |
|-------|------|-------------|--------------|-------|
| Term | Front | Yes | Yes | Plain text; supports rich text formatting (bold/italic) on Plus |
| Definition | Back | Yes | Yes | Plain text; supports rich text formatting on Plus |
| Image | Back (definition side only) | Gallery only | Upload own images | Free = Quizlet gallery search; Plus = upload JPG/GIF/PNG up to 3MB |

**Critical constraint:** Images can only be placed on the **definition side**, not the term side. The natural card structure for this project is therefore:

```
TERM (front):        agree
DEFINITION (back):   đồng ý
IMAGE (on back):     [illustration of two people nodding]
```

This is pedagogically sound — the learner sees the English word, recalls the Vietnamese meaning + image, then flips to confirm.

### How Quizlet sets are created via browser automation

Since the official API is closed, the only viable approach is Playwright automation against the Quizlet web UI:
1. Log in with user credentials (email + password)
2. Navigate to "Create set"
3. Fill term/definition fields per card
4. Upload image file per card (requires Plus; uses file input element)
5. Save set

The Quizlet web app is a React SPA — field selectors must be discovered via Playwright DOM inspection and may change across Quizlet deployments. This is the highest-risk component of the build.

### Import via tab-delimited text (fallback path)

Quizlet supports bulk import via tab-delimited text:
```
word\tVietnamese translation\n
word2\tVietnamese translation\n
```
This creates cards without images and works on free accounts. It is a useful fallback if image automation proves fragile. The cache JSON can trivially export to this format.

---

## Feature Dependencies

```
Index page scrape
    → Unit URL list
        → Unit page scrape (per unit, Playwright)
            → Word text + image URL extraction
                → Image download to disk
                → Vietnamese translation (googletrans)
                    → JSON cache write
                        → Quizlet set creation (Playwright)
                            → Card creation loop (term + definition + image upload)
```

Resume capability requires the JSON cache to exist at the "JSON cache write" step — partial runs can skip already-scraped units.

---

## MVP Recommendation

Prioritize in this order:

1. **Index page scraper** — discover all 30 unit URLs programmatically (not hardcoded)
2. **Unit page scraper** — Playwright renders one unit, extract 20 words + image URLs
3. **Image downloader** — fetch images locally; respect 1–1.5s delay between requests
4. **JSON cache** — write scraped data; support resume on partial failure
5. **Translation step** — batch translate all words via googletrans with retry/backoff
6. **Quizlet automation** — create set, add cards with term + definition + image upload

Defer: definition-in-card, audio, per-unit sets, Books 2–6.

The Quizlet image upload step (step 6) is the highest implementation risk due to Quizlet UI changes and Plus subscription requirement. Build steps 1–5 first so data pipeline is solid before tackling the automation.

---

## Sources

- Site structure: [essentialenglish.review apps index](https://www.essentialenglish.review/apps/) and robots.txt direct fetch
- Unit URL pattern: [Google site: search results](https://www.essentialenglish.review/apps/4000-essential-english-words-1/unit-1-the-lion-and-the-rabbit)
- Word structure (phonetic, POS, definition, example, image): [TESL-EJ series review](https://tesl-ej.org/wordpress/issues/volume14/ej53/ej53r2/), [Scribd word list PDF](https://www.scribd.com/document/592776096/4000EEW1-Word-List-ENG)
- Quizlet image constraints: [Quizlet Help — Adding your own images](https://help.quizlet.com/hc/en-us/articles/360030154311-Adding-your-own-images-to-sets), [Quizlet Help — Free gallery images](https://help.quizlet.com/hc/en-us/articles/360029814512-Adding-images-to-sets-from-the-free-gallery)
- SLA flashcard pedagogy: [Keyword method research — arXiv 2501.17099](https://arxiv.org/pdf/2501.17099), [Flashcard SLA effectiveness — IJRISS](https://rsisinternational.org/journals/ijriss/articles/the-effectiveness-of-flashcards-in-vocabulary-instruction-for-english-as-a-second-language-online-classes/)
- googletrans rate limits: [py-googletrans GitHub issue #277](https://github.com/ssut/py-googletrans/issues/277)
- robots.txt disallow on /apps-data: direct fetch of https://www.essentialenglish.review/robots.txt
