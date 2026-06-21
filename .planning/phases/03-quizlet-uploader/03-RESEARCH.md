# Phase 3: Quizlet Uploader — Research

**Researched:** 2026-06-21
**Domain:** Browser automation (Playwright Python), Quizlet web UI, session persistence
**Confidence:** MEDIUM

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** User has Quizlet Plus — image upload via browser automation proceeds as planned. No text-only fallback needed.
- **D-02:** Per-card image upload failure: skip-and-log, continue uploading remaining cards. End-of-run summary lists all cards whose image upload failed.
- **D-03:** Use Quizlet's built-in "Import from text" feature to create all 600 term/definition pairs in one operation (`word\ttranslation\n` delimited block). Do NOT automate form field-by-field.
- **D-04:** After import pass, a second image-upload pass iterates through the set editor card by card, using `page.expect_file_chooser()` to handle the local file chooser dialog.
- **D-05:** Single script `uploader.py` runs both passes sequentially in the same Playwright session.
- **D-06:** Track image upload status by adding `uploaded_image: true` field to each word's entry in `data/words.json`. On restart, skip any word that already has `uploaded_image: true`.
- **D-07:** Only the image-upload pass needs per-card resume tracking. The import pass is atomic.
- **D-08:** At startup, search the user's Quizlet sets page for a set matching the exact name "4000 Essential English Words — Book 1". If found, skip the import pass entirely.
- **D-09:** If no matching set is found, run the full import pass first, then the image-upload pass.
- **D-10:** After successful login, save Playwright's browser storage state to `data/quizlet_session.json`. On subsequent runs, load this file to skip the login step. If session is expired (Quizlet redirects to login), re-authenticate and re-save.

### Claude's Discretion

- Exact Playwright selectors for Quizlet's login page, import button, card editor, and image upload trigger — these must be discovered by inspecting the live UI during implementation.

### Deferred Ideas (OUT OF SCOPE)

- English definition on Quizlet cards — `definition` field available in `words.json` but explicitly excluded from card content.
- IPA pronunciation on cards — out of scope for v1.
- Books 2–6 — out of scope for this milestone.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| QUIZ-01 | Tool logs into Quizlet via browser automation (Playwright) using user credentials from `.env` | python-dotenv load_dotenv pattern; Playwright page.fill() for login form; storage_state save after login |
| QUIZ-02 | Tool creates one Quizlet set named "4000 Essential English Words — Book 1" | Quizlet import-from-text workflow; D-03/D-08/D-09 existing-set detection logic |
| QUIZ-03 | Each Quizlet card contains: English word as term, Vietnamese translation as definition, downloaded image attached | Two-pass approach: import pass for text, image-upload pass with expect_file_chooser + set_files |
| QUIZ-04 | Quizlet login session is persisted to `data/quizlet_session.json` so subsequent runs skip login | `context.storage_state(path=...)` save; `browser.new_context(storage_state=...)` load; expired-session re-auth |
| QUIZ-05 | Upload tracks per-card status so a failed run can resume without duplicating already-uploaded cards | `uploaded_image: true` field-presence resume pattern from D-06; incremental `save_words()` after each card |
</phase_requirements>

---

## Summary

Phase 3 builds `uploader.py`, a standalone Playwright Python script that completes the pipeline: log into Quizlet, bulk-create 600 flashcards via the Import feature, then attach a local PNG to each card through the browser file chooser. All data is ready — `data/words.json` has 600 entries with `word`, `translation`, and `image_path`; `data/images/` has 600 PNG files.

The implementation has two sequential passes in a single Playwright session. Pass 1 (import) is atomic: build a `word\ttranslation\n`-delimited string for all 600 words, navigate to Quizlet's "Create" flow, click "Import", paste the block, and confirm. Pass 2 (images) iterates card by card through the set editor, clicking the image upload trigger and using `page.expect_file_chooser()` to attach the corresponding local PNG. Per-card progress is tracked via `uploaded_image: true` in `words.json`, enabling clean resume on restart.

Session persistence uses Playwright's built-in `browser_context.storage_state()` — saves cookies + localStorage to `data/quizlet_session.json` after first login, then reloads it on subsequent runs via `browser.new_context(storage_state=...)`. If the session is expired (detected by checking whether Quizlet redirects to the login page), the script re-authenticates and re-saves.

