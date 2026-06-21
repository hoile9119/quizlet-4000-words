"""
scraper.py — Quizlet 4000 Essential English Words Builder: Phase 1 scraper.

Dynamically discovers all Book 1 unit URLs from the index page, scrapes
English words and image URLs, downloads images to data/images/, and writes
per-word entries to data/words.json.

Usage:
    python scraper.py          # headless (default), scrapes first unit only
    HEADED=1 python scraper.py # show browser window

Selectors (confirmed via recon.py):
    Index unit links:  a[href*='unit']
    Word text:         .en-word  (first text node = word)
    Image src:         .wordlist-image img
"""

import json
import os
import re
import sys
from pathlib import Path
from typing import Optional

import httpx
from playwright.sync_api import Page, sync_playwright

INDEX_URL = "https://www.essentialenglish.review/apps/4000-essential-english-words-1/"
SITE_ROOT = "https://www.essentialenglish.review"

DATA_DIR = Path("data")
IMAGES_DIR = DATA_DIR / "images"
WORDS_JSON = DATA_DIR / "words.json"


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
# Core scraping functions (reusable by Plan 02's full-loop extension)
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


def scrape_unit(page: Page, unit_url: str) -> list[dict]:
    """
    Load a unit page and return per-vocabulary-item dicts: {word, image_url}.

    Uses confirmed selectors:
      - .en-word        — word text (first text node, before phonetic span)
      - .wordlist-image img — image src (1:1 parallel with .en-word)

    Returns an empty list on failure.
    """
    try:
        page.goto(unit_url, wait_until="domcontentloaded", timeout=30_000)
        # Wait for at least one word element to appear (JS-rendered SPA)
        page.wait_for_selector(".en-word", timeout=15_000)
    except Exception as exc:
        print(f"  [scrape_unit] Failed to load {unit_url}: {exc}", file=sys.stderr)
        return []

    # Extract word texts — first text node only (strips phonetic span content)
    word_texts: list[str] = page.evaluate("""() => {
        const els = document.querySelectorAll('.en-word');
        return Array.from(els).map(el => {
            const textNodes = Array.from(el.childNodes).filter(n => n.nodeType === 3);
            return textNodes.length > 0
                ? textNodes[0].textContent.trim()
                : el.textContent.split('[')[0].trim();
        });
    }""")

    # Extract image srcs — resolve relative paths to absolute URLs
    img_elements = page.query_selector_all(".wordlist-image img")
    image_srcs: list[str] = []
    for img in img_elements:
        src = img.get_attribute("src") or img.get_attribute("data-src") or ""
        if src:
            src = resolve_url(src)
        image_srcs.append(src)

    # Pair words with images — only include entries where both exist
    entries: list[dict] = []
    for word, image_url in zip(word_texts, image_srcs):
        word = word.strip()
        if word and image_url:
            entries.append({"word": word, "image_url": image_url})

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
    Overwrites the file each time — Plan 02 calls this after every unit
    so an interruption leaves a valid partial JSON array.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    with open(WORDS_JSON, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# Main: Walking Skeleton (first unit only — Plan 02 extends to all 30)
# ---------------------------------------------------------------------------

def main() -> None:
    headed = os.environ.get("HEADED", "0") == "1"
    print(f"scraper.py starting (headless={not headed})")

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

        # Step 1: Discover all unit URLs dynamically
        print(f"Discovering unit URLs from {INDEX_URL} ...")
        unit_urls = discover_unit_urls(page)
        print(f"Discovered {len(unit_urls)} unit URLs.")
        if not unit_urls:
            print("ERROR: No unit URLs found. Check selectors via recon.py.", file=sys.stderr)
            browser.close()
            sys.exit(1)

        # Step 2: Scrape ONLY the first unit (Plan 02 adds the full loop)
        first_unit = unit_urls[0]
        print(f"Scraping first unit: {first_unit}")
        raw_entries = scrape_unit(page, first_unit)
        print(f"  Extracted {len(raw_entries)} word/image pairs.")

        browser.close()

    if not raw_entries:
        print("ERROR: No entries extracted from first unit.", file=sys.stderr)
        sys.exit(1)

    # Step 3: Download images and build final entries with image_path
    print("Downloading images via httpx ...")
    final_entries: list[dict] = []
    with httpx.Client(follow_redirects=True) as client:
        for item in raw_entries:
            word = item["word"]
            image_url = item["image_url"]
            image_path = download_image(client, image_url, word)
            if image_path:
                final_entries.append({
                    "word": word,
                    "image_url": image_url,
                    "image_path": image_path,
                })
            else:
                print(f"  [main] Image download failed for word={word!r} — entry omitted.")

    # Step 4: Persist to data/words.json
    save_words(final_entries)
    print(f"Saved {len(final_entries)} entries to {WORDS_JSON}.")
    print("scraper.py complete.")


if __name__ == "__main__":
    main()
