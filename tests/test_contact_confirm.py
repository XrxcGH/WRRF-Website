"""Confirmation email to people who send the Contact or Volunteer form (app/mailer.py: queue_confirmation).

A fake SMTP class replaces smtplib.SMTP, so nothing leaves the machine. The behaviors under test: off by default, needs SMTP,
only after the message is stored, one per address per day, per-IP and per-day caps, nothing to role or no-reply or WRRF
addresses, text part first, no echo of the sender's words, Reply-To the primary contact only while WRRF addresses are
live (none, and no mailbox named, while they are not), every decision logged.
"""
from __future__ import annotations

import re
import threading
from datetime import datetime, timedelta, timezone

import pytest

from conftest import get_csrf
from page_support import set_list

PRIMARY = 'info@wrrf.org'


class FakeSMTP:
    outbox: list = []
    fail = False

    def __init__(self, host, port, timeout=None, context=None):
        self.host, self.port, self.timeout = host, port, timeout

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def ehlo(self):
        pass

    def starttls(self, context=None):
        pass

    def login(self, user, password):
        pass

    def send_message(self, msg):
        if FakeSMTP.fail:
            raise OSError('connection refused')
        FakeSMTP.outbox.append(msg)


@pytest.fixture(autouse=True)
def fake_smtp(monkeypatch):
    FakeSMTP.outbox = []
    FakeSMTP.fail = False
    monkeypatch.setattr('app.mailer.smtplib.SMTP', FakeSMTP)
    monkeypatch.setattr('app.mailer.smtplib.SMTP_SSL', FakeSMTP)
    yield FakeSMTP


@pytest.fixture
def mail_app(make_app):
    return make_app(SMTP_HOST='smtp.invalid', SMTP_SECURITY='none', SMTP_FROM='website@wrrf.org', CONTACT_TO='board@wrrf.org')


def set_block(app, key: str, value: str) -> None:
    from app import content_store, db
    with app.app_context():
        db.run('UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = ?', [value, db.now_iso(), key])
        content_store.invalidate()


def turn_on(app) -> None:
    set_block(app, 'contact_confirm_email', 'on')


def drain() -> None:
    for t in threading.enumerate():
        if t.name.startswith('wrrf-mail'):
            t.join(10)


def send(client, email='ada@example.org', which='contact', message='A unique sentence about gearboxes 4471.', **more):
    form = {'_csrf': get_csrf(client, '/volunteer' if which == 'volunteer' else '/contact'), 'form': which,
            'name': 'Ada Quillfeather', 'email': email, 'team': 'Team Zephyrine', 'subject': 'Gearbox question 9931',
            'topic': 'Volunteering' if which == 'volunteer' else 'General question', 'message': message}
    if which == 'volunteer':
        form['topic'] = 'Year-round, wherever needed'
    form.update(more)
    r = client.post('/contact', data=form)
    drain()
    return r


def confirmations() -> list:
    return [m for m in FakeSMTP.outbox if 'Auto-Submitted' in m]


def notifications() -> list:
    return [m for m in FakeSMTP.outbox if 'Auto-Submitted' not in m]


def log_rows(app) -> list[dict]:
    from app import db
    with app.app_context():
        return db.all('SELECT * FROM confirmation_log ORDER BY id')


def stored(app) -> int:
    from app import db
    with app.app_context():
        return db.scalar('SELECT COUNT(*) FROM contact_messages')


# ------------------------------------------------------------------------------------------------- switches
def test_off_by_default_only_the_staff_notification_is_sent(mail_app):
    from app import content
    assert content.DEFAULTS['contact_confirm_email'] == 'off'
    c = mail_app.test_client()
    assert send(c).status_code == 302
    assert len(notifications()) == 1 and confirmations() == []
    assert notifications()[0]['To'] == 'board@wrrf.org'
    assert log_rows(mail_app) == []
    assert stored(mail_app) == 1


def test_nothing_is_sent_without_smtp_even_when_on(app, client):
    turn_on(app)
    assert send(client).status_code == 302
    assert FakeSMTP.outbox == [] and log_rows(app) == [] and stored(app) == 1