**Primary recommendation:** Follow the two-pass structure (import → image upload) within a single `sync_playwright` session. All Playwright patterns are already established in `scraper.py` and `translator.py`. The main implementation unknowns are the exact Quizlet UI selectors — the executor MUST use `HEADED=1` mode and browser DevTools to discover and verify these during development.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Quizlet login + session auth | Browser / Client | — | Playwright drives Chromium, handling cookies and localStorage directly |
| Session persistence | Local filesystem | — | `storage_state.json` written to `data/` by the script |
| Bulk card import (text) | Browser / Client | — | Playwright pastes text into Quizlet's import textarea |
| Image upload per card | Browser / Client | — | Playwright triggers file chooser; local PNG read from disk |
| Resume tracking | Local filesystem | — | `uploaded_image: true` field in `data/words.json` |
| Credentials loading | API / Script | — | `python-dotenv` reads `.env` into `os.environ` at startup |

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `playwright` | 1.60.0 | Browser automation (login, import, image upload) | Already installed; established in Phases 1 & 2; handles all Quizlet UI interactions |
| `python-dotenv` | 1.2.2 | Load `QUIZLET_EMAIL` / `QUIZLET_PASSWORD` from `.env` | CLAUDE.md mandates `.env` for credentials; standard 12-factor pattern; not yet in requirements.txt — **must add** |

### Supporting (already in project)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `httpx` | 0.28.1 | Not needed for Phase 3 | Already installed; no new HTTP downloads in this phase |
| `json` (stdlib) | — | Read/write `words.json` | Used via existing `load_existing_words()` / `save_words()` |
| `pathlib` (stdlib) | — | Image path resolution | Used in `safe_filename()` / `download_image()` patterns |
| `os` (stdlib) | — | `HEADED` env var, `os.getenv()` for credentials | Already used in scraper.py |

### No New Dependencies

Phase 3 adds exactly one new package: `python-dotenv`. Everything else (`playwright`, `json`, `pathlib`, `os`, `time`, `random`, `sys`) is already installed or stdlib.

**Installation:**
```bash
pip install python-dotenv==1.2.2
# Then add to requirements.txt: python-dotenv==1.2.2
```

**Version verification:**
```bash
pip show python-dotenv   # should show Version: 1.2.2
pip show playwright      # should show Version: 1.60.0 (already installed)
```

---

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| `playwright` | PyPI | ~5 yrs (Microsoft) | Very high (major framework) | github.com/microsoft/playwright-python | OK | Approved — already in project |
| `python-dotenv` | PyPI | ~10 yrs | Very high | github.com/theskumar/python-dotenv | OK | Approved — well-established |
| `httpx` | PyPI | ~5 yrs | Very high | github.com/encode/httpx | OK | Approved — already in project |

> Note: PyPI legitimacy checker returns `SUS` for all three packages due to missing weekly-download data in the seam (it uses npm-style metrics not available for PyPI). All three packages are major, well-established libraries confirmed via official project repos. [CITED: pypi.org/project/python-dotenv], [CITED: github.com/microsoft/playwright-python]

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none (seam data gap, not real risk)

---

## Architecture Patterns

### System Architecture Diagram

```
uploader.py startup
        │
        ▼
load_existing_words() ──► data/words.json (600 entries)
        │
        ▼
load_dotenv() ──► os.environ[QUIZLET_EMAIL, QUIZLET_PASSWORD]
        │
        ▼
session check: data/quizlet_session.json exists?
    YES ──► new_context(storage_state=...) ──► navigate to quizlet.com/sets
               │                                   │
               │                          redirected to login?
               │                             YES ──► re-authenticate ──► save_storage_state()
               │                             NO  ──► session valid, proceed
        │
       NO ──► browser.new_context() ──► login() ──► save_storage_state()
        │
        ▼
existing set check: search quizlet.com/[username] for "4000 Essential English Words — Book 1"
    FOUND ──────────────────────────────────────────────────────► capture set URL
    NOT FOUND ──► import_pass()                                         │
                    │                                                   │
                    ▼                                                   │
              build import_text (word\ttranslation\n × 600)            │
              navigate to quizlet.com/create-set                       │
              click "Import" button                                     │
              paste import_text into textarea                           │
              confirm delimiters (Tab / Newline)                       │
              click "Import" ──► all 600 cards created                 │
              capture set URL ──────────────────────────────────────────┘
                                                                        │
        ▼                                                               │
image_upload_pass(set_url) ◄───────────────────────────────────────────┘
        │
        ▼
for each word without uploaded_image: true:
    navigate to card in set editor
    trigger image upload button
    with page.expect_file_chooser():
        click image trigger
    fc.set_files(data/images/<word>.png)
    word['uploaded_image'] = True
    save_words() ──► incremental checkpoint
    skip-and-log on failure
        │
        ▼
end-of-run summary (failures list)
```

