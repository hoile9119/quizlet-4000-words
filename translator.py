"""
translator.py — Quizlet 4000 Essential English Words Builder: Phase 2 enrichment.

Two-pass enrichment of data/words.json followed by CSV export:

  Pass 1 (Site Enrichment): Re-visits all 30 unit pages via Playwright to parse
  pos and definition from the .en-word element text. Skips words that already
  have a pos field (per D-06, per-word resume).

  Pass 2 (Dictionary Lookup): Loads data/kaikki.org-dictionary-TiếngAnh.jsonl
  once into memory, then looks up each word's Vietnamese translation by matching
  pos. Hardcodes 'single' → 'đơn lẻ' (per D-02). Skips words that already have
  a translation field (per D-11). No network calls in this pass.

  CSV Export: Writes data/words.csv once at the end with columns: word,
  translation, image_path, pos, definition (per D-14, OUTP-01).

Usage:
    python translator.py          # headless (default), enriches all 30 units
    HEADED=1 python translator.py # show browser window

Selectors:
    Index unit links:  a[href*='unit']
    Word + meta text:  .en-word  (full innerText: word [phonetic] POS. definition)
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

from playwright.sync_api import Page, sync_playwright

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

INDEX_URL = "https://www.essentialenglish.review/apps/4000-essential-english-words-1/"
SITE_ROOT = "https://www.essentialenglish.review"

DATA_DIR = Path("data")
WORDS_JSON = Path("data/words.json")
DICT_JSONL = Path("data/kaikki.org-dictionary-TiếngAnh.jsonl")
WORDS_CSV = Path("data/words.csv")

# Part-of-speech abbreviation mapping (site → dictionary pos field) — D-05
POS_MAP: dict[str, str] = {
    "v": "verb",
    "n": "noun",
    "adj": "adj",
    "adv": "adv",
}


# ---------------------------------------------------------------------------
# URL helpers (reproduced from scraper.py)
# ---------------------------------------------------------------------------

def resolve_url(href: str) -> str:
    """Resolve a relative or absolute href to a full URL."""
    if href.startswith("http"):
        return href
    if href.startswith("/"):
        return SITE_ROOT + href
    return INDEX_URL.rstrip("/") + "/" + href.lstrip("/")


# ---------------------------------------------------------------------------
# Polite delay helper (reproduced from scraper.py — D-07, TRAN-03)
# ---------------------------------------------------------------------------

def polite_delay() -> None:
    """
    Sleep 1.0–2.0 seconds between consecutive page loads.

    Prevents hammering the server (D-07, TRAN-03).
    """
    delay = random.uniform(1.0, 2.0)
    time.sleep(delay)


# ---------------------------------------------------------------------------
# Persistence helpers (reproduced from scraper.py)
# ---------------------------------------------------------------------------

def save_words(entries: list[dict]) -> None:
    """
    Write the full entries list to data/words.json as a JSON array.

    Creates data/ if missing. Overwrites the file each time — called after
    every unit enrichment and after every dictionary lookup so an interruption
    leaves a valid partial JSON array (D-13).
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(WORDS_JSON, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


def load_existing_words() -> tuple[list[dict], set[str]]:
    """
    Load existing data/words.json if present and build a set of scraped word keys.

    Returns (entries, scraped_keys) where scraped_keys is a set of word text
    strings. Returns ([], set()) when no checkpoint exists yet.
    """
    if not WORDS_JSON.exists():
        return [], set()
    try:
        with open(WORDS_JSON, encoding="utf-8") as f:
            entries = json.load(f)
        scraped_keys = {e["word"] for e in entries if "word" in e}
        return entries, scraped_keys
    except (json.JSONDecodeError, OSError) as exc:
        print(
            f"  [load_existing_words] Could not load {WORDS_JSON}: {exc} — starting fresh.",
            file=sys.stderr,
        )
        return [], set()


# ---------------------------------------------------------------------------
# Unit URL discovery (reproduced from scraper.py)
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


# ---------------------------------------------------------------------------
# Site enrichment pass: scrape pos and definition from each unit page
# ---------------------------------------------------------------------------

# Regex to extract POS abbreviation from .en-pron text: "[phonetic] POS."
# e.g. "[əˈfreid] adj." → pos_abbr = "adj"
_PRON_POS_RE = re.compile(r"\]\s*(?P<pos_abbr>\w+)\.")


def scrape_unit_meta(page: Page, unit_url: str) -> list[dict]:
    """
    Load a unit page and return per-vocabulary-item dicts: {word, pos, definition}.

    The site structure has three parallel element sets per word (D-04):
      - .en-word first text node  → word text
      - .en-pron innerText        → "[phonetic] POS." (POS extracted via regex)
      - .en-desc innerText        → English definition

    Returns an empty list on page-load failure (same pattern as scraper.py
    scrape_unit()).

    Note: The plan spec assumed definitions were embedded in .en-word innerText,
    but the actual site puts definitions in a separate .en-desc element. This
    function reads from the correct parallel elements.  (Rule 1 auto-fix)
    """
    try:
        page.goto(unit_url, wait_until="domcontentloaded", timeout=30_000)
        page.wait_for_selector(".en-word", timeout=15_000)
    except Exception as exc:
        print(f"  [scrape_unit_meta] Failed to load {unit_url}: {exc}", file=sys.stderr)
        return []

    # Collect word text, pron text, and definition text in parallel
    data = page.evaluate("""() => {
        const words = document.querySelectorAll('.en-word');
        const prons  = document.querySelectorAll('.en-pron');
        const descs  = document.querySelectorAll('.en-desc');
        const count = Math.min(words.length, prons.length, descs.length);
        const results = [];
        for (let i = 0; i < count; i++) {
            // First text node of .en-word gives the bare word
            const textNodes = Array.from(words[i].childNodes).filter(n => n.nodeType === 3);
            const wordText = textNodes.length > 0
                ? textNodes[0].textContent.trim()
                : words[i].textContent.split('[')[0].trim();
            results.push({
                word: wordText,
                pron: prons[i].innerText.trim(),
                definition: descs[i].innerText.trim()
            });
        }
        return results;
    }""")

    results: list[dict] = []
    for item in data:
        word = item["word"]
        pron_text = item["pron"]
        definition = item["definition"]

        m = _PRON_POS_RE.search(pron_text)
        if not m:
            print(
                f"  [scrape_unit_meta] No POS in pron text for word={word!r}: {pron_text!r}",
                file=sys.stderr,
            )
            pos = "noun"  # fallback — D-05
        else:
            pos_abbr = m.group("pos_abbr").strip()
            pos = POS_MAP.get(pos_abbr, "noun")  # fallback to 'noun' for unknown POS — D-05

        results.append({"word": word, "pos": pos, "definition": definition})

    return results


# ---------------------------------------------------------------------------
# Dictionary lookup pass: offline Vietnamese translation
# ---------------------------------------------------------------------------

def load_dictionary() -> dict[str, list[dict]]:
    """
    Read data/kaikki.org-dictionary-TiếngAnh.jsonl once into memory.

    Builds dict[str, list[dict]] keyed by lowercase word. Each value is a list
    of {pos: str, glosses: list[str]} dicts extracted from the raw entry.

    Malformed JSON lines are logged and skipped (T-02-03 mitigation).

    Returns the completed index.
    """
    if not DICT_JSONL.exists():
        print(f"ERROR: Dictionary file not found: {DICT_JSONL}", file=sys.stderr)
        return {}

    index: dict[str, list[dict]] = {}
    line_count = 0
    error_count = 0

    with open(DICT_JSONL, encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError as exc:
                print(
                    f"  [load_dictionary] Malformed JSON at line {line_num}: {exc}",
                    file=sys.stderr,
                )
                error_count += 1
                continue

            word = entry.get("word", "")
            if not word:
                continue

            pos = entry.get("pos", "")
            glosses: list[str] = []
            for sense in entry.get("senses", []):
                glosses.extend(sense.get("glosses", []))

            key = word.lower()
            if key not in index:
                index[key] = []
            index[key].append({"pos": pos, "glosses": glosses})
            line_count += 1

    print(f"Loaded {line_count} dictionary entries ({error_count} malformed lines skipped).")
    return index


def lookup_translation(word: str, pos: str, dict_index: dict) -> Optional[str]:
    """
    Look up the Vietnamese translation for a word using the pre-built dictionary index.

    Strategy (D-08, D-09):
      1. Hardcode: 'single' → 'đơn lẻ' (D-02)
      2. Filter dictionary entries by matching pos. If none match, use all entries.
      3. Pick the first gloss that contains no parenthetical ('(' character).
         If all glosses contain '(', use the first gloss of the first candidate.
      4. Clean: take text before first ';', strip trailing '.'/','', strip whitespace.

    Returns the cleaned gloss string, or None if word not found in dictionary.
    """
    # D-02: hardcode missing word
    if word.lower() == "single":
        return "đơn lẻ"

    candidates = dict_index.get(word.lower(), [])
    if not candidates:
        return None

    # Filter by pos match; fall back to all entries if no pos match
    pos_matched = [c for c in candidates if c["pos"] == pos]
    pool = pos_matched if pos_matched else candidates

    # Select best gloss: prefer one without parenthetical qualifier
    selected_gloss: Optional[str] = None
    for entry in pool:
        for gloss in entry["glosses"]:
            if "(" not in gloss:
                selected_gloss = gloss
                break
        if selected_gloss is not None:
            break

    # Fallback: use first gloss of first candidate
    if selected_gloss is None:
        for entry in pool:
            if entry["glosses"]:
                selected_gloss = entry["glosses"][0]
                break

    if selected_gloss is None:
        return None

    # Clean: take before first ';', strip trailing '.' and ',', strip whitespace — D-09
    cleaned = selected_gloss.split(";")[0]
    cleaned = cleaned.rstrip(".,").strip()
    return cleaned if cleaned else None


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------

def export_csv(entries: list[dict]) -> None:
    """
    Write data/words.csv with columns: word, translation, image_path, pos, definition.

    csv.DictWriter handles all quoting automatically — no raw string interpolation
    into CSV output (T-02-04 mitigation, D-14, OUTP-01).
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fieldnames = ["word", "translation", "image_path", "pos", "definition"]
    with open(WORDS_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for entry in entries:
            writer.writerow({
                "word": entry.get("word", ""),
                "translation": entry.get("translation", ""),
                "image_path": entry.get("image_path", ""),
                "pos": entry.get("pos", ""),
                "definition": entry.get("definition", ""),
            })
    print(f"Exported {len(entries)} rows to {WORDS_CSV}")


# ---------------------------------------------------------------------------
# Main: two-pass enrichment + CSV export
# ---------------------------------------------------------------------------

def main() -> None:
    headed = os.environ.get("HEADED", "0") == "1"
    print(f"translator.py starting (headless={not headed})")

    # Load existing checkpoint
    all_entries, _scraped_keys = load_existing_words()
    if not all_entries:
        print("ERROR: data/words.json is empty or missing. Run scraper.py first.", file=sys.stderr)
        sys.exit(1)

    print(f"Loaded {len(all_entries)} entries from {WORDS_JSON}.")

    # -----------------------------------------------------------------------
    # Pass 1: Site enrichment — scrape pos and definition from unit pages
    # -----------------------------------------------------------------------

    already_enriched = sum(1 for e in all_entries if "pos" in e)
    needs_enrichment = len(all_entries) - already_enriched

    if needs_enrichment == 0:
        print(f"{already_enriched} words already have pos — skipping enrichment pass.")
    else:
        print(f"Enrichment pass: {already_enriched} already enriched, {needs_enrichment} to enrich.")

        enrichment_failures: list[dict] = []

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

            # Discover all unit URLs dynamically
            print(f"Discovering unit URLs from {INDEX_URL} ...")
            unit_urls = discover_unit_urls(page)
            print(f"Discovered {len(unit_urls)} unit URLs.")

            if not unit_urls:
                print("ERROR: No unit URLs found.", file=sys.stderr)
                browser.close()
                sys.exit(1)

            for unit_idx, unit_url in enumerate(unit_urls, start=1):
                print(f"\n[Unit {unit_idx}/{len(unit_urls)}] {unit_url}")

                if unit_idx > 1:
                    polite_delay()

                try:
                    unit_meta = scrape_unit_meta(page, unit_url)
                except Exception as exc:
                    reason = f"scrape_unit_meta raised: {exc}"
                    print(f"  ERROR: {reason}", file=sys.stderr)
                    enrichment_failures.append({"unit_url": unit_url, "reason": reason})
                    continue

                if not unit_meta:
                    print(f"  WARNING: no meta extracted for unit — skipping.")
                    continue

                # Build lookup dict for this unit keyed by word text
                unit_lookup: dict[str, dict] = {m["word"]: m for m in unit_meta}

                enriched = 0
                skipped = 0
                for entry in all_entries:
                    if "pos" in entry:
                        skipped += 1
                        continue
                    meta = unit_lookup.get(entry["word"])
                    if meta:
                        entry["pos"] = meta["pos"]
                        entry["definition"] = meta["definition"]
                        enriched += 1

                print(f"  [Unit {unit_idx}/{len(unit_urls)}] +{enriched} enriched, {skipped} already-done")

                # Incremental save after each unit (D-13)
                save_words(all_entries)

            browser.close()

        total_with_pos = sum(1 for e in all_entries if "pos" in e)
        print(f"\nEnrichment pass complete: {total_with_pos}/{len(all_entries)} entries have pos.")
        if enrichment_failures:
            print(f"Enrichment failures ({len(enrichment_failures)}):")
            for f in enrichment_failures:
                print(f"  unit={f['unit_url']}  reason={f['reason']}")

    # -----------------------------------------------------------------------
    # Pass 2: Dictionary lookup — Vietnamese translation
    # -----------------------------------------------------------------------

    already_translated = sum(1 for e in all_entries if "translation" in e and e["translation"])
    needs_translation = len(all_entries) - already_translated

    translation_failures: list[dict] = []

    if needs_translation == 0:
        print(f"\n{already_translated} words already have translation — skipping lookup pass.")
    else:
        print(f"\nTranslation pass: {already_translated} already translated, {needs_translation} to translate.")

        # Load dictionary once (D-01, D-03)
        dict_index = load_dictionary()
        if not dict_index:
            print("ERROR: Dictionary could not be loaded.", file=sys.stderr)
            sys.exit(1)

        for entry in all_entries:
            # Skip if already translated (D-11)
            if "translation" in entry and entry["translation"]:
                continue

            word = entry["word"]
            pos = entry.get("pos", "noun")

            result = lookup_translation(word, pos, dict_index)
            if result is not None:
                entry["translation"] = result
                save_words(all_entries)
            else:
                # D-10: skip-and-log — no translation found
                print(
                    f"  [lookup] No translation found for {word!r} (pos={pos!r})",
                    file=sys.stderr,
                )
                translation_failures.append({"word": word, "pos": pos})

    # -----------------------------------------------------------------------
    # CSV export (D-14, OUTP-01)
    # -----------------------------------------------------------------------

    export_csv(all_entries)

    # -----------------------------------------------------------------------
    # End-of-run summary
    # -----------------------------------------------------------------------

    translated_count = sum(1 for e in all_entries if "translation" in e and e["translation"])

    print("\n" + "=" * 60)
    print("TRANSLATION COMPLETE")
    print(f"Total entries in data/words.json: {len(all_entries)}")
    print(f"Translated: {translated_count} words")
    if translation_failures:
        print(f"\nFAILURES ({len(translation_failures)} total):")
        for fail in translation_failures:
            print(f"  word={fail['word']!r}  pos={fail['pos']!r}")
    else:
        print("0 failures — all words translated successfully.")
    print("=" * 60)


if __name__ == "__main__":
    main()
