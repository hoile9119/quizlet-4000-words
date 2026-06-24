"""
common.py — Shared constants, selectors, and helpers for the
essentialenglish.review "4000 Essential English Words" scraper.

Named `common` (not `site`) on purpose: a module named `site.py` in the project
root would shadow Python's stdlib `site` module.

The pure helpers (URL building, filename sanitisation, POS parsing, per-book
paths, CSV export) import with no third-party dependencies, so they can be
unit-tested without a browser. Playwright is imported lazily inside
`browser_page()` only.
"""

from __future__ import annotations

import csv
import random
import re
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# Site constants
# ---------------------------------------------------------------------------

SITE_ROOT = "https://www.essentialenglish.review"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

DATA_DIR = Path("data")

CSV_FIELDNAMES = ["word", "translation", "image_path", "pos", "definition"]

# Part-of-speech abbreviation mapping (site → normalized pos field)
POS_MAP: dict[str, str] = {"v": "verb", "n": "noun", "adj": "adj", "adv": "adv"}

# Extract the POS abbreviation from .en-pron text: "[phonetic] POS."
# e.g. "[əˈfreid] adj." → pos_abbr = "adj"
_PRON_POS_RE = re.compile(r"\]\s*(?P<pos_abbr>\w+)\.")

# JS that reads word + image + pron + definition for every word on a unit page.
# The four DOM element sets are parallel (1:1). Returns the raw counts so the
# caller can warn on misalignment, plus a record per word. Callers resolve image
# URLs and parse POS in Python.
UNIT_EXTRACTION_JS = """() => {
    const words = document.querySelectorAll('.en-word');
    const imgs  = document.querySelectorAll('.wordlist-image img');
    const prons = document.querySelectorAll('.en-pron');
    const descs = document.querySelectorAll('.en-desc');
    const wordText = (el) => {
        const textNodes = Array.from(el.childNodes).filter(n => n.nodeType === 3);
        return textNodes.length > 0
            ? textNodes[0].textContent.trim()
            : el.textContent.split('[')[0].trim();
    };
    const items = [];
    for (let i = 0; i < words.length; i++) {
        const img = imgs[i];
        items.push({
            word: wordText(words[i]),
            image_src: img ? (img.getAttribute('src') || img.getAttribute('data-src') || '') : '',
            pron: prons[i] ? prons[i].innerText.trim() : '',
            definition: descs[i] ? descs[i].innerText.trim() : '',
        });
    }
    return {
        counts: {words: words.length, imgs: imgs.length, prons: prons.length, descs: descs.length},
        items: items,
    };
}"""


# ---------------------------------------------------------------------------
# Pure helpers (no third-party imports — unit-testable without a browser)
# ---------------------------------------------------------------------------

def index_url(book: int) -> str:
    """Index page URL for a given book number (1, 2, 3, ...)."""
    return f"{SITE_ROOT}/apps/4000-essential-english-words-{book}/"


def resolve_url(href: str, base_url: str) -> str:
    """
    Resolve a relative or absolute href against base_url (the unit's index page).

    Absolute URLs pass through; root-relative ("/...") resolve against SITE_ROOT;
    everything else resolves against base_url.
    """
    if href.startswith("http"):
        return href
    if href.startswith("/"):
        return SITE_ROOT + href
    return base_url.rstrip("/") + "/" + href.lstrip("/")


def safe_filename(word: str) -> str:
    """
    Convert a word into a safe filename component.

    Strips path separators, leading dots, and any characters outside
    alphanumerics, hyphens, and underscores — prevents path traversal via
    crafted word text.
    """
    sanitized = word.replace("/", "").replace("\\", "").replace("\x00", "")
    sanitized = sanitized.lstrip(".")
    sanitized = re.sub(r"[^\w\-]", "_", sanitized, flags=re.ASCII)
    sanitized = re.sub(r"_+", "_", sanitized).strip("_")
    return sanitized or "word"


def parse_pos(pron_text: str, word: str = "") -> str:
    """Extract the normalized POS from a .en-pron string; fall back to 'noun'."""
    m = _PRON_POS_RE.search(pron_text or "")
    if not m:
        return "noun"
    return POS_MAP.get(m.group("pos_abbr").strip(), "noun")


# Common image content-types → file extension
_CONTENT_TYPE_EXT = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/svg+xml": ".svg",
}


def ext_for_content_type(content_type: str | None, default: str = ".png") -> str:
    """Map an HTTP Content-Type header to an image file extension."""
    if not content_type:
        return default
    key = content_type.split(";")[0].strip().lower()
    return _CONTENT_TYPE_EXT.get(key, default)


def polite_delay(min_s: float = 1.0, max_s: float = 2.0) -> None:
    """Sleep a random 1–2 s (default) to pace requests and respect the server."""
    time.sleep(random.uniform(min_s, max_s))


@dataclass(frozen=True)
class BookPaths:
    """Filesystem layout for one book's scrape outputs."""

    book: int
    data_dir: Path = field(default=DATA_DIR)

    @property
    def json_path(self) -> Path:
        return self.data_dir / f"book_{self.book}.json"

    @property
    def csv_path(self) -> Path:
        return self.data_dir / f"book_{self.book}.csv"

    @property
    def images_dir(self) -> Path:
        return self.data_dir / "images" / f"book_{self.book}"


# ---------------------------------------------------------------------------
# CSV export (no translation — preserved from an existing CSV, else left empty)
# ---------------------------------------------------------------------------

def load_existing_translations(csv_path: Path) -> dict[str, str]:
    """
    Read any existing CSV and return a {word: translation} map.

    Lets export_csv preserve translations already produced by an external tool so
    re-running the scraper never clobbers them. Returns {} when no CSV exists.
    """
    if not csv_path.exists():
        return {}
    out: dict[str, str] = {}
    try:
        with open(csv_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                word = (row.get("word") or "").strip()
                translation = (row.get("translation") or "").strip()
                if word and translation:
                    out[word] = translation
    except OSError as exc:
        print(f"  [load_existing_translations] Could not read {csv_path}: {exc}")
    return out


def export_csv(entries: list[dict], csv_path: Path) -> None:
    """
    Write the CSV with columns: word, translation, image_path, pos, definition.

    The `translation` column is NOT populated here — it is reserved for an
    external translation tool. Any translation already present in the existing
    CSV is preserved (merged by word); otherwise the column is left empty.

    csv.DictWriter handles all quoting automatically — no raw string interpolation
    into CSV output.
    """
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    existing = load_existing_translations(csv_path)
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES, extrasaction="ignore")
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
    print(f"Exported {len(entries)} rows to {csv_path}")


# ---------------------------------------------------------------------------
# Browser helper (lazy Playwright import keeps the pure helpers import-light)
# ---------------------------------------------------------------------------

@contextmanager
def browser_page(headed: bool = False):
    """
    Yield a Playwright page configured with the project user agent, closing the
    browser on exit. Playwright is imported lazily so importing this module for
    its pure helpers (e.g. in tests) does not require Playwright to be installed.
    """
    from playwright.sync_api import sync_playwright  # lazy import — see docstring

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not headed)
        context = browser.new_context(user_agent=USER_AGENT)
        page = context.new_page()
        try:
            yield page
        finally:
            browser.close()
