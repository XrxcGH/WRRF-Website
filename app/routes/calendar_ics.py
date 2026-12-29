"""Calendar extras: the data behind /calendar and its iCalendar downloads.

    GET /calendar.ics                one subscribable feed of every dated, not cancelled event
    GET /calendar/<id>.ics           a single event, for the "Add to calendar" links

`calendar_context()` is called by the /calendar view in resources.py. Events are all-day entries (WRRF dates carry no
times), written as RFC 5545 text with CRLF line endings and lines folded at 75 octets. Events without a start date
cannot go in a calendar, so they are left out of the feed and answer 404 on their own address.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

from flask import Blueprint, Response, abort, current_app, request

from .. import db
from ..content_store import get_blocks
from ..data.conference_data import pacific_today
from ..queries import past_events, upcoming_events
from ..sanitize import safe_url
from ..views import _parse_date, pacific_iso

bp = Blueprint('calendar_ics', __name__)

PRODID = '-//Western Region Robotics Forum//Website calendar//EN'
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']
PAST_LIMIT = 30


# --------------------------------------------------------------------------- event helpers
def event_kind(ev: dict) -> str:
    """calgames | conference | other, from the staff-set kind, else from the title."""
    kind = (ev.get('kind') or '').strip().lower()
    if kind in ('calgames', 'conference'):
        return kind
    title = (ev.get('title') or '').lower()
    if kind in ('', 'other'):
        if 'calgames' in title:
            return 'calgames'
        if 'conference' in title:
            return 'conference'
    return 'other'


def _span(ev: dict) -> tuple[date | None, date | None]:
    start = _parse_date(ev.get('starts_on'))
    end = _parse_date(ev.get('ends_on')) or start
    if start and end and end < start:
        start, end = end, start
    return start, end


def _decorate(ev: dict, when: str, today: date) -> dict:
    start, end = _span(ev)
    out = dict(ev)
    out['kind_key'] = event_kind(ev)
    out['when'] = when
    out['dated'] = start is not None
    out['cancelled'] = (ev.get('status') or '').lower() == 'cancelled'
    out['live'] = bool(when == 'upcoming' and start and start <= today <= (end or start))
    out['ics_path'] = f'/calendar/{ev["id"]}.ics' if start and not out['cancelled'] else ''
    return out


def _months_ahead(events: list[dict], today: date, count: int = 12) -> list[dict]:
    """A 12 month ribbon starting this month; each dated event sits in every month it touches."""
    months = []
    y, m = today.year, today.month
    for i in range(count):
        months.append({'index': i, 'year': y, 'month': m, 'short': MONTHS[m - 1][:3], 'long': MONTHS[m - 1],
                       'is_now': i == 0, 'events': []})
        m += 1
        if m > 12:
            m, y = 1, y + 1
    lookup = {(x['year'], x['month']): x for x in months}
    for ev in events:
        start, end = _span(ev)
        if not start:
            continue
        y, m = start.year, start.month
        for _ in range(12):
            cell = lookup.get((y, m))
            if cell is not None:
                cell['events'].append({'id': ev['id'], 'title': ev['title'], 'kind_key': ev['kind_key'],
                                       'day': start.day if (start.year, start.month) == (y, m) else ''})
            if (y, m) >= (end.year, end.month):
                break
            m += 1
            if m > 12:
                m, y = 1, y + 1
    return months


def calendar_context() -> dict:
    """Everything pages/calendar.html needs: events decorated for filtering, the next event, the ribbon, feed links."""
    today = pacific_today()
    upcoming = [_decorate(e, 'upcoming', today) for e in upcoming_events()]
    past = [_decorate(e, 'past', today) for e in past_events(limit=PAST_LIMIT)]
    dated = [e for e in upcoming if e['dated'] and not e['cancelled']]
    next_event = dated[0] if dated else next((e for e in upcoming if not e['cancelled']), None)
    countdown = None
    if next_event and next_event['dated']:
        start, end = _span(next_event)
        countdown = {'start': pacific_iso(start, '00:00:00'), 'end': pacific_iso(end, '23:59:59')}  # California time
        if next_event.get('kind_key') == 'conference':
            # a Workshop Series day has a start time: count to it, as the Conference page and Home do
            from ..data import conference_data as cd
            countdown = cd.event_instants(next_event) or countdown
    root = request.url_root.rstrip('/')
    return {
        'upcoming': upcoming,
        'past': past,
        'all_events': upcoming + past,
        'next_event': next_event,
        'countdown': countdown,
        'months': _months_ahead(dated, today),
        'undated': [e for e in upcoming if not e['dated'] and not e['cancelled']],
        'feed_url': root + '/calendar.ics',
        'webcal_url': 'webcal://' + root.split('://', 1)[-1] + '/calendar.ics',
        'today': today,
    }


# --------------------------------------------------------------------------- iCalendar text
def _esc(text: str) -> str:
    return (str(text).replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,')
            .replace('\r\n', '\\n').replace('\n', '\\n').replace('\r', '\\n'))


def _fold(line: str) -> str:
    """Fold a content line at 75 octets without splitting a character."""
    out, used, limit = [], 0, 75
    chunk = ''
    for ch in line:
        size = len(ch.encode('utf-8'))
        if used + size > limit:
            out.append(chunk)
            chunk, used, limit = '', 1, 75  # the continuation line starts with one space
        chunk += ch
        used += size
    out.append(chunk)
    return '\r\n '.join(out)


def _absolute(url: str) -> str:
    url = safe_url(url or '')
    if not url or not url.startswith('/'):
        return url
    base = (current_app.config.get('SITE_URL') or request.url_root).rstrip('/')
    return base + url


def _uid_host() -> str:
    return urlsplit(current_app.config.get('SITE_URL') or request.url_root).hostname or 'wrrf.org'


def _vevent(ev: dict, stamp: str) -> list[str] | None:
    start, end = _span(ev)
    if not start:
        return None
    end = (end or start) + timedelta(days=1)  # all-day DTEND is exclusive
    lines = ['BEGIN:VEVENT', f'UID:wrrf-event-{ev["id"]}@{_uid_host()}', f'DTSTAMP:{stamp}',
             f'DTSTART;VALUE=DATE:{start:%Y%m%d}', f'DTEND;VALUE=DATE:{end:%Y%m%d}',
             f'SUMMARY:{_esc(ev.get("title") or "WRRF event")}']
    url = _absolute(ev.get('url') or '')
    description = (ev.get('description') or '').strip()
    if description or url:
        lines.append('DESCRIPTION:' + _esc((description + ('\n' if description and url else '') + url).strip()))
    location = (ev.get('location') or '').strip()
    if location and 'to be announced' not in location.lower():
        lines.append(f'LOCATION:{_esc(location)}')
    if url:
        lines.append(f'URL:{url}')
    lines.append('STATUS:' + ('CANCELLED' if (ev.get('status') or '').lower() == 'cancelled' else 'CONFIRMED'))
    lines += ['TRANSP:TRANSPARENT', 'END:VEVENT']
    return lines


def build_calendar(events: list[dict], name: str) -> str:
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', f'PRODID:{PRODID}', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH',
             f'X-WR-CALNAME:{_esc(name)}']
    for ev in events:
        block = _vevent(ev, stamp)
        if block:
            lines += block
    lines.append('END:VCALENDAR')
    return '\r\n'.join(_fold(line) for line in lines) + '\r\n'


def _response(body: str, filename: str, inline: bool = False) -> Response:
    resp = Response(body, mimetype='text/calendar')
    resp.headers['Content-Type'] = 'text/calendar; charset=utf-8'
    resp.headers['Content-Disposition'] = f'{"inline" if inline else "attachment"}; filename="{filename}"'
    resp.headers['Cache-Control'] = 'public, max-age=900'
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    return resp


# --------------------------------------------------------------------------- routes
@bp.get('/calendar.ics')
def feed():
    rows = db.all("SELECT * FROM events WHERE status <> 'cancelled' AND starts_on IS NOT NULL AND starts_on <> '' "
                  'ORDER BY starts_on ASC, id ASC')
    name = get_blocks().get('calendar_feed_name') or 'WRRF events'
    return _response(build_calendar(rows, name), 'wrrf-events.ics', inline=True)


@bp.get('/calendar/<int:event_id>.ics')
def single(event_id: int):
    ev = db.get('SELECT * FROM events WHERE id = ?', [event_id])
    if not ev or not _span(ev)[0]:
        abort(404)
    slug = re.sub(r'[^a-z0-9]+', '-', (ev.get('title') or 'event').lower()).strip('-')[:60] or 'event'
    return _response(build_calendar([ev], ev.get('title') or 'WRRF event'), f'wrrf-{slug}.ics')
