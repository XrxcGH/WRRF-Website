"""Mailing lists, automated mode: double opt-in through /lists/join and /lists/confirm, sealed expiring tokens, the
same answer for every branch, caps, honeypot, CSRF, and the provider call (a FakeProvider; app/groups.py)."""
from __future__ import annotations

import base64
import re

import pytest

from conftest import do_login, get_csrf

GROUP = 'news@example.org'


@pytest.fixture
def api_app(make_app, monkeypatch):
    from app import cms_store
    from app.groups import FakeProvider
    app = make_app(SMTP_HOST='smtp.example.test', SMTP_FROM='web@example.org')
    app.config['GROUPS_PROVIDER'] = FakeProvider()
    with app.app_context():
        cms_store.save_list('maillists', [{'label': 'WRRF News', 'description': 'Event dates.', 'group_address': GROUP,
                                           'join_url': 'https://groups.google.com/g/wrrf-community', 'audience': 'Everyone',
                                           'show_on': 'home, volunteer', 'button': 'Join WRRF News'}], None)
        cms_store.save_block('maillists_api_enabled', 'on', None)
    sent = []
    monkeypatch.setattr('app.mailer._send', lambda settings, em, label='': sent.append(em) or True)
    app.sent = sent
    return app


def _list_id(app):
    from app.routes.lists import list_id
    return list_id(GROUP)


def _signup(app, client, email='person@example.net', **extra):
    token = get_csrf(client, '/lists/join')
    data = {'_csrf': token, 'email': email, 'list': _list_id(app), 'leave_blank': ''}
    data.update(extra)
    return client.post('/lists/join', data=data)


def _link(em) -> str:
    m = re.search(r'https?://\S+/lists/confirm\?t=\S+', em.get_content())
    assert m, em.get_content()
    return m.group(0)


# ------------------------------------------------------------------------------------------------ buttons
def test_buttons_switch_to_the_sign_up_page_when_ready(api_app):
    html = api_app.test_client().get('/').get_data(as_text=True)
    assert f'href="/lists/join?list={_list_id(api_app)}#signup"' in html
    assert 'We email you a link to confirm' in html
    assert 'Set-Cookie' not in api_app.test_client().get('/').headers


def test_buttons_stay_join_links_until_everything_is_set_up(make_app):
    from app import cms_store
    app = make_app()          # no SMTP and no Google settings
    with app.app_context():
        cms_store.save_list('maillists', [{'label': 'WRRF News', 'group_address': GROUP,
                                           'join_url': 'https://groups.google.com/g/wrrf-community', 'show_on': 'home'}], None)
        cms_store.save_block('maillists_api_enabled', 'on', None)
    html = app.test_client().get('/').get_data(as_text=True)
    assert '/lists/join' not in html and 'https://groups.google.com/g/wrrf-community' in html
    # the sign-up page itself shows the join links instead of a form
    page = app.test_client().get('/lists/join').get_data(as_text=True)
    assert 'name="email"' not in page and 'https://groups.google.com/g/wrrf-community' in page


# ------------------------------------------------------------------------------------------- double opt-in
def test_full_double_opt_in_adds_the_member_after_the_click(api_app):
    c = api_app.test_client()
    r = _signup(api_app, c)
    assert r.status_code == 303 and r.headers['Location'].endswith('/lists/join?sent=1#signup')
    assert len(api_app.sent) == 1
    em = api_app.sent[0]
    assert em['To'] == 'person@example.net' and em['Auto-Submitted'] == 'auto-generated'
    assert 'WRRF News' in em.get_content()
    provider = api_app.config['GROUPS_PROVIDER']
    assert provider.calls == [], 'nobody is added before the click'
    link = _link(em)
    path = link.split('://', 1)[1].split('/', 1)[1]
    page = c.get('/' + path)
    body = page.get_data(as_text=True)
    assert page.status_code == 200 and 'Confirm and join' in body and 'WRRF News' in body
    assert 'noindex' in body
    assert provider.calls == [], 'opening the link (or a mail scanner prefetching it) adds nobody'
    token = re.search(r'name="t" value="([^"]+)"', body).group(1)
    done = c.post('/lists/confirm', data={'_csrf': get_csrf(c, '/' + path), 't': token})
    assert done.status_code == 200 and 'You Are on the List' in done.get_data(as_text=True)
    assert provider.members[GROUP] == {'person@example.net'}
    again = c.post('/lists/confirm', data={'_csrf': get_csrf(c, '/' + path), 't': token})
    assert again.status_code == 200 and 'You Are on the List' in again.get_data(as_text=True), 'a second click is fine'
    with api_app.app_context():
        from app import db
        rows = db.all("SELECT detail FROM audit_log WHERE action = 'maillist_signup_confirmed'")
    assert rows and all('person@example.net' not in (r['detail'] or '') for r in rows), 'no address in the audit log'


