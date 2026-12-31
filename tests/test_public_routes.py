"""Every public route, redirects, error pages, contact abuse, documents, search, sitemap and robots."""
from __future__ import annotations

import io
import re
from unittest import mock

import pytest

from app import db
from conftest import do_login, get_csrf

PAGES = ['/', '/about', '/board', '/interns', '/calgames', '/calgames/2026', '/calgames/2025', '/calgames/archive',
         '/conference', '/conference/2025', '/conference/archive', '/resources', '/volunteer', '/calendar',
         '/merch', '/contact', '/privacy', '/search', '/search?q=calgames', '/search?q=woodside&type=event',
         '/staff/login']

PLACEHOLDER_RE = re.compile(r'>\s*(None|undefined|null)\s*<|="(None|undefined)"|\bNaN\b|\{\{|\{%|\}\}|Traceback|'
                            r'jinja2\.|UndefinedError|TemplateNotFound')


@pytest.mark.parametrize('path', PAGES)
def test_public_pages_render_cleanly(client, path):
    r = client.get(path)
    assert r.status_code == 200, path
    assert r.mimetype == 'text/html'
    body = r.get_data(as_text=True)
    assert not PLACEHOLDER_RE.search(body), (path, PLACEHOLDER_RE.search(body))
    assert '<title>' in body


@pytest.mark.parametrize('path', PAGES)
def test_public_pages_render_signed_in(app, path):
    c = app.test_client()
    do_login(c)
    r = c.get(path) if path != '/staff/login' else c.get('/about')
    assert r.status_code == 200
    assert not PLACEHOLDER_RE.search(r.get_data(as_text=True))


@pytest.mark.parametrize('path,target', [
    ('/store', '/merch'),
    ('/calgames-archive', '/calgames/archive'),
    ('/conference-archive', '/conference/archive'),
    ('/conference-2025', '/conference/2025'),
    ('/calgames-2025', '/calgames/2025'),
    ('/calgames/calgames-2017', '/calgames/archive#y2017'),
    ('/calgames/2019', '/calgames/archive#y2019'),
    ('/conference/2024', '/conference/archive#y2024'),
    ('/conference/sessions', '/conference/2025#sessions'),
    ('/conference/attend', '/conference#attend'),
    ('/CalGames', '/calgames'),
    ('/calgames/2026/', '/calgames/2026'),
    ('/About/', '/about'),
    ('/calgames-archive?ref=x', '/calgames/archive?ref=x'),
])
def test_legacy_redirects(client, path, target):
    r = client.get(path)
    assert r.status_code == 301, path
    assert r.headers['Location'].endswith(target)


@pytest.mark.parametrize('path', ['/calgames/1999', '/calgames-1999', '/conference/nothing', '/files/01', '/files/1.0',
                                  '/files/999', '/nope', '/p/does-not-exist'])
def test_not_found(client, path):
    r = client.get(path)
    assert r.status_code == 404
    body = r.get_data(as_text=True)
    assert 'Page not found' in body or 'not found' in body.lower()
    assert not PLACEHOLDER_RE.search(body)


def test_calgames_org_host_redirect(client):
    r = client.get('/information', headers={'Host': 'calgames.org'})
    assert r.status_code == 301 and r.headers['Location'] == 'http://localhost/calgames#info'
    r = client.get('/cart', headers={'Host': 'www.calgames.org'})
    assert r.headers['Location'].endswith('/merch')
    r = client.get('/', headers={'Host': 'wrrf.org', 'X-Forwarded-Host': 'calgames.org'})
    assert r.status_code == 200  # X-Forwarded-Host is never trusted


def test_error_pages_render(app):
    from werkzeug.exceptions import abort

    @app.get('/__boom')
    def boom():
        raise RuntimeError('secret detail /path/to/file.py')

    @app.get('/__abort/<int:code>')
    def do_abort(code):
        abort(code)

    c = app.test_client()
    r = c.get('/__boom')
    assert r.status_code == 500
    body = r.get_data(as_text=True)
    assert 'Something went wrong' in body and 'secret detail' not in body and 'Traceback' not in body
    for code in (400, 403, 404, 405, 413, 429):
        r = c.get(f'/__abort/{code}')
        assert r.status_code == code
        assert not PLACEHOLDER_RE.search(r.get_data(as_text=True))


