"""Template helpers for the shared FAQ (content in app/content/faq.py, markup in partials/faq.html).

    {% from "partials/faq.html" import faq_band with context %}
    {{ faq_band('volunteer') }}

`faq_items(tag)` returns the visible questions that list the tag, in the order staff set. It returns an empty
list while the `faq_show` toggle is off, so a hidden FAQ leaves no trace for visitors. A signed-in staff member
sees the band as a preview (the page is then sent with `noindex`, like every hidden-until-ready feature).
"""
from __future__ import annotations

import re

from flask import Blueprint, g

from ..content_store import get_lists
from ..features import live, previewing

bp = Blueprint('faq', __name__)

TAGS = ('volunteer', 'calgames', 'conference', 'general')
_SPLIT = re.compile(r'[\s,;/|]+')


def split_tags(value: str) -> list[str]:
    """'Volunteer, CalGames' -> ['volunteer', 'calgames'] (lower case, no blanks, no repeats)."""
    out: list[str] = []
    for part in _SPLIT.split((value or '').lower()):
        if part and part not in out:
            out.append(part)
    return out


def matching_items(tag: str) -> list[dict]:
    """The visible questions for a tag, whether or not the feature is on (no gating here)."""
    tag = (tag or '').strip().lower()
    if not tag:
        return []
    rows = []
    for row in get_lists().get('faq_items', []):
        if (row.get('show') or '').strip().lower() == 'off':
            continue
        if not (row.get('question') or '').strip() or not (row.get('answer') or '').strip():
            continue
        if tag in split_tags(row.get('topics', '')):
            rows.append(row)
    return rows


@bp.app_template_global('faq_items')
def faq_items(tag: str) -> list[dict]:
    """Questions to print for a tag: [] while the feature is off (staff get a preview)."""
    if live('faq_show'):
        return matching_items(tag)
    if previewing('faq_show'):
        items = matching_items(tag)
        if items:
            g.preview_of = 'faq_show'
        return items
    return []


@bp.app_template_global('faq_has')
def faq_has(tag: str) -> bool:
    """True when `faq_band(tag)` will print something on this request."""
    return bool(faq_items(tag))