def test_sent_page_reads_the_same_for_every_branch(api_app):
    """Valid, capped, and honeypot requests all end on the same page, so nothing reveals an address."""
    c = api_app.test_client()
    answers = []
    for kw in ({}, {}, {}, {'leave_blank': 'bot'}):
        r = _signup(api_app, c, **kw)
        answers.append((r.status_code, r.headers.get('Location')))
    assert len(set(answers)) == 1, answers
    assert len(api_app.sent) == 2, 'two emails per address per day; the third and the bot get none'
    page = c.get('/lists/join?sent=1').get_data(as_text=True)
    assert 'Check your inbox' in page and 'If that address can join' in page


def test_invalid_input_is_a_form_error_not_a_send(api_app):
    c = api_app.test_client()
    r = _signup(api_app, c, email='not-an-email')
    assert r.status_code == 400 and 'Enter a valid email address.' in r.get_data(as_text=True)
    r = _signup(api_app, c, list='nope')
    assert r.status_code == 400 and 'Choose a list.' in r.get_data(as_text=True)
    assert api_app.sent == []


def test_per_ip_limit_answers_429(api_app):
    from app.routes.lists import SIGNUP_PER_IP
    c = api_app.test_client()
    codes = [_signup(api_app, c, email=f'p{i}@example.net').status_code for i in range(SIGNUP_PER_IP + 1)]
    assert codes[-1] == 429 and codes[0] == 303


def test_posts_need_the_csrf_token(api_app):
    c = api_app.test_client()
    assert c.post('/lists/join', data={'email': 'a@example.net', 'list': _list_id(api_app)}).status_code == 403
    assert c.post('/lists/confirm', data={'t': 'x'}).status_code == 403
    assert api_app.sent == []


def test_switching_the_toggle_off_closes_the_flow(api_app):
    from app import cms_store
    with api_app.app_context():
        cms_store.save_block('maillists_api_enabled', 'off', None)
    c = api_app.test_client()
    assert c.get('/lists/join').status_code == 404
    token = get_csrf(c, '/contact')
    assert c.post('/lists/join', data={'_csrf': token, 'email': 'a@example.net'}).status_code == 404


# ---------------------------------------------------------------------------------------------- the token
def test_token_is_sealed_signed_and_expires(api_app):
    from app.routes.lists import make_token, read_token
    with api_app.test_request_context('/'):
        tok = make_token(GROUP, 'secret.person@example.net')
        assert read_token(tok) == {'g': GROUP, 'e': 'secret.person@example.net'}
        body = tok.rsplit('.', 2)[0]
        raw = base64.urlsafe_b64decode(body + '=' * (-len(body) % 4))
        assert b'secret.person' not in raw and 'secret' not in tok, 'the address never shows in a link or a log'
        assert read_token(tok[:-2] + ('AA' if not tok.endswith('AA') else 'BB')) is None, 'tampering is refused'
        assert read_token(tok, max_age=-1) is None, 'expired'
        assert read_token('') is None and read_token('x' * 2000) is None


def test_expired_or_forged_link_shows_the_expired_page(api_app):
    c = api_app.test_client()
    r = c.get('/lists/confirm?t=forged.token.value')
    assert r.status_code == 200 and 'This Link Has Expired' in r.get_data(as_text=True)
    r = c.post('/lists/confirm', data={'_csrf': get_csrf(c, '/lists/join'), 't': 'forged'})
    assert r.status_code == 400
    assert api_app.config['GROUPS_PROVIDER'].calls == []


