"""One website: CalGames and the Conference live at wrrf.org/calgames and wrrf.org/conference.
Everything that used to live elsewhere answers with a permanent (301) redirect, so old links keep working.

  host_redirect   requests for calgames.org or www.calgames.org (point that domain at this app, or use
                  the registrar's forwarding with the same map; see README)
  bp              paths from the old WordPress wrrf.org, the old conference minisite and this
                  prototype's earlier flat URLs
  normalised_redirect()  /CalGames/2026/ style addresses (capitals, trailing slash) -> the real page
"""
from __future__ import annotations

import re

from flask import Blueprint, abort, current_app, redirect, request

from .data.history import LEGACY_CONFERENCE_PAGES, calgames_history, conference_history, find

bp = Blueprint('redirects', __name__)

CALGAMES_HOSTS = {'calgames.org', 'www.calgames.org'}

# calgames.org path -> wrrf.org path. Anything not listed goes to /calgames.
CALGAMES_ORG_MAP = {
    '/': '/calgames',
    '/information': '/calgames#info',
    '/event-information': '/calgames#info',
    '/schedule': '/calgames#rules',
    '/about-calgames': '/calgames#about',
    '/cart': '/merch',
    '/store': '/merch',
}


def _site_url() -> str:
    site = (current_app.config.get('SITE_URL') or '').rstrip('/')
    return site if re.match(r'^https?://[A-Za-z0-9.-]+(:\d+)?$', site) else 'https://wrrf.org'


def _moved(target: str):
    """301 to a site path, keeping the visitor's query string."""
    qs = request.query_string.decode('latin-1')
    if qs and '#' not in target:
        target = f'{target}?{qs}'
    resp = redirect(target, 301)
    resp.headers['Cache-Control'] = 'public, max-age=86400'
    return resp


def host_redirect():
    """before_request: calgames.org and www.calgames.org answer with a 301 to wrrf.org/calgames.
    Uses the Host header only (X-Forwarded-Host is never trusted)."""
    host = (request.host or '').split(':', 1)[0].lower()
    if host not in CALGAMES_HOSTS:
        return None
    path = request.path.rstrip('/').lower() or '/'
    return redirect(_site_url() + CALGAMES_ORG_MAP.get(path, '/calgames'), 301)


def _year_target(history: list[dict], year: int, archive: str):
    ev = find(history, year)
    if ev is None:
        abort(404)
    return ev['page'] or f'{archive}#y{year}'


# this prototype's earlier flat URLs
@bp.get('/calgames-archive')
def calgames_archive_flat():
    return _moved('/calgames/archive')


@bp.get('/conference-archive')
def conference_archive_flat():
    return _moved('/conference/archive')


@bp.get('/calgames-<int:year>')
@bp.get('/calgames/calgames-<int:year>')
def calgames_year_flat(year: int):
    return _moved(_year_target(calgames_history(), year, '/calgames/archive'))


@bp.get('/conference-<int:year>')
def conference_year_flat(year: int):
    return _moved(_year_target(conference_history(), year, '/conference/archive'))


# old conference minisite sub-pages
@bp.get('/conference/<string:page>')
def conference_minisite(page: str):
    target = LEGACY_CONFERENCE_PAGES.get(page.lower())
    if not target:
        abort(404)
    return _moved(target)


# year URLs with no page of their own go to that year's row in the archive
@bp.get('/calgames/<int:year>')
def calgames_year(year: int):
    return _moved(_year_target(calgames_history(), year, '/calgames/archive'))


@bp.get('/conference/<int:year>')
def conference_year(year: int):
    return _moved(_year_target(conference_history(), year, '/conference/archive'))


SKIP_NORMALISE = ('/assets/', '/media/', '/files/', '/staff/')


def normalised_redirect():
    """For a GET that 404s: if the lower-case path without a trailing slash is a real page, 301 there."""
    if request.method not in ('GET', 'HEAD'):
        return None
    path = request.path
    if path.startswith(SKIP_NORMALISE) or len(path) > 300:
        return None
    norm = path.lower().rstrip('/') or '/'
    if norm == path:
        return None
    adapter = current_app.url_map.bind('localhost')
    try:
        adapter.match(norm, method='GET')
    except Exception:
        return None
    return _moved(norm)
