# Pitfalls Research

**Project:** Quizlet 4000 Essential English Words Builder
**Domain:** Python scraping + browser automation + translation pipeline
**Researched:** 2026-06-21

---

## Critical Pitfalls (will definitely bite you)

### Pitfall 1: Quizlet Requires Quizlet Plus to Upload Custom Images

- **Risk**: The entire value proposition of this tool — attaching word images to flashcards — is locked behind a paid Quizlet Plus subscription. Free accounts can only add images from Quizlet's internal gallery, not upload arbitrary local files. This is confirmed in Quizlet's help documentation: "You can upload your own images to your sets if you are subscribed to Quizlet Plus." As of 2024, image-related features moved fully behind the paywall.
- **Warning signs**: The image upload UI (file picker / drag-and-drop) does not appear, or you get a paywall modal when attempting to attach images programmatically.
- **Prevention**: Verify the Quizlet account has an active Plus subscription before building the image upload phase. Do not assume a free account works — test manually on the target account first. If the user does not have Plus, the architecture must change (cards without images, or switch to an alternative like Anki which is free).
- **Phase**: Verify in Phase 1 (account + manual smoke test) before writing any code.

---

### Pitfall 2: googletrans Is Permanently Broken and Dependency-Poisoned

- **Risk**: The canonical `googletrans` package (v4.0.0rc1, the last release on PyPI from 2021) pins `httpx==0.13.3`, which conflicts with virtually every modern Python library (including `anthropic`, `openai`, `fastapi`, and many others that require `httpx>=0.23`). Installing `googletrans` will silently downgrade or break those dependencies. Additionally, the library calls Google's unofficial web translation endpoint which can change without notice, causing `AttributeError` or `JSONDecodeError` failures unrelated to rate limits.
- **Warning signs**: `pip install googletrans==4.0.0rc1` produces dependency resolution warnings. `from googletrans import Translator` raises `AttributeError: 'NoneType' object has no attribute 'group'` — a known symptom of Google having changed its internal API response format.
- **Prevention**: Do **not** use `googletrans` directly. Use `deep-translator` instead (`pip install deep-translator`), which actively maintains a `GoogleTranslator` backend and does not have the httpx pinning problem. For 600 words, deep-translator's unofficial Google backend works reliably with proper throttling. Add 1–2 second delays between requests; Google's unofficial endpoint blocks at roughly 5+ requests/second sustained. If deep-translator's Google backend becomes unreliable, the upgrade path is the official Google Cloud Translation API (free tier: 500k chars/month, sufficient for 600 short words).
- **Phase**: Lock this decision in Phase 1 before writing translation code. Never import `googletrans`.

---

### Pitfall 3: Quizlet Login May Trigger CAPTCHA or Account Lock Under Automation

- **Risk**: Quizlet's login flow detects automated browsers via `navigator.webdriver=true`, headless fingerprints (missing plugins, non-standard WebGL renderer), and behavioral signals (instant form fill, no mouse movement). A detected bot triggers either a CAPTCHA challenge or a soft block on the account. Repeated failed logins can lock the account. Quizlet is not known to use Cloudflare Bot Fight Mode (which would be much harder), but it does run first-party bot detection on its login page.
- **Warning signs**: Login page doesn't advance after credential submission; a CAPTCHA modal appears; the browser is redirected back to the login page in a loop; account receives a suspicious-activity email.
- **Prevention**: Use Playwright in **headed mode** (not headless) for all Quizlet interactions. Apply `playwright-stealth` (`pip install playwright-stealth`) to patch `navigator.webdriver`. Set a realistic viewport (1280x800), a real user-agent string, and simulate human-like delays between keystrokes (use `page.type()` with `delay=50` ms rather than `page.fill()`). Persist the browser session to a `user_data_dir` so Quizlet sees a returning user with cookies rather than a fresh browser every run. Never run more than one parallel Quizlet session from the same account.
- **Phase**: Phase 2 (Quizlet automation). Test login manually first in headed Playwright before building the card creation loop.

---

### Pitfall 4: Quizlet's Create-Set UI Is a React SPA — Selectors Break Silently

