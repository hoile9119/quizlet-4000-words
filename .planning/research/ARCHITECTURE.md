# Architecture Research

**Project:** Quizlet 4000 Essential English Words Builder
**Researched:** 2026-06-21
**Confidence:** MEDIUM (web sources; patterns are well-established for this problem class)

---

## Recommended Architecture

### Pipeline Overview

Use a **sequential stage pipeline with a JSON checkpoint file as the shared state bus**.
This is the right choice for a personal automation script because:

- Each stage is independently testable and re-runnable.
- The checkpoint file is the resume mechanism — no database, no message queue.
- Failures in stage N do not require re-running stages 0..N-1.
- No event-driven overhead for a tool that runs once or twice and then done.

```
Stage 1 — Scraper
  Input : site URL + unit list
  Output: data/words.json  (words + image URLs, all 600 entries)
          data/images/      (downloaded image files)

Stage 2 — Translator
  Input : data/words.json  (reads entries missing "translation" field)
  Output: data/words.json  (same file, adds "translation" to each entry in-place)

Stage 3 — Uploader
  Input : data/words.json  (reads complete entries only)
  Output: Quizlet set created; data/upload_state.json (tracks card upload progress)
```

The checkpoint file (`data/words.json`) acts as the single source of truth. Each stage reads its input, checks which entries are already complete, processes only the remainder, and writes results back. This gives idempotent, resumable stages at zero extra infrastructure cost.

---

### Component Breakdown

#### Scraper (`scraper/scraper.py`)

**Responsibility:** Navigate to each unit page, extract word text and image URL, download images locally.

- Uses **sync Playwright** (not async) — the scrape is sequential across 30 units; concurrency adds complexity with no meaningful gain for 600 words.
- Per-unit loop: navigate → wait for JS render → extract words + image URLs → download images → append to `words.json`.
- Resume check: before scraping a unit, check if all its words are already present in `words.json`. Skip if complete.
- Image naming convention: `data/images/{unit_number}_{word_slug}.jpg` — deterministic, avoids re-download on retry.

#### Translator (`translator/translator.py`)

**Responsibility:** Add Vietnamese translations to all words in `words.json` that are missing the `translation` field.

- Uses **`googletrans` 4.x** (unofficial) with rate-limit backoff.
- Translate in small batches (10–20 words) with a 1–2 second sleep between batches to avoid IP bans.
- Write translation back to `words.json` after each word (not after full batch) so a crash does not lose completed translations.
- Upgrade path: swap `googletrans.Translator` for `google-cloud-translate` client — same interface, no structural change.

#### Uploader (`uploader/uploader.py`)

**Responsibility:** Log into Quizlet via browser automation and create one flashcard set with all words.

- Uses **sync Playwright** — same rationale as scraper (sequential card creation, no concurrency needed).
- Session persistence: save Playwright browser storage state to `data/quizlet_session.json` after first login. On subsequent runs, load saved state to skip login and avoid repeated credential use.
- Card upload loop: iterate `words.json`, for each entry call Quizlet's card-add UI. Track progress in `data/upload_state.json` (`{word: status}` where status is `pending | done | failed`).
- Resume logic: on start, load `upload_state.json` and skip entries where status is `done`.

#### Cache / State Layer (not a module, a convention)

The `data/` directory is the cache. No separate cache library is needed:

| File | Purpose |
|------|---------|
| `data/words.json` | Canonical word list; fields added progressively by each stage |
| `data/images/` | Downloaded images; presence = already downloaded |
| `data/upload_state.json` | Quizlet upload progress per word |
| `data/quizlet_session.json` | Saved Playwright browser state (cookies + localStorage) |

A word entry in `words.json` looks like:

```json
{
  "unit": 1,
  "word": "abandon",
  "image_url": "https://essentialenglish.review/...",
  "image_path": "data/images/1_abandon.jpg",
  "translation": "từ bỏ",
  "uploaded": false
}
```

The presence and population of each field signals stage completion. Any stage can inspect this and decide what work remains.

