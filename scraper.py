"""
scraper.py — Quizlet 4000 Essential English Words Builder: scraper.

Dynamically discovers all Book 1 unit URLs from the index page and, in a single
pass per unit, scrapes each word's text, image, part-of-speech, and English
definition. Images are downloaded to data/images/, per-word entries are written
to data/words.json, and the run finishes by exporting data/words.csv.

Translation is intentionally NOT performed here — the CSV ships with an empty
`translation` column (existing translations are preserved) for an external tool
to fill in afterwards.

Features:
  - Single page visit per unit extracts word + image + pos + definition together
  - Full 30-unit loop with per-word resume (load existing words.json on startup,
    skip already-scraped words without new network requests)
  - 1–2s polite delay between consecutive page loads and image downloads
  - Skip-and-log failure handling: one bad page/image never aborts the whole run
  - End-of-run console summary listing every failed word with unit + reason
  - CSV export preserves any existing translation column (merge by word)

Usage:
    python scraper.py          # headless (default), scrapes all 30 units
    HEADED=1 python scraper.py # show browser window

Selectors (confirmed via recon.py):
    Index unit links:  a[href*='unit']
    Word text:         .en-word   (first text node = word)
    Pronunciation/POS: .en-pron   ("[phonetic] POS." — POS extracted via regex)
    Definition:        .en-desc   (English definition)
    Image src:         .wordlist-image img
"""

import csv
import json
import os
import random
import re
import sys
import time
from pathlib import Path
from typing import Optional

import httpx
from playwright.sync_api import Page, sync_playwright

INDEX_URL = "https://www.essentialenglish.review/apps/4000-essential-english-words-1/"
SITE_ROOT = "https://www.essentialenglish.review"

DATA_DIR = Path("data")
IMAGES_DIR = DATA_DIR / "images"
WORDS_JSON = DATA_DIR / "words.json"
WORDS_CSV = DATA_DIR / "words.csv"

# Part-of-speech abbreviation mapping (site → normalized pos field)
POS_MAP: dict[str, str] = {
    "v": "verb",
    "n": "noun",
    "adj": "adj",
    "adv": "adv",
}

# Extract the POS abbreviation from .en-pron text: "[phonetic] POS."
# e.g. "[əˈfreid] adj." → pos_abbr = "adj"
_PRON_POS_RE = re.compile(r"\]\s*(?P<pos_abbr>\w+)\.")


# ---------------------------------------------------------------------------
# URL helpers
# ---------------------------------------------------------------------------

def resolve_url(href: str) -> str:
    """Resolve a relative or absolute href to a full URL."""
    if href.startswith("http"):
        return href
    if href.startswith("/"):
        return SITE_ROOT + href
    return INDEX_URL.rstrip("/") + "/" + href.lstrip("/")


def safe_filename(word: str) -> str:
    """
    Convert a word into a safe filename component.

    Strips path separators, leading dots, and any characters outside
    alphanumerics, hyphens, and underscores.  Threat T-01-01 mitigation:
    prevents path traversal via crafted word text.
    """
    # Remove path separators and null bytes first
    sanitized = word.replace("/", "").replace("\\", "").replace("\x00", "")
    # Strip leading dots (prevents hidden files / relative traversal)
    sanitized = sanitized.lstrip(".")
    # Keep only safe characters
    sanitized = re.sub(r"[^\w\-]", "_", sanitized, flags=re.ASCII)
    # Collapse multiple underscores and strip surrounding underscores
    sanitized = re.sub(r"_+", "_", sanitized).strip("_")
    return sanitized or "word"


# ---------------------------------------------------------------------------
# Polite delay helper (D-11, SCRP-05)
# ---------------------------------------------------------------------------

def polite_delay() -> None:
    """
    Sleep 1.0–2.0 seconds between consecutive page loads or image downloads.

    Prevents hammering the server and satisfies the 1–2s pacing requirement
    (SCRP-05, D-11, T-01-02 mitigation).
    """
    delay = random.uniform(1.0, 2.0)
    time.sleep(delay)


# ---------------------------------------------------------------------------
# Core scraping functions
# ---------------------------------------------------------------------------

def discover_unit_urls(page: Page) -> list[str]:
    """
    Load the Book 1 index page and return ALL unit URLs found in the DOM.

    No hardcoded unit slugs — discovery is purely dynamic (SCRP-01, D-12).
    Returns a list of absolute URLs.
    """
    page.goto(INDEX_URL, wait_until="networkidle", timeout=30_000)
    elements = page.query_selector_all("a[href*='unit']")
    urls: list[str] = []
    seen: set[str] = set()
    for el in elements:
        href = el.get_attribute("href")
        if href:
            full_url = resolve_url(href)
            if full_url not in seen:
                seen.add(full_url)
                urls.append(full_url)
    return urls


def _parse_pos(pron_text: str, word: str) -> str:
    """Extract the normalized POS from a .en-pron string, falling back to noun."""
    m = _PRON_POS_RE.search(pron_text)
    if not m:
        print(
            f"  [scrape_unit] No POS in pron text for word={word!r}: {pron_text!r}",
            file=sys.stderr,
        )
        return "noun"  # fallback — D-05
    pos_abbr = m.group("pos_abbr").strip()
    return POS_MAP.get(pos_abbr, "noun")  # fallback to 'noun' for unknown POS