- **Risk**: Quizlet's set editor is a React single-page application. CSS class names are hashed (e.g., `SetPageEditorCard-module__termSide___Xy3Z`), change with every deployment, and provide no stable semantic hook. An automation script that works today will silently stop finding elements after Quizlet deploys a UI update — with no error, just a timeout. Quizlet has historically updated its editor UI every 6–12 months. The "Done" button in the editor has been documented as flaky even in manual use ("users must click it multiple times").
- **Warning signs**: `page.locator('...')` times out even though the element is visually present. Automation that worked last week fails today. The set is created but cards are empty.
- **Prevention**: Use **semantic selectors** (ARIA roles, `aria-label` attributes, data-testid if present) rather than CSS class names. Prefer `page.get_by_role('textbox', name='Term')` over `.SetPageEditorCard__term`. Add `page.wait_for_selector('[aria-label="Term"]', timeout=10000)` before each interaction. Record a reference Playwright trace (`playwright show-trace`) to diagnose element-not-found failures. Structure the Quizlet interaction code in its own module so selector updates are isolated to one file.
- **Phase**: Phase 2. Build selector logic with explicit ARIA targeting from day one; do not use hashed class names at all.

---

### Pitfall 5: essentialenglish.review Is a JavaScript SPA — `networkidle` Is Unreliable

- **Risk**: The target site (`essentialenglish.review/apps/4000-essential-english-words-1/`) loads vocabulary content via JavaScript after the DOM is ready. Using `wait_for_load_state('networkidle')` is officially discouraged in Playwright's documentation because pages with analytics pings, WebSockets, or polling requests never reach true network idle — causing either indefinite hangs or timeouts. Scraping the DOM before JS has rendered the cards yields empty or incomplete results with no error raised.
- **Warning signs**: Scraped word lists are empty or shorter than expected. The script hangs at a navigation step for 30+ seconds. Extracting text from selectors returns empty strings on first attempt but works when retried after a delay.
- **Prevention**: Never use `wait_for_load_state('networkidle')` on this site. Instead use `page.wait_for_selector('[data-testid="word-card"]', timeout=15000)` (or whatever selector maps to an actual vocabulary card element). Validate the selector against real page structure in a one-off manual Playwright script before building the scraping loop. Add a `.count()` assertion after the selector resolves — if count is 0, the selector is wrong, not the timing.
- **Phase**: Phase 1 (scraper spike). Identify stable selectors before building the full 30-unit loop.

---

## Moderate Pitfalls (common gotchas)

### Pitfall 6: No Cache = Catastrophic Wasted Work on Any Failure

- **Risk**: The pipeline has three expensive, fallible phases: scraping (30 units of Playwright), translation (600 HTTP calls), and Quizlet upload (600 card interactions). If phase 3 fails at card 400 with no checkpointing, the entire run must restart from scratch — including re-scraping 30 units and re-translating 600 words.
- **Warning signs**: Restart after a failure re-scrapes everything. The script has no output files after a crash.
- **Prevention**: Persist scraped data to `data/raw_words.json` after the scraping phase. Persist translations to `data/translated_words.json` after the translation phase. Before each unit scrape, check if that unit's data already exists in the JSON and skip it. Before each translation call, check if the word already has a translation cached. This is already called out in PROJECT.md requirements but must be implemented before writing the 30-unit scraping loop, not as an afterthought.
- **Phase**: Phase 1. The cache structure should be the first thing designed, not the last.

---

### Pitfall 7: Playwright Memory Accumulation Over 30 Units

- **Risk**: Playwright's browser context accumulates memory over long sessions. Documented issues show memory consumption reaching 400MB–1GB after 20 minutes of page reloading due to event listeners, cached response buffers, and page objects not being garbage collected. For 30 sequential unit pages, this manifests as sluggishness, eventual OOM crashes, or hung browser processes.
- **Warning signs**: Playwright process consumes 500MB+ RAM. The browser slows noticeably after unit 10. The script hangs indefinitely mid-run with no error output.
- **Prevention**: Close the page object after scraping each unit (`await page.close()`). Optionally create a fresh `browser_context` every 10 units. Do not use persistent `page.on()` event listeners inside the scraping loop — if you must listen to network events, remove them with `page.remove_listener()` after use. Test memory profile on units 1–5 before running all 30.
- **Phase**: Phase 1 (scraping loop). Build the close/cleanup pattern into the loop structure from the start.

---

### Pitfall 8: Quizlet Image Upload Is Slow and Breaks at Scale

