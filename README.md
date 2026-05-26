# Canada Citizenship — Absence Auto-Fill

Automates filling absence entries on the **Canadian Physical Presence Calculator**:  
`https://eservices.cic.gc.ca/rescalc/rescalcwizard.do`

Handles the WET-BOEW jQuery Mobile datepicker overlays, session timeouts, periodic saves, auto-resume on crash, and screenshots on failure — so you can fill hundreds of entries without babysitting the browser.

---

## Features

| Feature | Detail |
|---|---|
| **CSV-driven** | Put your dates in `absences.csv` — no code editing |
| **Dry run mode** | Fills every field but never clicks Add Absence |
| **Auto-resume** | `progress.txt` tracks last entry — just re-run if it crashes |
| **Saved login** | `auth.json` saves your session — skips login on reruns |
| **WET datepicker fix** | Dates injected via JavaScript to bypass the calendar overlay |
| **Session keep-alive** | Shift keypress every 10 entries resets the idle timer |
| **Session popup** | Auto-clicks "Continue" if a timeout popup appears |
| **Periodic save** | Clicks Save every 20 entries (configurable) |
| **Humanized delays** | 4–8 s between entries, 0.3–0.8 s between fields |
| **Circuit breaker** | Stops after 3 consecutive errors to prevent runaway failures |
| **Auto-screenshot** | Saves a PNG to `screenshots/` on any error |
| **Full log** | Every entry result written to `absences_log.txt` |

---

## Requirements

- Python 3.10+
- A [Canadian government account](https://www.canada.ca/en/immigration-refugees-citizenship/services/canadian-citizenship/become-citizen/eligibility/physical-presence-calculator.html) with an in-progress Physical Presence Calculator application

---

## Installation

```bash
pip install playwright
playwright install chromium
```

---

## Quick Start

### 1. Prepare your absence dates

Copy the sample file and fill in your own dates:

```bash
cp absences_sample.csv absences.csv
```

Edit `absences.csv` — one absence per row, dates in `YYYY-MM-DD` format:

```csv
from_date,to_date
2022-01-02,2022-01-10
2022-01-12,2022-01-14
2022-03-05,2022-03-08
```

`from_date` = the date you **left Canada**.  
`to_date` = the date you **returned to Canada**.

### 2. Configure (optional)

Open `fill_absences.py` and adjust the config block at the top:

```python
COUNTRY_VALUE = "461"    # 461 = United States of America (see below for others)
REASON        = "work"   # Text entered in the Reason field
SAVE_EVERY    = 20       # Click Save every N entries
```

**Finding your country value:**  
On the Physical Presence Calculator absences page, right-click the **Destination** dropdown → *Inspect*, then look for the correct `<option value="...">` tag.

Common values:

| Country | Value |
|---|---|
| United States of America | `461` |
| United Kingdom | `120` |
| France | `101` |
| Mexico | `166` |
| India | `115` |

### 3. Dry run (mandatory first step)

```python
# fill_absences.py
DRY_RUN       = True
DRY_RUN_LIMIT = 3        # fills 3 entries then stops
```

```bash
python fill_absences.py
```

The browser will open. Log in when prompted, then navigate to the **Absences** section and press Enter. Watch that:

- ✅ Destination = your country
- ✅ From date = correct `YYYY-MM-DD`
- ✅ To date = correct `YYYY-MM-DD`
- ✅ Reason = your reason text
- ✅ **Add Absence is NOT clicked**

Screenshots are saved to `screenshots/dryrun_*.png` so you can inspect each filled form.

### 4. Go live

Once the dry run looks correct, **delete `progress.txt`** (so the live run starts from entry 1), then change:

```python
DRY_RUN = False
```

```bash
# Delete the dry-run progress tracker first!
del progress.txt        # Windows
rm progress.txt         # Mac / Linux

python fill_absences.py
```

Watch the first 10 entries submit. You should see each row appear in the summary table at the top of the page. Then you can step away and let it run.

---

## Resuming After a Crash

Just run `python fill_absences.py` again. `progress.txt` stores the last successfully completed entry index — the script picks up exactly where it left off.

To restart from the beginning, delete `progress.txt`.

---

## Files Created at Runtime

| File | Purpose |
|---|---|
| `absences.csv` | **Your input** — absence dates (you create this) |
| `progress.txt` | Last completed entry index (auto-resume) |
| `auth.json` | Saved browser session (skips manual login on reruns) |
| `absences_log.txt` | Full log of every entry result |
| `screenshots/` | Auto-screenshots on errors + dry run verification |

> **Note:** `absences.csv` and `auth.json` contain personal data — they are in `.gitignore` and will not be committed.

---

## Configuration Reference

| Variable | Default | Description |
|---|---|---|
| `DRY_RUN` | `True` | `True` = fill fields only, never submit |
| `DRY_RUN_LIMIT` | `3` | Entries to process in dry run (`0` = no limit) |
| `ABSENCES_CSV` | `"absences.csv"` | Path to your dates file |
| `COUNTRY_VALUE` | `"461"` | Destination dropdown value |
| `REASON` | `"work"` | Text for the Reason field |
| `SAVE_EVERY` | `20` | Click Save button every N entries |
| `MAX_ERRORS` | `3` | Circuit breaker threshold |

---

## Troubleshooting

**Date fields not filling?**  
The site uses WET-BOEW jQuery datepicker overlays. The script bypasses these via JavaScript. If dates still don't fill, run this in the browser console to test manually:
```javascript
var el = document.getElementById('absenceFromDate');
el.value = '2022-01-02';
el.dispatchEvent(new Event('change', {bubbles: true}));
```

**Session timeout popup?**  
The script handles this automatically. If it still times out, reduce `SAVE_EVERY` from `20` to `10`.

**Wrong country selected?**  
Find your country's `value` attribute by inspecting the `#absenDestination` dropdown on the form, then update `COUNTRY_VALUE` in the config.

**Script crashed mid-way?**  
Just re-run. `progress.txt` will resume from the last successful entry. Check `absences_log.txt` and `screenshots/` to see what failed.

**Want to restart from scratch?**  
Delete `progress.txt`. The script will start from entry 1.

---

## Windows Setup Notes

Before a long run:
- **Power & Sleep** → set to *Never* (prevents sleep mid-run)
- **Windows Update** → pause for 7 days
- **Focus Assist** → turn off

---

## License

MIT
