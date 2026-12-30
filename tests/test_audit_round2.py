"""Audit round 2 (2026-12-29): IPv6 clients and per-IP limits (B1), text over the limit (B2), the order of people (B3)."""
from __future__ import annotations

import json
import re

import pytest

from app import db
from app.cms_store import LINK_MAX, TEXT_MAX, TEXTAREA_MAX
from app.security import rate_key
from cms_support import admin_client, post, text
from conftest import ADMIN_EMAIL, get_csrf
from test_contact_confirm import confirmations, fake_smtp, log_rows, mail_app, send, turn_on  # noqa: F401  (fixtures)


# ------------------------------------------------------------------ B1: one IPv6 /64 is one client
@pytest.mark.parametrize('ip,key', [
    ('203.0.113.9', '203.0.113.9'),
    ('2001:db8:1:2:aaaa::1', '2001:db8:1:2::/64'),
    ('2001:db8:1:2:ffff:ffff:ffff:ffff', '2001:db8:1:2::/64'),
    ('2001:db8:1:3::1', '2001:db8:1:3::/64'),
    ('::ffff:203.0.113.9', '203.0.113.9'),
    ('fe80::1%eth0', 'fe80::/64'),
    ('unknown', 'unknown'),
])
def test_rate_key(ip, key):
    assert rate_key(ip) == key


def _sign_in(c, token, ip, email=ADMIN_EMAIL):
    return c.post('/staff/login', data={'_csrf': token, 'email': email, 'password': 'nope'},
                  environ_base={'REMOTE_ADDR': ip}).status_code


def test_changing_address_inside_one_ipv6_network_does_not_dodge_the_sign_in_limit(client, app):
    token = get_csrf(client, '/staff/login')
    codes = [_sign_in(client, token, f'2001:db8:1:2::{i:x}') for i in range(1, 25)]
    first = codes.index(429)
    assert codes == [401] * first + [429] * (24 - first) and first <= 20
    assert _sign_in(client, token, '2001:db8:1:3::1', 'x@example.org') == 401       # another network is another client
    with app.app_context():       # the log names the address itself, not its network
        assert 'latest from 2001:db8:1:2::5' in db.scalar("SELECT detail FROM audit_log WHERE action = 'login_locked'")


def test_other_per_ip_limits_count_the_ipv6_network(client):
    codes = [client.get('/search/suggest?q=cal', environ_base={'REMOTE_ADDR': f'2001:db8:9:9::{i:x}'}).status_code
             for i in range(1, 63)]
    assert codes[:60] == [200] * 60 and codes[60:] == [429] * 2


def test_confirmation_cap_counts_the_ipv6_network_and_logs_the_address(mail_app, monkeypatch):  # noqa: F811
    from app import mailer
    monkeypatch.setattr(mailer, 'CONFIRM_PER_IP', 3)
    turn_on(mail_app)
    c = mail_app.test_client()
    for i in range(1, 6):
        c.environ_base['REMOTE_ADDR'] = f'2001:db8:1:2::{i}'
        send(c, f'person{i}@example.org', message=f'Message number {i} for the cap test.')
    assert len(confirmations()) == 3
    rows = log_rows(mail_app)
    assert [r['status'] for r in rows] == ['sent'] * 3 + ['skipped:ip-cap'] * 2
    assert [r['ip'] for r in rows] == [f'2001:db8:1:2::{i}' for i in range(1, 6)]
    c.environ_base['REMOTE_ADDR'] = '2001:db8:1:3::1'
    send(c, 'neighbor@example.org', message='A message from another network.')
    assert len(confirmations()) == 4


# ------------------------------------------------------------------ B2: text is never cut in silence
def _save_card(c, title):
    return post(c, '/staff/content', {'_group': 'about', 'l.about_do_cards.present': '1', 'l.about_do_cards._row.0': '1',
                                      'l.about_do_cards.title': title}, page='/staff/content?group=about')


def _stored(app, key):
    with app.app_context():
        return db.scalar('SELECT value FROM content_blocks WHERE key = ?', [key])


def test_long_text_in_a_list_is_refused_and_kept_in_the_form(app):
    c = admin_client(app)
    before, long = _stored(app, 'about_do_cards'), 'word ' * 119 + 'last'
    r = _save_card(c, long)
    body = text(r)
    assert r.status_code == 400 and f'is too long (599 characters; the limit is {TEXT_MAX})' in body
    assert long in body and _stored(app, 'about_do_cards') == before
    assert _save_card(c, 'x' * TEXT_MAX).status_code == 302
    assert json.loads(_stored(app, 'about_do_cards'))[0]['title'] == 'x' * TEXT_MAX


@pytest.mark.parametrize('key,value,limit', [
    ('about_mission_title', 'x', TEXT_MAX), ('home_hero_text', 'x', TEXTAREA_MAX), ('calgames_docs_url', 'https://example.org/', LINK_MAX)])
def test_blocks_over_the_limit_are_refused(app, key, value, limit):
    from app import cms_store
    with app.app_context():
        if key not in cms_store.content.BY_KEY:
            key = next(k for k, b in cms_store.content.BY_KEY.items() if b['type'] == 'text' and k.endswith('_title'))
        full = value + 'x' * (limit - len(value))
        assert cms_store.validate_block(key, full) == full
        with pytest.raises(cms_store.ValidationError, match='too long') as e:
            cms_store.validate_block(key, full + 'x')
        assert e.value.field == 'b.' + key


def test_editor_fields_carry_the_same_limits(app):
    page = text(admin_client(app).get('/staff/content?group=about'))
    tags = re.findall(r'<(?:input|textarea)[^>]*name="l\.about_do_cards\.title"[^>]*>', page)
    assert len(tags) > 1 and all(f'maxlength="{TEXT_MAX}"' in t for t in tags)          # the rows and the empty row
    home = text(admin_client(app).get('/staff/content?group=home'))
    assert f'maxlength="{TEXTAREA_MAX}"' in re.search(r'<textarea[^>]*name="b\.home_hero_text"[^>]*>', home).group(0)


# ------------------------------------------------------------------ B3: a new person goes last, an edited one stays
def _board(app, kind='board'):
    from app import cms_store
    with app.app_context():
        return [p['name'] for p in cms_store.list_people(kind)]


def test_new_people_go_last_and_an_edit_keeps_the_place(app):
    c = admin_client(app)
    before = _board(app)
    assert post(c, '/staff/people', {'name': 'New Director', 'kind': 'board', 'active': 'on'},
                page='/staff/people/new').status_code == 302
    assert _board(app) == before + ['New Director']
    with app.app_context():
        pid = db.scalar("SELECT id FROM people WHERE name = 'New Director'")
    assert post(c, f'/staff/people/{pid}', {'name': 'New Director', 'kind': 'board', 'role': 'Director', 'active': 'on'},
                page='/staff/people').status_code == 302
    assert _board(app) == before + ['New Director']
    post(c, '/staff/people', {'name': 'A Lead', 'kind': 'lead', 'active': 'on'}, page='/staff/people/new')
    leads = _board(app, 'lead')
    post(c, f'/staff/people/{pid}', {'name': 'New Director', 'kind': 'lead', 'active': 'on'}, page='/staff/people')
    assert _board(app) == before and _board(app, 'lead') == leads + ['New Director']      # a new group: last there
