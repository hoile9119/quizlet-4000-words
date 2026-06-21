"""
recon.py — Re-runnable Playwright DOM diagnostic for essentialenglish.review.

Navigates to the Book 1 index and the first discovered unit page, then prints
labeled selector candidates with sample values.  Writes NO files.

Confirmed selectors (discovered during initial recon):
  - Index unit links:  a[href*='unit']
  - Unit title:        page.title() or h3
  - Word list:         .wordlist
  - Individual words:  .en-word  (first text node = word, <span class='en-pron'> = phonetic)
  - Images:            .wordlist-image img  (one per word, parallel to .en-word list)

Usage:
    python recon.py          # headless (default)
    HEADED=1 python recon.py # show browser window
"""

import os
from typing import Optional
from playwright.sync_api import sync_playwright

INDEX_URL = "https://www.essentialenglish.review/apps/4000-essential-english-words-1/"
SITE_ROOT = "https://www.essentialenglish.review"

# Maximum characters printed per element sample
SAMPLE_LEN = 300


def truncate(text: str, max_len: int = SAMPLE_LEN) -> str:
    text = text.strip()
    if len(text) > max_len:
        return text[:max_len] + " ... [truncated]"
    return text


def resolve_url(href: str) -> str:
    """Resolve a relative or absolute href to a full URL."""
    if href.startswith("http"):
        return href
    if href.startswith("/"):
        return SITE_ROOT + href
    return INDEX_URL.rstrip("/") + "/" + href.lstrip("/")


def probe_index(page) -> Optional[str]:
    """
    Load the index page and print selector candidates for unit links.
    Returns the href of the first unit found, or None.
    """
    print(f"\n--- Index page: {INDEX_URL} ---")
    try:
        page.goto(INDEX_URL, wait_until="networkidle", timeout=30_000)
    except Exception as exc:
        print(f"  ERROR loading index: {exc}")
        return None

    # Primary confirmed selector
    primary_sel = "a[href*='unit']"
    first_unit_href = None

    try:
        elements = page.query_selector_all(primary_sel)
        unit_links = [
            el for el in elements
            if el.get_attribute("href")
        ]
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
        # Fallback diagnostic: dump all <a> hrefs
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

    # --- Unit title (page.title() is most reliable; h3 contains story title) ---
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
            print(f"\n  [Word list container — selector: '.wordlist'] present")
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
            # Extract just the word text (first text node, before phonetic span)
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

    # --- Correlation check: word count == image count ---
    try:
        en_word_count = len(page.query_selector_all(".en-word"))
        img_count = len(page.query_selector_all(".wordlist-image img"))
        match = "OK" if en_word_count == img_count else "MISMATCH"
        print(f"\n  [Word/image count correlation] .en-word={en_word_count}  .wordlist-image img={img_count}  [{match}]")
    except Exception as exc:
        print(f"\n  Could not check word/image count: {exc}")


def main() -> None:
    headed = os.environ.get("HEADED", "0") == "1"
    print(f"recon.py starting (headless={not headed})")
    print(f"Target: {INDEX_URL}")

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

        first_unit_href = probe_index(page)

        if first_unit_href:
            unit_url = resolve_url(first_unit_href)
            probe_unit(page, unit_url)
        else:
            print("\nCould not discover first unit URL — skipping unit probe.")
            print("SELECTOR NOT FOUND: index unit links (no unit href discovered)")

        browser.close()

    print("\nrecon.py complete — no files written.")


if __name__ == "__main__":
    main()