def scrape_unit(page: Page, unit_url: str) -> list[dict]:
    """
    Load a unit page and return per-vocabulary-item dicts:
    {word, image_url, pos, definition}.

    A single page visit reads four parallel DOM element sets:
      - .en-word            — word text (first text node, before phonetic span)
      - .wordlist-image img — image src (1:1 parallel with .en-word)
      - .en-pron            — "[phonetic] POS." (POS extracted via regex)
      - .en-desc            — English definition

    Returns an empty list on failure.
    """
    try:
        page.goto(unit_url, wait_until="domcontentloaded", timeout=30_000)
        # Wait for at least one word element to appear (JS-rendered SPA)
        page.wait_for_selector(".en-word", timeout=15_000)
    except Exception as exc:
        print(f"  [scrape_unit] Failed to load {unit_url}: {exc}", file=sys.stderr)
        return []

    # Read word text, image src, pronunciation, and definition in parallel.
    # First text node of .en-word gives the bare word (strips phonetic span).
    data = page.evaluate("""() => {
        const words = document.querySelectorAll('.en-word');
        const imgs  = document.querySelectorAll('.wordlist-image img');
        const prons = document.querySelectorAll('.en-pron');
        const descs = document.querySelectorAll('.en-desc');
        const count = words.length;
        const results = [];
        for (let i = 0; i < count; i++) {
            const textNodes = Array.from(words[i].childNodes).filter(n => n.nodeType === 3);
            const wordText = textNodes.length > 0
                ? textNodes[0].textContent.trim()
                : words[i].textContent.split('[')[0].trim();
            const img = imgs[i];
            const src = img ? (img.getAttribute('src') || img.getAttribute('data-src') || '') : '';
            results.push({
                word: wordText,
                image_src: src,
                pron: prons[i] ? prons[i].innerText.trim() : '',
                definition: descs[i] ? descs[i].innerText.trim() : '',
            });
        }
        return results;
    }""")

    entries: list[dict] = []
    for item in data:
        word = (item.get("word") or "").strip()
        image_src = item.get("image_src") or ""
        image_url = resolve_url(image_src) if image_src else ""
        # Only include entries where both word and image exist (parity with
        # the original scraper behaviour).
        if word and image_url:
            entries.append({
                "word": word,
                "image_url": image_url,
                "pos": _parse_pos(item.get("pron") or "", word),
                "definition": item.get("definition") or "",
            })

    return entries


def download_image(client: httpx.Client, image_url: str, word: str) -> Optional[str]:
    """
    Stream the image at image_url to data/images/<safe_word>.png.

    Returns the relative image_path string on success, or None on failure.

    Threat T-01-01 mitigation: filename is derived from safe_filename(word),
    which strips path separators and restricts to safe characters.  The output
    path is constructed under IMAGES_DIR, never outside it.
    """
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    filename = safe_filename(word) + ".png"
    dest = IMAGES_DIR / filename
    # Prevent path traversal: dest must remain inside IMAGES_DIR
    try:
        dest.resolve().relative_to(IMAGES_DIR.resolve())
    except ValueError:
        print(f"  [download_image] Rejected unsafe path for word={word!r}", file=sys.stderr)
        return None

    try:
        with client.stream("GET", image_url, timeout=20.0) as response:
            response.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in response.iter_bytes(chunk_size=8192):
                    f.write(chunk)
        return str(dest)
    except Exception as exc:
        print(f"  [download_image] Failed {image_url!r} for word={word!r}: {exc}", file=sys.stderr)
        return None