#### CLI Entry Point (`main.py`)

**Responsibility:** Accept `--stage` flag and dispatch to the right component. Default runs all stages in order.

```
python main.py              # run all stages
python main.py --stage scrape
python main.py --stage translate
python main.py --stage upload
python main.py --stage upload --word abandon  # retry single word
```

Use `argparse` (stdlib) — no third-party CLI framework needed for this scope.

---

### Directory Structure

```
quizlet/
├── main.py                     # CLI entry point; dispatches to stages
├── config.py                   # Loads Settings from .env; single import
├── .env                        # Credentials + paths (gitignored)
├── .env.example                # Template committed to repo
├── requirements.txt
│
├── scraper/
│   ├── __init__.py
│   └── scraper.py              # Playwright scrape logic
│
├── translator/
│   ├── __init__.py
│   └── translator.py           # googletrans wrapper with retry
│
├── uploader/
│   ├── __init__.py
│   └── uploader.py             # Playwright Quizlet automation
│
└── data/                       # Runtime outputs — gitignored
    ├── words.json              # Progressive state file
    ├── upload_state.json       # Upload progress tracker
    ├── quizlet_session.json    # Saved browser session
    └── images/
        └── 1_abandon.jpg
        └── ...
```

---

### Data Flow

```
essentialenglish.review (JS-rendered)
        |
        | Playwright navigates each unit page
        v
  [raw DOM]
        |
        | CSS selector extraction → word text + image URL
        v
  words.json (unit, word, image_url)
        |
        | HTTP download of image files
        v
  data/images/*.jpg + words.json (image_path added)
        |
        | googletrans batch translate
        v
  words.json (translation added per word)
        |
        | Playwright login → Quizlet card creation loop
        v
  Quizlet flashcard set (English term / Vietnamese def / image)
        |
        | progress written back
        v
  upload_state.json (word → done)
```

---

### Configuration

Use **`pydantic-settings`** with a `.env` file. This gives type validation, environment variable override, and a clean import pattern — one `Settings` object imported by any module that needs it.

`config.py`:
```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    quizlet_email: str
    quizlet_password: str
    target_url: str = "https://www.essentialenglish.review/apps/4000-essential-english-words-1/"
    data_dir: str = "data"
    translate_batch_size: int = 15
    translate_delay_seconds: float = 1.5
    headless: bool = True
    playwright_timeout_ms: int = 30000

    class Config:
        env_file = ".env"

settings = Settings()
```

`.env` (gitignored):
```
QUIZLET_EMAIL=you@example.com
QUIZLET_PASSWORD=yourpassword
```

`.env.example` (committed):
```
QUIZLET_EMAIL=
QUIZLET_PASSWORD=
```

**Why pydantic-settings over plain python-dotenv:** Type validation catches misconfiguration at startup (e.g. missing credentials) rather than mid-run. The `Settings` object is importable anywhere without re-reading the file.

---

### Error Handling Patterns

#### Playwright Timeouts

Wrap every navigation and element wait in a try/except for `playwright.sync_api.TimeoutError`. On timeout:
1. Log the failure with context (unit, word, URL).
2. Write `status: failed` to the state file for that item.
3. Continue to next item — do not abort the run.
4. After the run, the caller can re-run with `--stage scrape` which will retry only failed/missing items.

Avoid `page.wait_for_timeout()` (fixed sleep). Use `page.wait_for_selector()` with a specific CSS selector — this waits for the actual condition, not an arbitrary duration.

#### Quizlet Session Expiry

On any Quizlet page that returns to the login screen (detect by checking `page.url` contains `/login`):
1. Delete `data/quizlet_session.json`.
2. Re-run the login flow to get a fresh session.
3. Save new session state.
4. Resume upload from the last checkpoint in `upload_state.json`.

This means the uploader should wrap its main loop with a session-validity check at startup, not just assume the saved session is valid.

#### Captcha

For a personal tool running against Quizlet (one account, human-like pace), captchas are unlikely but possible on first login. Strategy: run with `headless=False` for the first login to handle any manual captcha, then save session. Subsequent runs use the saved session and never hit login.