### Recommended Project Structure

```
quizlet/
├── scraper.py          # Phase 1 (complete)
├── translator.py       # Phase 2 (complete)
├── uploader.py         # Phase 3 — NEW
├── requirements.txt    # Add python-dotenv==1.2.2
├── .env                # QUIZLET_EMAIL, QUIZLET_PASSWORD (gitignored)
└── data/
    ├── words.json      # Shared state bus — Phase 3 adds uploaded_image field
    ├── quizlet_session.json  # NEW — written after first login
    └── images/         # 600 PNGs (complete)
```

### Pattern 1: Session Persistence Save/Load

**What:** Save browser context storage state (cookies + localStorage) to disk; reload on subsequent runs.

**When to use:** After successful Quizlet login; on every subsequent run startup.

```python
# Source: playwright.dev/python/docs/auth
# Save after successful login:
context.storage_state(path=str(SESSION_FILE))

# Load on subsequent runs (pass as kwarg to new_context):
context = browser.new_context(storage_state=str(SESSION_FILE))
```

**Expired session detection:** Navigate to `https://quizlet.com/latest` (or any authenticated URL). If `page.url` contains `/login`, the session is expired — re-authenticate, then call `storage_state()` again.

### Pattern 2: File Chooser for Image Upload

**What:** Playwright intercepts the OS-level file chooser dialog triggered by clicking an image upload button.

**When to use:** Each card's image upload step in the second pass.

```python
# Source: playwright.dev/python/docs/input#upload-files
with page.expect_file_chooser() as fc_info:
    page.click('[aria-label="Add image"]')  # Selector TBD — inspect live UI
file_chooser = fc_info.value
file_chooser.set_files(str(image_path))
```

**Alternative — direct input if element is an `<input type="file">`:**
```python
page.locator('input[type="file"]').set_input_files(str(image_path))
```

> **Executor note:** The exact selector (`[aria-label="Add image"]` or equivalent) is `[ASSUMED]` — it MUST be verified against the live Quizlet editor using DevTools. Run with `HEADED=1` to inspect.

### Pattern 3: Bulk Import via Clipboard Paste

**What:** Build the full 600-card import string and paste into Quizlet's import textarea.

**When to use:** Pass 1, when no existing set is found.

```python
# Build import text: tab between term/definition, newline between cards
import_text = "\n".join(
    f"{entry['word']}\t{entry['translation']}"
    for entry in all_entries
)

# Navigate, click Import, fill textarea, confirm
page.goto("https://quizlet.com/create-set")
page.click("text=Import")              # selector TBD — inspect UI
page.fill("textarea", import_text)
page.click("text=Tab")                 # ensure Tab delimiter selected
page.click("button[data-testid='import-confirm']")  # selector TBD
```

> **Executor note:** All Quizlet UI selectors are `[ASSUMED]` from training knowledge. They MUST be verified against the live UI. Use `HEADED=1` and Playwright's `page.pause()` or DevTools to discover real selectors.

### Pattern 4: Existing Set Detection

**What:** Search the user's set list for an exact name match to skip the import pass on re-runs.

**When to use:** At script startup, after login.

```python
# [ASSUMED] — URL and selector pattern, verify live
page.goto("https://quizlet.com/[username]")  # profile/sets page
# Search for set title matching exact name (em dash, not hyphen)
SET_NAME = "4000 Essential English Words — Book 1"
set_link = page.get_by_text(SET_NAME, exact=True).first
if set_link:
    set_url = set_link.get_attribute("href")
    return set_url
return None
```

### Pattern 5: Skip-and-Log with End-of-Run Summary

**What:** Identical to Phases 1 & 2 — accumulate failures, print summary, never abort.

**When to use:** Every card in the image-upload pass.