def test_confirmation_goes_to_the_sender_only(mail_app):
    turn_on(mail_app)
    c = mail_app.test_client()
    assert send(c, 'Ada@Example.org').status_code == 302
    assert len(notifications()) == 1 and len(confirmations()) == 1
    m = confirmations()[0]
    assert m['To'] == 'ada@example.org' and m['Cc'] is None and m['Bcc'] is None
    assert m['Reply-To'] is None and 'website@wrrf.org' in m['From']          # addresses not live: nothing to reply to
    assert m['Subject'] == 'We received your message'
    assert m['Auto-Submitted'] == 'auto-generated' and m['X-Auto-Response-Suppress'] == 'All'
    rows = log_rows(mail_app)
    assert len(rows) == 1 and rows[0]['status'] == 'sent' and rows[0]['form'] == 'contact'
    assert rows[0]['email'] == 'ada@example.org' and rows[0]['ip'] == '127.0.0.1'


def test_multipart_with_the_plain_text_part_first(mail_app):
    turn_on(mail_app)
    send(mail_app.test_client())
    m = confirmations()[0]
    assert m.get_content_type() == 'multipart/alternative'
    kinds = [p.get_content_type() for p in m.iter_parts()]
    assert kinds == ['text/plain', 'text/html']
    plain = m.get_body(preferencelist=('plain',)).get_content()
    html = m.get_body(preferencelist=('html',)).get_content()
    assert plain.startswith('Hello,') and 'Thank you for writing to the Western Region Robotics Forum' in plain
    assert '<table' in html and '#551A73' in html and 'lang="en"' in html and '<img' not in html and 'href=' not in html


def test_states_the_real_response_promise_from_the_contact_content(mail_app):
    turn_on(mail_app)
    send(mail_app.test_client())
    plain = confirmations()[0].get_body(preferencelist=('plain',)).get_content()
    assert 'We aim to answer within three business days.' in plain          # the Contact page's "Replies" fact, written once
    assert 'A WRRF volunteer will read it and write back.' in plain and 'contact form' in plain
    assert 'reply to this email' not in plain                                 # no mailbox while addresses are not live


def test_the_promise_follows_the_contact_content_and_is_never_invented(mail_app):
    turn_on(mail_app)
    set_list(mail_app, 'contact_facts', [{'term': 'Replies', 'text': 'We aim to answer within 5 business days.'}])
    c = mail_app.test_client()
    send(c)
    assert '5 business days' in confirmations()[0].get_body(preferencelist=('plain',)).get_content()
    set_list(mail_app, 'contact_facts', [{'term': 'Who answers', 'text': 'Volunteers.'}])
    send(c, 'grace@example.org')
    plain = confirmations()[1].get_body(preferencelist=('plain',)).get_content()
    assert 'business days' not in plain and 'Volunteers.' not in plain


def test_nothing_the_sender_wrote_is_echoed_back(mail_app):
    turn_on(mail_app)
    send(mail_app.test_client(), message='Please call 555-0147 about the parts we owe, from Zephyrine.')
    m = confirmations()[0]
    del m['Message-ID']                                                       # random digits here and in the boundary can hold 9931
    m.set_boundary('part')
    whole = m.as_string() + ''.join(p.get_content() for p in m.iter_parts())
    for secret in ('Quillfeather', 'Zephyrine', 'Gearbox', '9931', '555-0147', 'gearboxes', 'parts we owe', 'General question'):
        assert secret not in whole, secret
    assert 'ada@example.org' in m['To']                                       # the only thing from the form is the address


def test_volunteer_sign_up_gets_its_own_wording(mail_app):
    turn_on(mail_app)
    assert send(mail_app.test_client(), which='volunteer').status_code == 302
    m = confirmations()[0]
    assert m['Subject'] == 'We received your volunteer sign-up'
    assert 'offering to volunteer' in m.get_body(preferencelist=('plain',)).get_content()
    assert log_rows(mail_app)[0]['form'] == 'volunteer'


