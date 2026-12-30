"""Public route for staff-built pages: /p/<slug>. Drafts are visible only to signed-in staff (with a banner).

The body is staff HTML. It is sanitised (sanitize.clean_html) and its h2 headings get stable ids, so the page
can show an "On this page" list beside the text (the |anchored filter below)."""
from __future__ import annotations

import html
import re

from flask import Blueprint, abort
from markupsafe import Markup

from .. import cms_store
from ..sanitize import clean_html
from ..security import current_user
from ..views import render_page

bp = Blueprint('custom_pages', __name__)

_H2_RE = re.compile(r'<h2(\s[^>]*)?>(.*?)</h2>', re.S | re.I)
_TAG_RE = re.compile(r'<[^>]+>')


def heading_slug(text: str, taken: set[str]) -> str:
    base = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')[:48].strip('-') or 'section'
    slug, n = 'sec-' + base, 2
    while slug in taken:
        slug, n = f'sec-{base}-{n}', n + 1
    taken.add(slug)
    return slug


def anchored(body) -> tuple[Markup, list[dict]]:
    """Sanitised body HTML with an id on every h2, plus the list of those headings [{id, text}]."""
    clean = clean_html(body or '')
    toc: list[dict] = []
    taken: set[str] = set()

    def add_id(m: re.Match) -> str:
        text = html.unescape(_TAG_RE.sub('', m.group(2))).strip()
        if not text:
            return m.group(0)
        hid = heading_slug(text, taken)
        toc.append({'id': hid, 'text': text})
        return f'<h2{m.group(1) or ""} id="{hid}">{m.group(2)}</h2>'

    out = _H2_RE.sub(add_id, clean)
    return Markup(out), toc  # clean_html output plus ids we generated from [a-z0-9-] only


@bp.get('/p/<slug>')
def show(slug: str):
    staff = current_user() is not None
    page = cms_store.get_page(slug, include_drafts=staff)
    if not page:
        abort(404)
    others = [p for p in cms_store.get_published_pages() if p['slug'] != page['slug']][:6]
    body, toc = anchored(page['body'])
    return render_page('pages/custom-page.html', title_key='custom_page', page=page, other_pages=others,
                       body_html=body, toc=toc if len(toc) >= 2 else [],
                       page_title=page['title'], meta_description=(page['summary'] or '')[:300],
                       is_draft=not page['published'], noindex=not page['published'])
