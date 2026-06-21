# Stack Research

**Project:** Quizlet 4000 Essential English Words Builder
**Researched:** 2026-06-21
**Overall confidence:** MEDIUM (all sources are web/PyPI; findings cross-checked across multiple sources)

---

## Recommended Stack

### Web Scraping

**Recommendation: `playwright` 1.60.0**

```
pip install playwright
playwright install chromium
```

Playwright is the unambiguous 2025/2026 choice for scraping JavaScript-rendered sites. The target site (essentialenglish.review) is a React/JS app — `requests` + `BeautifulSoup` will return an empty shell because the vocabulary content is injected by JavaScript after page load.

Why Playwright over Selenium:
- Connects via Chrome DevTools Protocol directly — no driver version management (`chromedriver` mismatch is the #1 Selenium pain point)
- Built-in `auto_wait`: elements are waited for automatically — no `time.sleep()` needed
- 2.9s average page load vs Selenium's 4.8s in benchmarks
- 2% crash rate vs Selenium's 9%
- Handles shadow DOM and modern JS frameworks natively
- The same library handles both scraping (Phase 1) and Quizlet automation (Phase 3) — one dependency, one mental model

Add `playwright-stealth` to avoid basic bot-detection fingerprinting on the scraping side (the target site is low-security, but stealth costs nothing to add):

```
pip install playwright-stealth
```

**Anti-bot note:** The target site (essentialenglish.review) appears to be a simple educational site without Cloudflare or DataDome. `playwright-stealth` is sufficient; commercial anti-bot bypass services are not needed.

---

### Translation

**Recommendation: `googletrans` 4.0.2 with `google-cloud-translate` as the documented upgrade path**

```
pip install googletrans==4.0.2
```

Rationale for this project specifically:
- This is a ~600-word one-shot personal automation tool, not a production service
- `googletrans` 4.0.2 (released January 2025) is free, requires no API key, no billing account, no GCP project setup
- Single English words are well within the 15,000 character/request limit
- Vietnamese (`vi`) is a first-class Google Translate language
- The risk profile is acceptable: if Google blocks the IP mid-run, the cache (JSONL) means the tool resumes from where it left off, re-running only un-translated words

Known fragility: `googletrans` is unofficial and reverse-engineered. It can break if Google changes its internal translation endpoint. When this breaks (not if), the fix is to swap to `google-cloud-translate`:

```
# Upgrade path — only if googletrans breaks:
pip install google-cloud-translate
# Requires: GCP project, billing enabled, GOOGLE_APPLICATION_CREDENTIALS env var
```

Do NOT use `deep-translator` 1.11.4 — last released June 2023, development has stalled, and it adds an abstraction layer with no benefit over calling `googletrans` directly.

---

### Quizlet Automation

**Recommendation: Custom Playwright browser automation (no third-party Quizlet library)**

This is the hardest part of the stack. Key facts established by research:

1. **Quizlet's official API is closed to new developers** (since ~2020). There is no legitimate API path.
2. **All unofficial Quizlet Python libraries are read-only.** `itscrystalline/quizlet-api` and `pyquizlet` (tdomhan) can only retrieve existing sets — neither can create sets or upload images. Do not install them.
3. **The only viable creation path is full Playwright browser automation**: log in with user credentials, navigate the set-creation UI, fill term/definition fields via DOM interaction, and trigger image file uploads via `<input type="file">` elements.
4. **CRITICAL SUBSCRIPTION REQUIREMENT**: Uploading custom images to Quizlet cards requires a **Quizlet Plus** subscription. Free accounts can only add images from Quizlet's built-in gallery (not custom uploads). This must be verified before building Phase 3. If the user does not have Quizlet Plus, the image attachment step cannot be automated.

The automation strategy:
```
1. playwright login → save storage_state to session.json (re-use across runs)
2. Navigate to /create
3. Fill set title
4. For each word: fill term field, fill definition field, click image icon,
   trigger file upload (page.set_input_files()), wait for upload confirmation
5. Save set
```

Use `browser_context.storage_state()` to save the authenticated session so login only happens once per run, not once per card.

```
pip install playwright  # already required for scraping — no new dependency
```

---

### Image Handling

**Recommendation: `httpx` 0.27.x (sync mode)**

```
pip install httpx
```

Why `httpx` over `requests`:
- Supports streaming responses (`stream=True` equivalent) — streams image bytes to disk without loading the full file into RAM
- HTTP/2 support (useful if the image CDN supports it)
- Modern API nearly identical to `requests` — trivial migration
- Actively maintained; `requests` is in low-maintenance mode

Why not `aiohttp`:
- `aiohttp` is async-first. Adding `asyncio` event loop management for downloading 600 images sequentially adds complexity with no meaningful speedup for this use case. `httpx` sync is simpler and correct here.

Image download pattern:
```python
with httpx.stream("GET", image_url) as r:
    with open(local_path, "wb") as f:
        for chunk in r.iter_bytes():
            f.write(chunk)
```

---

### Data Persistence

**Recommendation: JSONL (JSON Lines) cache file**

No third-party library needed — Python's built-in `json` module suffices.

Why JSONL over SQLite:
- Human-readable — easy to inspect what was scraped, what was translated, what was uploaded
- Zero dependencies
- Trivially loadable: `[json.loads(l) for l in open("cache.jsonl")]`
- **Corruption-resistant**: JSONL appends one record per line. A single JSON array file corrupts entirely if the process is killed mid-write; JSONL loses at most one line

Why JSONL over a single JSON array:
- Append-only writes are atomic at the line level
- Resume logic is trivial: load all lines, build a set of already-processed word keys, skip them

Recommended cache schema (one record per line):
```json
{
  "word": "abandon",
  "unit": 1,
  "image_url": "https://essentialenglish.review/...",
  "image_path": "images/abandon.jpg",
  "translation": "từ bỏ",
  "translated_at": "2026-06-21T08:00:00Z",
  "quizlet_card_id": null
}
```

`quizlet_card_id` starts as `null` and is populated after the card is successfully created in Quizlet.

---

## Complete Dependency List

```
# requirements.txt
playwright==1.60.0
playwright-stealth==2.0.2
googletrans==4.0.2
httpx==0.27.0
```

Install browsers after:
```bash
playwright install chromium
```

Python version: 3.10+ (as defined in PROJECT.md)

---

## What NOT to Use

| Library | Reason to Avoid |
|---------|----------------|
| `selenium` | Requires external browser drivers, slower, worse JS support, no benefit over Playwright |
| `requests-html` | Abandoned since 2020, uses pyppeteer (unmaintained Puppeteer port), do not use |
| `scrapy` | Framework-level overhead for a 30-unit scraper; correct for large crawls, wrong here |
| `beautifulsoup4` + `requests` alone | Will not render the JavaScript that produces vocabulary content on the target site |
| `deep-translator` | Stale since June 2023, adds abstraction with no benefit for this use case |
| `googletrans==4.0.0rc1` | The release candidate pinned an incompatible `httpx` version (0.13.3), causes import errors |
| `itscrystalline/quizlet-api` | Read-only; cannot create sets or upload images; do not install |
| `pyquizlet` (tdomhan) | Read-only wrapper for deprecated API; do not install |
| `aiohttp` | Async-first with no sync mode; adds unnecessary complexity for this sequential workload |
| `pyppeteer` | Unmaintained Python port of Puppeteer; superseded entirely by Playwright |
| `Pillow` | Not needed — images are downloaded as-is and uploaded as-is; no image processing required |

---

## Key Risks

### Risk 1: Quizlet Plus subscription required for image upload (HIGH — potential project blocker)
Quizlet free accounts cannot upload custom images to cards. Only Quizlet Plus subscribers can attach user-uploaded images. If the user does not have Quizlet Plus, the automation can still create cards with terms and definitions, but images cannot be attached. **Verify subscription tier before building Phase 3.** Mitigation: build Phase 3 in two steps — (a) create cards with text only, (b) add images as a conditional step gated on subscription check.

### Risk 2: Quizlet UI changes breaking Playwright selectors (HIGH — ongoing risk)
Quizlet is a live product. The set-creation UI can change at any time, breaking CSS/XPath selectors. Mitigation: use `data-testid` or `aria-label` selectors where available (more stable than CSS class names). Build a dry-run mode that validates the page structure before committing 600 card uploads.

### Risk 3: googletrans blocking (MEDIUM — manageable with retry logic)
Google may rate-limit or block the IP after bulk translation calls. For 600 single words, this risk is low but non-zero. Mitigation: add 0.5s delay between translation calls; resume from JSONL cache on error. Upgrade path to `google-cloud-translate` documented in stack above.

### Risk 4: essentialenglish.review site structure changes (LOW for now)
The target site appears to be a stable educational resource, unlikely to change. Risk is low for a one-shot scrape. The JSONL cache means a re-scrape is only needed if word list or image URLs change.

### Risk 5: Quizlet card limit per set (LOW — verify)
Quizlet sets may have a maximum card count. With ~600 words, this should be within limits (Quizlet supports 2,000+ terms per set), but this should be confirmed during Phase 3 exploration.

---

## Sources

- [playwright PyPI page](https://pypi.org/project/playwright/) — version 1.60.0 confirmed
- [Playwright vs Selenium comparison — Apify](https://blog.apify.com/playwright-vs-selenium/)
- [Playwright vs Selenium — Scrapfly](https://scrapfly.io/blog/posts/playwright-vs-selenium)
- [googletrans PyPI page](https://pypi.org/project/googletrans/) — version 4.0.2, Jan 2025
- [deep-translator PyPI page](https://pypi.org/project/deep-translator/) — version 1.11.4, Jun 2023 (stale)
- [itscrystalline/quizlet-api GitHub](https://github.com/itscrystalline/quizlet-api) — read-only, no creation capability
- [HTTPX vs Requests vs AIOHTTP — Oxylabs](https://oxylabs.io/blog/httpx-vs-requests-vs-aiohttp)
- [Playwright Stealth — Scrapfly](https://scrapfly.io/blog/posts/playwright-stealth-bypass-bot-detection)
- [Playwright auth/storage state docs](https://playwright.dev/python/docs/auth)
- [How to store scraped data — Roundproxies](https://roundproxies.com/blog/store-scraped-data/)
