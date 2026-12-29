"""Printable sheets (volunteer flyer, sponsor one-pager) and the staff-only Print Codes helper.

Both sheets are gated by `flyer_open` (app/features.py): a 404 for visitors until staff publish them, a noindex
preview for staff. They are ordinary pages styled for paper by public/assets/css/pages/collateral.css (Letter and
A4; the browser's Print command makes the PDF, so no PDF library is needed).

QR codes are drawn here as inline SVG with segno (pure Python, no network). `qr_svg()` accepts only a path on this
site and builds the address from SITE_URL, so a code can never point anywhere else, and there is no public URL that
makes codes on request: the sheets carry their own codes and staff use /staff/print-codes.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

from flask import Blueprint, Response, abort, current_app, request
from markupsafe import Markup, escape

from ..content_store import get_blocks, get_lists
from ..features import gated
from ..security import login_required
from ..views import render_page

bp = Blueprint('collateral', __name__)

TOGGLE = 'flyer_open'
QR_DARK = '#1E1726'      # Ink (brand palette): the darkest text colour, highest contrast on white
QR_LIGHT = '#FFFFFF'
_PATH_RE = re.compile(r"^/[A-Za-z0-9\-._~/%#?=&+]*$")


def site_path(path: str) -> str | None:
    """`path` when it is a plain path on this site ('/volunteer#signup'), else None."""
    p = (path or '').strip()
    if not p.startswith('/') or p.startswith('//') or '\\' in p or len(p) > 200 or not _PATH_RE.match(p):
        return None
    return p


def site_base() -> str:
    base = (current_app.config.get('SITE_URL') or '').rstrip('/')
    return base if re.match(r'^https?://[A-Za-z0-9.-]+(:\d+)?$', base) else 'https://wrrf.org'


def site_link(path: str) -> str | None:
    """The absolute address a code opens: SITE_URL plus a site path. None for anything that is not a site path."""
    p = site_path(path)
    return site_base() + p if p else None


def display_link(url: str, anchor: bool = False) -> str:
    """What to print under a code: host and path, without the scheme, 'www.' or the #fragment ('wrrf.org/volunteer').
    `anchor=True` (Staff > Print Codes) keeps the query and the #fragment, so the codes for '/volunteer' and
    '/volunteer#signup' can be told apart."""
    parts = urlsplit(url)
    host = parts.netloc[4:] if parts.netloc.startswith('www.') else parts.netloc
    path = parts.path.rstrip('/')
    if anchor:
        path += ('?' + parts.query if parts.query else '') + ('#' + parts.fragment if parts.fragment else '')
    return host + path


def qr_svg(path: str, label: str = '') -> Markup:
    """Inline SVG QR code for a site path (empty Markup when the path is not on this site)."""
    url = site_link(path)
    if not url:
        return Markup('')
    import segno
    code = segno.make(url, error='m', micro=False)
    svg = code.svg_inline(dark=QR_DARK, light=QR_LIGHT, border=4, omitsize=True, svgclass='qr-code',
                          lineclass='qr-code-line', title=label or url)
    svg = svg.replace('<svg ', f'<svg role="img" aria-label="{escape(label or url)}" shape-rendering="crispEdges" ', 1)
    return Markup(svg)


def _code(path: str, label: str) -> dict | None:
    url = site_link(path)
    if not url:
        return None
    return {'label': label, 'path': site_path(path), 'url': url, 'display': display_link(url), 'svg': qr_svg(path, label)}


def _first(*values: str) -> str:
    return next((v for v in values if (v or '').strip()), '')


# ------------------------------------------------------------------------------------------------- the sheets
@bp.get('/volunteer/flyer')
@gated(TOGGLE)
def volunteer_flyer():
    blocks = get_blocks()
    lists = get_lists()
    layout = 'half' if request.args.get('layout') == 'half' else 'full'
    tabs = [(blocks.get('volunteer_tab_calgames', ''), lists.get('volunteer_roles_calgames') or []),
            (blocks.get('volunteer_tab_conference', ''), lists.get('volunteer_roles_conference') or []),
            (blocks.get('volunteer_tab_year', ''), lists.get('volunteer_roles_year') or [])]
    tabs = [(name, [r for r in roles if (r.get('title') or '').strip()]) for name, roles in tabs]
    # the Volunteer numbers band writes {roles} for "the number of role cards", typed nowhere (volunteer.html)
    role_count = str(sum(len(roles) for _name, roles in tabs))
    stats = [dict(s, number=s['number'].replace('{roles}', role_count))
             for s in lists.get('volunteer_stats') or [] if s.get('number') and s.get('label')][:4]
    sheet = {
        'headline': _first(blocks.get('flyer_headline', ''), blocks.get('volunteer_hero_title', '')),
        'subline': _first(blocks.get('flyer_subline', ''), blocks.get('volunteer_hero_summary', '')),
        'stats': stats,
        'tabs': [(name, roles) for name, roles in tabs if name and roles],
        'steps': [s for s in lists.get('volunteer_steps') or [] if (s.get('title') or '').strip()][:4],
        'code': _code(blocks.get('flyer_qr_path', ''), blocks.get('flyer_scan_text', '')),
    }
    return render_page('pages/flyer-volunteer.html', title_key='volunteer_flyer', section='volunteer',
                       body_class='print-sheet', sheet=sheet, layout=layout)


@bp.get('/sponsor/one-pager')
@gated(TOGGLE)
def sponsor_one_pager():
    blocks = get_blocks()
    lists = get_lists()
    # the sponsor commitments come from the draft Prospectus: on paper only once 'sponsor_commitments_show' is on
    promise = str(blocks.get('sponsor_commitments_show', 'off')).strip().lower() == 'on'
    sheet = {
        'stats': [s for s in lists.get('home_stats') or [] if s.get('number') and s.get('label')][:4],
        'ways': [w for w in lists.get('sponsor_ways') or [] if (w.get('title') or '').strip()][:6],
        'promises': [r for r in lists.get('sponsor_get') or [] if promise and (r.get('text') or '').strip()],
        'limits': [r for r in lists.get('sponsor_never') or [] if promise and (r.get('text') or '').strip()],
        'code': _code(blocks.get('onepager_qr_path', ''), blocks.get('onepager_scan_text', '')),
    }
    return render_page('pages/flyer-sponsor.html', title_key='sponsor_one_pager', section='contact',
                       body_class='print-sheet', sheet=sheet)


# ------------------------------------------------------------------------------------------ staff: print codes
PNG_SCALE = 24     # pixels per module: a short site address with its quiet zone is 37 modules, about 888 px square


def _file_name(path: str) -> str:
    """'wrrf-code-volunteer-signup.png' for '/volunteer#signup' (letters, digits, and hyphens only)."""
    slug = re.sub(r'[^a-z0-9]+', '-', (path or '').lower()).strip('-')[:60] or 'home'
    return f'wrrf-code-{slug}.png'


def _staff_code(path: str, label: str) -> dict | None:
    """A code for the Print Codes page: the caption keeps the #anchor and may break after a slash, never mid-word."""
    c = _code(path, label)
    if c:
        c['display'] = display_link(c['url'], anchor=True)
        c['display_html'] = Markup('/<wbr>').join(escape(part) for part in c['display'].split('/'))
        c['filename'] = _file_name(c['path'])
    return c