```python
# (Reproduced from translator.py pattern)
image_failures: list[dict] = []
for entry in all_entries:
    if entry.get("uploaded_image"):
        continue
    try:
        # ... attempt upload ...
        entry["uploaded_image"] = True
        save_words(all_entries)
    except Exception as exc:
        print(f"  [upload] FAILED {entry['word']!r}: {exc}", file=sys.stderr)
        image_failures.append({"word": entry["word"], "reason": str(exc)})
        continue
```

### Anti-Patterns to Avoid

- **Hardcoded Quizlet selectors without inspection:** Quizlet is a React SPA — DOM structure changes with deployments. Never assume `#id` or `.class` from documentation or AI suggestions. Always inspect the live page with DevTools.
- **Field-by-field card creation (600 × form fills):** Explicitly forbidden by D-03. Use Import feature instead — 600 cards in one paste.
- **Saving session to git:** `data/quizlet_session.json` contains auth cookies. It is NOT gitignored by default — add it. (`.env` is already gitignored.)
- **Assuming session is valid without checking:** Always probe `page.url` after loading storage state. A stale session silently redirects to login and the script would fail on the first Quizlet action.
- **Using `time.sleep()` inside file chooser context:** The `with page.expect_file_chooser()` block must contain the click that triggers the chooser — not a sleep or intermediate action.
- **Absolute image paths:** `file_chooser.set_files()` resolves relative paths from cwd, but absolute paths also work. Use `Path(...).resolve()` to be safe.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| OS file chooser dialog | Custom input injection / JS eval | `page.expect_file_chooser()` + `fc.set_files()` | Playwright intercepts the chooser at the browser level; JS injection is unreliable for `<input type="file">` that is dynamically created |
| Session persistence | Custom cookie serialization | `context.storage_state(path=...)` + `browser.new_context(storage_state=...)` | Playwright captures all cookies + localStorage atomically; manual cookie handling misses httpOnly/secure flags |
| `.env` parsing | `open('.env').read().split(...)` | `python-dotenv` | Handles comments, quoting, multiline values, encoding edge cases |
| Bulk card creation | 600 × `page.fill()` calls | Import-from-text paste | One atomic paste creates all 600 cards in seconds; field-by-field is fragile and O(n) |

**Key insight:** Playwright's `storage_state` and `expect_file_chooser` APIs exist precisely for these two problems. Using them directly is always more reliable than workarounds.

---

## Common Pitfalls

### Pitfall 1: Quizlet Redirects to Login After Loading Storage State

**What goes wrong:** Script loads `quizlet_session.json`, creates context, navigates to Quizlet — but the session has expired. All subsequent actions fail silently or throw navigation errors.

**Why it happens:** Quizlet session cookies expire (typically days to weeks). The file exists but the tokens inside are no longer valid.

**How to avoid:** After loading storage state and navigating to any authenticated Quizlet URL, check `page.url`. If it contains `/login`, treat as expired: fall through to the re-authentication path and overwrite `quizlet_session.json`.

**Warning signs:** `page.url` does not match expected Quizlet path; selectors for set content throw `TimeoutError`.

---

### Pitfall 2: Em Dash vs Hyphen in Set Name

**What goes wrong:** Set name comparison fails because `"4000 Essential English Words — Book 1"` (em dash, U+2014) is compared against `"4000 Essential English Words - Book 1"` (hyphen, U+002D).

**Why it happens:** Both look visually similar. If the existing-set detection uses the wrong character, it fails to find the set and runs the full import pass again, creating a duplicate set.

**How to avoid:** Define `SET_NAME = "4000 Essential English Words — Book 1"` as a constant. Never use a literal hyphen.

**Warning signs:** After a successful run, a subsequent run creates a second set with the same visual name.

---

### Pitfall 3: Import Textarea Selector Not Found

**What goes wrong:** `page.click("text=Import")` or `page.fill("textarea", ...)` throws `TimeoutError` — Quizlet has changed its UI.

**Why it happens:** Quizlet is a React SPA. Selectors like `text=Import` may match multiple elements or none if the UI has been updated. This is RISK-02 from CLAUDE.md.

**How to avoid:** During implementation, run with `HEADED=1` and use `page.pause()` to inspect the live DOM. Use role-based locators (`page.get_by_role("button", name="Import")`) which are more stable than CSS classes.

**Warning signs:** Any `TimeoutError` or `ElementNotFound` on the Quizlet create-set page.

---

### Pitfall 4: File Chooser Timeout During Image Upload Pass

