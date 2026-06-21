<!-- GSD:project-start source:PROJECT.md -->

## Project

**Quizlet 4000 Essential English Words Builder**

A Python automation tool that scrapes the "4000 Essential English Words Book 1" web app (essentialenglish.review), extracts all vocabulary words and their associated images across all units, fetches Vietnamese translations via Google Translate, and creates a single Quizlet flashcard set via browser automation. Each card contains the English word, its image, and the Vietnamese translation.

**Core Value:** Every word from Book 1 becomes a Quizlet card with image and Vietnamese translation — zero manual effort.

### Constraints

- **Runtime**: Python 3.10+ — standard ecosystem for scraping/automation
- **Quizlet access**: Requires user's Quizlet credentials (email + password) for browser automation login
- **Google Translate**: Start with unofficial `googletrans` library; upgrade to official API if rate limits are hit
- **Images**: Must be downloaded locally before attaching to Quizlet cards
- **Reproducibility**: Scraped data must be cached so partial runs can resume without re-scraping

<!-- GSD:project-end -->

<!-- GSD:stack-start source:research/STACK.md -->

## Technology Stack

## Recommended Stack

### Web Scraping

- Connects via Chrome DevTools Protocol directly — no driver version management (`chromedriver` mismatch is the #1 Selenium pain point)
- Built-in `auto_wait`: elements are waited for automatically — no `time.sleep()` needed
- 2.9s average page load vs Selenium's 4.8s in benchmarks
- 2% crash rate vs Selenium's 9%
- Handles shadow DOM and modern JS frameworks natively
- The same library handles both scraping (Phase 1) and Quizlet automation (Phase 3) — one dependency, one mental model

### Translation

- This is a ~600-word one-shot personal automation tool, not a production service
- `googletrans` 4.0.2 (released January 2025) is free, requires no API key, no billing account, no GCP project setup
- Single English words are well within the 15,000 character/request limit
- Vietnamese (`vi`) is a first-class Google Translate language
- The risk profile is acceptable: if Google blocks the IP mid-run, the cache (JSONL) means the tool resumes from where it left off, re-running only un-translated words

# Upgrade path — only if googletrans breaks:

# Requires: GCP project, billing enabled, GOOGLE_APPLICATION_CREDENTIALS env var

### Quizlet Automation

### Image Handling

- Supports streaming responses (`stream=True` equivalent) — streams image bytes to disk without loading the full file into RAM
- HTTP/2 support (useful if the image CDN supports it)
- Modern API nearly identical to `requests` — trivial migration
- Actively maintained; `requests` is in low-maintenance mode
- `aiohttp` is async-first. Adding `asyncio` event loop management for downloading 600 images sequentially adds complexity with no meaningful speedup for this use case. `httpx` sync is simpler and correct here.

### Data Persistence

- Human-readable — easy to inspect what was scraped, what was translated, what was uploaded
- Zero dependencies
- Trivially loadable: `[json.loads(l) for l in open("cache.jsonl")]`
- **Corruption-resistant**: JSONL appends one record per line. A single JSON array file corrupts entirely if the process is killed mid-write; JSONL loses at most one line
- Append-only writes are atomic at the line level
- Resume logic is trivial: load all lines, build a set of already-processed word keys, skip them

## Complete Dependency List

# requirements.txt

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

## Key Risks

### Risk 1: Quizlet Plus subscription required for image upload (HIGH — potential project blocker)

### Risk 2: Quizlet UI changes breaking Playwright selectors (HIGH — ongoing risk)

### Risk 3: googletrans blocking (MEDIUM — manageable with retry logic)

### Risk 4: essentialenglish.review site structure changes (LOW for now)

### Risk 5: Quizlet card limit per set (LOW — verify)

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

<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->

## Conventions

Conventions not yet established. Will populate as patterns emerge during development.
<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->

## Architecture

Architecture not yet mapped. Follow existing patterns found in the codebase.
<!-- GSD:architecture-end -->

<!-- GSD:skills-start source:skills/ -->

## Project Skills

No project skills found. Add skills to any of: `.claude/skills/`, `.agents/skills/`, `.cursor/skills/`, `.github/skills/`, or `.codex/skills/` with a `SKILL.md` index file.
<!-- GSD:skills-end -->

<!-- GSD:workflow-start source:GSD defaults -->

## GSD Workflow Enforcement

Before using Edit, Write, or other file-changing tools, start work through a GSD command so planning artifacts and execution context stay in sync.

Use these entry points:

- `/gsd-quick` for small fixes, doc updates, and ad-hoc tasks
- `/gsd-debug` for investigation and bug fixing
- `/gsd-execute-phase` for planned phase work

Do not make direct repo edits outside a GSD workflow unless the user explicitly asks to bypass it.
<!-- GSD:workflow-end -->

<!-- GSD:profile-start -->

## Developer Profile

> Profile not yet configured. Run `/gsd-profile-user` to generate your developer profile.
> This section is managed by `generate-claude-profile` -- do not edit manually.
<!-- GSD:profile-end -->