@bp.get('/staff/print-codes/file')
@login_required
def print_code_file():
    """One code as a PNG download (signed-in staff only; the same site-path rule as the page, so 404 otherwise)."""
    from io import BytesIO
    path = site_path(request.args.get('path') or '')
    url = site_link(path or '')
    if not url:
        abort(404)
    import segno
    buf = BytesIO()
    segno.make(url, error='m', micro=False).save(buf, kind='png', scale=PNG_SCALE, border=4, dark=QR_DARK,
                                                 light=QR_LIGHT)
    return Response(buf.getvalue(), mimetype='image/png',
                    headers={'Content-Disposition': f'attachment; filename="{_file_name(path)}"',
                             'Cache-Control': 'private, no-store'})


@bp.get('/staff/print-codes')
@login_required
def print_codes():
    from .admin import render_staff
    codes = [c for c in (_staff_code(r.get('path', ''), (r.get('label') or '').strip() or r.get('path', ''))
                         for r in get_lists().get('collateral_codes') or []) if c]
    asked = (request.args.get('path') or '').strip()[:200]
    custom = _staff_code(asked, asked) if asked else None
    return render_staff('admin/print-codes.html', 'Print Codes', codes=codes, asked=asked, custom=custom,
                        refused=bool(asked) and custom is None, base=site_base(),
                        public_site=site_base() in ('https://wrrf.org', 'https://www.wrrf.org'))
