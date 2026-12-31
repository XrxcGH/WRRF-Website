"""Audit fixes for the Contact and Volunteer forms, mail status, sign-in log, and the staff dashboard."""
from __future__ import annotations

import re

from conftest import ADMIN_PASSWORD, do_login, get_csrf
from cms_support import admin_client, editor_client
from test_contact_confirm import FakeSMTP, fake_smtp, mail_app, send, set_block, stored  # noqa: F401  (fixtures)


def _form(token: str, **extra) -> dict:
    data = {'_csrf': token, 'form': 'contact', 'name': 'Test Person', 'email': 'test@example.org',
            'topic': 'General question', 'subject': '', 'message': 'A sentence to keep.'}
    data.update(extra)
    return data


def _rows(app, sql='SELECT * FROM contact_messages ORDER BY id') -> list[dict]:
    from app import db
    with app.app_context():
        return db.all(sql)


def test_safety_topic_goes_to_the_dedicated_address_only_while_live(mail_app):
    c = mail_app.test_client()
    send(c, topic='Safety concern', message='one')
    assert FakeSMTP.outbox[-1]['To'] == 'board@wrrf.org'
    set_block(mail_app, 'safety_address_live', 'on')
    send(c, topic='Safety concern', message='two')
    assert FakeSMTP.outbox[-1]['To'] == 'safety@wrrf.org'
    send(c, message='three')
    assert FakeSMTP.outbox[-1]['To'] == 'board@wrrf.org'
    set_block(mail_app, 'contact_safety_email', 'not an address')
    send(c, topic='Safety concern', message='four')
    assert FakeSMTP.outbox[-1]['To'] == 'board@wrrf.org'


def test_only_a_true_repeat_is_skipped(app, client):
    token = get_csrf(client)
    for extra in ({}, {}, {'topic': 'Sponsorship'}, {'name': 'Other Person'}, {'team': 'Team 1'}, {'subject': 'Again'}):
        client.post('/contact', data=_form(token, **extra))
    assert len(_rows(app)) == 5


def test_default_subject_is_set_only_when_storing(app, client):
    token = get_csrf(client)
    r = client.post('/contact', data=_form(token, email='nope'))
    assert re.search(r'id="c-subject"[^>]*value=""', r.get_data(as_text=True))
    client.post('/contact', data=_form(token, topic='Safety concern'))
    assert _rows(app)[0]['subject'] == 'Safety concern'


def test_expired_public_form_keeps_the_text_and_stores_nothing(app, client):
    get_csrf(client)
    for form, path in (('contact', '/contact'), ('volunteer', '/volunteer')):
        r = client.post('/contact', data=_form('stale', form=form))
        html = r.get_data(as_text=True)
        assert r.status_code == 403 and 'This form expired. Your text is still here.' in html
        assert 'A sentence to keep.' in html and 'Staff Sign-In' not in html.split('<main', 1)[1].split('</main>')[0]
        token = re.search(r'name="_csrf" value="([^"]+)"', html).group(1)
        assert token != 'stale'
    assert not _rows(app)
    assert client.post('/contact', data=_form(token)).status_code == 302      # the fresh token works
    blocked = app.test_client().post('/contact', data=_form('stale'))
    assert blocked.status_code == 403 and 'did not send the cookie' in blocked.get_data(as_text=True)


def test_another_website_never_fills_the_form_and_staff_keep_their_own_wording(app, client):
    r = client.post('/contact', data=_form(get_csrf(client)), headers={'Origin': 'https://evil.example'})
    html = r.get_data(as_text=True)
    assert r.status_code == 403 and 'A sentence to keep.' not in html and 'sent from another website' in html
    assert 'This page is for staff with access' not in html and not _rows(app)
    staff = client.post('/staff/login', data={'_csrf': 'stale', 'email': 'test@example.org', 'password': 'x'})
    assert staff.status_code == 403 and 'Go back, reload the page' in staff.get_data(as_text=True)


def test_rate_limit_keeps_the_text_and_says_how_long(app, client):
    token = get_csrf(client)
    for i in range(7):
        r = client.post('/contact', data=_form(token, message=f'Message number {i}'))
    html = r.get_data(as_text=True)
    assert r.status_code == 429 and r.headers['Retry-After'].isdigit()
    assert 'Message number 6' in html and re.search(r'Please wait \d+ minutes', html) and len(_rows(app)) == 6


def test_a_failed_notification_shows_on_the_dashboard_until_mail_works(mail_app):
    admin = admin_client(mail_app)
    FakeSMTP.fail = True
    send(mail_app.test_client(), message='one')
    rows = _rows(mail_app, "SELECT value FROM wrrf_meta WHERE key = 'mail:last_failure'")
    assert rows == [{'value': 'OSError'}]
    assert 'id="mail-failure"' in admin.get('/staff').get_data(as_text=True)
    FakeSMTP.fail = False
    send(mail_app.test_client(), message='two')
    assert 'id="mail-failure"' not in admin.get('/staff').get_data(as_text=True)


def test_only_email_addresses_reach_the_sign_in_log(client, app):
    do_login(client, email='Secret-Passphrase-1', password='x')
    do_login(client, email='test@example.org', password='x')
    details = [r['detail'] for r in _rows(app, "SELECT detail FROM audit_log WHERE action = 'login_failed' ORDER BY id")]
    assert details[0].startswith('not an email address (') and details[1].startswith('test@example.org (')


def test_editors_do_not_see_sign_in_events_on_the_dashboard(app):
    editor = editor_client(app)
    editor.post('/staff/logout', data={'_csrf': get_csrf(editor, '/staff/account')})
    admin = admin_client(app)
    assert '<strong>Signed out</strong>' in admin.get('/staff').get_data(as_text=True)
    do_login(editor, 'editor@example.test', 'Editor-Password-Long-7')
    html = editor.get('/staff').get_data(as_text=True)
    assert '<strong>Signed in</strong>' not in html and '<strong>Signed out</strong>' not in html


def test_wrong_current_password_takes_focus(app):
    admin = admin_client(app)
    r = admin.post('/staff/account/password', data={'_csrf': get_csrf(admin, '/staff/account'),
                                                    'current_password': ADMIN_PASSWORD + 'x',
                                                    'new_password': 'x', 'confirm_password': 'x'})
    assert re.search(r'id="pw-current"[^>]* autofocus', r.get_data(as_text=True))
