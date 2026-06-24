"""
recon.py — Re-runnable Playwright DOM diagnostic for essentialenglish.review.

Navigates to a book's index and its first discovered unit page, then prints
labeled selector candidates with sample values. Writes NO files. Use it to
confirm or repair the selectors scraper.py relies on after a site change.

Confirmed selectors:
  - Index unit links:  a[href*='unit']
  - Unit title:        page.title() or h3
  - Word list:         .wordlist
  - Individual words:  .en-word   (first text node = word, .en-pron = phonetic+POS)
  - Definition:        .en-desc
  - Images:            .wordlist-image img   (one per word, parallel to .en-word)

Usage:
    python recon.py                 # book 1, headless
    python recon.py --book 2        # book 2
    python recon.py --book 1 --headed
    HEADED=1 python recon.py        # env var also enables headed mode
"""

import argparse
import os
from typing import Optional

from common import browser_page, index_url, resolve_url

# Maximum characters printed per element sample
SAMPLE_LEN = 300


def truncate(text: str, max_len: int = SAMPLE_LEN) -> str:
    text = text.strip()
    if len(text) > max_len:
        return text[:max_len] + " ... [truncated]"
    return text


def probe_index(page, base_url: str) -> Optional[str]:
    """
    Load the index page and print selector candidates for unit links.
    Returns the href of the first unit found, or None.
    """
    print(f"\n--- Index page: {base_url} ---")
    try:
        page.goto(base_url, wait_until="networkidle", timeout=30_000)
    except Exception as exc:
        print(f"  ERROR loading index: {exc}")
        return None

    primary_sel = "a[href*='unit']"
    first_unit_href = None

    try:
        elements = page.query_selector_all(primary_sel)
        unit_links = [el for el in elements if el.get_attribute("href")]
        if unit_links:
            print(f"\n  [Index unit links — selector: '{primary_sel}'] ({len(unit_links)} found)")
            for link in unit_links[:3]:
                href = link.get_attribute("href") or ""
                text = link.inner_text().strip()[:70]
                print(f"    href={href!r}")
                print(f"    text={text!r}")
            first_unit_href = unit_links[0].get_attribute("href")
        else:
            print(f"\n  SELECTOR NOT FOUND: index unit links ('{primary_sel}' returned 0 results)")
    except Exception as exc:
        print(f"\n  SELECTOR NOT FOUND: index unit links (error: {exc})")

    if first_unit_href is None:
        print("\n  Fallback — all <a> hrefs for diagnosis:")
        try:
            all_links = page.query_selector_all("a")
            for link in all_links[:20]:
                href = link.get_attribute("href") or ""
                text = link.inner_text().strip()[:40]
                print(f"    href={href!r}  text={text!r}")
        except Exception as exc:
            print(f"  Could not enumerate links: {exc}")

    return first_unit_href