def test_wording_is_editable_and_html_escaped(mail_app):
    turn_on(mail_app)
    set_block(mail_app, 'mail_confirm_subject_contact', 'Got it, thank you')
    set_block(mail_app, 'mail_confirm_intro_contact', 'We have it <script>alert(1)</script> & will reply.')
    send(mail_app.test_client())
    m = confirmations()[0]
    assert m['Subject'] == 'Got it, thank you'
    assert '<script>alert(1)</script>' in m.get_body(preferencelist=('plain',)).get_content()
    html = m.get_body(preferencelist=('html',)).get_content()
    assert '<script' not in html and '&lt;script&gt;' in html and '&amp; will reply' in html


def test_missing_wording_sends_nothing(mail_app):
    turn_on(mail_app)
    set_block(mail_app, 'mail_confirm_intro_contact', '')
    send(mail_app.test_client())
    assert confirmations() == [] and len(notifications()) == 1 and stored(mail_app) == 1


def test_invalid_reply_address_sends_nothing_once_addresses_are_live(mail_app):
    turn_on(mail_app)
    set_block(mail_app, 'emails_live', 'on')
    set_block(mail_app, 'contact_email', 'not-an-address')
    send(mail_app.test_client())
    assert confirmations() == [] and stored(mail_app) == 1


def test_reply_address_is_not_needed_while_addresses_are_not_live(mail_app):
    turn_on(mail_app)
    set_block(mail_app, 'contact_email', 'not-an-address')
    send(mail_app.test_client())
    assert len(confirmations()) == 1 and confirmations()[0]['Reply-To'] is None


def test_invalid_sender_sends_nothing(make_app):
    app = make_app(SMTP_HOST='smtp.invalid', SMTP_SECURITY='none', SMTP_FROM='not-an-address', SMTP_USER='')
    turn_on(app)
    send(app.test_client())
    assert confirmations() == [] and stored(app) == 1


# ------------------------------------------------------------------------------------------------- Reply-To and emails_live
def test_reply_to_follows_the_emails_live_switch(mail_app):
    turn_on(mail_app)
    c = mail_app.test_client()
    send(c)                                                                    # off (the default): no way to write back
    off = confirmations()[0]
    whole = off.as_string() + ''.join(p.get_content() for p in off.iter_parts())
    assert off['Reply-To'] is None and 'reply to this email' not in whole
    assert PRIMARY not in whole and 'contact form' in whole
    set_block(mail_app, 'emails_live', 'on')
    send(c, 'grace@example.org')
    on = confirmations()[1]
    assert on['Reply-To'] == PRIMARY
    assert 'To add something, reply to this email.' in on.get_body(preferencelist=('plain',)).get_content()


def test_the_visitor_address_never_reaches_the_application_log(mail_app, caplog):
    import logging
    turn_on(mail_app)
    with caplog.at_level(logging.INFO, logger='wrrf.mailer'):
        send(mail_app.test_client())
    assert len(confirmations()) == 1
    assert 'ada@example.org' not in caplog.text and 'confirmation email sent to the requester' in caplog.text


# ------------------------------------------------------------------------------------------------- only after storing
def test_failed_validation_honeypot_and_duplicates_send_nothing(mail_app):
    turn_on(mail_app)
    c = mail_app.test_client()
    assert send(c, email='not-an-email').status_code == 400
    assert send(c, leave_blank='http://spam.example').status_code == 302
    assert FakeSMTP.outbox == [] and stored(mail_app) == 0
    assert send(c).status_code == 302
    assert send(c).status_code == 302                                          # the same message again: stored once
    assert stored(mail_app) == 1 and len(confirmations()) == 1 and len(notifications()) == 1


def test_a_mail_problem_never_fails_the_request_or_loses_the_message(mail_app):
    turn_on(mail_app)
    FakeSMTP.fail = True
    c = mail_app.test_client()
    assert send(c).status_code == 302
    assert stored(mail_app) == 1 and FakeSMTP.outbox == []
    assert [r['status'] for r in log_rows(mail_app)] == ['failed']
    # a failed attempt used the allowance: a second message does not retry the confirmation within the day
    FakeSMTP.fail = False
    send(c, message='A different message entirely.')
    assert confirmations() == [] and log_rows(mail_app)[-1]['status'] == 'skipped:address-cap'


