# Canada Citizenship Absence Auto-Fill — Claude Code Guide

## What This Project Does
Automates filling absence entries on the Canadian Physical Presence Calculator:
`https://eservices.cic.gc.ca/rescalc/rescalcwizard.do`

Absence dates are read from `absences.csv` (not hardcoded).
Country, reason, and all other settings are configurable at the top of `fill_absences.py`.

---

## Project Structure
```
fill_absences.py       Main script
absences_sample.csv    Template — copy to absences.csv and fill in your dates
README.md              Full usage guide
requirements.txt       pip dependencies
.gitignore             Excludes personal data files
```

Runtime files (not committed):
```
absences.csv           Your absence dates (from absences_sample.csv)
auth.json              Saved browser session
progress.txt           Last completed entry index (auto-resume)
absences_log.txt       Full run log
screenshots/           Error screenshots + dry run verification images
```

---

## Step 1 — Install Dependencies
```
pip install playwright
playwright install chromium
```

---

## Step 2 — Prepare absences.csv
```
cp absences_sample.csv absences.csv
```
Edit `absences.csv` with your dates in `YYYY-MM-DD` format:
```csv
from_date,to_date
2022-01-02,2022-01-10
2022-01-12,2022-01-14
```

---

## Step 3 — Configure fill_absences.py
Open `fill_absences.py` and set these at the top:
- `COUNTRY_VALUE` — dropdown value for your destination (461 = USA)
- `REASON` — text for the Reason field
- `DRY_RUN = True` for testing, `False` for live

---

## Step 4 — Dry Run (MANDATORY)
Confirm `DRY_RUN = True` and `DRY_RUN_LIMIT = 3` then run:
```
python fill_absences.py
```
Watch 3 entries fill (no Add Absence click).
Check `screenshots/dryrun_*.png` to verify all fields.

---

## Step 5 — Go Live
Delete progress.txt (dry run saved fake progress), then:
```
# Windows:  del progress.txt
# Mac/Linux: rm progress.txt
```
Change `DRY_RUN = False` and run again.

---

## Form Field IDs (confirmed by inspection)
| Field       | Selector                    | Notes                       |
|-------------|-----------------------------|-----------------------------|
| Country     | `select#absenDestination`   | value="461" for USA         |
| From date   | `input#absenceFromDate`     | JS-injected (WET bypass)    |
| To date     | `input#absenceToDate`       | JS-injected (WET bypass)    |
| Reason      | `textarea` (first/only)     | plain textarea              |
| Add Absence | `input[name='add.abs']`     | click to submit entry       |
| Save        | `input[name='saveapp']`     | .first (two on page)        |

---

## Safeguards
| Feature              | Detail                                                   |
|----------------------|----------------------------------------------------------|
| DRY_RUN              | True = fills but never clicks Add Absence                |
| Progress tracker     | progress.txt saves last index — resumes on crash         |
| Auth state           | auth.json saves login — skips manual login on reruns     |
| WET datepicker fix   | Dates injected via JS + dispatchEvent                    |
| Session keep-alive   | Shift keypress every 10 entries                          |
| Session popup        | Auto-clicks Continue if timeout popup appears            |
| Save button          | Clicks Save every 20 entries (.first to avoid duplicates)|
| Humanized delays     | 4-8s between entries, 0.3-0.8s between fields           |
| Circuit breaker      | Stops after 3 consecutive errors                         |
| Auto-screenshot      | Saved to screenshots/ on any failure                     |
| Full logging         | absences_log.txt logs every entry result                 |