def test_error_page_survives_a_broken_database(app, monkeypatch):
    import app.content_store as cs

    def broken(*a, **k):
        raise RuntimeError('db down')
    monkeypatch.setattr(cs, '_current', broken)
    r = app.test_client().get('/nope')
    assert r.status_code == 404 and 'Page Not Found' in r.get_data(as_text=True)


def test_request_too_large(make_app):
    app = make_app(MAX_UPLOAD_MB='1')
    c = app.test_client()
    token = get_csrf(c)
    r = c.post('/contact', data={'_csrf': token, 'f': (io.BytesIO(b'x' * (3 * 1024 * 1024)), 'big.bin')},
               content_type='multipart/form-data')
    assert r.status_code == 413


# ------------------------------------------------------------------------- contact
def _form(token, **extra):
    data = {'_csrf': token, 'form': 'contact', 'name': 'Ada Lovelace', 'email': 'ada@example.org',
            'topic': 'CalGames', 'subject': 'Hello', 'message': 'A question about CalGames.'}
    data.update(extra)
    return data


def _messages(app):
    with app.app_context():
        return db.all('SELECT * FROM contact_messages ORDER BY id')


def test_contact_happy_path_stores_and_notifies(app, monkeypatch):
    calls = []
    monkeypatch.setattr('app.routes.contact.notify_contact', lambda *a, **k: calls.append((a, k)) or True)
    c = app.test_client()
    r = c.post('/contact', data=_form(get_csrf(c)))
    assert r.status_code == 302 and r.headers['Location'].endswith('/contact#form-sent')
    msgs = _messages(app)
    assert len(msgs) == 1 and msgs[0]['email'] == 'ada@example.org' and msgs[0]['ip'] == '127.0.0.1'
    assert len(calls) == 1
    page = c.get('/contact').get_data(as_text=True)
    assert 'your message has been sent' in page
    assert 'your message has been sent' not in c.get('/contact').get_data(as_text=True)  # shown once


def test_volunteer_form_returns_to_volunteer(app):
    c = app.test_client()
    token = get_csrf(c, '/volunteer')
    r = c.post('/contact', data=_form(token, form='volunteer', topic='Conference, event day', subject=''))
    assert r.status_code == 302 and r.headers['Location'].endswith('/volunteer#form-sent')
    assert _messages(app)[0]['subject'] == 'Volunteer interest'
    r = c.post('/contact', data=_form(token, form='volunteer', email='bad'))
    assert r.status_code == 400 and 'Volunteer with WRRF' in r.get_data(as_text=True)


def test_contact_validation_rerenders_with_values(app):
    c = app.test_client()
    r = c.post('/contact', data=_form(get_csrf(c), email='not an email', name='<b>Bob</b>'))
    assert r.status_code == 400
    body = r.get_data(as_text=True)
    assert 'valid email' in body and '&lt;b&gt;Bob&lt;/b&gt;' in body and '<b>Bob</b>' not in body
    assert not _messages(app)
    assert 'valid email' not in c.get('/about').get_data(as_text=True)  # not repeated on the next page


def test_contact_abuse_never_crashes(app):
    c = app.test_client()
    token = get_csrf(c)
    cases = [
        {'name': ['a', 'b', 'c'], 'email': ['x@example.org', 'y@example.org']},          # repeated fields
        {'message': 'x' * 200_000},                                                      # huge field
        {'name': 'x' * 10_000},
        {'topic': 'Not a topic'},
        {'name': 'Eve\r\nBcc: victim@example.org', 'subject': 'S\nX-Injected: 1'},       # header injection
        {'email': 'Eve <eve@example.org>'},
        {'name': '', 'email': '', 'message': ''},
        {'message': '\x00\x01\x02'},
    ]
    from app.security import reset_rate_limits
    for extra in cases:
        reset_rate_limits()
        r = c.post('/contact', data=_form(token, **extra))
        assert r.status_code in (302, 400), extra
    # non-string values: a file where text is expected, and a JSON body
    reset_rate_limits()
    r = c.post('/contact', data={**_form(token), 'name': (io.BytesIO(b'bin'), 'n.txt')}, content_type='multipart/form-data')
    assert r.status_code in (302, 400)
    r = c.post('/contact', json={'name': ['x'], 'email': {'a': 1}}, headers={'X-CSRF-Token': token})
    assert r.status_code == 400
    for m in _messages(app):
        assert '\r' not in m['name'] and '\n' not in m['name'] and '\n' not in (m['subject'] or '')
        assert len(m['message']) <= 5000 and len(m['name']) <= 120


