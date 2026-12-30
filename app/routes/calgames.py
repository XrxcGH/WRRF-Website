"""CalGames sub-brand pages: overview, year recaps and the archive.

Data sources: the events collection (next edition and its countdown), the staff-edited archive list
(`calgames_archive_years`, read through data.history.calgames_history: one row per year with dates, venue, game,
team count, alliances, awards and links), the gallery (photos in section CalGames, matched to a year by their
"taken on" date) and content blocks (everything else). The year recaps read the same archive row as the archive
table, so a result is typed once.
"""
from __future__ import annotations

import re

from flask import Blueprint
from markupsafe import Markup, escape

from ..data.history import (archive_stats, calgames_history, decades, find, recap_figures, top_winners,
                            venue_options)
from ..queries import upcoming_events
from ..views import event_countdown, render_page

bp = Blueprint('calgames', __name__)

_FIRST = re.compile(r'\bFIRST\b')


@bp.app_template_filter('first_em')
def first_em(value) -> Markup:
    """Escape a plain-text value (a game name, an archive note) and set the word FIRST in italics, as the brand asks
    for every FIRST in HTML copy."""
    return Markup(_FIRST.sub('<em>FIRST</em>', str(escape(value or ''))))


def is_calgames(ev: dict) -> bool:
    return ev.get('kind') == 'calgames' or 'calgames' in (ev.get('title') or '').lower().replace(' ', '')


def _events() -> list[dict]:
    return [e for e in upcoming_events() if is_calgames(e)]


def _countdown(ev: dict | None) -> dict | None:
    """data-countdown start and end in California time with its UTC offset; None without a real start date."""
    return event_countdown(ev, '08:00:00', '18:00:00')


def _photos(year: int) -> list[dict]:
    try:
        from ..cms_store import get_gallery
        photos = get_gallery(section='calgames') or []
    except Exception:
        return []
    return [p for p in photos if str(p.get('taken_on') or '').startswith(str(year))]


@bp.get('/calgames')
def index():
    history = calgames_history()
    upcoming = _events()
    nxt = upcoming[0] if upcoming else None
    return render_page('pages/calgames.html', section='calgames', upcoming_events=upcoming, next_event=nxt,
                       countdown=_countdown(nxt), history=history, recaps=[e for e in history if e['page']][:2])


def _year_page(year: int):
    history = calgames_history()
    # a year page keeps working (without its facts) even if staff remove its archive row
    row = find(history, year) or {'year': year, 'status': '', 'kind': 'tbc', 'dates': '', 'venue': '', 'location': '',
                                  'place': '', 'game': '', 'teams': '', 'notes': '', 'page': '', 'winners': [],
                                  'finalists': [], 'semifinalists': [], 'semi_groups': [], 'awards': [], 'tba_url': '',
                                  'frc_events_url': '', 'address': '', 'city': '', 'state': '', 'format': ''}
    others = [e for e in history if e['page'] and e['year'] != year][:1]
    return render_page(f'pages/calgames-{year}.html', section='calgames', year=year, row=row,
                       photos=_photos(year), others=others, figures=recap_figures(history, year))


@bp.get('/calgames/2026')
def year_2026():
    return _year_page(2026)


@bp.get('/calgames/2025')
def year_2025():
    return _year_page(2025)


@bp.get('/calgames/archive')
def archive():
    history = calgames_history()
    leaders = top_winners(history)
    top = leaders[0]['wins'] if leaders else 0
    for w in leaders:
        w['share'] = round(w['wins'] / top, 3) if top else 0
    return render_page('pages/calgames-archive.html', section='calgames', history=history, stats=archive_stats(history),
                       timeline=list(reversed(history)), leaders=leaders, venues=venue_options(history),
                       decades=decades(history))
