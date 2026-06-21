# Phase 3: Quizlet Uploader — Pattern Map

**Mapped:** 2026-06-21
**Files analyzed:** 2 (uploader.py new, requirements.txt modified)
**Analogs found:** 2 / 2

---

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `uploader.py` | script/automation | request-response + file-I/O | `scraper.py` + `translator.py` | role-match (both are single-script Playwright automations with two-pass resume) |
| `requirements.txt` | config | — | `requirements.txt` (existing) | exact |
| `.gitignore` | config | — | `.gitignore` (existing) | exact |

---

## Pattern Assignments

### `uploader.py` (script, request-response + file-I/O)

**Primary analog:** `scraper.py`
**Secondary analog:** `translator.py`

---

**Imports pattern** (`scraper.py` lines 26–35, `translator.py` lines 27–37):

```python
import json
import os
import random
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright
from dotenv import load_dotenv
```

Note: `translator.py` does not use `httpx` — Phase 3 similarly has no HTTP downloads. Add `from dotenv import load_dotenv` (new for Phase 3).

---

**Constants block** (`scraper.py` lines 37–43):

```python
DATA_DIR = Path("data")
IMAGES_DIR = DATA_DIR / "images"
WORDS_JSON = DATA_DIR / "words.json"
```

Phase 3 additions (new constants, copy pattern from above):

```python
SESSION_FILE = DATA_DIR / "quizlet_session.json"
SET_NAME = "4000 Essential English Words — Book 1"  # em dash U+2014, not hyphen
```

---

**Credentials loading** (new for Phase 3 — no analog in codebase, use RESEARCH.md pattern):

```python
load_dotenv()
QUIZLET_EMAIL = os.getenv("QUIZLET_EMAIL")
QUIZLET_PASSWORD = os.getenv("QUIZLET_PASSWORD")
if not QUIZLET_EMAIL or not QUIZLET_PASSWORD:
    print("ERROR: QUIZLET_EMAIL and QUIZLET_PASSWORD must be set in .env", file=sys.stderr)
    sys.exit(1)
```

---

**Playwright launch + headed env var** (`scraper.py` lines 236–237, 247–256):

```python
headed = os.environ.get("HEADED", "0") == "1"

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=not headed)
    context = browser.new_context(
        user_agent=(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    )
    page = context.new_page()
```

Phase 3 variation: session persistence changes how `context` is created. The `browser.new_context()` call is replaced by `browser.new_context(storage_state=str(SESSION_FILE))` when the session file exists. The `user_agent` kwarg is carried over only for the fresh-login path.

---

**load_existing_words() / save_words()** (`scraper.py` lines 197–228, identical copy in `translator.py` lines 91–123):

```python
def save_words(entries: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(WORDS_JSON, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


def load_existing_words() -> tuple[list[dict], set[str]]:
    if not WORDS_JSON.exists():
        return [], set()
    try:
        with open(WORDS_JSON, encoding="utf-8") as f:
            entries = json.load(f)
        scraped_keys = {e["word"] for e in entries if "word" in e}
        return entries, scraped_keys
    except (json.JSONDecodeError, OSError) as exc:
        print(f"  [load_existing_words] Could not load {WORDS_JSON}: {exc} — starting fresh.", file=sys.stderr)
        return [], set()
```

**Copy directly** — do not duplicate the logic. Import from `scraper.py` or reproduce verbatim. The comment in CONTEXT.md says "import or copy directly".

---

**polite_delay()** (`scraper.py` lines 81–89, identical copy in `translator.py` lines 77–84):

```python
def polite_delay() -> None:
    delay = random.uniform(1.0, 2.0)
    time.sleep(delay)
```

Use between Quizlet page navigations (login → sets page → editor → per-card navigation).

---

**Field-presence resume pattern** (`translator.py` lines 542–545 and 586–589):

```python
# Skip if already processed — field-presence signals completion
if "pos" in entry:
    skipped += 1
    continue
```

Phase 3 adaptation — check `uploaded_image` field:

```python
if entry.get("uploaded_image"):
    continue
```

---

**Skip-and-log failure accumulation** (`translator.py` lines 496, 573–605, 617–628):

