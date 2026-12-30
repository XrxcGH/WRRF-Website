"""A fixed site clock for tests of the dated pages (not a test module).

The public pages work out "upcoming", "past", countdowns, and the calendar ribbon from today's date (app/queries.py,
app/views.py, app/routes/home.py, app/routes/calendar_ics.py), and the Workshop Series rows are real dated events in a
fresh database (November 21, November 22, and December 6, 2026). So a test that reads those pages must not depend on the
day it runs. `freeze_today` pins the one clock they all read (WRRF_NOW, see app/data/conference_data.site_now).
"""
from __future__ import annotations

from datetime import date, timedelta

# The default clock for the dated page tests: after the Workshop Series proposal deadlines for the two Maker Nexus days
# and before the first day, so all three Series days are upcoming and dated.
TODAY = date(2026, 11, 12)

# the seeded Workshop Series 2026 days (app/data/conference_data.SERIES_EVENTS)
SERIES_TITLES = ('WRRF Workshop Series 2026: Hardware Day', 'WRRF Workshop Series 2026: Software Day',
                 'WRRF Workshop Series 2026: Business Day')
SERIES_FIRST_DAY = date(2026, 11, 21)


def freeze_today(monkeypatch, day: date = TODAY) -> date:
    """Make the whole site see `day` as today, at 9 a.m. Pacific. Every "today" reads the same clock
    (conference_data.pacific_today), so WRRF_NOW is all it takes. Returns the date."""
    monkeypatch.setenv('WRRF_NOW', f'{day.isoformat()}T09:00:00')
    return day


def days_from_today(days: int, today: date = TODAY) -> str:
    """An ISO date `days` after the frozen today."""
    return (today + timedelta(days=days)).isoformat()
