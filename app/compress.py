"""gzip for text responses (HTML, CSS, JS, JSON, SVG, XML) when the browser accepts it.

waitress does not compress, and a first visit is mostly text, so this saves most of the transfer.
Skips small bodies, ranged and already-encoded responses, 304s, and pages that carry a CSRF token.
"""
from __future__ import annotations

import gzip

from flask import g, request

COMPRESSIBLE = {'text/html', 'text/css', 'text/plain', 'text/xml', 'application/javascript', 'text/javascript',
                'application/json', 'application/xml', 'image/svg+xml', 'application/manifest+json'}
MIN_SIZE = 1024
MAX_SIZE = 4 * 1024 * 1024


def _accepts_gzip() -> bool:
    for part in request.headers.get('Accept-Encoding', '').split(','):
        token, _, params = part.strip().partition(';')
        if token.strip().lower() in ('gzip', '*'):
            q = params.strip().lower()
            if q.startswith('q='):
                try:
                    return float(q[2:]) > 0
                except ValueError:
                    return False
            return True
    return False


def _strip_gz_etags():
    """before_request: a client revalidating the gzip variant ("x-gz") should match the plain ETag ("x")."""
    value = request.environ.get('HTTP_IF_NONE_MATCH')
    if value and '-gz"' in value:
        request.environ['HTTP_IF_NONE_MATCH'] = value.replace('-gz"', '"')


def compress_response(response):
    if (response.status_code < 200 or response.status_code >= 300 or response.status_code == 206
            or request.method == 'HEAD' or 'Content-Encoding' in response.headers
            or (response.mimetype or '') not in COMPRESSIBLE):
        return response
    if g.get('csrf_token'):
        # Never compress a page that carries a form token next to text a visitor can influence (BREACH).
        return response
    response.vary.add('Accept-Encoding')
    if not _accepts_gzip():
        return response
    length = response.content_length
    if length is not None and (length < MIN_SIZE or length > MAX_SIZE):
        return response
    try:
        response.direct_passthrough = False
        data = response.get_data()
    except Exception:
        return response
    if len(data) < MIN_SIZE or len(data) > MAX_SIZE:
        return response
    response.set_data(gzip.compress(data, compresslevel=6))
    response.headers['Content-Encoding'] = 'gzip'
    etag, weak = response.get_etag()
    if etag:
        response.set_etag(etag + '-gz', weak=weak)
    return response


def init_app(app) -> None:
    """Register first: after_request hooks run in reverse order, so compression runs last."""
    app.before_request(_strip_gz_etags)
    app.after_request(compress_response)
