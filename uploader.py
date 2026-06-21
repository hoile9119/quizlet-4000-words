"""
uploader.py — Quizlet 4000 Essential English Words Builder: Phase 3 uploader.

Two-pass upload to Quizlet in a single Playwright session:

  Pass 1 (Set Creation): Bulk-imports all ~600 term/definition pairs via
  Quizlet's "Import from text" feature. Skipped entirely if a matching set is
  found on the user's Quizlet account (D-08/D-09).

  Pass 2 (Image Upload): Iterates through each card in the set editor and
  attaches the corresponding local PNG from data/images/. Tracks per-card
  progress via the uploaded_image field in data/words.json (D-06).

Authentication: Logs into Quizlet using QUIZLET_EMAIL and QUIZLET_PASSWORD
from .env. Persists the browser storage state to data/quizlet_session.json
after first login; subsequent runs restore the session and skip login (D-10).

Usage:
    python uploader.py          # headless (default)
    HEADED=1 python uploader.py # show browser window

Selectors (to be confirmed against live Quizlet UI via HEADED=1 + DevTools;
documented here as constants for easy update):
    Login email field:   input[data-testid="username"] or [name="username"]
    Login password field: input[data-testid="password"] or [name="password"]
    Login submit button: button[data-testid="login"] or get_by_role("button", name="Log in")
"""

import json
import os
import random
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DATA_DIR = Path("data")
IMAGES_DIR = DATA_DIR / "images"
WORDS_JSON = DATA_DIR / "words.json"
SESSION_FILE = DATA_DIR / "quizlet_session.json"

# Set name uses em dash U+2014 (NOT a hyphen) — Pitfall 2 in RESEARCH.md
SET_NAME = "4000 Essential English Words — Book 1"

QUIZLET_HOME = "https://quizlet.com/latest"
QUIZLET_LOGIN_URL = "https://quizlet.com/login"

# Real Edge profile — bypass bot detection by using a genuine browser fingerprint.
# Edge must be fully closed before running this script.
EDGE_PROFILE_DIR = Path.home() / "Library" / "Application Support" / "Microsoft Edge" / "Default"

# ---------------------------------------------------------------------------
# Credentials loading — QUIZ-01, T-03-01 mitigation
# ---------------------------------------------------------------------------

load_dotenv()  # reads .env → os.environ

QUIZLET_EMAIL = os.getenv("QUIZLET_EMAIL")
QUIZLET_PASSWORD = os.getenv("QUIZLET_PASSWORD")

if not QUIZLET_EMAIL or not QUIZLET_PASSWORD:
    print(
        "ERROR: QUIZLET_EMAIL and QUIZLET_PASSWORD must be set in .env",
        file=sys.stderr,
    )
    sys.exit(1)


# ---------------------------------------------------------------------------
# Polite delay helper (reproduced from scraper.py)
# ---------------------------------------------------------------------------

def polite_delay() -> None:
    """
    Sleep 1.0–2.0 seconds between consecutive page loads or Quizlet actions.

    Prevents hammering the server and mirrors the pacing from scraper.py.
    """
    delay = random.uniform(1.0, 2.0)
    time.sleep(delay)


# ---------------------------------------------------------------------------
# Persistence helpers (reproduced verbatim from scraper.py — CONTEXT.md D-reuse)
# ---------------------------------------------------------------------------