For the scrape site (essentialenglish.review), no login is required so captcha risk is near zero.

#### googletrans Failures

`googletrans` can return `None` or raise on rate limit or IP ban. Wrap each translate call:
1. Retry up to 3 times with exponential backoff (1s, 2s, 4s).
2. If all retries fail, write `translation: null` and log the word.
3. After the full run, a `--stage translate` re-run will pick up only null-translation entries.
4. If systematic failures persist, switch to `google-cloud-translate` (official API).

---

## Build Order

**Build in this order. Each stage can be tested in isolation before the next is written.**

### 1. Scraper first

The scraper produces the canonical data file that all other stages depend on. Without `words.json` there is nothing to translate or upload. Build this first and verify you get correct word/image data for at least one unit before moving on.

This stage also validates the core assumption: that Playwright can render the JS app and CSS selectors reliably extract the vocabulary. If this breaks, nothing else matters.

### 2. Translator second

With `words.json` populated, the translator can be built and tested without touching Quizlet at all. You can verify translations for a handful of words and inspect the output file. This stage is the easiest to iterate on because it has no browser session state complexity.

Build the rate-limit backoff here. This is where `googletrans` reliability will first be encountered.

### 3. Uploader third

The uploader is the riskiest component: Quizlet's UI may change, session management is stateful, and uploading 600 cards is slow. Build this last so that if the Quizlet automation approach requires significant debugging, the scrape and translate data is already stable and cached.

Start with a dry-run mode that prints what would be uploaded without touching Quizlet. Then implement the real upload for a small batch (5–10 cards) before running the full 600.

### 4. CLI wiring last

`main.py` is a thin dispatcher. Wire it up after all three stages work independently. The `--stage` flag makes it easy to run only the component you are currently developing.

---

## Phase-Specific Warnings

| Phase | Likely Pitfall | Mitigation |
|-------|---------------|------------|
| Scraper | JS rendering timing — words may not be in DOM on first page load | Use `page.wait_for_selector()` on a word element before extracting, not a fixed sleep |
| Scraper | Image URLs may be relative paths | Resolve against `page.url` using `urllib.parse.urljoin` |
| Translator | `googletrans` 4.x has known instability on some Python versions | Pin to `googletrans==4.0.0rc1`; test against a 10-word batch before running all 600 |
| Uploader | Quizlet card image upload requires file input interaction, not URL paste | Use `page.set_input_files()` — Playwright's file input API — not URL fields |
| Uploader | Quizlet may require human verification on first login | Run with `headless=False` for initial session; save state and go headless after |
| Resume | Re-running with stale `words.json` but deleted images | Check both JSON entry AND file existence before skipping image download |

---

## Sources

- [Playwright Python sync vs async — official docs](https://playwright.dev/python/docs/library)
- [Async Web Scraping with Playwright Python — Medium](https://medium.com/@backendbyeli/async-web-scraping-with-playwright-python-faster-scraping-without-blocking-2eab5f3810a1)
- [Web Scraping with Playwright — ScrapFly](https://scrapfly.io/blog/posts/web-scraping-with-playwright-and-python)
- [Playwright error handling — WebScraping.AI](https://webscraping.ai/faq/playwright/how-to-handle-errors-and-exceptions-in-playwright)
- [Pydantic Settings management — official docs](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
- [Configuration management with Pydantic + dotenv — Medium](https://medium.com/pythonistas/configuration-management-in-python-like-a-boss-pydantic-with-python-dotenv-b4832eb9d930)
- [googletrans PyPI](https://pypi.org/project/googletrans/)
- [py-googletrans GitHub](https://github.com/ssut/py-googletrans)
- [Web Scraping Pipeline: Dev to Production 2026 — DEV Community](https://dev.to/agenthustler/web-scraping-pipeline-from-development-to-production-in-2026-48ff)
- [Simple file-based JSON cache in Python — Medium](https://medium.com/@tk512/simple-file-based-json-cache-in-python-61b2c11faa84)
