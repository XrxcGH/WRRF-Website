"""Language help: validation for the page a visitor was reading when they asked for help in another language.

The "need this page in another language?" link opens /contact?topic=language&page=/calgames. The contact route
calls `prefill_subject` to turn that query into a subject line. The `page` value comes from the address bar, so it
is never trusted: it must be a plain site path that matches a real public page. Nothing is stored (no cookie, no
session, no database row); the prefill exists only in the page that is sent back.
"""
from __future__ import annotations

import re

from flask import current_app
from werkzeug.exceptions import HTTPException

from .content_store import get_blocks, get_lists

TOPIC_KEY = 'language'
MAX_PAGE_LENGTH = 120
_PATH = re.compile(r'/(?:[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)*)?')
# Endpoint prefixes that are never offered as "the page I was reading".
_PRIVATE = ('admin', 'auth', 'static', 'media', 'wellknown', 'contact', 'features')


def valid_page(value) -> str:
    """The page path when `value` is a plain path to a real public page, else ''."""
    if not isinstance(value, str) or not value or len(value) > MAX_PAGE_LENGTH or not value.isascii():
        return ''
    if not _PATH.fullmatch(value) or '..' in value:
        return ''
    try:
        adapter = current_app.url_map.bind('localhost', url_scheme='http')
        endpoint, _args = adapter.match(value, method='GET')
    except HTTPException:  # not found, a redirect (trailing slash), wrong method
        return ''
    except Exception:
        return ''
    if endpoint.split('.', 1)[0] in _PRIVATE or value.startswith(('/staff', '/healthz', '/search')):
        return ''
    return value


def language_topic_label() -> str:
    """The label of the contact topic whose key is `language` ('' when staff removed it)."""
    for row in get_lists().get('contact_form_topics', []):
        if (row.get('key') or '').strip().lower() == TOPIC_KEY and row.get('label'):
            return row['label']
    return ''


def prefill_subject(page_arg, topic_label: str) -> str:
    """The subject to pre-fill ('' for any other topic or any page that does not validate)."""
    label = language_topic_label()
    page = valid_page(page_arg)
    if not label or topic_label != label or not page:
        return ''
    template = get_blocks().get('language_request_subject') or ''
    return template.replace('{page}', page).strip()[:150]
