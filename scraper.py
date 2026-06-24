"""
scraper.py — 4000 Essential English Words scraper.

Dynamically discovers all unit URLs for a given book from its index page and,
in a single pass per unit, scrapes each word's text, image, part-of-speech, and
English definition. Images are downloaded to data/images/book_<N>/, per-word
entries are checkpointed to data/book_<N>.json, and the run finishes by
exporting data/book_<N>.csv.

Translation is intentionally NOT performed here — the CSV ships with an empty
`translation` column (existing translations are preserved) for an external tool
to fill in afterwards.

Features:
  - Multi-book: --book N selects the book (default 1)
  - Single page visit per unit extracts word + image + pos + definition together
  - Full unit loop with per-word resume that backfills incomplete entries and
    re-downloads missing image files
  - 1–2s polite delay between consecutive page loads and image downloads
  - Image downloads retry once on failure with a short backoff
  - Content-type-aware image file extension
  - Skip-and-log failure handling: one bad page/image never aborts the whole run
  - End-of-run console summary listing every failed word with unit + reason

Usage:
    python scraper.py                  # book 1, headless
    python scraper.py --book 2         # book 2
    python scraper.py --book 1 --headed
    HEADED=1 python scraper.py         # env var also enables headed mode

Selectors (confirmed via recon.py):
    Index unit links:  a[href*='unit']
    Word text:         .en-word   (first text node = word)
    Pronunciation/POS: .en-pron   ("[phonetic] POS." — POS extracted via regex)
    Definition:        .en-desc   (English definition)
    Image src:         .wordlist-image img
"""

import argparse
import json
import os
import sys
from pathlib import Path

import httpx

from common import (
    BookPaths,
    UNIT_EXTRACTION_JS,
    browser_page,
    export_csv,
    ext_for_content_type,
    index_url,
    parse_pos,
    polite_delay,
    resolve_url,
    safe_filename,
)

# Number of attempts for a single image download (1 try + retries-1 retries)
IMAGE_DOWNLOAD_ATTEMPTS = 2


# ---------------------------------------------------------------------------
# Scraping
# ---------------------------------------------------------------------------

def discover_unit_urls(page, base_url: str) -> list[str]:
    """
    Load a book's index page and return ALL unit URLs found in the DOM.

    No hardcoded unit slugs — discovery is purely dynamic. Returns absolute URLs.
    """
    page.goto(base_url, wait_until="networkidle", timeout=30_000)
    elements = page.query_selector_all("a[href*='unit']")
    urls: list[str] = []
    seen: set[str] = set()
    for el in elements:
        href = el.get_attribute("href")
        if href:
            full_url = resolve_url(href, base_url)
            if full_url not in seen:
                seen.add(full_url)
                urls.append(full_url)
    return urls


def scrape_unit(page, unit_url: str, base_url: str) -> list[dict]:
    """
    Load a unit page and return per-vocabulary-item dicts:
    {word, image_url, pos, definition}.

    A single page visit reads four parallel DOM element sets (.en-word,
    .wordlist-image img, .en-pron, .en-desc). If their counts differ a warning is
    logged, since misaligned indices would silently pair a word with the wrong
    POS/definition.

    Returns an empty list on page-load failure.
    """
    try:
        page.goto(unit_url, wait_until="domcontentloaded", timeout=30_000)
        page.wait_for_selector(".en-word", timeout=15_000)
    except Exception as exc:
        print(f"  [scrape_unit] Failed to load {unit_url}: {exc}", file=sys.stderr)
        return []

    payload = page.evaluate(UNIT_EXTRACTION_JS)
    counts = payload.get("counts", {})
    items = payload.get("items", [])

    if counts and len(set(counts.values())) > 1:
        print(
            f"  [scrape_unit] WARNING element-count mismatch at {unit_url}: {counts} "
            "— pos/definition may misalign with words.",
            file=sys.stderr,
        )

    entries: list[dict] = []
    for item in items:
        word = (item.get("word") or "").strip()
        image_src = item.get("image_src") or ""
        image_url = resolve_url(image_src, base_url) if image_src else ""
        # Only include entries where both word and image exist.
        if word and image_url:
            entries.append({
                "word": word,
                "image_url": image_url,
                "pos": parse_pos(item.get("pron") or "", word),
                "definition": item.get("definition") or "",
            })
    return entries