**What goes wrong:** `page.expect_file_chooser()` times out waiting for the dialog. The click inside the `with` block did not trigger a file chooser.

**Why it happens:** The image upload button may not directly trigger an `<input type="file">` in some card editor states. The element may need to be in edit mode first. Or the button selector is wrong.

**How to avoid:** Ensure the card is in edit mode before clicking the image trigger. If the file chooser still doesn't appear, try `page.locator('input[type="file"]').set_input_files(...)` directly as a fallback. Use D-02 skip-and-log if neither works for a given card.

**Warning signs:** `playwright._impl._errors.Error: Timeout waiting for file chooser`.

---

### Pitfall 5: `quizlet_session.json` Not Gitignored

**What goes wrong:** Auth cookies committed to git — security leak.

**Why it happens:** `.gitignore` currently does not list `data/quizlet_session.json`.

**How to avoid:** Add `data/quizlet_session.json` to `.gitignore` as a first task in this phase.

**Warning signs:** `git status` shows `data/quizlet_session.json` as an untracked file after first run.

---

### Pitfall 6: Import Creates Duplicate Set on Resume

**What goes wrong:** Script crashed after import but before writing set URL. On restart, existing-set detection navigates to the wrong page or fails, and a second import creates a duplicate set.

**Why it happens:** D-08 requires navigating to the user's sets page and searching by exact name. If navigation or selector for set list fails, the fallback is to create a new set.

**How to avoid:** After import completes, verify the set URL is captured and optionally persist it (e.g., in a `data/uploader_state.json` or a field on `words.json`). D-08 + D-09 logic must be robust.

**Warning signs:** Two sets with the same name appear in the user's Quizlet account.

---

## Code Examples

### Complete Session Save/Load Pattern

```python
# Source: playwright.dev/python/docs/auth
from pathlib import Path

SESSION_FILE = Path("data/quizlet_session.json")
QUIZLET_HOME = "https://quizlet.com/latest"  # redirects to sets page when authenticated

def load_or_create_session(browser, email: str, password: str):
    """Returns an authenticated BrowserContext."""
    if SESSION_FILE.exists():
        context = browser.new_context(storage_state=str(SESSION_FILE))
        page = context.new_page()
        page.goto(QUIZLET_HOME, wait_until="networkidle", timeout=30_000)
        if "/login" not in page.url:
            print("Session loaded from file — login skipped.")
            return context, page
        print("Session expired — re-authenticating.")
        context.close()

    # Fresh login
    context = browser.new_context()
    page = context.new_page()
    login(page, email, password)
    context.storage_state(path=str(SESSION_FILE))
    print(f"Session saved to {SESSION_FILE}")
    return context, page
```

### File Chooser Pattern for Image Upload

```python
# Source: playwright.dev/python/docs/input#upload-files
def upload_image_to_card(page, image_path: Path) -> bool:
    """
    Attempt to upload image_path to the currently-active card in the Quizlet editor.
    Returns True on success, False on failure.
    Exact selectors for the image trigger MUST be verified against live Quizlet UI.
    """
    try:
        with page.expect_file_chooser(timeout=10_000) as fc_info:
            # [ASSUMED] selector — verify with HEADED=1 and DevTools
            page.click('[aria-label="Add image"]')
        fc_info.value.set_files(str(image_path.resolve()))
        return True
    except Exception as exc:
        print(f"  [upload_image] File chooser failed: {exc}", file=sys.stderr)
        return False
```

### python-dotenv Credentials Loading

```python
# Source: pypi.org/project/python-dotenv
import os
from dotenv import load_dotenv

load_dotenv()  # reads .env → os.environ

QUIZLET_EMAIL = os.getenv("QUIZLET_EMAIL")
QUIZLET_PASSWORD = os.getenv("QUIZLET_PASSWORD")

if not QUIZLET_EMAIL or not QUIZLET_PASSWORD:
    print("ERROR: QUIZLET_EMAIL and QUIZLET_PASSWORD must be set in .env", file=sys.stderr)
    sys.exit(1)
```

### Import Text Build Pattern