def probe_unit(page, unit_url: str) -> None:
    """Load a unit page and print confirmed selector candidates for content regions."""
    print(f"\n--- Unit page: {unit_url} ---")
    try:
        page.goto(unit_url, wait_until="networkidle", timeout=30_000)
    except Exception as exc:
        print(f"  ERROR loading unit page: {exc}")
        return

    # --- Unit title ---
    try:
        page_title = page.title()
        if page_title:
            print(f"\n  [Unit title — page.title()] {page_title!r}")
        else:
            print("\n  SELECTOR NOT FOUND: Unit title (page.title() returned empty)")

        h3 = page.query_selector("h3")
        if h3:
            print(f"\n  [Unit story title — selector: 'h3'] {h3.inner_text().strip()!r}")
        else:
            print("\n  SELECTOR NOT FOUND: Unit story title (h3 not found)")
    except Exception as exc:
        print(f"\n  SELECTOR NOT FOUND: Unit title (error: {exc})")

    # --- Word list container ---
    try:
        wl = page.query_selector(".wordlist")
        if wl:
            wl_text = truncate(page.inner_text(".wordlist"), 150)
            print("\n  [Word list container — selector: '.wordlist'] present")
            print(f"  Text sample: {wl_text!r}")
        else:
            print("\n  SELECTOR NOT FOUND: Word list container ('.wordlist' not found)")
    except Exception as exc:
        print(f"\n  SELECTOR NOT FOUND: Word list container (error: {exc})")

    # --- Individual word text ---
    try:
        en_words = page.query_selector_all(".en-word")
        if en_words:
            print(f"\n  [Individual word text — selector: '.en-word'] ({len(en_words)} elements)")
            word_texts = page.evaluate("""() => {
                const els = document.querySelectorAll('.en-word');
                return Array.from(els).slice(0, 5).map(el => {
                    const textNodes = Array.from(el.childNodes).filter(n => n.nodeType === 3);
                    return textNodes.length > 0
                        ? textNodes[0].textContent.trim()
                        : el.textContent.split('[')[0].trim();
                });
            }""")
            for wt in word_texts:
                print(f"    word={wt!r}")
        else:
            print("\n  SELECTOR NOT FOUND: Individual word text ('.en-word' returned 0 results)")
    except Exception as exc:
        print(f"\n  SELECTOR NOT FOUND: Individual word text (error: {exc})")

    # --- Pronunciation / POS ---
    try:
        prons = page.query_selector_all(".en-pron")
        if prons:
            print(f"\n  [Pronunciation/POS — selector: '.en-pron'] ({len(prons)} found)")
            for p in prons[:5]:
                print(f"    pron={truncate(p.inner_text(), 60)!r}")
        else:
            print("\n  SELECTOR NOT FOUND: Pronunciation/POS ('.en-pron' returned 0 results)")
    except Exception as exc:
        print(f"\n  SELECTOR NOT FOUND: Pronunciation/POS (error: {exc})")

    # --- Definition ---
    try:
        descs = page.query_selector_all(".en-desc")
        if descs:
            print(f"\n  [Definition — selector: '.en-desc'] ({len(descs)} found)")
            for d in descs[:3]:
                print(f"    def={truncate(d.inner_text(), 80)!r}")
        else:
            print("\n  SELECTOR NOT FOUND: Definition ('.en-desc' returned 0 results)")
    except Exception as exc:
        print(f"\n  SELECTOR NOT FOUND: Definition (error: {exc})")

    # --- Image elements ---
    try:
        imgs = page.query_selector_all(".wordlist-image img")
        if imgs:
            print(f"\n  [Image element — selector: '.wordlist-image img'] ({len(imgs)} found)")
            for img in imgs[:3]:
                src = img.get_attribute("src") or img.get_attribute("data-src") or ""
                alt = img.get_attribute("alt") or ""
                print(f"    src={src!r}  alt={alt!r}")
        else:
            print("\n  SELECTOR NOT FOUND: Image element ('.wordlist-image img' returned 0 results)")
    except Exception as exc:
        print(f"\n  SELECTOR NOT FOUND: Image element (error: {exc})")

    # --- Correlation check: all four element sets should be 1:1 ---
    try:
        c = {
            ".en-word": len(page.query_selector_all(".en-word")),
            ".wordlist-image img": len(page.query_selector_all(".wordlist-image img")),
            ".en-pron": len(page.query_selector_all(".en-pron")),
            ".en-desc": len(page.query_selector_all(".en-desc")),
        }
        match = "OK" if len(set(c.values())) == 1 else "MISMATCH"
        print(f"\n  [Element count correlation] {c}  [{match}]")
    except Exception as exc:
        print(f"\n  Could not check element counts: {exc}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="DOM diagnostic for a '4000 Essential English Words' book.")
    parser.add_argument("--book", type=int, default=1, help="Book number to probe (default: 1)")
    parser.add_argument("--headed", action="store_true", help="Show the browser window")
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    headed = args.headed or os.environ.get("HEADED", "0") == "1"
    base_url = index_url(args.book)
    print(f"recon.py starting — book {args.book} (headless={not headed})")
    print(f"Target: {base_url}")

    with browser_page(headed) as page:
        first_unit_href = probe_index(page, base_url)
        if first_unit_href:
            probe_unit(page, resolve_url(first_unit_href, base_url))
        else:
            print("\nCould not discover first unit URL — skipping unit probe.")
            print("SELECTOR NOT FOUND: index unit links (no unit href discovered)")

    print("\nrecon.py complete — no files written.")


if __name__ == "__main__":
    main()