def download_image(
    client: httpx.Client,
    image_url: str,
    word: str,
    images_dir: Path,
    attempts: int = IMAGE_DOWNLOAD_ATTEMPTS,
) -> str | None:
    """
    Stream the image at image_url to images_dir/<safe_word>.<ext>.

    The extension follows the response Content-Type (falling back to .png).
    Retries up to `attempts` times with a short backoff. Returns the saved path
    on success, or None on failure.

    Path-traversal safe: filename derives from safe_filename(word) (no separators)
    and the destination is asserted to stay inside images_dir.
    """
    images_dir.mkdir(parents=True, exist_ok=True)
    base = safe_filename(word)
    last_exc: Exception | None = None

    for attempt in range(1, attempts + 1):
        try:
            with client.stream("GET", image_url, timeout=20.0) as response:
                response.raise_for_status()
                ext = ext_for_content_type(response.headers.get("content-type"))
                dest = images_dir / (base + ext)
                # Defense in depth: dest must remain inside images_dir.
                try:
                    dest.resolve().relative_to(images_dir.resolve())
                except ValueError:
                    print(f"  [download_image] Rejected unsafe path for word={word!r}", file=sys.stderr)
                    return None
                with open(dest, "wb") as f:
                    for chunk in response.iter_bytes(chunk_size=8192):
                        f.write(chunk)
            return str(dest)
        except Exception as exc:
            last_exc = exc
            if attempt < attempts:
                polite_delay()  # brief backoff before retrying

    print(
        f"  [download_image] Failed {image_url!r} for word={word!r} "
        f"after {attempts} attempts: {last_exc}",
        file=sys.stderr,
    )
    return None


# ---------------------------------------------------------------------------
# Checkpoint persistence (keyed by word so resume can update in place)
# ---------------------------------------------------------------------------

def save_words(entries_by_word: dict[str, dict], paths: BookPaths) -> None:
    """Write all entries to the book's JSON checkpoint as a JSON array."""
    paths.json_path.parent.mkdir(parents=True, exist_ok=True)
    with open(paths.json_path, "w", encoding="utf-8") as f:
        json.dump(list(entries_by_word.values()), f, ensure_ascii=False, indent=2)


def load_existing_words(paths: BookPaths) -> dict[str, dict]:
    """
    Load the book's JSON checkpoint into a {word: entry} dict.

    Returns {} when no checkpoint exists or it cannot be parsed.
    """
    if not paths.json_path.exists():
        return {}
    try:
        with open(paths.json_path, encoding="utf-8") as f:
            entries = json.load(f)
        return {e["word"]: e for e in entries if "word" in e}
    except (json.JSONDecodeError, OSError) as exc:
        print(f"  [load_existing_words] Could not load {paths.json_path}: {exc} — starting fresh.", file=sys.stderr)
        return {}


