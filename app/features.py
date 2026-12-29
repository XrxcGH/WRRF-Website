"""Hidden-until-ready features.

Some pages and sections are built ahead of the real content or a Board decision (donate, financials shelf, media
kit, printable flyers, FAQ, newsletter sign-up and so on). Each one is switched by a `toggle` content block that
defaults to 'off'. While it is off:

* visitors get a normal 404 and the page is left out of the sitemap, search results, menus and footer;
* signed-in staff can still open it as a preview (the page is sent with `noindex` and shows a notice) so the
  content can be written and checked before it is switched on in Staff > Website content.

Usage in a route module::

    from ..features import gated

    @bp.get('/donate')
    @gated('donate_open')
    def donate(): ...

and in a template::  {% if feature_on('financials_open') %} ... {% endif %}
"""
from __future__ import annotations

import re
from functools import wraps

from flask import abort, g, has_app_context

from . import db
from .content_store import get_blocks
from .security import current_user


def live(toggle_key: str) -> bool:
    """True when the toggle block is on. Anything else (off, blank, missing) is off."""
    return str(get_blocks().get(toggle_key, 'off')).strip().lower() == 'on'


def previewing(toggle_key: str) -> bool:
    """True when the feature is off but a signed-in staff member is looking at it."""
    return (not live(toggle_key)) and current_user() is not None


def gated(toggle_key: str):
    """Route decorator: 404 for visitors while the feature is off; staff preview it."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not live(toggle_key):
                if current_user() is None:
                    abort(404)
                g.preview_of = toggle_key
            return fn(*args, **kwargs)
        return wrapper
    return deco


# ---------------------------------------------------------------------------------------------- Document Library
# The Document Library (/documents) exists for visitors only while at least one PUBLIC document is posted. With none,
# the page answers 404 for visitors (signed-in staff see a friendly preview) and no link to it appears anywhere:
# menus, Home quick links, About, the footer, search, the sitemap, and any link or formatted text staff type into
# content. ONE helper decides: has_public_documents(). Templates call it directly ({% if has_public_documents() %});
# the `url_ok`, `rich`, and `md` filters in app/views.py use `hide_documents_link()` / `unlink_documents()` below, so
# a link typed into a content block obeys it too.
_DOCUMENTS_PATH = '/documents'
_DOCUMENTS_LINK = re.compile(
    r'<a\b[^>]*\bhref\s*=\s*["\']/documents(?:[/?#][^"\']*)?["\'][^>]*>(.*?)</a>', re.I | re.S)


def has_public_documents() -> bool:
    """True when at least one document is public. Cached for the request; any database problem counts as none."""
    try:
        if has_app_context():
            cached = g.get('_has_public_documents')
            if cached is not None:
                return cached
        found = bool(db.scalar("SELECT 1 FROM documents WHERE visibility = 'public' LIMIT 1"))
        if has_app_context():
            g._has_public_documents = found
        return found
    except Exception:
        return False


def is_documents_link(url) -> bool:
    """True for the Document Library page itself (/documents, with or without a query or fragment), not for a
    file under it."""
    if not isinstance(url, str):
        return False
    path = url.strip().split('#', 1)[0].split('?', 1)[0].rstrip('/')
    return path == _DOCUMENTS_PATH


def hide_documents_link(url) -> bool:
    """True when `url` points at the Document Library while the library has nothing public to show."""
    return is_documents_link(url) and not has_public_documents()


def unlink_documents(html: str) -> str:
    """Formatted text with every link to the Document Library turned into plain text, while it has nothing public."""
    if '/documents' not in html or has_public_documents():
        return html
    return _DOCUMENTS_LINK.sub(r'\1', html)