def save_words(entries: list[dict]) -> None:
    """
    Write the full entries list to data/words.json as a JSON array.

    Creates data/ and data/images/ if missing. Overwrites the file each time —
    called after every successful image upload so an interruption leaves a valid
    partial JSON array.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    with open(WORDS_JSON, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


def load_existing_words() -> tuple[list[dict], set[str]]:
    """
    Load existing data/words.json if present and build a set of word keys.

    Returns (entries, word_keys) where word_keys is a set of word text strings.
    Returns ([], set()) when no checkpoint exists yet.
    """
    if not WORDS_JSON.exists():
        return [], set()
    try:
        with open(WORDS_JSON, encoding="utf-8") as f:
            entries = json.load(f)
        word_keys = {e["word"] for e in entries if "word" in e}
        return entries, word_keys
    except (json.JSONDecodeError, OSError) as exc:
        print(
            f"  [load_existing_words] Could not load {WORDS_JSON}: {exc} — starting fresh.",
            file=sys.stderr,
        )
        return [], set()


# ---------------------------------------------------------------------------
# Quizlet login automation
# ---------------------------------------------------------------------------

# Login form selectors — discovered via HEADED=1 + DevTools; update if Quizlet changes UI.
# Quizlet uses aria-label/name attributes which are more stable than CSS classes.
_LOGIN_EMAIL_SELECTOR = 'input[name="username"]'
_LOGIN_PASSWORD_SELECTOR = 'input[name="password"]'
_LOGIN_SUBMIT_SELECTOR = 'button[type="submit"]'


def login(page, email: str, password: str) -> None:
    """
    Log into Quizlet using the provided credentials.

    Navigates to the Quizlet login page, fills the email and password fields,
    submits the form, and waits for navigation away from /login.

    Selectors use name/type attributes (more stable than dynamic CSS classes on
    React SPAs — Pitfall 3 in RESEARCH.md). Prefer page.get_by_label when the
    form has accessible labels; fall back to attribute selectors otherwise.
    """
    print(f"Logging in to Quizlet as {email} ...")
    page.goto(QUIZLET_LOGIN_URL, wait_until="domcontentloaded", timeout=30_000)

    # Fill credentials using accessible label selectors first, fall back to
    # name-attribute selectors which are stable on Quizlet's login form.
    try:
        page.get_by_label("Username or email").fill(email)
    except Exception:
        page.fill(_LOGIN_EMAIL_SELECTOR, email)

    try:
        page.get_by_label("Password").fill(password)
    except Exception:
        page.fill(_LOGIN_PASSWORD_SELECTOR, password)

    # Submit — use role-based locator for resilience (RESEARCH.md Pitfall 3)
    try:
        page.get_by_role("button", name="Log in").click()
    except Exception:
        page.click(_LOGIN_SUBMIT_SELECTOR)

    # Wait for navigation away from the login page (up to 30 s)
    page.wait_for_function("!window.location.href.includes('/login')", timeout=30_000)
    print("Login successful.")


# ---------------------------------------------------------------------------
# Session persistence — QUIZ-04, D-10, T-03-02 / T-03-03 mitigation
# ---------------------------------------------------------------------------

def load_or_create_session(pw, email: str, password: str):
    """
    Launch Edge with the user's real profile and return an authenticated (context, page).

    Uses launch_persistent_context so Quizlet sees a genuine browser fingerprint
    (real cookies, extensions, Canvas/WebGL signatures) — bypasses bot detection
    that blocks plain Playwright launches.

    If the profile already has a valid Quizlet session, login is skipped entirely.
    Otherwise, login() is called and the session is persisted automatically in the
    Edge profile directory (no separate quizlet_session.json needed).

    IMPORTANT: Microsoft Edge must be fully closed before running this script.
    """
    headed = os.environ.get("HEADED", "0") == "1"
    if not EDGE_PROFILE_DIR.exists():
        print(
            f"ERROR: Edge profile not found at {EDGE_PROFILE_DIR}\n"
            "  Open Edge at least once to create a profile, or update EDGE_PROFILE_DIR.",
            file=sys.stderr,
        )
        sys.exit(1)

    context = pw.chromium.launch_persistent_context(
        str(EDGE_PROFILE_DIR),
        channel="msedge",
        headless=not headed,
        slow_mo=80,  # human-like pacing between actions
        args=["--disable-blink-features=AutomationControlled"],
    )
    # Remove the navigator.webdriver flag that bot detectors key on.
    context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    page = context.pages[0] if context.pages else context.new_page()

    # Check whether the profile already has an active Quizlet session.
    try:
        page.goto(QUIZLET_HOME, wait_until="domcontentloaded", timeout=30_000)
    except Exception as exc:
        print(f"  [load_or_create_session] Navigation error: {exc}", file=sys.stderr)

    polite_delay()

    if "/login" not in page.url:
        print("Session active — already logged into Quizlet (login skipped).")
        return context, page

    print("Not logged in — running login automation...")
    login(page, email, password)
    # Session is persisted automatically in the Edge profile; no separate file needed.
    print(f"Session saved in Edge profile: {EDGE_PROFILE_DIR.name}")
    return context, page


# ---------------------------------------------------------------------------
# Main — Plan 03-01 scope: authenticate and confirm session ready
# (Set creation and image upload arrive in plans 03-02 and 03-03)
# ---------------------------------------------------------------------------

def main() -> None:
    headed = os.environ.get("HEADED", "0") == "1"
    print(f"uploader.py starting (headless={not headed})")
    print(f"Set name: {SET_NAME!r}")

    # Load words from shared state bus
    all_entries, word_keys = load_existing_words()
    if word_keys:
        print(f"Loaded {len(all_entries)} entries from {WORDS_JSON}.")
    else:
        print(f"WARNING: {WORDS_JSON} is empty or missing — image upload pass will have nothing to do.")

    with sync_playwright() as pw:
        context, page = load_or_create_session(pw, QUIZLET_EMAIL, QUIZLET_PASSWORD)

        # Plan 03-01 scope ends here — session is authenticated and ready.
        # Plans 03-02 (set creation + import) and 03-03 (image upload) build on this.
        print("Authenticated — session ready.")

        context.close()


if __name__ == "__main__":
    main()
