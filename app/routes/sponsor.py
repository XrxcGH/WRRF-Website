"""Sponsor WRRF (/contact/sponsor). Content: app/content/sponsor.py; template: app/templates/pages/sponsor.html.

The page itself is public. Four of its sections are hidden-until-ready (toggles sponsor_costs_show,
sponsor_commitments_show, sponsor_levels_show and sponsor_why_show, all off by default); the template checks them with
feature_on() and shows signed-in staff a marked preview instead, so visitors never see proposed values.
"""
from __future__ import annotations

from flask import Blueprint

from .. import cms_store
from ..views import render_page

bp = Blueprint('sponsor', __name__)


def _sponsors() -> list[dict]:
    """Active sponsors (not partners) for the thank-you row. Never raises: the page works without them."""
    try:
        return cms_store.get_sponsors(kind='sponsor') or []
    except Exception:
        return []


@bp.get('/contact/sponsor')
def index():
    return render_page('pages/sponsor.html', title_key='sponsor', section='contact', sponsors=_sponsors())