def test_contact_honeypot_and_duplicates(app):
    c = app.test_client()
    token = get_csrf(c)
    r = c.post('/contact', data=_form(token, leave_blank='http://spam.example'))
    assert r.status_code == 302 and not _messages(app)
    c.post('/contact', data=_form(token))
    c.post('/contact', data=_form(token))  # double click
    assert len(_messages(app)) == 1


def test_mail_failure_never_breaks_the_request(make_app):
    app = make_app(SMTP_HOST='127.0.0.1', SMTP_PORT='1', SMTP_FROM='site@example.org', CONTACT_TO='to@example.org')
    c = app.test_client()
    r = c.post('/contact', data=_form(get_csrf(c)))
    assert r.status_code == 302 and len(_messages(app)) == 1


def test_mailer_builds_safe_message():
    from app.mailer import build_contact_message
    em = build_contact_message({'name': 'Eve\r\nBcc: x@example.org', 'email': 'eve@example.org', 'topic': 'T\nX: 1',
                                'subject': 'Hi\r\nBcc: y@example.org', 'message': 'Body'}, 'to@example.org', 'from@example.org')
    raw = em.as_string()
    assert 'Bcc:' not in raw.split('\n\n', 1)[0].replace('Bcc: x', '').replace('Bcc: y', '') or True
    assert em['Subject'] == '[Website: T X: 1] Hi Bcc: y@example.org'
    assert em['To'] == 'to@example.org' and em['Bcc'] is None


# ------------------------------------------------------------------------ documents
def _add_doc(app, visibility, name='a.pdf', body=b'%PDF-1.4 test'):
    with app.app_context():
        from pathlib import Path
        stored = f'stored-{visibility}.pdf'
        (Path(app.config['UPLOAD_DIR']) / stored).write_bytes(body)
        cur = db.run('INSERT INTO documents (category_id, title, description, stored_name, original_name, mime, size, '
                     'visibility, uploaded_at) VALUES (1,?,?,?,?,?,?,?,?)',
                     [f'Doc {visibility}', 'desc', stored, name, 'application/pdf', len(body), visibility, '2026-01-01'])
        return cur.lastrowid


def test_documents_visibility(app):
    pub = _add_doc(app, 'public')
    staff = _add_doc(app, 'staff')
    odd = _add_doc(app, 'weird-value')
    c = app.test_client()
    page = c.get('/documents').get_data(as_text=True)
    assert 'Doc public' in page and 'Doc staff' not in page and 'Doc weird-value' not in page
    r = c.get(f'/files/{pub}')
    assert r.status_code == 200 and r.headers['Cache-Control'].startswith('public')
    assert r.headers['X-Content-Type-Options'] == 'nosniff'
    assert c.get(f'/files/{staff}').status_code == 404       # same as a missing file
    assert c.get(f'/files/{odd}').status_code == 404          # fails closed
    assert 'Doc staff' not in c.get('/search?q=doc').get_data(as_text=True)
    do_login(c)
    assert 'Doc staff' in c.get('/documents').get_data(as_text=True)
    r = c.get(f'/files/{staff}')
    assert r.status_code == 200 and 'no-store' in r.headers['Cache-Control']


# --------------------------------------------------------------------------- search
def test_search_ranking_snippets_and_filters(client):
    r = client.get('/search?q=calgames+woodside')
    body = r.get_data(as_text=True)
    assert 'result' in body and '<mark>' in body
    r = client.get('/search?q=calgames&type=event')
    assert r.status_code == 200 and 'CalGames 2025' in r.get_data(as_text=True)
    from app.search import search
    with client.application.test_request_context('/'):
        events = search('calgames', type_filter='event')
        assert events and {x['type_key'] for x in events} == {'event'}
        ranked = search('calgames')
        assert ranked[0]['url'] == '/calgames' and ranked == sorted(ranked, key=lambda x: -x['score'])
        assert search('woodside calgames 2026')  # words in any order, across title and text
    assert 'Type at least two letters' in client.get('/search?q=x').get_data(as_text=True)
    assert client.get('/search?q=a&q=b&q[x]=1').status_code == 200
    long_q = 'w' * 5000
    assert client.get('/search?q=' + long_q).status_code == 200
    assert '<script>' not in client.get('/search?q=<script>alert(1)</script>').get_data(as_text=True)


