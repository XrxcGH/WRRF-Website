"""Template globals and headers for hidden-until-ready features (see app/features.py)."""
from __future__ import annotations

from flask import Blueprint, g

from ..features import live

bp = Blueprint('features', __name__)


@bp.app_context_processor
def _inject():
    return {
        'feature_on': live,
        'preview_of': g.get('preview_of'),
    }


@bp.after_app_request
def _noindex_previews(resp):
    if g.get('preview_of'):
        resp.headers['X-Robots-Tag'] = 'noindex, nofollow'
        resp.headers['Cache-Control'] = 'no-store'
    return resp