```python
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

---

**End-of-run summary** (`scraper.py` lines 337–347, `translator.py` lines 618–629):

```python
print("\n" + "=" * 60)
print("UPLOAD COMPLETE")
print(f"Total entries in data/words.json: {len(all_entries)}")
if image_failures:
    print(f"\nFAILURES ({len(image_failures)} total):")
    for i, f in enumerate(image_failures, start=1):
        print(f"  {i}. word={f['word']!r}  reason={f['reason']}")
else:
    print("\n0 failures — all images uploaded successfully.")
print("=" * 60)
```

---

**main() startup guard** (`scraper.py` lines 235, 350–351):

```python
def main() -> None:
    ...

if __name__ == "__main__":
    main()
```

---

**Two-pass structure** (`translator.py` lines 472–629):

`translator.py` is the closest structural analog for Phase 3's two-pass design (Pass 1 = import, Pass 2 = image upload). The pattern is:

```python
def main() -> None:
    # 1. Load data
    all_entries, _ = load_existing_words()

    # 2. Check resume state
    already_done = sum(1 for e in all_entries if "uploaded_image" in e)
    needs_upload = len(all_entries) - already_done

    # 3. Pass 1 (atomic — skip if set already exists)
    # ... existing set detection or import pass ...

    # 4. Pass 2 (per-card image upload with resume)
    # ... for entry in all_entries: if not uploaded_image: upload ...

    # 5. End-of-run summary
```

---

### `requirements.txt` (config)

**Analog:** existing `requirements.txt`

Add one line following the existing format (library==version):

```
python-dotenv==1.2.2
```

---

### `.gitignore` (config)

**Analog:** existing `.gitignore`

Add one line:

```
data/quizlet_session.json
```

Must be done before first run to prevent auth cookies from being committed (Pitfall 5 in RESEARCH.md).

---

## Shared Patterns

### Playwright Session Management
**Source:** RESEARCH.md Pattern 1 (no codebase analog — new for Phase 3)
**Apply to:** `uploader.py` — session load/save functions

```python
SESSION_FILE = Path("data/quizlet_session.json")
QUIZLET_HOME = "https://quizlet.com/latest"

def load_or_create_session(browser, email: str, password: str):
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

### File Chooser Upload
**Source:** RESEARCH.md Pattern 2 (no codebase analog — new for Phase 3)
**Apply to:** `uploader.py` — image upload pass, per-card

```python
def upload_image_to_card(page, image_path: Path) -> bool:
    try:
        with page.expect_file_chooser(timeout=10_000) as fc_info:
            page.click('[aria-label="Add image"]')  # selector TBD — verify live
        fc_info.value.set_files(str(image_path.resolve()))
        return True
    except Exception as exc:
        print(f"  [upload_image] File chooser failed: {exc}", file=sys.stderr)
        return False
```

### Incremental Save After Each Operation
**Source:** `translator.py` line 598 and `scraper.py` line 333
**Apply to:** `uploader.py` — after each successful image upload

```python
entry["uploaded_image"] = True
save_words(all_entries)   # checkpoint immediately
```

### Error Printing to stderr
**Source:** `scraper.py` lines 132, 184, 193 and throughout `translator.py`
**Apply to:** All failure branches in `uploader.py`

```python
print(f"  [function_name] Error message for {word!r}: {exc}", file=sys.stderr)
```

---

## No Analog Found

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| Session persistence (`load_or_create_session`) | utility | request-response | No authenticated browser session pattern exists in project yet — use RESEARCH.md Pattern 1 |
| Quizlet login automation (`login()`) | utility | request-response | No login automation in project — selectors must be discovered live with `HEADED=1` |
| Existing set detection | utility | request-response | No Quizlet navigation pattern exists — selectors must be discovered live |
| Import pass (bulk text paste) | utility | request-response | No Quizlet create-set pattern exists — selectors must be discovered live |

---

## Metadata

**Analog search scope:** `/Users/hoile/Developer/quizlet/` root (scraper.py, translator.py)
**Files scanned:** 2 analog files (scraper.py 352 lines, translator.py 634 lines)
**Pattern extraction date:** 2026-06-21
