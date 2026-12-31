"""The privacy policy names every page that sets a cookie (app/content/privacy.py, section "cookies").

The Cookies and Tracking section promises that reading the site sets no cookie and names the pages with a form that
do. This test walks every public GET route anonymously, with every hidden-until-ready switch turned on (so a page that
only exists once a feature is published is covered too) and the automated mailing-list sign-up ready, and fails when a
page sets a cookie that the policy does not name.
"""
from __future__ import annotations

import json
import re

import pytest

GROUP = 'news@example.org'

# Page -> the words in the Cookies section that name it. A new page with a form needs a row here AND a mention in
# the policy text (privacy_sections, row "cookies"), or this test fails.
NAMED = {
    '/contact': 'Contact',
    '/volunteer': 'Volunteer',
    '/lists/join': 'mailing list sign-up',
    '/lists/confirm': 'confirmation pages',
    '/staff/login': 'staff sign-in',
}


def _named(path: str) -> str | None:
    """The words that name `path`. Every staff page sends a visitor to the sign-in page (and its sign-in note is
    kept in that cookie), so the staff area is covered by "staff sign-in"."""
    if path in NAMED:
        return NAMED[path]
    return NAMED['/staff/login'] if path == '/staff' or path.startswith('/staff/') else None


@pytest.fixture
def full_app(make_app):
    from app import cms_store, content
    from app.groups import FakeProvider
    from app.hidden_features import FEATURES
    app = make_app(SMTP_HOST='smtp.example.test', SMTP_FROM='web@example.org')
    app.config['GROUPS_PROVIDER'] = FakeProvider()
    with app.app_context():
        cms_store.save_list('maillists', [{'label': 'WRRF News', 'description': 'Event dates.', 'group_address': GROUP,
                                           'join_url': '', 'audience': 'Everyone', 'show_on': 'home, volunteer',
                                           'button': 'Join WRRF News'}], None)
        toggles = {f['key'] for f in FEATURES} | {'maillists_api_enabled'}
        for key in sorted(toggles):
            if key in content.BY_KEY and content.BY_KEY[key]['type'] == 'toggle':
                cms_store.save_block(key, 'on', None)
    return app


def _cookie_text(app) -> str:
    html = app.test_client().get('/privacy').get_data(as_text=True)
    m = re.search(r'<details[^>]*\bid="cookies"[^>]*>(.*?)</details>', html, re.S)
    assert m, 'the privacy page has no Cookies section'
    return ' '.join(re.sub(r'<[^>]+>', ' ', m.group(1)).split())


def _public_paths(app) -> list[str]:
    out = set()
    for rule in app.url_map.iter_rules():
        if 'GET' not in (rule.methods or ()) or rule.arguments or rule.endpoint == 'static':
            continue
        out.add(rule.rule)
    return sorted(out)


def test_every_page_that_sets_a_cookie_is_named_in_the_policy(full_app):
    from app.routes.lists import list_id, make_token
    with full_app.test_request_context():
        token = make_token(GROUP, 'person@example.net')
    paths = _public_paths(full_app) + [f'/lists/join?list={list_id(GROUP)}', f'/lists/confirm?t={token}']
    setters = {}
    for path in paths:
        r = full_app.test_client().get(path)            # a fresh visitor every time
        cookies = r.headers.getlist('Set-Cookie')
        if cookies:
            setters[path.split('?', 1)[0]] = cookies
    assert {'/contact', '/lists/join', '/lists/confirm'} <= set(setters), setters   # the walk reached the forms
    text = _cookie_text(full_app)
    unnamed = sorted(p for p in setters if _named(p) is None)
    assert not unnamed, f'pages set a cookie the privacy policy does not name: {unnamed}'
    for path in setters:
        assert _named(path) in text, f'{path} sets a cookie but the Cookies section does not mention "{_named(path)}"'
    for path, cookies in setters.items():                # and it is the one cookie the policy describes
        assert all(c.startswith('wrrf_session=') for c in cookies), (path, cookies)


def test_reading_pages_stay_cookie_free(full_app):
    for path in ('/', '/about', '/privacy', '/calgames', '/resources'):
        assert full_app.test_client().get(path).headers.getlist('Set-Cookie') == [], path


def test_policy_states_the_mailing_list_facts():
    from app import content
    rows = {r['slug']: r['body'] for r in content.LISTS['privacy_sections']}
    collect, share, keep = rows['what-we-collect'], rows['how-we-share'], rows['how-long-we-keep-it']
    assert 'Google Groups' in collect and 'only after you confirm' in collect and 'expires after three days' in collect
    assert 'only the name of the list' in collect                     # the audit log row is the list name only
    assert 'Google Groups that run our mailing lists' in share
    assert 'the website keeps no copy' in keep
    assert 'mailing list sign-up and confirmation pages' in rows['cookies']


def test_the_previous_policy_text_moves_forward():
    """A database still holding the text before the mailing-list pass is upgraded (content SUPERSEDED)."""
    from app import content
    olds = [json.loads(v) for v in content.SUPERSEDED['privacy_sections']]
    before = [o for o in olds if any('(Contact and Volunteer)' in r['body'] for r in o)
              and not any('Google Groups' in r['body'] for r in o)]
    assert before, 'privacy_sections has no SUPERSEDED entry for the text before the mailing-list pass'
    current = content.LISTS['privacy_sections']
    assert [r['slug'] for r in before[-1]] == [r['slug'] for r in current]


def test_the_policy_text_before_the_accuracy_pass_moves_forward():
    from app import content
    current = {r['slug']: r['body'] for r in content.LISTS['privacy_sections']}
    assert "website's own database" in current['how-we-protect-it']
    assert '2-Step' not in current['how-we-protect-it']          # not until the owner confirms it
    assert 'sign-in attempts' in current['how-long-we-keep-it'] and 'backup copies' in current['how-long-we-keep-it']
    last = {r['slug']: r['body'] for r in json.loads(content.SUPERSEDED['privacy_sections'][-1])}
    assert 'on every WRRF account.' in last['how-we-protect-it'] and 'backup' not in last['how-long-we-keep-it']
    assert 'Confirmation email records' in last['how-long-we-keep-it']


def test_the_lists_code_keeps_the_promises_the_policy_makes(full_app, monkeypatch, caplog):
    """No address in the audit log or the application log; the token is sealed (no address in the URL)."""
    import logging
    from conftest import get_csrf
    sent = []
    monkeypatch.setattr('app.mailer._send', lambda settings, em, label='': sent.append(em) or True)
    c = full_app.test_client()
    from app.routes.lists import list_id
    with caplog.at_level(logging.INFO):
        c.post('/lists/join', data={'_csrf': get_csrf(c, '/lists/join'), 'email': 'person@example.net',
                                    'list': list_id(GROUP), 'leave_blank': ''})
        link = re.search(r'https?://\S+/lists/confirm\?t=(\S+)', sent[0].get_content())
        assert link and 'person' not in link.group(0) and 'example.net' not in link.group(0)
        c.post('/lists/confirm', data={'_csrf': get_csrf(c, '/lists/join'), 't': link.group(1)})
    assert 'person@example.net' not in caplog.text
    with full_app.app_context():
        from app import db
        rows = db.all("SELECT detail FROM audit_log WHERE action LIKE 'maillist_%'")
    assert rows and all('example.net' not in (r['detail'] or '') for r in rows)