def save_words(entries: list[dict]) -> None:
    """
    Write the full entries list to data/words.json as a JSON array.

    Creates data/ and data/images/ if missing (SCRP-04, D-09).
    Overwrites the file each time — called after every unit so an interruption
    leaves a valid partial JSON array.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    with open(WORDS_JSON, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


def load_existing_words() -> tuple[list[dict], set[str]]:
    """
    Load existing data/words.json if present and build a set of scraped word keys.

    Returns (entries, scraped_keys) where scraped_keys is a set of word text
    strings already in the checkpoint (D-03, D-04).  Returns ([], set()) when
    no checkpoint exists yet.
    """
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


# ---------------------------------------------------------------------------
# CSV export (no translation — left for an external tool)
# ---------------------------------------------------------------------------

def load_existing_translations() -> dict[str, str]:
    """
    Read any existing data/words.csv and return a {word: translation} map.

    Lets export_csv preserve translations already produced by an external tool
    so re-running the scraper never clobbers them. Returns {} when no CSV exists.
    """
    if not WORDS_CSV.exists():
        return {}
    out: dict[str, str] = {}
    try:
        with open(WORDS_CSV, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                word = (row.get("word") or "").strip()
                translation = (row.get("translation") or "").strip()
                if word and translation:
                    out[word] = translation
    except OSError as exc:
        print(f"  [load_existing_translations] Could not read {WORDS_CSV}: {exc}", file=sys.stderr)
    return out


def export_csv(entries: list[dict]) -> None:
    """
    Write data/words.csv with columns: word, translation, image_path, pos, definition.

    The `translation` column is NOT populated here — it is reserved for an
    external translation tool. Any translation already present in the existing
    CSV is preserved (merged by word); otherwise the column is left empty.

    csv.DictWriter handles all quoting automatically — no raw string interpolation
    into CSV output (T-02-04 mitigation, OUTP-01).
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    existing = load_existing_translations()
    fieldnames = ["word", "translation", "image_path", "pos", "definition"]
    with open(WORDS_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for entry in entries:
            word = entry.get("word", "")
            writer.writerow({
                "word": word,
                "translation": existing.get(word, ""),
                "image_path": entry.get("image_path", ""),
                "pos": entry.get("pos", ""),
                "definition": entry.get("definition", ""),
            })
    print(f"Exported {len(entries)} rows to {WORDS_CSV}")


# ---------------------------------------------------------------------------
# Main: Full 30-unit loop with per-word resume, polite delays, error handling
# ---------------------------------------------------------------------------

def main() -> None:
    headed = os.environ.get("HEADED", "0") == "1"
    print(f"scraper.py starting (headless={not headed})")

    # Load existing checkpoint so already-scraped words can be skipped (D-03, D-04)
    all_entries, scraped_keys = load_existing_words()
    if scraped_keys:
        print(f"Resuming: {len(scraped_keys)} words already scraped — will skip them.")

    # In-memory failures list: {word, unit_url, reason} (D-05, D-06)
    failures: list[dict] = []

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

        # Step 1: Discover all unit URLs dynamically (SCRP-01, D-12)
        print(f"Discovering unit URLs from {INDEX_URL} ...")
        unit_urls = discover_unit_urls(page)
        print(f"Discovered {len(unit_urls)} unit URLs.")
        if not unit_urls:
            print("ERROR: No unit URLs found. Check selectors via recon.py.", file=sys.stderr)
            browser.close()
            sys.exit(1)

        # Step 2: Full loop over all discovered units
        with httpx.Client(follow_redirects=True) as client:
            for unit_idx, unit_url in enumerate(unit_urls, start=1):
                print(f"\n[Unit {unit_idx}/{len(unit_urls)}] {unit_url}")

                # Polite delay between page loads (skip before the first unit;
                # the index page was the previous load so we still delay here
                # to respect pacing from the very first unit onwards)
                if unit_idx > 1:
                    polite_delay()

                # Scrape the unit — failure returns [] and is handled below
                try:
                    raw_entries = scrape_unit(page, unit_url)
                except Exception as exc:
                    reason = f"scrape_unit raised: {exc}"
                    print(f"  ERROR: {reason}", file=sys.stderr)
                    failures.append({"word": "(unit)", "unit_url": unit_url, "reason": reason})
                    continue

                if not raw_entries:
                    reason = "scrape_unit returned no entries"
                    failures.append({"word": "(unit)", "unit_url": unit_url, "reason": reason})
                    print(f"  WARNING: no entries extracted — skipping unit.")
                    continue

                added = 0
                skipped = 0
                for item in raw_entries:
                    word = item["word"]
                    image_url = item["image_url"]

                    # Per-word resume: skip words already in the checkpoint (D-03, D-04)
                    if word in scraped_keys:
                        skipped += 1
                        continue

                    # Polite delay between image downloads
                    polite_delay()

                    # Download image — failure is skip-and-log (D-05)
                    try:
                        image_path = download_image(client, image_url, word)
                    except Exception as exc:
                        reason = f"download_image raised: {exc}"
                        print(f"  ERROR downloading image for {word!r}: {reason}", file=sys.stderr)
                        failures.append({"word": word, "unit_url": unit_url, "reason": reason})
                        continue

                    if image_path is None:
                        reason = "download_image returned None (see stderr above)"
                        failures.append({"word": word, "unit_url": unit_url, "reason": reason})
                        continue

                    # Entry is complete — add to accumulated list
                    all_entries.append({
                        "word": word,
                        "image_url": image_url,
                        "image_path": image_path,
                        "pos": item.get("pos", "noun"),
                        "definition": item.get("definition", ""),
                    })
                    scraped_keys.add(word)
                    added += 1

                print(f"  Unit {unit_idx}: +{added} new, {skipped} skipped  (total so far: {len(all_entries)})")

                # Incremental save after each unit — interruption leaves a valid partial JSON (SCRP-04)
                save_words(all_entries)

        browser.close()

    # Export the final CSV for the external translation tool
    export_csv(all_entries)

    # End-of-run failure summary (D-06)
    print("\n" + "=" * 60)
    print("SCRAPE COMPLETE")
    print(f"Total entries in data/words.json: {len(all_entries)}")
    if failures:
        print(f"\nFAILURES ({len(failures)} total):")
        for i, f in enumerate(failures, start=1):
            print(f"  {i}. word={f['word']!r}  unit={f['unit_url']}  reason={f['reason']}")
    else:
        print("\n0 failures — all units and images scraped successfully.")
    print("=" * 60)


if __name__ == "__main__":
    main()