def test_queue_confirmation_never_raises(mail_app, monkeypatch):
    from app import mailer
    turn_on(mail_app)
    from app.content_store import get_blocks, get_lists
    monkeypatch.setattr(mailer, 'build_confirmation', lambda *a, **k: (_ for _ in ()).throw(ValueError('boom')))
    with mail_app.app_context():
        out = mailer.queue_confirmation(mail_app, mail_app.config['WRRF_SETTINGS'], email='x@example.org', form='contact',
                                        ip='9.9.9.9', blocks=get_blocks(), lists=get_lists())
    assert out == 'skipped:error' and FakeSMTP.outbox == []


# ------------------------------------------------------------------------------------------------- caps
def test_one_per_address_per_day_then_again_after_the_window(mail_app):
    turn_on(mail_app)
    c = mail_app.test_client()
    send(c, message='First message about the field.')
    send(c, message='Second message about the field.')
    send(c, 'ADA@example.org', message='Third message about the field.')       # same address, different case
    assert len(confirmations()) == 1 and len(notifications()) == 3 and stored(mail_app) == 3
    assert [r['status'] for r in log_rows(mail_app)] == ['sent', 'skipped:address-cap', 'skipped:address-cap']
    from app import db
    old = (datetime.now(timezone.utc) - timedelta(hours=25)).strftime('%Y-%m-%dT%H:%M:%S.000Z')
    with mail_app.app_context():
        db.run('UPDATE confirmation_log SET created_at = ?', [old])
    send(c, message='Fourth message after a day.')
    assert len(confirmations()) == 2


def test_per_ip_cap(mail_app, monkeypatch):
    from app import mailer
    monkeypatch.setattr(mailer, 'CONFIRM_PER_IP', 3)
    turn_on(mail_app)
    c = mail_app.test_client()
    for i in range(5):
        send(c, f'person{i}@example.org', message=f'Message number {i} for the cap test.')
    assert len(confirmations()) == 3 and len(notifications()) == 5
    assert [r['status'] for r in log_rows(mail_app)] == ['sent'] * 3 + ['skipped:ip-cap'] * 2


def test_per_day_cap_for_the_whole_site(mail_app, monkeypatch):
    from app import mailer
    monkeypatch.setattr(mailer, 'CONFIRM_PER_DAY', 2)
    turn_on(mail_app)
    c = mail_app.test_client()
    for i in range(4):
        send(c, f'person{i}@example.org', message=f'Message number {i} for the day cap.')
    assert len(confirmations()) == 2
    assert [r['status'] for r in log_rows(mail_app)][-2:] == ['skipped:day-cap'] * 2


@pytest.mark.parametrize('address', ['noreply@example.org', 'no-reply@example.org', 'No_Reply+x@example.org', 'donotreply@example.org',
                                     'do.not.reply@example.org', 'mailer-daemon@example.org', 'postmaster@example.org',
                                     'info@example.org', 'support@example.org', 'sales+form@example.org', 'admin@example.org',
                                     'webmaster@example.org', 'hello@example.org', 'bounces-abc@example.org'])
def test_no_confirmation_to_role_or_no_reply_addresses(mail_app, address):
    turn_on(mail_app)
    assert send(mail_app.test_client(), address).status_code == 302
    assert confirmations() == [] and len(notifications()) == 1 and stored(mail_app) == 1
    assert log_rows(mail_app)[0]['status'] == 'skipped:role-address'


def test_no_confirmation_to_wrrf_addresses(mail_app):
    turn_on(mail_app)
    c = mail_app.test_client()
    send(c, 'treasurer@wrrf.org', message='Testing from a WRRF mailbox.')
    send(c, 'board@wrrf.org', message='Testing from the notification mailbox.')
    assert confirmations() == [] and [r['status'] for r in log_rows(mail_app)] == ['skipped:own-address'] * 2


