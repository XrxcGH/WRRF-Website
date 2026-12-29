"""Volunteer page. Its sign-up form posts to /contact with form=volunteer (see contact.py).

The page template asks `volunteer_extras()` for two facts that are not content: whether the safety card's link
resolves (so it never points at a missing page) and whether the Workshop Series is over (so the sign-up card for it
goes away by itself). A global, not route context, because the contact handler re-renders this template on errors.
"""
from __future__ import annotations

from flask import Blueprint, current_app

from ..content_store import get_blocks, get_lists
from ..data import conference_data as cd
from ..views import render_page
from .contact import blank_form

bp = Blueprint('volunteer', __name__)


def link_resolves(url: str) -> bool:
    """True when a staff-set link will not 404: an external address, a custom page, or a route this site has."""
    url = (url or '').strip()
    if url.startswith(('http://', 'https://')):
        return True
    path = url.split('#', 1)[0].split('?', 1)[0]
    if path.startswith('/p/'):
        return True
    return bool(path) and any(r.rule == path for r in current_app.url_map.iter_rules())


@bp.app_template_global('volunteer_extras')
def volunteer_extras() -> dict:
    series_next = None
    try:
        days = cd.series_days(get_lists())
        series_over = cd.series_over(days)
        # the next Workshop Series day still ahead, by the site clock (California time), with its weekday and place:
        # the same day, in the same words, as the Conference page, Home, and the Calendar
        series_next = cd.first_upcoming_day(days)
    except Exception:  # a content problem must never take the page down
        series_over = True
    return {'safety_ready': link_resolves(get_blocks().get('volunteer_safety_link_url', '')),
            'series_over': series_over, 'series_next': series_next}


@bp.get('/volunteer')
def index():
    return render_page('pages/volunteer.html', section='volunteer', form=blank_form(), form_errors=[])
