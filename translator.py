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
EN_DICT_JSONL = Path("data/kaikki.org-dictionary-TiếngAnh.jsonl")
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

_GLOSS_PAREN_RE = re.compile(r"\s*\([^)]*\)")


def build_en_vn_index(dict_path: Path) -> dict[str, list[dict]]:
    """
    Read kaikki.org-dictionary-TiếngAnh.jsonl and build a direct lookup index.

    Maps lowercase(word) → list of {pos, glosses: [str]} where glosses are
    the Vietnamese translation strings from each sense.
    """
    if not dict_path.exists():
        print(f"ERROR: Dictionary not found: {dict_path}", file=sys.stderr)
        return {}

    index: dict[str, list[dict]] = {}
    entry_count = 0

    with open(dict_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue

            word = entry.get("word", "").lower()
            pos = entry.get("pos", "")
            glosses = [
                g.strip()
                for sense in entry.get("senses", [])
                for g in sense.get("glosses", [])
                if g.strip()
            ]

            if word and glosses:
                if word not in index:
                    index[word] = []
                index[word].append({"pos": pos, "glosses": glosses})
                entry_count += 1

    print(f"Loaded {entry_count} entries from {dict_path.name}.")
    return index


def _clean_gloss(gloss: str) -> str:
    """Extract the primary Vietnamese term from a gloss string."""
    g = gloss.rstrip(".")
    g = _GLOSS_PAREN_RE.sub("", g).strip()
    first = re.split(r"[,;]", g)[0].strip()
    # Strip "word + word" suffixes (e.g. "nhìn + phó từ" → "nhìn")
    first = re.sub(r"\s+\+.*$", "", first).strip()
    # Strip trailing &) or & artifacts from dictionary encoding
    first = re.sub(r"\s*&\s*\)*$", "", first).strip()
    # Strip unbalanced closing paren
    if first.endswith(")") and "(" not in first:
        first = first.rstrip(")").strip()
    return first.lower()


def lookup_translation(word: str, pos: str, definition: str, en_index: dict) -> Optional[str]:
    """
    Find the Vietnamese translation for an English word using POS context.

    Strategy:
      1. Check hardcoded overrides (slang collisions, wrong-sense homophones).
      2. Look up the word in the TiếngAnh→Vietnamese index.
      3. Pick the entry whose POS best matches the target POS.
      4. Return the first clean gloss from that entry.
    """
    _HARDCODED: dict[str, str] = {
        # missing from index / too obscure
        "single": "đơn lẻ",
        "neighbor": "hàng xóm",
        "description": "mô tả",
        "lone": "cô đơn",
        "amaze": "kinh ngạc",
        "critic": "nhà phê bình",
        "populate": "cư trú",
        "driveway": "đường vào nhà",
        # slang / internet-term collisions
        "support": "ủng hộ",
        "deliver": "giao hàng",
        "share": "chia sẻ",
        # wrong-sense homophones
        "survive": "sống sót",
        "meat": "thịt",
        "steal": "ăn cắp",
        "smell": "ngửi",
        "escape": "thoát",
        "fail": "thất bại",
        "gain": "đạt được",
        "spend": "chi tiêu",
        "rush": "vội vàng",
        "step": "bước",
        "shoot": "bắn",
        "beat": "đánh bại",
        # wrong POS / archaic first sense
        "hide": "ẩn",              # lột da = to skin/flay
        "nervous": "lo lắng",      # thần kinh = nerve (anatomy)
        "challenge": "thách thức", # tiếng hô "đứng lại" = sentry's cry
        "chart": "biểu đồ",        # bản đồ đi biển = nautical chart
        "pet": "thú cưng",         # cơn giận = fit of anger
        "upset": "khó chịu",       # làm đổ = to overturn
        "issue": "vấn đề",         # sự phát ra = emission
        "grade": "điểm",           # grát = phonetic loan
        "relax": "thư giãn",       # nới lỏng = to loosen
        "community": "cộng đồng",  # dân = people (too vague)
        "meal": "bữa ăn",          # bột xay chưa mịn = ground meal
        "coach": "huấn luyện viên", # xe ngựa = stagecoach
        "consume": "tiêu thụ",     # thiêu = to cremate
        "excite": "làm phấn khích", # kích thích &) = artifact
        "extreme": "cực đoan",     # ở tít đằng đầu = vague/wrong
        "realize": "nhận ra",      # thực hiện = to implement
        "pound": "nện",            # kiểm tra trọng lượng... = wrong sense
        "level": "mức độ",         # ống bọt nước = spirit level
        "solution": "giải pháp",   # sự hoà tan = chemical dissolution
        "product": "sản phẩm",     # sản vật = yield/produce of nature
        "staff": "nhân viên",      # gậy = walking stick
        "toward": "về phía",       # dễ bảo = tractable
        "goal": "mục tiêu",        # khung thành = soccer goalpost
        "regard": "coi như",       # nhìn + phó từ = artifact
        "advance": "tiến lên",     # đưa lên = to raise/elevate
        "behind": "phía sau",      # mông đít = buttocks
        "member": "thành viên",    # chân = leg/foot
        "mental": "tinh thần",     # cằm = chin (completely wrong)
        "instrument": "nhạc cụ",   # dụng cụ &) = artifact; context is musical
        "web": "mạng nhện",        # vi dệt = wrong
        "period": "thời kỳ",       # kỷ = geological era
        "tradition": "truyền thống", # sự truyền miệng = oral tradition only
        "trash": "rác",            # bã = dregs/residue
        "deal": "thỏa thuận",      # gỗ tùng = pine plank (archaic)
        "desert": "sa mạc",        # công lao = merit/deserts
        "barely": "hầu như không", # công khai = publicly
        "garbage": "rác",          # lòng = intestines
        "list": "danh sách",       # trạng thái nghiêng = ship's list
        "stage": "sân khấu",       # bệ = pedestal
        "center": "trung tâm",     # centre = English word
        "image": "hình ảnh",       # vẽ hình = to draw a picture
        "focus": "tập trung",      # làm tụ vào = optics focus
        "identify": "xác định",    # đồng nhất hoá = to identify with
        "release": "thả ra",       # làm nhẹ = to relieve/ease
        "whole": "toàn bộ",        # bình an vô sự = safe and sound
        # wrong gloss selected (archaic/rare/wrong sense)
        "lot": "rất nhiều",        # thăm = lottery draw (wrong)
        "concern": "lo lắng",      # sự liên quan đến = to be related to (wrong)
        "positive": "tích cực",    # xác thực = authentic/verified (wrong)
        "familiar": "quen thuộc",  # thuộc gia đình = of the family (wrong)
        "prepare": "chuẩn bị",     # sửa soạn sắm sửa = verbose/archaic
        "exam": "bài thi",         # của examination = definition, not translation
        "mail": "thư",             # áo giáp = chain mail/armor (wrong)
        "store": "cửa hàng",       # sự có nhiều = abundance (wrong)
        "excellent": "xuất sắc",   # hơn hẳn = superior/much better (wrong)
        "hurry": "vội vàng",       # thúc giục = to urge/push (wrong)
        "charge": "khoản phí",     # vật mang = carrier (wrong)
        "perform": "biểu diễn",    # làm = to do (too vague)
        "medicine": "thuốc",       # y học = medical science (wrong sense)
        "produce": "sản xuất",     # trình ra = to present/show (wrong)
        "scan": "quét",            # poetry scanning sense (wrong)
        # remaining original entries
        "physical": "thể chất",
        "society": "xã hội",
        "social": "xã hội",
        "importance": "tầm quan trọng",
        "laboratory": "phòng thí nghiệm",
        "nurse": "y tá",
        "journey": "hành trình",
        "breakfast": "bữa sáng",
        "grass": "cỏ",
        "blood": "máu",
        "bone": "xương",
        "alive": "còn sống",
        "attention": "sự chú ý",
        "chance": "cơ hội",
        "term": "thuật ngữ",
        "cell": "tế bào",
        "among": "trong số",
        "terrible": "kinh khủng",
        "correct": "đúng",
        "proper": "đúng đắn",
        "primary": "chính",
        "visible": "có thể thấy",
        "above": "phía trên",
    }
    if word.lower() in _HARDCODED:
        return _HARDCODED[word.lower()]

    entries = en_index.get(word.lower(), [])
    if not entries:
        return None

    def pos_score(entry: dict) -> int:
        ep = entry["pos"].lower()
        if ep == pos:
            return 2
        if ep in ("verb", "noun", "adj", "adv"):
            return 1
        return 0

    best = max(entries, key=pos_score)

    for gloss in best["glosses"]:
        cleaned = _clean_gloss(gloss)
        if len(cleaned) >= 2:
            return cleaned

    return None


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

        # Build direct index from English→Vietnamese dictionary once
        en_index = build_en_vn_index(EN_DICT_JSONL)
        if not en_index:
            print("ERROR: Dictionary could not be loaded.", file=sys.stderr)
            sys.exit(1)

        for entry in all_entries:
            # Skip if already translated (D-11)
            if "translation" in entry and entry["translation"]:
                continue

            word = entry["word"]
            pos = entry.get("pos", "noun")
            definition = entry.get("definition", "")

            result = lookup_translation(word, pos, definition, en_index)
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
