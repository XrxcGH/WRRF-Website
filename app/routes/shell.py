"""Template helper for the site frame (header, footer): does a path on this site have a route?

The compact footer links to pages that are built as separate features (for example /accessibility). A link is
printed only while its route is registered, so the footer can never point at a page that does not exist:

    {% if path_exists('/accessibility') %}<a href="/accessibility">...</a>{% endif %}

Only the URL map is consulted (no request is made), so the check is cheap and has no side effects. It answers
"is there a GET route for this path", not "is the page published": a page behind a publish toggle keeps its own
`feature_on(...)` check beside this one.
"""
from __future__ import annotations

from flask import Blueprint, current_app
from werkzeug.exceptions import HTTPException
from werkzeug.routing import RequestRedirect

bp = Blueprint('shell', __name__)


def path_exists(path) -> bool:
    """True when a GET route is registered for the site-relative `path` (query string and fragment ignored)."""
    if not isinstance(path, str) or not path.startswith('/') or path.startswith('//'):
        return False
    path = path.split('#', 1)[0].split('?', 1)[0] or '/'
    try:
        endpoint, _ = current_app.url_map.bind('localhost').match(path, method='GET')
    except RequestRedirect:
        return True   # the same page with or without a trailing slash
    except HTTPException:
        return False  # 404 or 405: nothing answers a GET here
    except Exception:  # never let a frame helper break a page
        return False
    return endpoint != 'static'


@bp.app_context_processor
def _inject():
    return {'path_exists': path_exists}