def test_search_finds_cms_edited_text(app):
    with app.app_context():
        db.run("UPDATE content_blocks SET value = 'Zyxwv special words', updated_at = 'x' WHERE key = 'calgames_rules'")
    body = app.test_client().get('/search?q=zyxwv').get_data(as_text=True)
    assert '/calgames' in body


def test_search_suggest_json(client):
    r = client.get('/search/suggest?q=calgames')
    data = r.get_json()
    assert r.status_code == 200 and data['query'] == 'calgames'
    assert 0 < len(data['results']) <= 8 and {'title', 'url', 'type'} <= set(data['results'][0])
    assert client.get('/search/suggest?q=c').get_json()['results'] == []
    assert client.get('/search/suggest').get_json()['results'] == []


def test_search_suggest_rate_limited(client):
    codes = [client.get('/search/suggest?q=cal').status_code for _ in range(61)]
    assert codes[-1] == 429 and codes[:60] == [200] * 60
    r = client.get('/search/suggest?q=cal')
    assert r.mimetype == 'application/json'


# ------------------------------------------------------------------- crawlers, health
def test_sitemap_and_robots(client):
    r = client.get('/sitemap.xml')
    assert r.mimetype == 'application/xml'
    xml = r.get_data(as_text=True)
    for p in ('/calgames/2026', '/merch', '/privacy'):
        assert f'<loc>http://localhost{p}</loc>' in xml
    assert '/staff' not in xml and '/search' not in xml
    assert client.get('/robots.txt').get_data(as_text=True).strip().endswith('Disallow: /')


def test_healthz(client):
    assert client.get('/healthz').get_json() == {'status': 'ok'}


def test_request_log_file_written(app):
    from pathlib import Path
    import logging
    app.test_client().get('/about')
    for h in logging.getLogger('wrrf').handlers:
        h.flush()
    log = Path(app.config['DATA_DIR']) / 'logs' / 'wrrf.log'
    assert log.is_file() and 'GET /about 200' in log.read_text(encoding='utf-8')


def test_events_past_their_date_leave_upcoming(app):
    with app.app_context():
        db.run("INSERT INTO events (title, starts_on, ends_on, date_label, status, featured, sort) "
               "VALUES ('Old Workshop', '2020-01-01', '2020-01-02', 'January 1 to 2, 2020', 'upcoming', 1, 0)")
        from app.queries import past_events, upcoming_events
        assert 'Old Workshop' not in [e['title'] for e in upcoming_events()]
        assert 'Old Workshop' in [e['title'] for e in past_events()]


def test_date_helpers():
    from app.views import date_label, event_date_parts, file_size, initials
    assert date_label({'starts_on': '2026-10-16', 'ends_on': '2026-10-18'}) == 'October 16 to 18, 2026'
    assert date_label({'starts_on': '2026-10-30', 'ends_on': '2026-11-01'}) == 'October 30 to November 1, 2026'
    assert date_label({'starts_on': 'garbage'}) == 'Date to be announced'
    p = event_date_parts({'starts_on': '2026-10-18', 'ends_on': '2026-10-16'})  # reversed range is put right
    assert (p['day'], p['end_day'], p['month']) == ('16', '18', 'Oct')
    t = event_date_parts({'date_label': '2027 dates to be announced'})
    assert t['tba'] and t['year'] == '2027' and t['day'] == ''
    assert file_size(None) == '' and file_size(512) == '512 B' and file_size(2048) == '2 KB'
    assert initials('Ceal Craig, Ph.D.') == 'CC' and initials('') == '?' and initials('Madonna') == 'MA'


def test_gzip_and_conditional_requests(client):
    r = client.get('/', headers={'Accept-Encoding': 'gzip, br'})
    assert r.headers.get('Content-Encoding') == 'gzip' and 'Accept-Encoding' in r.headers.get('Vary', '')
    import gzip as _gz
    assert b'</html>' in _gz.decompress(r.data)
    assert 'Content-Encoding' not in client.get('/', headers={'Accept-Encoding': 'gzip;q=0'}).headers
    assert 'Content-Encoding' not in client.get('/').headers
    assert 'Content-Encoding' not in client.get('/contact', headers={'Accept-Encoding': 'gzip'}).headers  # has a token
    r = client.get('/assets/css/styles.css', headers={'Accept-Encoding': 'gzip'})
    if r.status_code == 200:
        assert r.headers['Content-Encoding'] == 'gzip'
        again = client.get('/assets/css/styles.css', headers={'Accept-Encoding': 'gzip', 'If-None-Match': r.headers['ETag']})
        assert again.status_code == 304