- **Risk**: Quizlet's image upload for each card is a file-chooser dialog interaction. At 600 cards with images, each upload requires: opening the card, clicking the image button, waiting for the file picker, providing the file path via `set_input_files()`, waiting for upload confirmation, and verifying the image thumbnail appears. This is fragile — Quizlet may re-render the card list after each save, losing focus on the next card. A single missed upload silently leaves a card without an image. At 600 cards, even a 2% failure rate means 12 cards need manual fixing.
- **Warning signs**: Some cards are missing images after a run. The automation stalls on a file chooser that doesn't appear. Upload confirmation never comes (no thumbnail visible).
- **Prevention**: Implement the Quizlet phase as upload-in-batches with explicit verification: after uploading each image, assert the thumbnail is visible before proceeding. Log successes and failures to a file. On retry runs, check the failure log and only re-process failed cards. Quizlet's `set_input_files()` target is a `<input type="file">` element — use Playwright's `FileChooser` API (`page.expect_file_chooser()`) for the most reliable interaction with hidden file inputs.
- **Phase**: Phase 2. Design with per-card retry and success tracking from the start.

---

### Pitfall 9: Building the Scraper Without First Verifying Site Structure

- **Risk**: A common time-wasting pattern: spend 2 hours writing a Playwright scraping loop for 30 units, only to discover that (a) words are inside an iframe, (b) the unit URL structure is not predictable, (c) images are lazy-loaded with placeholder `src` values, or (d) the vocabulary data is embedded in a `<script>` tag as JSON (making Playwright unnecessary). On this site, the flash-card images use paths like `/apps-data/4000-essential-english-words-1/images/flash-card/600.png`, suggesting structured, predictable URLs — but this needs verification.
- **Warning signs**: Selector returns no results during initial testing. Image `src` attributes are all `data:image/gif;base64,...` placeholder values. The word text is inside a shadow DOM component.
- **Prevention**: Before writing the scraping loop, open the site in Playwright interactively and manually extract: one unit's word list, one word's image URL, and the navigation mechanism for moving between units. Spend 30 minutes on this spike. Check if the vocabulary data is embedded in a `<script type="application/json">` tag — if so, `json.loads(page.locator('script[type="application/json"]').text_content())` is 10x faster than DOM scraping and has no selector fragility.
- **Phase**: Phase 0 / first task of Phase 1. This is the most important 30 minutes of the entire project.

---

### Pitfall 10: Google Translate Batching Failure — Translating 600 Words One at a Time

- **Risk**: Making 600 individual HTTP calls to Google's translation endpoint with no batching and no delay will trigger rate limiting within minutes. Even with deep-translator's Google backend, which nominally allows 5 requests/second, sustained requests against the unofficial endpoint result in `TooManyRequests` errors. The unofficial endpoint has no published SLA and can return errors even at lower volumes.
- **Warning signs**: `deep_translator.exceptions.TooManyRequests` after roughly 50–100 requests. Translation output is partially empty.
- **Prevention**: Batch translations: deep-translator supports `translate_batch(word_list)` which sends multiple words in a single request. For 600 single-word translations, group them in batches of 50–100 words with a 2-second delay between batches. Add exponential backoff on `TooManyRequests` (start at 5s, double each retry, max 3 retries). Cache each successful translation immediately so a rate-limit failure mid-batch doesn't lose completed work.
- **Phase**: Phase 1 (translation module).

---

## Minor Pitfalls (easy to recover)

### Pitfall 11: Image File Format Surprises

- **Risk**: Quizlet accepts JPG, GIF, and PNG up to 3MB. The source site serves images as PNG. If any downloaded image exceeds 3MB (unlikely for vocabulary flashcard images, but possible), the upload will fail silently or with an opaque error. Animated GIFs are also technically allowed, which could cause confusion if the scraper encounters GIF-format files on the source.
- **Warning signs**: Upload completes but image does not appear on the card. Console error mentions file size or format.
- **Prevention**: After downloading each image, assert `file_size < 3_000_000` and `file_extension in ('.jpg', '.jpeg', '.png', '.gif')`. For any file over 3MB, resize/compress it with Pillow (`pip install Pillow`) before uploading. This edge case is unlikely but takes 5 minutes to guard against.
- **Phase**: Phase 1 (image download step).

---

### Pitfall 12: Running Out of Disk Space on Image Downloads

- **Risk**: 600 PNG flashcard images. If the source images are high-resolution (e.g., 1000x1000px at ~200KB each), the download totals ~120MB — trivial. However, if images are larger (some vocabulary apps use high-DPI images at 1–2MB each), 600 images could reach 1.2GB. The scraper will fail mid-download with no useful error if the disk fills up.
- **Warning signs**: Download errors after a certain number of images. File sizes vary significantly between units.
- **Prevention**: After scraping one unit (~20 words), check the average image file size. If >500KB average, add a Pillow resize step to downsample to 800px maximum dimension before saving. Check available disk space at startup (`shutil.disk_usage('.')`).
- **Phase**: Phase 1 (image download). Quick check, low effort.

