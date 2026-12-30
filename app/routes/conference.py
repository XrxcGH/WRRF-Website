"""WRRF Conference sub-brand pages: the overview (this year the WRRF Workshop Series 2026), the 2025 sessions and
the archive of past conferences and Workshops. Data and the date logic live in app/data/conference_data.py."""
from __future__ import annotations

import re

from flask import Blueprint

from ..data import conference_data as cd
from ..queries import past_events
from ..views import render_page

bp = Blueprint('conference', __name__)

SESSION_TOKEN = '{sessions}'
LUNCH_BLOCK = cd.LUNCH_BLOCK      # the lunch Q&A row is listed with the sessions but is not a talk or workshop
CARD_ANCHORS = ('attend', 'present', 'volunteer')     # the sign-up cards on the overview (ids in conference.html)


def _lists() -> dict:
    try:
        from ..content_store import get_lists
        return get_lists()
    except Exception:  # a database problem must never take the page down
        return {}


def session_count(lists: dict | None = None) -> int:
    """Talks and workshops at the 2025 Conference: the session list minus the lunch Q&A. Typed nowhere else:
    the stat tiles use the {sessions} token and get this number."""
    rows = (lists if lists is not None else _lists()).get('conference_2025_sessions') or []
    return sum(1 for row in rows if str((row or {}).get('title') or '').strip()
               and str((row or {}).get('block') or '').strip().lower() != LUNCH_BLOCK)


def session_groups(rows: list[dict], topics: list[dict], times: dict | None = None) -> list[dict]:
    """Sessions chunked by time block, in list order: [{'block', 'time', 'key', 'sessions': [...]}]. Each session
    gets topic_key (the shared filter value) and the label of its topic as staff typed it in the topic list."""
    by_key = {t['key']: t for t in topics}
    groups: list[dict] = []
    index: dict[str, dict] = {}
    for raw in rows:
        s = {k: str(v or '').strip() for k, v in (raw or {}).items()}
        if not s.get('title') or s.get('show', '').lower() == 'off':
            continue
        key = cd.slug(s.get('topic'))
        s['topic_key'] = key
        s['topic_label'] = by_key[key]['label'] if key in by_key else s.get('topic', '')
        block = s.get('block') or ''
        s['is_qa'] = block.strip().lower() == LUNCH_BLOCK     # shown and counted in the list; left out of the session figure (session_count)
        s['summary_shown'] = cd.glue(s.get('summary'))        # "Session 2" and "vision-language" never split across lines
        g = index.get(block)
        if g is None:
            g = {'block': block, 'time': (times or {}).get(block) or s.get('time', ''), 'key': cd.slug(block) or 'other',
                 'sessions': []}
            index[block] = g
            groups.append(g)
        elif not g['time'] and s.get('time'):
            g['time'] = s['time']
        s['time'] = g['time']
        g['sessions'].append(s)
    for g in groups:      # each card knows how many cards share its block, so the page can balance the rows
        for s in g['sessions']:
            s['block_count'] = len(g['sessions'])
    return groups


def used_topics(groups: list[dict], topics: list[dict]) -> list[dict]:
    """The shared filters that at least one of these sessions uses, in the shared order."""
    used = {s['topic_key'] for g in groups for s in g['sessions']}
    return [t for t in topics if t['key'] in used]


def _past_conference_events(known: set[int]) -> list[dict]:
    """A past Conference event staff added for a year the archive list lacks (the Workshop Series has its own card)."""
    out = []
    try:
        for event in past_events():
            if event.get('kind') != 'conference' and 'conference' not in (event.get('title') or '').lower():
                continue
            if 'workshop series' in (event.get('title') or '').lower():
                continue
            m = re.match(r'(\d{4})', event.get('starts_on') or '')
            year = int(m.group(1)) if m else None
            if not year or year in known:
                continue
            known.add(year)
            out.append({'year': year, 'series': 'conference', 'name': event.get('title') or '', 'status': 'held',
                        'dates': event.get('date_label') or '', 'venue': event.get('location') or '', 'city': '',
                        'state': '', 'host': '', 'organizer': '', 'format': '', 'theme': '',
                        'notes': event.get('description') or '', 'page': event.get('url') or '', 'public': True})
    except Exception:
        pass
    return out


