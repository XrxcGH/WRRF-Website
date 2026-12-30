"""Home page.

Everything dated on the page comes from the events table (Staff, Events):
  next_tiles     two sub-brand tiles, CalGames then the WRRF Conference, each with the next upcoming event of that
                 kind (or None), a status ('live', 'dated', 'tba' or 'none'), the countdown instants, and the most
                 recent past event of that kind ('last'), so an undated tile still says what is known
  calendar_rows  the next three upcoming events that are not already in a tile, so the preview never repeats the
                 strip above it. Past events are not topped up: the tiles already say when each was last held, and
                 an empty preview turns into a compact "subscribe to the calendar" band instead of stale cards
  webcal_url     the subscribable calendar feed, for that band

Template filter: keep_compounds (a hyphenated term such as "K-16" or "low-pressure" never breaks across two lines).
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from flask import Blueprint, request, url_for
from markupsafe import Markup, escape

from ..content_store import get_blocks
from ..data.conference_data import pacific_today
from ..queries import past_events, upcoming_events
from ..views import event_date_parts, render_page

bp = Blueprint('home', __name__)

TILE_KINDS = ('calgames', 'conference')

# A hyphenated term ("K-16", "low-pressure", "off-season", "volunteer-run") is one unit: a line may break before or
# after it, never at its hyphen. Barlow has no non-breaking hyphen glyph, so the term is wrapped, not respelled.
_TAG = re.compile(r'(<[^>]*>)')
_COMPOUND = re.compile(r'(?<![\w-])\w+(?:-\w+)+(?![\w-])')
COMPOUND_MAX = 22    # a longer run may still break, so it can never push a phone layout wide


@bp.app_template_filter('keep_compounds')
def keep_compounds(value) -> Markup:
    """Text with every hyphenated term kept on one line. Takes plain staff text (escaped here) or markup that is
    already safe (`{{ blocks.home_intro_html|rich|keep_compounds }}`); only the text between tags is touched, so a
    class name or a link address with a hyphen in it stays as it is. Only for element content."""
    if value is None or value == '':
        return Markup('')
    parts = _TAG.split(str(escape(value)))

    def keep(m):
        term = m.group(0)
        return f'<span class="nowrap">{term}</span>' if len(term) <= COMPOUND_MAX else term
    for i in range(0, len(parts), 2):   # even items are text, odd items are tags
        parts[i] = _COMPOUND.sub(keep, parts[i])
    return Markup(''.join(parts))
CALENDAR_ROWS = 3
PAST_LOOKBACK = 12


def event_kind(ev: dict) -> str:
    """The kind staff chose for the event (calgames, conference, workshop, meeting, other). Only a row saved
    before kinds existed is guessed from its title, so a deadline such as "CalGames registration opens", filed
    under "other", never takes over the CalGames tile."""
    kind = (ev.get('kind') or '').strip().lower()
    if kind:
        return kind
    title = (ev.get('title') or '').lower().replace(' ', '')
    if 'calgames' in title:
        return 'calgames'
    if 'conference' in title:
        return 'conference'
    return 'other'


def _nth_sunday(year: int, month: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))


def pacific_offset(day: date) -> str:
    """UTC offset in California on that day: daylight time runs from the second Sunday of March to the first
    Sunday of November. Written out so the site needs no time zone database."""
    return '-07:00' if _nth_sunday(day.year, 3, 2) <= day < _nth_sunday(day.year, 11, 1) else '-08:00'


def _day(value) -> date | None:
    try:
        return date.fromisoformat(str(value).strip()[:10]) if value else None
    except ValueError:
        return None


def tile_for(kind: str, events: list[dict], today: date, past: list[dict] | None = None) -> dict:
    """The next upcoming event of one kind, ready for a home page tile. `past` (most recent first) gives the
    tile its "last held" fact while the next event has no date."""
    ev = next((e for e in events if event_kind(e) == kind), None)
    last = next((e for e in (past or []) if event_kind(e) == kind and _day(e.get('starts_on'))), None)
    tile = {'kind': kind, 'event': ev, 'status': 'none', 'parts': None, 'countdown': '', 'countdown_end': '',
            'last': last}
    if not ev:
        return tile
    start, end = _day(ev.get('starts_on')), _day(ev.get('ends_on'))
    if start and end and end < start:
        start, end = end, start
    tile['parts'] = event_date_parts(ev)
    if not start:
        tile['status'] = 'tba'
        return tile
    end = end or start
    tile['status'] = 'live' if start <= today <= end else 'dated'
    tile['countdown'] = f'{start.isoformat()}T00:00:00{pacific_offset(start)}'
    tile['countdown_end'] = f'{end.isoformat()}T23:59:59{pacific_offset(end)}'
    if kind == 'conference':
        # a Workshop Series day has a start time: count to it, as the Conference page and the Calendar do
        from ..data import conference_data as cd
        day = cd.event_instants(ev)
        if day:
            tile['countdown'], tile['countdown_end'] = day['start'], day['end']
    return tile


def calendar_rows(events: list[dict], tiles: list[dict], limit: int = CALENDAR_ROWS) -> list[dict]:
    shown = {t['event']['id'] for t in tiles if t['event'] and t['event'].get('id') is not None}
    return [{'event': e, 'past': False} for e in events if e.get('id') not in shown][:limit]


def webcal_url() -> str:
    """The calendar feed as a webcal:// link (the calendar page's subscribe button uses the same form)."""
    try:
        feed = request.url_root.rstrip('/') + url_for('calendar_ics.feed')
    except Exception:  # the feed route is switched off: the band keeps its other button
        return ''
    return 'webcal://' + feed.split('://', 1)[-1]


@bp.get('/')
def index():
    today = pacific_today()
    events = upcoming_events()
    past = past_events(limit=PAST_LOOKBACK)
    tiles = [tile_for(kind, events, today, past) for kind in TILE_KINDS]
    # with the strip switched off, its events belong in the calendar preview instead
    strip_on = get_blocks().get('home_next_show') == 'on'
    return render_page('pages/home.html', section=None, next_tiles=tiles,
                       calendar_rows=calendar_rows(events, tiles if strip_on else []), webcal_url=webcal_url())