---

### Pitfall 13: Quizlet Session Expiry During Long Upload Runs

- **Risk**: Uploading 600 cards with images takes time — potentially 30–60 minutes of browser interaction. Quizlet's session cookie may expire mid-run, logging the user out and causing subsequent card interactions to redirect to the login page. The script may not detect this and continue interacting with the wrong page state.
- **Warning signs**: After a certain number of cards, Playwright actions start failing with timeouts or elements not found. Inspecting the page URL shows `quizlet.com/login`.
- **Prevention**: After every 50 cards, assert the current URL does not contain `/login`. If a redirect is detected, re-authenticate before resuming. Persist the Quizlet session cookies to a file so re-authentication re-uses the existing session rather than triggering a new login CAPTCHA risk.
- **Phase**: Phase 2 (Quizlet upload loop).

---

### Pitfall 14: Image `src` Values Are Relative URLs

- **Risk**: If image `src` attributes on the source site are relative paths (e.g., `/apps-data/.../images/flash-card/600.png` rather than `https://www.essentialenglish.review/apps-data/.../600.png`), a naive scraper may try to download from `localhost/apps-data/...` or produce broken URLs.
- **Warning signs**: HTTP 404 errors or connection refused on all image downloads. URL strings start with `/` rather than `https://`.
- **Prevention**: Always resolve image URLs against the page's base URL using `urllib.parse.urljoin(page_url, img_src)` before downloading. One-liner fix, but easy to forget.
- **Phase**: Phase 1 (scraper). Standard URL handling — build it correctly from the start.

---

## Phase-Specific Warning Summary

| Phase Topic | Likely Pitfall | Mitigation |
|---|---|---|
| Account setup | Quizlet Plus required for images | Verify subscription before writing code |
| Site structure spike | SPA lazy loading, iframe, JSON in `<script>` | 30-min manual Playwright exploration first |
| Scraping loop | networkidle hangs, memory leak at 30 units | Use element selectors; close pages after each unit |
| Image download | Relative URLs, file size > 3MB | `urljoin`; Pillow resize guard |
| Translation | googletrans broken/dependency hell; rate limits | Use deep-translator; batch + delay + cache |
| Quizlet login | Bot detection, CAPTCHA | Headed mode; playwright-stealth; human-like delays |
| Card creation loop | Hashed CSS class names break on UI update | ARIA selectors only; avoid class names |
| Image upload at scale | File chooser flakiness, silent failures | Per-card verify + failure log + retry |
| Long upload session | Session expiry mid-run | Session check every 50 cards; persist cookies |

---

## Sources

- [Quizlet Help: Adding your own images to sets](https://help.quizlet.com/hc/en-us/articles/360030154311-Adding-your-own-images-to-sets)
- [Quizlet Plus Review 2026 — features behind paywall](https://www.myengineeringbuddy.com/blog/quizlet-reviews-alternatives-pricing-offerings/)
- [googletrans outdated httpx issue — GitHub ssut/py-googletrans#400](https://github.com/ssut/py-googletrans/issues/400)
- [deep-translator rate limits discussion — GitHub nidhaloff/deep-translator#228](https://github.com/nidhaloff/deep-translator/issues/228)
- [deep-translator PyPI](https://pypi.org/project/deep-translator/)
- [Playwright memory leak — GitHub microsoft/playwright-python#1847](https://github.com/microsoft/playwright-python/issues/1847)
- [Playwright memory leak — BrowserContext reuse #286](https://github.com/microsoft/playwright-python/issues/286)
- [Playwright waitForLoadState pitfalls — BrowserStack](https://www.browserstack.com/guide/playwright-waitforloadstate)
- [Playwright bot detection — AlterLab 2026](https://alterlab.io/blog/playwright-bot-detection-what-actually-works-in-2026)
- [playwright-stealth Python status — BrightData](https://brightdata.com/blog/how-tos/avoid-bot-detection-with-playwright-stealth)
- [Python caching in scraping — Froxy](https://blog.froxy.com/en/python-caching-in-web-scraping)
- [Playwright file upload guide](https://software-testing-tutorials-automation.com/2025/06/upload-files-in-playwright.html)
