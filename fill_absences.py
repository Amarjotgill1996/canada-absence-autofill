"""
Canadian Citizenship Physical Presence Calculator
Absence Auto-Fill — Generic Script

Automates filling absence entries on:
  https://eservices.cic.gc.ca/rescalc/rescalcwizard.do

Quick start:
  1. Copy absences_sample.csv → absences.csv and fill in your dates
  2. Set DRY_RUN = True, run the script, verify 3 entries fill correctly
  3. Set DRY_RUN = False and run again to submit for real
"""

import csv
import time
import random
import os
import logging
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

# ═══════════════════════════════════════════════════════════════
# CONFIG — edit these before running
# ═══════════════════════════════════════════════════════════════
DRY_RUN          = True     # True = fill fields but never click Add Absence
DRY_RUN_LIMIT    = 3        # How many entries to fill in dry run (0 = all)

ABSENCES_CSV     = "absences.csv"   # Your absence dates (see absences_sample.csv)

# Country dropdown value from the Physical Presence Calculator form.
# To find your country: right-click the Destination dropdown → Inspect,
# then look for <option value="...">Country Name</option>
# Common values: 461 = United States of America, 101 = France, 120 = United Kingdom
COUNTRY_VALUE    = "461"            # Default: United States of America

REASON           = "work"           # Reason text shown in the Reason field (max 400 chars)

SAVE_EVERY       = 20       # Click the Save button every N entries
MAX_ERRORS       = 3        # Circuit breaker: stop after N consecutive failures

PROGRESS_FILE    = "progress.txt"
AUTH_FILE        = "auth.json"
SCREENSHOT_DIR   = "screenshots"
LOG_FILE         = "absences_log.txt"
FORM_URL         = "https://eservices.cic.gc.ca/rescalc/rescalcwizard.do"

# Humanized delays (seconds) — keeps behaviour human-like
DELAY_BETWEEN_FIELDS  = lambda: random.uniform(0.3, 0.8)
DELAY_BETWEEN_ENTRIES = lambda: random.uniform(4.0, 8.0)