def is_complete(entry: dict) -> bool:
    """
    True when an entry is fully scraped and its image is still on disk.

    `definition` may legitimately be empty for a word, so completeness checks for
    the `pos` key and a present `image_path` whose file exists — this is what
    lets resume backfill old/partial checkpoints and re-fetch missing images.
    """
    if "pos" not in entry:
        return False
    image_path = entry.get("image_path")
    return bool(image_path) and Path(image_path).exists()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape a '4000 Essential English Words' book.")
    parser.add_argument("--book", type=int, default=1, help="Book number to scrape (default: 1)")
    parser.add_argument("--headed", action="store_true", help="Show the browser window")
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    headed = args.headed or os.environ.get("HEADED", "0") == "1"
    paths = BookPaths(args.book)
    base_url = index_url(args.book)

    print(f"scraper.py starting — book {args.book} (headless={not headed})")
    print(f"Index: {base_url}")

    # Load checkpoint so already-complete words can be skipped (and incomplete
    # ones backfilled).
    entries_by_word = load_existing_words(paths)
    if entries_by_word:
        complete = sum(1 for e in entries_by_word.values() if is_complete(e))
        print(f"Resuming: {len(entries_by_word)} words in checkpoint ({complete} complete).")

    failures: list[dict] = []

    with browser_page(headed) as page:
        # Step 1: discover all unit URLs dynamically
        print("Discovering unit URLs ...")
        unit_urls = discover_unit_urls(page, base_url)
        print(f"Discovered {len(unit_urls)} unit URLs.")
        if not unit_urls:
            print("ERROR: No unit URLs found. Check selectors via recon.py.", file=sys.stderr)
            sys.exit(1)

        # Step 2: full loop over all discovered units
        with httpx.Client(follow_redirects=True) as client:
            for unit_idx, unit_url in enumerate(unit_urls, start=1):
                print(f"\n[Unit {unit_idx}/{len(unit_urls)}] {unit_url}")

                if unit_idx > 1:
                    polite_delay()

                try:
                    raw_entries = scrape_unit(page, unit_url, base_url)
                except Exception as exc:
                    reason = f"scrape_unit raised: {exc}"
                    print(f"  ERROR: {reason}", file=sys.stderr)
                    failures.append({"word": "(unit)", "unit_url": unit_url, "reason": reason})
                    continue

                if not raw_entries:
                    reason = "scrape_unit returned no entries"
                    failures.append({"word": "(unit)", "unit_url": unit_url, "reason": reason})
                    print("  WARNING: no entries extracted — skipping unit.")
                    continue

                added = 0
                skipped = 0
                for item in raw_entries:
                    word = item["word"]

                    # Per-word resume: skip only fully-complete entries.
                    existing = entries_by_word.get(word)
                    if existing and is_complete(existing):
                        skipped += 1
                        continue

                    polite_delay()  # pace image downloads

                    try:
                        image_path = download_image(client, item["image_url"], word, paths.images_dir)
                    except Exception as exc:
                        reason = f"download_image raised: {exc}"
                        print(f"  ERROR downloading image for {word!r}: {reason}", file=sys.stderr)
                        failures.append({"word": word, "unit_url": unit_url, "reason": reason})
                        continue

                    if image_path is None:
                        reason = "download_image returned None (see stderr above)"
                        failures.append({"word": word, "unit_url": unit_url, "reason": reason})
                        continue

                    # Insert or update the entry in place.
                    entries_by_word[word] = {
                        "word": word,
                        "image_url": item["image_url"],
                        "image_path": image_path,
                        "pos": item.get("pos", "noun"),
                        "definition": item.get("definition", ""),
                    }
                    added += 1

                print(f"  Unit {unit_idx}: +{added} new/updated, {skipped} skipped  (total: {len(entries_by_word)})")

                # Incremental save after each unit — interruption leaves valid JSON.
                save_words(entries_by_word, paths)

    # Export the final CSV for the external translation tool.
    export_csv(list(entries_by_word.values()), paths.csv_path)

    # End-of-run failure summary.
    print("\n" + "=" * 60)
    print("SCRAPE COMPLETE")
    print(f"Total entries in {paths.json_path}: {len(entries_by_word)}")
    if failures:
        print(f"\nFAILURES ({len(failures)} total):")
        for i, f in enumerate(failures, start=1):
            print(f"  {i}. word={f['word']!r}  unit={f['unit_url']}  reason={f['reason']}")
    else:
        print("\n0 failures — all units and images scraped successfully.")
    print("=" * 60)


if __name__ == "__main__":
    main()