def test_role_address_detection_does_not_catch_people():
    from app.mailer import is_role_address
    for ok in ('ada@example.org', 'noah.reyes@example.org', 'helen@example.org', 'reply.guy@example.org',
               'robin+frc@example.org', 'sam.office.worker@example.org', 'teamwork@example.org', 'infosec.ian@example.org'):
        assert not is_role_address(ok), ok
    for bad in ('noreply@x.org', 'NO-REPLY@x.org', 'postmaster@x.org', 'info@x.org', 'Support@x.org'):
        assert is_role_address(bad), bad


def test_skip_reasons_unit():
    from app.mailer import confirmation_skip_reason as why
    own = ['website@wrrf.org', 'info@wrrf.org']
    assert why('ada@example.org', own) is None
    assert why('', own) == 'address' and why('a@b', own) == 'address' and why('a..b@example.org', own) == 'address'
    assert why('x' * 250 + '@example.org', own) == 'address'
    assert why('info@example.org', own) == 'role-address'
    assert why('someone@wrrf.org', own) == 'own-address' and why('INFO@WRRF.ORG', own) == 'role-address'


# ------------------------------------------------------------------------------------------------- log and storage
def test_old_log_rows_are_removed_as_new_ones_are_written(mail_app):
    turn_on(mail_app)
    from app import db
    with mail_app.app_context():
        db.run("INSERT INTO confirmation_log (created_at, form, email, ip, status) VALUES ('2020-01-01T00:00:00.000Z','contact','old@example.org','1.1.1.1','sent')")
    send(mail_app.test_client())
    emails = [r['email'] for r in log_rows(mail_app)]
    assert emails == ['ada@example.org']


def test_old_log_rows_are_removed_without_a_new_confirmation(app, client):
    from app import db
    fresh = datetime.now(timezone.utc) - timedelta(days=89)
    with app.app_context():
        for when, email in ((fresh - timedelta(days=2), 'old@example.org'), (fresh, 'fresh@example.org')):
            db.run("INSERT INTO confirmation_log (created_at, form, email, ip, status) VALUES (?,'contact',?,'1.1.1.1','sent')",
                   [when.strftime('%Y-%m-%dT%H:%M:%S.000Z'), email])
    app.extensions.pop('wrrf_confirm_pruned', None)          # as if an hour has passed
    assert client.get('/healthz').status_code == 200
    assert [r['email'] for r in log_rows(app)] == ['fresh@example.org']


def test_the_privacy_page_states_the_confirmation_record_and_its_period(client):
    from app import mailer
    page = client.get('/privacy').get_data(as_text=True)
    assert 'Confirmation emails.' in page
    assert re.search(rf'Confirmation email records</t[hd]>\s*<td[^>]*>{mailer.CONFIRM_KEEP_DAYS} days<', page)


def test_the_table_is_created_by_a_migration_and_is_idempotent(app):
    import importlib
    from app import db
    mod = importlib.import_module('app.migrations.164_confirmation_log')
    with app.app_context():
        assert db.get_db().table_exists('confirmation_log')
        mod.run(db.get_db())
        mod.run(db.get_db())
        cols = {c for c in db.get_db().columns('confirmation_log')}
    assert {'id', 'created_at', 'form', 'email', 'ip', 'status', 'detail'} <= cols


def test_content_blocks_are_in_the_contact_group_and_off(app):
    from app import content
    keys = [k for k in content.BY_KEY if k.startswith('mail_confirm_')] + ['contact_confirm_email']
    assert len(keys) >= 10
    for k in keys:
        assert content.BY_KEY[k]['page'] == 'Contact', k
    assert content.BY_KEY['contact_confirm_email']['type'] == 'toggle'
    assert 'SMTP' in content.BY_KEY['contact_confirm_email']['hint']
    for k in keys:                                               # no placeholder text, and the dash and American-spelling rules hold
        v = str(content.DEFAULTS.get(k, ''))
        assert not re.search(r'[–—]', v) and not re.search(r'(?i)\b(tbd|lorem|todo)\b', v)


def test_confirmation_wording_is_not_searchable_as_page_text(client):
    html = client.get('/search?q=one-time+confirmation').get_data(as_text=True)
    assert 'we will not email you again' not in html


def test_anonymous_page_views_still_set_no_cookie(app, client):
    turn_on(app)
    r = client.get('/about')
    assert 'Set-Cookie' not in r.headers