```python
# Build tab-delimited import block for all 600 cards
def build_import_text(entries: list[dict]) -> str:
    lines = []
    for entry in entries:
        word = entry.get("word", "").strip()
        translation = entry.get("translation", "").strip()
        if word and translation:
            lines.append(f"{word}\t{translation}")
    return "\n".join(lines)
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Quizlet public API (deprecated) | Browser automation (Playwright) | API retired ~2020 | No official API exists; Playwright is the only viable route |
| `storage_state` path as string | `storage_state` as str or Path | Playwright 1.x | Both work; use `str(Path(...))` for clarity |
| `indexed_db=False` (default) | `indexed_db=True` available since 1.51 | Playwright 1.51 | Quizlet may use IndexedDB for auth tokens; including it is safer |

**Deprecated/outdated:**
- `pyquizlet` (tdomhan): Read-only wrapper for deprecated Quizlet API. Do not install. [CITED: CLAUDE.md]
- `itscrystalline/quizlet-api`: Read-only. Do not install. [CITED: CLAUDE.md]
- `requests-html` / `pyppeteer`: Abandoned. [CITED: CLAUDE.md]

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Quizlet's import button selector is `text=Import` or `get_by_role("button", name="Import")` | Code Examples / Pattern 3 | Import pass fails; executor must inspect live UI to find real selector |
| A2 | Quizlet's image upload trigger has `aria-label="Add image"` | Code Examples / Pattern 2 | Image upload pass fails for all cards; executor must inspect live UI |
| A3 | Quizlet's sets page is navigable at `quizlet.com/[username]` or `quizlet.com/latest` for existing-set detection | Pattern 4 | D-08 set detection fails; import pass runs when it shouldn't (duplicate set risk) |
| A4 | Quizlet allows pasting 600+ cards into the import textarea without truncation or rate limiting | Pattern 3 | Import may fail silently; reduce batch size or split into multiple imports |
| A5 | Quizlet Plus subscription supports image upload from local file via browser file chooser | All image upload patterns | If false, image upload pass fails entirely; D-01 states user confirmed Plus |
| A6 | `data/quizlet_session.json` is not yet in `.gitignore` | Pitfall 5 | Security leak — auth cookies in git |
| A7 | `indexed_db=True` should be passed to `storage_state()` to capture all Quizlet auth tokens | Pattern 1 | Session may not restore correctly if Quizlet uses IndexedDB for auth |

---

## Open Questions (RESOLVED)

1. **What are the exact Quizlet UI selectors for the import flow and image upload trigger?**
   - What we know: Quizlet is a React SPA; selectors change with deployments; `aria-label` and `data-testid` attributes are more stable than CSS classes
   - What's unclear: Current selector values (cannot be scraped without Quizlet auth)
   - Recommendation: Executor runs with `HEADED=1` and uses `page.pause()` + DevTools to discover real selectors before writing final code. Document selectors as constants at the top of `uploader.py`.
   - **RESOLVED:** Delegated to executor as Claude's Discretion (CONTEXT.md). Executor discovers live selectors with `HEADED=1` + DevTools before writing final code. Selector constants documented at top of `uploader.py`.

2. **Does Quizlet's card editor require navigating to each card individually, or can image upload be triggered from a bulk editor view?**
   - What we know: D-04 specifies "iterates through the set editor card by card"
   - What's unclear: Whether there is a list view in the editor that exposes all image fields at once, or whether the executor must click through each card
   - Recommendation: Executor checks the set editor UI during development. Prefer the most efficient stable approach.
   - **RESOLVED:** Plan 03-03 uses per-card iteration (D-04); executor may optimize to bulk view if discovered live. Either approach satisfies D-04 and QUIZ-03.

3. **Does `indexed_db=True` improve session persistence reliability for Quizlet?**
   - What we know: Quizlet is a modern SPA; modern SPAs sometimes use IndexedDB for auth tokens; `indexed_db=True` was added in Playwright 1.51 (project uses 1.60.0)
   - What's unclear: Whether Quizlet specifically uses IndexedDB or relies solely on cookies/localStorage
   - Recommendation: Use `indexed_db=True` by default — it is strictly more thorough and backward-compatible.
   - **RESOLVED:** Plan 03-01 uses `indexed_db=True` by default in `storage_state()` calls (A7 assumption handled proactively).

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.10+ | Script runtime | Verified | 3.x | — |
| `playwright` (Chromium) | All browser automation | Verified | 1.60.0 | — |
| `python-dotenv` | QUIZ-01 credentials loading | Not installed | — | Must install before running |
| `.env` with `QUIZLET_EMAIL` / `QUIZLET_PASSWORD` | QUIZ-01 login | Must be created by user | — | Script exits with error message if missing |
| `data/words.json` (600 entries) | All card creation | Verified | 600 words, all with `word`/`translation`/`image_path` | — |
| `data/images/` (600 PNGs) | QUIZ-03 image upload | Verified | 600 PNG files | — |

**Missing dependencies with no fallback:**
- `python-dotenv` — must be installed (`pip install python-dotenv==1.2.2`)
- `.env` file with valid credentials — must be created by user

**Missing dependencies with fallback:**
- None

---

## Security Domain

> `security_enforcement: true` in config.json — section required.

### Applicable ASVS Categories (Level 1)

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | Yes — Quizlet login | Credentials from `.env` only; never hardcoded; `python-dotenv` |
| V3 Session Management | Yes — session cookie persistence | Playwright `storage_state()` to file; file must be gitignored |
| V4 Access Control | No — single-user personal tool | N/A |
| V5 Input Validation | Low — word/translation from trusted local JSON | No external input; `words.json` is trusted pipeline output |
| V6 Cryptography | No — no custom crypto | N/A |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Credentials in source code | Info Disclosure | `.env` file pattern; `python-dotenv`; `QUIZLET_EMAIL` / `QUIZLET_PASSWORD` never hardcoded |
| Auth cookies committed to git | Info Disclosure | Add `data/quizlet_session.json` to `.gitignore` **before first run** (Pitfall 5) |
| Path traversal via image filename | Tampering | Use `safe_filename()` from `scraper.py`; all `image_path` values are already sanitized in `words.json` |

**Security task required:** `.gitignore` must be updated to include `data/quizlet_session.json` before the first run.

---

## Sources

### Primary (MEDIUM confidence — official documentation)

- [playwright.dev/python/docs/auth](https://playwright.dev/python/docs/auth) — storage_state save/load patterns [CITED]
- [playwright.dev/python/docs/input#upload-files](https://playwright.dev/python/docs/input#upload-files) — expect_file_chooser + set_files [CITED]
- [playwright.dev/python/docs/api/class-filechooser](https://playwright.dev/python/docs/api/class-filechooser) — FileChooser.set_files() API reference [CITED]
- [pypi.org/project/python-dotenv](https://pypi.org/project/python-dotenv/) — version 1.2.2, load_dotenv() usage [CITED]

### Secondary (LOW confidence — web search)

- [help.quizlet.com/hc/en-us/articles/360029977151](https://help.quizlet.com/hc/en-us/articles/360029977151-Creating-sets-by-importing-content) — Quizlet import from text workflow [ASSUMED — access restricted, confirmed via search summaries]
- [help.quizlet.com/hc/en-us/articles/360030154311](https://help.quizlet.com/hc/en-us/articles/360030154311-Adding-your-own-images-to-sets) — Quizlet image upload: JPG/GIF/PNG up to 3MB [ASSUMED — access restricted]

### Project Codebase

- `scraper.py` — `sync_playwright`, `polite_delay()`, `save_words()`, `load_existing_words()`, skip-and-log pattern [VERIFIED: codebase grep]
- `translator.py` — two-pass resume, field-presence checks, incremental save, skip-and-log accumulation [VERIFIED: codebase grep]
- `.gitignore` — `.env` already gitignored; `data/quizlet_session.json` is NOT yet gitignored [VERIFIED: codebase grep]
- `requirements.txt` — `playwright==1.60.0`, `httpx==0.28.1`; `python-dotenv` missing [VERIFIED: codebase grep]
- `data/words.json` — 600 entries, all with `word`, `translation`, `image_path`; no `uploaded_image` field yet [VERIFIED: runtime check]
- `data/images/` — 600 PNG files present [VERIFIED: runtime check]

---

## Metadata

**Confidence breakdown:**
- Standard stack: MEDIUM — playwright and python-dotenv confirmed via PyPI; versions verified via pip show
- Architecture patterns (storage_state, file chooser): MEDIUM — from official Playwright docs
- Quizlet UI selectors: LOW — cannot be inspected without auth; all selectors are [ASSUMED] and must be verified live
- Quizlet import workflow: LOW — help pages returned 403; confirmed via web search summaries only

**Research date:** 2026-06-21
**Valid until:** 2026-07-21 (stable APIs) / 2026-06-28 (Quizlet UI selectors — check before running if >1 week old)
