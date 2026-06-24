"""Unit tests for common.py pure helpers — no browser/network required."""

import csv
from pathlib import Path

import pytest

import common
from common import (
    BookPaths,
    SITE_ROOT,
    export_csv,
    ext_for_content_type,
    index_url,
    load_existing_translations,
    parse_pos,
    resolve_url,
    safe_filename,
)


# --- index_url ---------------------------------------------------------------

@pytest.mark.parametrize("book,expected", [
    (1, f"{SITE_ROOT}/apps/4000-essential-english-words-1/"),
    (2, f"{SITE_ROOT}/apps/4000-essential-english-words-2/"),
    (6, f"{SITE_ROOT}/apps/4000-essential-english-words-6/"),
])
def test_index_url(book, expected):
    assert index_url(book) == expected


# --- resolve_url -------------------------------------------------------------

def test_resolve_url_absolute_passes_through():
    assert resolve_url("https://cdn.example.com/x.png", index_url(1)) == "https://cdn.example.com/x.png"


def test_resolve_url_root_relative_uses_site_root():
    assert resolve_url("/img/x.png", index_url(1)) == f"{SITE_ROOT}/img/x.png"


def test_resolve_url_relative_uses_base():
    base = index_url(1)
    assert resolve_url("unit-1", base) == base.rstrip("/") + "/unit-1"


# --- safe_filename -----------------------------------------------------------

@pytest.mark.parametrize("word,expected", [
    ("afraid", "afraid"),
    ("ice cream", "ice_cream"),
    ("re-run", "re-run"),
])
def test_safe_filename_basic(word, expected):
    assert safe_filename(word) == expected


def test_safe_filename_strips_path_traversal():
    # No separators, no leading dots survive — cannot escape a directory.
    out = safe_filename("../../etc/passwd")
    assert "/" not in out and "\\" not in out
    assert not out.startswith(".")


def test_safe_filename_empty_falls_back():
    assert safe_filename("") == "word"
    assert safe_filename("...") == "word"


# --- parse_pos ---------------------------------------------------------------

@pytest.mark.parametrize("pron,expected", [
    ("[əˈfreid] adj.", "adj"),
    ("[əˈgriː] v.", "verb"),
    ("[ˈbɒtəm] n.", "noun"),
    ("[ˈfaɪnəli] adv.", "adv"),
])
def test_parse_pos_known(pron, expected):
    assert parse_pos(pron) == expected


@pytest.mark.parametrize("pron", ["", "no pos here", "[xyz] prep."])
def test_parse_pos_fallback_noun(pron):
    # Unknown or missing POS falls back to noun.
    assert parse_pos(pron) == "noun"


# --- ext_for_content_type ----------------------------------------------------

@pytest.mark.parametrize("ct,expected", [
    ("image/png", ".png"),
    ("image/jpeg", ".jpg"),
    ("image/webp", ".webp"),
    ("image/png; charset=binary", ".png"),
    ("IMAGE/JPEG", ".jpg"),
    (None, ".png"),
    ("application/octet-stream", ".png"),
])
def test_ext_for_content_type(ct, expected):
    assert ext_for_content_type(ct) == expected


# --- BookPaths ---------------------------------------------------------------

def test_book_paths_layout(tmp_path):
    p = BookPaths(2, data_dir=tmp_path)
    assert p.json_path == tmp_path / "book_2.json"
    assert p.csv_path == tmp_path / "book_2.csv"
    assert p.images_dir == tmp_path / "images" / "book_2"


def test_book_paths_default_data_dir():
    p = BookPaths(1)
    assert p.csv_path == common.DATA_DIR / "book_1.csv"


# --- export_csv / load_existing_translations ---------------------------------

def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_export_csv_writes_columns_and_empty_translation(tmp_path):
    csv_path = tmp_path / "book_9.csv"
    entries = [
        {"word": "afraid", "image_path": "data/images/book_9/afraid.png", "pos": "adj",
         "definition": "feeling fear"},
    ]
    export_csv(entries, csv_path)
    rows = _read_csv(csv_path)
    assert rows[0] == {
        "word": "afraid",
        "translation": "",
        "image_path": "data/images/book_9/afraid.png",
        "pos": "adj",
        "definition": "feeling fear",
    }


def test_export_csv_preserves_existing_translation(tmp_path):
    csv_path = tmp_path / "book_9.csv"
    # First export with a translation already present (simulating external tool).
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=common.CSV_FIELDNAMES)
        w.writeheader()
        w.writerow({"word": "afraid", "translation": "sợ hãi", "image_path": "x.png",
                    "pos": "adj", "definition": "old"})

    # Re-export from scraper data that has NO translation — must not clobber it.
    entries = [
        {"word": "afraid", "image_path": "new.png", "pos": "adj", "definition": "feeling fear"},
        {"word": "agree", "image_path": "agree.png", "pos": "verb", "definition": "to say yes"},
    ]
    export_csv(entries, csv_path)
    rows = {r["word"]: r for r in _read_csv(csv_path)}
    assert rows["afraid"]["translation"] == "sợ hãi"   # preserved
    assert rows["afraid"]["image_path"] == "new.png"   # other columns refreshed
    assert rows["agree"]["translation"] == ""           # new word: empty


def test_load_existing_translations_missing_file(tmp_path):
    assert load_existing_translations(tmp_path / "nope.csv") == {}


def test_load_existing_translations_skips_blank(tmp_path):
    csv_path = tmp_path / "book_9.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=common.CSV_FIELDNAMES)
        w.writeheader()
        w.writerow({"word": "a", "translation": "x", "image_path": "", "pos": "", "definition": ""})
        w.writerow({"word": "b", "translation": "", "image_path": "", "pos": "", "definition": ""})
    assert load_existing_translations(csv_path) == {"a": "x"}
