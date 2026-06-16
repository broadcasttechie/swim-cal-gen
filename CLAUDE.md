# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Flask web application that fetches swimming/leisure activity schedules from Birmingham Leisure's Legend Online Services API and lets users view them in a calendar (FullCalendar.js) or export them as `.ics` files.

## Running the App

```bash
pip install -r requirements.txt
flask run          # development server (app.py exports `app`)
gunicorn app:app   # production (as defined in Procfile)
```

Python version is pinned to **3.10.14** (`runtime.txt`).

There is no automated test suite. `test.py` and `generate.py` are manual exploration scripts, not a test framework.

## Architecture

### Request Flow

```
Browser → Flask route → Birmingham Leisure API (HTTPS/POST) → objects.py → Jinja2 template / .ics response
```

### Key Files

| File | Role |
|---|---|
| `app.py` | All Flask routes, API calls, template filter registrations, global cache |
| `objects.py` | `Activity` data model (parses API response, computes duration/datetime) |
| `templates/` | Jinja2 templates using Bootstrap 5 and FullCalendar.js |

### Routes

- `GET /` — home; lists facilities (cached in `locationscache`)
- `GET /facility/<id>` — activity selector for a facility
- `GET /facility/<id>/events` — calendar view (FullCalendar + table)
- `GET /facility/<id>/events.ics` — iCalendar download

### External API

All requests target `birminghamleisure.legendonlineservices.co.uk`. The base URL is hardcoded in `app.py`. Key endpoints:

- `GetSites` — returns list of facilities
- `GetActivities` — returns bookable activities for a site
- `GetScheduledActivities` — returns time-slotted events

Dates sent to the API use ISO 8601 with `+00:00` offset. The app treats all event times as `Europe/London`.

### Caching

`locationscache` is a module-level dict in `app.py` that stores location name lookups (ID → display name). It is populated on first use and never invalidated. There is no other caching.

### Templates

- `base.html` — navbar, Bootstrap 5 CDN, block structure
- `home.html` — facility card grid
- `facility.html` — activity checkboxes; swimming activities are grouped separately via inline logic
- `events.html` — FullCalendar initialisation + fallback HTML table

### Template Filters (registered in `app.py`)

`format_datetime` and `name_cleaner` are Jinja2 filters applied in templates to format API strings for display.

## Conventions

- **Date/time:** always parse with `dateutil.parser`; attach `Europe/London` timezone before sending to iCalendar or FullCalendar.
- **Activity grouping:** `facility.html` splits activities into "swimming" vs "other" based on name matching — keep this logic in the template, not in Python.
- **API payloads:** sent as JSON via `requests.post`; responses are plain JSON dicts — no SDK or ORM involved.
- **`locations.py`** — this file has syntax errors and is not imported anywhere; ignore or delete it.
