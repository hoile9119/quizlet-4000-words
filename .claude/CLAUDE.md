<!-- GSD:project-start source:PROJECT.md -->

## Project

**4000 Essential English Words — Scraper**

A Python tool that scrapes the *4000 Essential English Words* series from the
essentialenglish.review web app. For a given book (`--book N`), it discovers all
unit pages and, in a single pass per word, extracts the English word, its image,
part of speech, and English definition. Output per book is `data/book_<N>.csv`
(plus a JSON checkpoint and downloaded images).

Translation is **not** performed in this project — the CSV ships with an empty
`translation` column for an external tool to fill in. (Earlier milestones
included an in-house Vietnamese translation step and a Quizlet uploader; both
were removed — see the Quick Tasks history in STATE.md.)

**Core Value:** Every word from any book becomes a clean CSV row — word, image,
POS, definition — ready for an external translator and any downstream use.

### Constraints

- **Runtime**: Python 3.10+ — standard ecosystem for scraping/automation
- **Scope**: Scrape-only. No translation, no Quizlet upload, no credentials.
- **Images**: Downloaded locally to `data/images/book_<N>/`.
- **Reproducibility**: Scraped data is checkpointed (`data/book_<N>.json`) so
  partial runs resume without re-scraping; the CSV exporter preserves any
  existing `translation` column across re-runs.

<!-- GSD:project-end -->

<!-- GSD:stack-start source:research/STACK.md -->

## Technology Stack

### Web Scraping — Playwright (Chromium)

- The vocabulary content is JS-rendered, so a real browser engine is required.
- Connects via Chrome DevTools Protocol directly — no driver version management.
- Built-in `auto_wait` and robust selector handling for the SPA.

### Image Handling — httpx (sync)

- Streams image bytes to disk without loading the whole file into RAM.
- Sync API is simpler and correct for this sequential workload (no async needed).
- The downloader retries once on failure and picks the file extension from the
  response `Content-Type`.

### Data Persistence — JSON checkpoint + CSV export

- `data/book_<N>.json` is the per-book checkpoint (a JSON array, rewritten after
  each unit so an interruption leaves a valid file). Resume loads it into a
  `{word: entry}` dict and re-scrapes any incomplete word or missing image.
- `data/book_<N>.csv` is the deliverable, written via `csv.DictWriter` (safe
  quoting). The exporter merges in any existing `translation` values by word so
  re-running never clobbers an external translator's work.

## Dependency List

Runtime (`requirements.txt`): `playwright`, `httpx`.
Dev (`requirements-dev.txt`): adds `pytest`.

## What NOT to Use

| Library | Reason to Avoid |
|---------|----------------|
| `selenium` | External browser drivers, slower, worse JS support; no benefit over Playwright |
| `requests-html` | Abandoned since 2020 (unmaintained pyppeteer) |
| `scrapy` | Framework overhead for a small per-book scraper; wrong fit here |
| `beautifulsoup4` + `requests` alone | Will not render the JS that produces the vocabulary content |
| `aiohttp` | Async-first; unnecessary complexity for this sequential workload |
| `Pillow` | Images are downloaded as-is; no image processing required |

## Key Risks

### Risk 1: essentialenglish.review structure changes (MEDIUM — ongoing)

Selectors (`.en-word`, `.en-pron`, `.en-desc`, `.wordlist-image img`) live in
`common.py`. `recon.py --book N` re-confirms them and flags element-count
mismatches; `scrape_unit` also warns at runtime if the four sets misalign.

### Risk 2: Per-book URL/selector drift across books (LOW)

Book URL is derived as `…/4000-essential-english-words-<N>/`. A new book may vary
its markup — run `recon.py --book N` before a full scrape.

<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->

## Conventions

- **Shared helpers live in `common.py`.** Constants, selectors, the unit
  extraction JS, pure helpers, `BookPaths`, and CSV export are centralized so
  `scraper.py` and `recon.py` stay thin and a selector change is a one-file edit.
- **Keep pure helpers dependency-free and tested.** Functions that don't need a
  browser (URL/filename/POS parsing, paths, CSV export) take no third-party
  imports; Playwright is lazy-imported inside `browser_page()` only. This keeps
  `import common` cheap and lets `tests/` run without a browser or network.
- **Per-book paths via `BookPaths(N)`** — never hardcode `data/words.*`.
- **Skip-and-log, never abort.** One bad page/image is recorded in a failures
  list and reported at the end; the run continues.
- **Resume is correctness-gated**, not just presence-gated: a word is "done"
  only if its entry is complete *and* the image file exists on disk.
- Module named `common` (not `site`) to avoid shadowing the stdlib `site` module.
<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->

## Architecture

Scrape-only pipeline, one command:

```
recon.py ──(confirm selectors)──┐
                                 │   common.py  (constants, selectors, pure
scraper.py ──────────────────────┤   helpers, BookPaths, export_csv,
   │                             │   browser_page[lazy Playwright])
   │ discover_unit_urls(book)    │
   │ scrape_unit  → {word, image_url, pos, definition}
   │ download_image (httpx, retry, content-type ext)
   │ save_words   → data/book_<N>.json  (checkpoint, per unit)
   └ export_csv   → data/book_<N>.csv   (translation column left for ext. tool)
```

- Entry points: `scraper.py` (scrape + export) and `recon.py` (diagnostic).
  Both take `--book N` (default 1) and `--headed` (or `HEADED=1`).
- Data flow: unit pages → in-memory `{word: entry}` dict → JSON checkpoint →
  CSV export. Images stream to `data/images/book_<N>/`.
- Tests: `tests/test_common.py` exercises the pure helpers; `pyproject.toml`
  sets `pythonpath = ["."]` so `pytest` resolves `import common` from the root.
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
