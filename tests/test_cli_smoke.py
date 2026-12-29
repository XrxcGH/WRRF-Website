"""python -m app smoke: read-only post-deploy checks, including the no-cookie promise, against a running site."""
from __future__ import annotations

import threading
from email.message import Message

import pytest


def _client_fetcher(app, tamper=None):
    """fetch(path) through the Flask test client, without following redirects or keeping cookies."""
    from app.smoke import Reply

    def fetch(path):
        client = app.test_client()
        resp = client.get(path)
        headers = Message()
        for k, v in resp.headers.items():
            headers[k] = v
        reply = Reply(resp.status_code, headers, resp.get_data(as_text=True))
        return tamper(path, reply) if tamper else reply
    return fetch


def test_seeded_site_passes(app):
    from app.smoke import run_smoke
    report = run_smoke(_client_fetcher(app), 'http://localhost')
    assert report.ok, report.failed
    labels = ' | '.join(report.passed)
    assert 'GET / sets no cookie' in labels and 'GET /contact sets only wrrf_session' in labels
    assert 'GET /store is 301 to /merch' in labels and 'GET /staff/content is 302 to /staff/login' in labels
    assert '/healthz Cache-Control no-store' in labels
    assert any('security.txt is not published' in n for n in report.notes)


def test_a_cookie_on_a_reading_page_fails(app):
    from app.smoke import run_smoke

    def add_cookie(path, reply):
        if path == '/about':
            reply.headers['Set-Cookie'] = 'cdn_id=abc; Path=/'
        if path == '/contact':
            reply.headers['Set-Cookie'] = 'tracker=1; Path=/'
        return reply
    report = run_smoke(_client_fetcher(app, add_cookie), 'http://localhost')
    assert not report.ok
    text = ' | '.join(report.failed)
    assert 'GET /about sets no cookie: Set-Cookie: cdn_id' in text
    assert 'unexpected cookie(s): tracker' in text


def test_production_address_must_not_block_robots(app):
    from app.smoke import run_smoke
    report = run_smoke(_client_fetcher(app), 'https://wrrf.example')   # test app: robots blocks everything
    text = ' | '.join(report.failed)
    assert 'robots.txt allows search engines' in text
    assert 'HSTS on the home page' in text   # the test client is plain http, so no HSTS: reported


def test_broken_redirects_and_health_are_reported(app):
    from app.smoke import run_smoke

    def tamper(path, reply):
        if path == '/store':
            reply.status = 200
        if path == '/healthz':
            del reply.headers['Cache-Control']
        return reply
    report = run_smoke(_client_fetcher(app, tamper), 'http://localhost')
    text = ' | '.join(report.failed)
    assert 'GET /store is 301 to /merch' in text and '/healthz Cache-Control no-store' in text


def test_sitemap_pages_are_checked_too(app):
    from app.smoke import _sitemap_paths
    body = app.test_client().get('/sitemap.xml').get_data(as_text=True)
    assert '/calgames/archive' in _sitemap_paths(body)


def test_smoke_over_http_against_a_real_server(app, capsys):
    from werkzeug.serving import make_server

    from app.smoke import smoke
    server = make_server('127.0.0.1', 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        code = smoke(f'http://127.0.0.1:{server.server_port}', verbose=True)
    finally:
        server.shutdown()
    out = capsys.readouterr().out
    assert code == 0, out
    assert 'ok    GET /privacy sets no cookie' in out and '0 failed' in out


@pytest.mark.parametrize('bad', ['', 'wrrf.org', 'ftp://wrrf.org'])
def test_smoke_needs_an_address(bad, capsys):
    from app.smoke import smoke
    assert smoke(bad) == 2