# ═══════════════════════════════════════════════════════════════
# LOGGING
# ═══════════════════════════════════════════════════════════════
os.makedirs(SCREENSHOT_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger()


# ═══════════════════════════════════════════════════════════════
# CSV LOADER
# ═══════════════════════════════════════════════════════════════
def load_absences(csv_path: str) -> list[tuple[str, str]]:
    """
    Load absence date pairs from a CSV file.

    Expected CSV columns (header required):
        from_date,to_date
        2022-01-02,2022-01-10
        2022-01-12,2022-01-14
        ...

    Dates must be in YYYY-MM-DD format.
    Returns a list of (from_date, to_date) tuples.
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(
            f"\n  ❌  Absences file not found: '{csv_path}'\n"
            f"  Copy absences_sample.csv → absences.csv and fill in your dates.\n"
        )
    rows = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, start=1):
            fd = row.get("from_date", "").strip()
            td = row.get("to_date", "").strip()
            if not fd or not td:
                log.warning(f"  ⚠  Row {i} in CSV is missing from_date or to_date — skipping")
                continue
            rows.append((fd, td))
    if not rows:
        raise ValueError(f"No valid rows found in '{csv_path}'. Check the file format.")
    return rows


# ═══════════════════════════════════════════════════════════════
# INTERACTIVE HELPER
# ═══════════════════════════════════════════════════════════════
def wait_for_user(prompt: str, auto_delay: int = 5):
    """
    In an interactive terminal: wait for the user to press Enter.
    When stdin is not a TTY (e.g. piped or automated): auto-proceed
    after `auto_delay` seconds so the user has time to act in the browser.
    """
    log.info(prompt)
    try:
        input()
    except EOFError:
        log.info(f"  [Non-interactive — waiting {auto_delay}s before continuing]")
        for remaining in range(auto_delay, 0, -5):
            log.info(f"  ... {remaining}s")
            time.sleep(min(5, remaining))


# ═══════════════════════════════════════════════════════════════
# PROGRESS TRACKER
# ═══════════════════════════════════════════════════════════════
def load_progress() -> int:
    """Return 0-based index of last successfully completed entry, or -1."""
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE) as f:
            return int(f.read().strip())
    return -1


def save_progress(index: int):
    with open(PROGRESS_FILE, "w") as f:
        f.write(str(index))


# ═══════════════════════════════════════════════════════════════
# BROWSER SETUP
# ═══════════════════════════════════════════════════════════════
def setup_browser(playwright):
    """Launch Chromium. Loads saved auth state if auth.json is present."""
    browser = playwright.chromium.launch(headless=False, slow_mo=50)
    if os.path.exists(AUTH_FILE):
        log.info(f"  Loading saved auth state from {AUTH_FILE}")
        context = browser.new_context(storage_state=AUTH_FILE)
    else:
        context = browser.new_context()
    page = context.new_page()
    return browser, context, page


# ═══════════════════════════════════════════════════════════════
# SESSION KEEP-ALIVE
# ═══════════════════════════════════════════════════════════════
def keep_alive(page):
    """Press Shift to reset the idle timeout counter without changing anything."""
    try:
        page.keyboard.press("Shift")
    except Exception:
        pass


def handle_session_popup(page):
    """Dismiss 'Continue Session?' popup if it appears."""
    try:
        btn = page.locator(
            "button:has-text('Continue'), button:has-text('Yes'), a:has-text('Continue session')"
        )
        if btn.count() > 0:
            btn.first.click()
            log.info("  🔄 Session popup dismissed")
            time.sleep(1)
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════════
# SAVE BUTTON
# ═══════════════════════════════════════════════════════════════
def click_save(page):
    """Click the Save button to persist progress on the server."""
    try:
        page.locator("input[name='saveapp']").first.click()
        log.info("  💾 Save clicked — progress saved to server")
        time.sleep(3)
    except Exception as e:
        log.warning(f"  ⚠  Save button not clicked: {e}")


# ═══════════════════════════════════════════════════════════════
# ERROR DETECTION
# ═══════════════════════════════════════════════════════════════
def check_for_errors(page) -> bool:
    """Return True if a WET validation error banner is visible."""
    try:
        error = page.locator(".alert-danger, .wb-frmvld-msg, [class*='error'], [class*='alert']")
        if error.count() > 0 and error.first.is_visible():
            return True
    except Exception:
        pass
    return False


# ═══════════════════════════════════════════════════════════════
# FILL ONE ABSENCE
# ═══════════════════════════════════════════════════════════════
def fill_one(page, dep: str, ret: str) -> bool:
    """
    Fill one absence row using JS injection for WET-BOEW date fields.
    In DRY_RUN mode: fills all fields and takes a screenshot, but does NOT
    click Add Absence.
    """
    handle_session_popup(page)

    # 1. Country / Destination dropdown
    page.select_option("#absenDestination", value=COUNTRY_VALUE)
    page.evaluate("document.querySelector('#absenDestination').dispatchEvent(new Event('change', {bubbles: true}))")
    time.sleep(DELAY_BETWEEN_FIELDS())

    # 2. From date — inject via JS to bypass WET-BOEW datepicker overlay
    page.evaluate(f"""
        var el = document.getElementById('absenceFromDate');
        el.value = '{dep}';
        el.dispatchEvent(new Event('input',  {{bubbles: true}}));
        el.dispatchEvent(new Event('change', {{bubbles: true}}));
    """)
    time.sleep(DELAY_BETWEEN_FIELDS())

    # 3. To date — same JS injection
    page.evaluate(f"""
        var el = document.getElementById('absenceToDate');
        el.value = '{ret}';
        el.dispatchEvent(new Event('input',  {{bubbles: true}}));
        el.dispatchEvent(new Event('change', {{bubbles: true}}));
    """)
    time.sleep(DELAY_BETWEEN_FIELDS())

    # 4. Reason field — plain <textarea> (only one on the form)
    reason_el = page.locator("textarea").first
    reason_el.fill(REASON)
    page.evaluate("document.querySelector('textarea').dispatchEvent(new Event('change', {bubbles: true}))")
    time.sleep(DELAY_BETWEEN_FIELDS())

    # 5. DRY RUN — screenshot then return without clicking Add Absence
    if DRY_RUN:
        ts  = datetime.now().strftime("%H%M%S")
        img = os.path.join(SCREENSHOT_DIR, f"dryrun_{dep}_{ts}.png")
        try:
            page.screenshot(path=img)
            log.info(f"  [DRY RUN] Screenshot: {img}")
        except Exception as e:
            log.warning(f"  [DRY RUN] Screenshot failed: {e}")
        log.info("  [DRY RUN] Would click Add Absence — skipping")
        return True

    # 6. Click Add Absence
    page.locator("input[name='add.abs']").click()
    time.sleep(random.uniform(2.5, 3.5))

    # 7. Check for validation errors
    if check_for_errors(page):
        return False

    return True


# ═══════════════════════════════════════════════════════════════
# MAIN LOOP
# ═══════════════════════════════════════════════════════════════
def main_loop(page, context, absences: list, start_index: int):
    success          = 0
    consecutive_errs = 0
    failed           = []
    total            = len(absences)

    for i in range(start_index, total):
        dep, ret  = absences[i]
        entry_num = i + 1

        # Dry run entry cap
        if DRY_RUN and DRY_RUN_LIMIT > 0 and (i - start_index) >= DRY_RUN_LIMIT:
            log.info(f"[DRY RUN] Limit of {DRY_RUN_LIMIT} entries reached. Stopping.")
            break

        log.info(f"[{entry_num:>3}/{total}]  {dep}  →  {ret}")

        # Keep-alive ping every 10 entries
        if entry_num % 10 == 0:
            keep_alive(page)

        try:
            ok = fill_one(page, dep, ret)
        except Exception as e:
            ok  = False
            ts  = datetime.now().strftime("%H%M%S")
            img = os.path.join(SCREENSHOT_DIR, f"error_{entry_num}_{ts}.png")
            try:
                page.screenshot(path=img)
                log.error(f"  ❌ Exception: {e} — screenshot: {img}")
            except Exception:
                log.error(f"  ❌ Exception: {e}")

        if ok:
            log.info(f"  ✅ Added")
            success          += 1
            consecutive_errs  = 0
            save_progress(i)

            # Periodic save to server
            if entry_num % SAVE_EVERY == 0:
                log.info(f"  — {SAVE_EVERY} entries done, saving...")
                click_save(page)

            delay = DELAY_BETWEEN_ENTRIES()
            log.info(f"  ⏳ Waiting {delay:.1f}s")
            time.sleep(delay)

        else:
            log.warning(f"  ❌ Failed — {dep} → {ret}")
            failed.append((dep, ret))
            consecutive_errs += 1

            if consecutive_errs >= MAX_ERRORS:
                log.error(f"  🛑 CIRCUIT BREAKER: {MAX_ERRORS} consecutive errors. Stopping.")
                ts  = datetime.now().strftime("%H%M%S")
                img = os.path.join(SCREENSHOT_DIR, f"circuit_break_{ts}.png")
                try:
                    page.screenshot(path=img)
                except Exception:
                    pass
                break

    return success, failed


# ═══════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════
def main():
    # Load absences from CSV
    absences = load_absences(ABSENCES_CSV)

    log.info("=" * 60)
    log.info("Canadian Citizenship — Absence Auto-Fill")
    log.info(f"Mode            : {'🧪 DRY RUN' if DRY_RUN else '🚀 LIVE'}")
    log.info(f"CSV             : {ABSENCES_CSV}")
    log.info(f"Total entries   : {len(absences)}")
    log.info(f"Country value   : {COUNTRY_VALUE}")
    log.info(f"Reason          : {REASON}")
    log.info(f"Save every      : {SAVE_EVERY} entries")
    log.info(f"Circuit breaker : {MAX_ERRORS} consecutive errors")
    log.info("=" * 60)

    # Resume from last saved progress
    last_done   = load_progress()
    start_index = last_done + 1
    if start_index > 0:
        log.info(f"Resuming from entry {start_index + 1} (last completed: {last_done + 1})")
    else:
        log.info("Starting from the beginning")

    log.info("")
    log.info("ACTION REQUIRED:")
    log.info("  1. Make sure you are logged in to the Physical Presence Calculator")
    log.info("  2. Navigate to the ABSENCES section of the wizard")
    wait_for_user("  Press Enter when ready...", auto_delay=10)

    with sync_playwright() as p:
        browser, context, page = setup_browser(p)
        page.goto(FORM_URL)
        log.info(f"  Page loaded: {page.title()}")

        # First run: save auth state after manual login
        if not os.path.exists(AUTH_FILE):
            wait_for_user(
                "  Log in manually, then press Enter to save your session...",
                auto_delay=180
            )
            context.storage_state(path=AUTH_FILE)
            log.info(f"  Auth state saved to {AUTH_FILE}")

        wait_for_user(
            "  Navigate to the Absences section, then press Enter to start filling...",
            auto_delay=120
        )

        success, failed = main_loop(page, context, absences, start_index)

        # Final save
        log.info("Clicking final Save...")
        click_save(page)

        log.info("")
        log.info("=" * 60)
        log.info(f"✅ Success  : {success}")
        log.info(f"❌ Failed   : {len(failed)}")
        if failed:
            for dep, ret in failed:
                log.info(f"   {dep} → {ret}")
        log.info(f"📄 Full log : {LOG_FILE}")
        log.info(f"📸 Errors   : {SCREENSHOT_DIR}/")
        log.info("=" * 60)

        wait_for_user("Press Enter to close browser...", auto_delay=10)
        browser.close()


if __name__ == "__main__":
    main()
