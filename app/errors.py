"""Error pages for 400, 403, 404, 405, 413, 429 and 500.

Rendered through errors/<code>.html (or errors/error.html) inside the site layout when possible.
If rendering fails (the error happened before the request was set up, the database is down, a
template is broken) a small self-contained page is returned instead. Details never reach visitors.
"""
from __future__ import annotations

import logging

from flask import g, request
from markupsafe import escape
from werkzeug.exceptions import HTTPException, InternalServerError, default_exceptions

from .security import CSRFError

log = logging.getLogger('wrrf.errors')

DEFAULTS = {
    400: ('Something was wrong with that request', 'The page could not understand what was sent. Go back and try again.'),
    403: ('This page is for staff with access', 'Sign in with a staff account that has access, or head back to the home page.'),
    404: ('Page Not Found', 'We could not find that page. It may have moved. Try the search, or start from the home page.'),
    405: ('That link works another way', 'Go back and use the button or form on the page.'),
    413: ('That file is too large', 'The upload is bigger than the site accepts. Make the file smaller and try again.'),
    429: ('Too Many Requests', 'Too many requests in a short time. Please wait a few minutes and try again.'),
    500: ('Something went wrong', 'An unexpected error occurred on our side. Please try again in a moment.'),
}

FALLBACK_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | Western Region Robotics Forum</title>
<style>body{{font-family:Barlow,Arial,sans-serif;background:#F7F5F9;color:#1C1C1C;margin:0;padding:48px 16px}}main{{max-width:40rem;margin:0 auto}}
h1{{color:#2A0B3B;font-size:2rem;margin:0 0 .5rem}}a{{color:#5A1F7A}}</style></head>
<body><main><p>Western Region Robotics Forum</p><h1>{title}</h1><p>{message}</p><p><a href="/">Go to the home page</a></p></main></body></html>"""


def _text(code: int, error: Exception | None) -> tuple[str, str]:
    title, message = DEFAULTS.get(code, DEFAULTS[500])
    try:
        from .content_store import get_blocks
        blocks = get_blocks()
        title = blocks.get(f'error_{code}_title') or title
        message = blocks.get(f'error_{code}_text') or message
        if isinstance(error, CSRFError):   # a form problem, not a page the visitor may not see
            title = blocks.get('error_form_title') or 'This form was not sent'
    except Exception:
        pass
    # A route may raise abort(403, description='...') or a CSRF/rate-limit error with a specific, safe message.
    desc = getattr(error, 'description', None)
    if code in (400, 403, 404, 413, 429) and isinstance(desc, str) and desc \
            and desc != getattr(default_exceptions.get(code), 'description', None):
        message = desc
    return title, message


def render_error(code: int, error: Exception | None = None):
    title, message = _text(code, error)
    headers = {}
    if isinstance(error, HTTPException):
        for k, v in error.get_headers():
            if k.lower() in ('retry-after', 'allow'):
                headers[k] = v
    headers['Cache-Control'] = 'no-store'
    if request.path.startswith(('/search/suggest', '/healthz')) or request.accept_mimetypes.best == 'application/json':
        from flask import jsonify
        resp = jsonify(error=title, message=message)
        resp.status_code = code
        resp.headers.update(headers)
        return resp
    try:
        from flask import render_template
        from .views import render_page
        templates = [f'errors/{code}.html', 'errors/error.html']
        if isinstance(error, CSRFError) and not request.path.startswith('/staff'):
            templates = ['errors/error.html']   # a public form: no staff sign-in button
        from jinja2 import TemplateNotFound
        for name in templates:
            try:
                html = render_page(name, title_key=f'error_{code}', page_title=title, error_code=code,
                                   error_title=title, error_message=message, noindex=True)
                return html, code, headers
            except TemplateNotFound:
                continue
        html = render_template('pages/simple.html', page_title=title, heading=title, message=message,
                               error_code=code, noindex=True)
        return html, code, headers
    except Exception:
        log.exception('error page for %s could not be rendered; using the fallback', code)
    return FALLBACK_HTML.format(title=escape(title), message=escape(message)), code, {
        **headers, 'Content-Type': 'text/html; charset=utf-8'}


def init_app(app) -> None:
    @app.errorhandler(HTTPException)
    def _http_error(error: HTTPException):
        code = error.code or 500
        if code < 400:
            return error
        if code == 404:
            try:
                from .redirects import normalised_redirect
                resp = normalised_redirect()
                if resp is not None:
                    return resp
            except Exception:
                pass
        if code >= 500:
            log.error('%s on %s %s', code, request.method, request.path)
        if code not in DEFAULTS:
            code = 400 if code < 500 else 500
        return render_error(code, error)

    @app.errorhandler(OverflowError)
    def _overflow(error: OverflowError):
        # An id or page number too large for SQLite (/files/99999999999999999999999): nothing can have that
        # number, so it is a plain 404, without a traceback in the log for every hit.
        log.info('number out of range on %s %s', request.method, request.path)
        return render_error(404)

    @app.errorhandler(Exception)
    def _unhandled(error: Exception):
        log.exception('unhandled error on %s %s', request.method, request.path)
        return render_error(500, InternalServerError())