def test_a_removed_list_cannot_be_joined_with_an_old_link(api_app):
    from app import cms_store
    from app.routes.lists import make_token
    with api_app.test_request_context('/'):
        tok = make_token('gone@example.org', 'person@example.net')
    r = api_app.test_client().get('/lists/confirm', query_string={'t': tok})
    assert 'This Link Has Expired' in r.get_data(as_text=True)


def test_provider_failure_shows_a_clear_page_and_is_logged(api_app):
    from app.routes.lists import make_token
    api_app.config['GROUPS_PROVIDER'].fail = True
    c = api_app.test_client()
    with api_app.test_request_context('/'):
        tok = make_token(GROUP, 'person@example.net')
    r = c.post('/lists/confirm', data={'_csrf': get_csrf(c, '/lists/join'), 't': tok})
    assert r.status_code == 503 and 'We Could Not Finish Your Sign-Up' in r.get_data(as_text=True)
    with api_app.app_context():
        from app import db
        assert db.get("SELECT 1 AS x FROM audit_log WHERE action = 'maillist_signup_failed'")


def test_confirmation_email_has_no_html_and_carries_the_postal_address(api_app):
    _signup(api_app, api_app.test_client())
    em = api_app.sent[0]
    assert em.get_content_type() == 'text/plain'
    from app import content
    assert content.DEFAULTS['contact_address'].split('\n')[0].split(',')[0] in em.get_content()


def test_confirmation_email_footer_names_the_organization_once(api_app):
    _signup(api_app, api_app.test_client())
    body = api_app.sent[0].get_content()
    footer = body.rstrip('\n').rsplit('\n', 1)[-1]
    assert footer == 'Western Region Robotics Forum, Inc., 2530 Berryessa Road, #134, San Jose, CA 95132'
    assert body.count('Western Region Robotics Forum') == 1


def test_footer_follows_the_address_and_legal_name_blocks(api_app, monkeypatch):
    import app.routes.lists as mod
    monkeypatch.setattr(mod, 'get_lists', lambda: {'about_legal_facts': [
        {'term': 'Legal Name', 'text': 'Western Region Robotics Forum, Inc.'}]})
    with api_app.app_context():
        # staff wrote the address without the name: the legal name goes in front, once
        assert mod.postal_footer({'contact_address': 'PO Box 1\nSan Jose, CA 95101'}) == \
            'Western Region Robotics Forum, Inc., PO Box 1, San Jose, CA 95101'
        # an older stored value with <br> line breaks reads the same as the current one
        assert mod.postal_footer({'contact_address': 'Western Region Robotics Forum, Inc.<br>2530 Berryessa Road, '
                                                     '#134<br>San Jose, CA 95132'}) == \
            'Western Region Robotics Forum, Inc., 2530 Berryessa Road, #134, San Jose, CA 95132'
        assert mod.postal_footer({'contact_address': ''}) == ''


# ---------------------------------------------------------------------------------------------- staff side
def test_status_page_reports_ready_and_the_connection_check(api_app):
    c = api_app.test_client()
    do_login(c)
    body = c.get('/staff/lists').get_data(as_text=True)
    assert 'Automated sign-up' in body and GROUP in body and 'Sign-up form on this site' in body
    r = c.post('/staff/lists/check', data={'_csrf': get_csrf(c, '/staff/lists')})
    assert r.status_code in (302, 303)
    assert 'connected to news@example.org' in c.get('/staff/lists').get_data(as_text=True)


def test_staff_preview_while_off_shows_the_form_and_the_notice(api_app):
    from app import cms_store
    with api_app.app_context():
        cms_store.save_block('maillists_api_enabled', 'off', None)
    c = api_app.test_client()
    do_login(c)
    r = c.get('/lists/join')
    body = r.get_data(as_text=True)
    assert r.status_code == 200 and 'Preview, not published' in body and 'name="email"' in body
    assert 'noindex' in r.headers.get('X-Robots-Tag', '')