@bp.app_context_processor
def _series_helpers() -> dict:
    """conference_series_over() for the sub-brand bar (partials/subbrand.html): True once every dated Workshop Series
    day is behind us in California time, the same clock and rule the overview page uses."""
    def conference_series_over() -> bool:
        try:
            return cd.series_over(cd.series_days(_lists()))
        except Exception:      # a bad row must never take a page down: show every link
            return False
    def conference_link_gone(url) -> bool:
        """True for a menu link whose target on the overview is gone or closed: /conference#present once every
        proposal deadline has passed (the call for presenters is over), and the attend, present, and volunteer
        cards once the whole series is over. The header menu (partials/nav.html) leaves such a row out, the same
        way the sub-brand bar drops its sign-up rows after the last day."""
        try:
            path, _, anchor = str(url or '').partition('#')
            if (path.rstrip('/') or '/') != '/conference' or anchor not in CARD_ANCHORS:
                return False
            days = cd.series_days(_lists())
            return cd.series_over(days) or (anchor == 'present' and cd.proposals_closed(days))
        except Exception:      # a bad row must never take a page down: show every link
            return False
    return {'conference_series_over': conference_series_over, 'conference_link_gone': conference_link_gone}


@bp.get('/conference')
def index():
    lists = _lists()
    now = cd.site_now()
    days = cd.series_days(lists, now)
    over = cd.series_over(days)
    extra = {}
    if over:      # the recap has its own search and link preview description (the days are no longer "this year")
        try:
            from ..content_store import get_blocks
            recap = str(get_blocks().get('meta_conference_over_description') or '').strip()
            if recap:
                extra['meta_description'] = recap
        except Exception:
            pass
    nxt = cd.first_upcoming_day(days, now)
    return render_page('pages/conference.html', section='conference', days=days, series_over=over,
                       call_closed=cd.proposals_closed(days), next_day=nxt, next_live=cd.day_is_on(nxt, now),
                       session_count=session_count(lists), **extra)


@bp.get('/conference/2025')
def sessions_2025():
    lists = _lists()
    topics = cd.topics(lists)
    times = {r.get('title'): r.get('time') for r in lists.get('conference_2025_schedule') or [] if r.get('title')}
    groups = session_groups(lists.get('conference_2025_sessions') or [], topics, times)
    days = cd.series_days(lists)
    return render_page('pages/conference-2025.html', section='conference', session_count=session_count(lists),
                       groups=groups, topics=used_topics(groups, topics),
                       series_over=cd.series_over(days), call_closed=cd.proposals_closed(days))


@bp.get('/conference/archive')
def archive():
    lists = _lists()
    topics = cd.topics(lists)
    count = session_count(lists)
    years = cd.public_years(lists)
    sessions = cd.archive_sessions(lists)
    for y in years:
        y['notes'] = y['notes'].replace(SESSION_TOKEN, str(count))
        mine = [s for s in sessions if s.get('year') == str(y['year'])]
        y['groups'] = session_groups(mine, topics)
        y['topics'] = used_topics(y['groups'], topics)
        y['count'] = count if y['year'] == 2025 and y['page'] else sum(len(g['sessions']) for g in y['groups'])
        y['blocked'] = any(g['block'] for g in y['groups'])
    conference = [y for y in years if y['series'] == 'conference' and (y['dates'] or y['venue'] or y['notes'] or y['page'])]
    conference += _past_conference_events({y['year'] for y in years})
    conference.sort(key=lambda y: y['year'], reverse=True)
    workshops = [y for y in years if y['series'] == 'workshops' and (y['dates'] or y['groups'])]
    listed = [y for y in conference if y.get('groups') and y.get('blocked') and not y['page']]
    series = cd.series_days(lists)
    return render_page('pages/conference-archive.html', section='conference', years=conference, workshops=workshops,
                       session_years=listed, days=series, series_over=cd.series_over(series))
