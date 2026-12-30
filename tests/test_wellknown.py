"""/.well-known/security.txt (RFC 9116) from the editable 'security_contact_email' block; 404 while blank."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def test_block_is_defined_blank_in_the_global_group():
    from app import content
    block = content.BY_KEY['security_contact_email']
    assert block['value'] == '' and block['page'] == 'Global' and block['type'] == 'text'
    assert 'not live yet' in block['label'] and 'two people' in block['hint']
    assert content.BY_KEY['security_policy_url']['type'] == 'url'


def test_404_while_blank(client):
    assert client.get('/.well-known/security.txt').status_code == 404
    assert client.get('/security.txt').status_code == 404


def test_published_once_an_address_is_set(app, client):
    _set(app, 'security_contact_email', 'security@wrrf.org')
    resp = client.get('/.well-known/security.txt')
    assert resp.status_code == 200 and resp.mimetype == 'text/plain'
    body = resp.get_data(as_text=True)
    assert 'Contact: mailto:security@wrrf.org\n' in body
    assert 'Preferred-Languages: en\n' in body
    assert 'Canonical: http://localhost/.well-known/security.txt\n' in body
    assert 'Policy:' not in body
    expires = re.search(r'^Expires: (\S+)$', body, re.M).group(1)
    when = datetime.fromisoformat(expires.replace('Z', '+00:00'))
    now = datetime.now(timezone.utc)
    assert now + timedelta(days=150) < when < now + timedelta(days=365)
    assert expires.endswith('Z')
    assert 'Set-Cookie' not in resp.headers
    legacy = client.get('/security.txt')
    assert legacy.status_code == 301 and legacy.headers['Location'].endswith('/.well-known/security.txt')


def test_policy_line_is_absolute_https_only(app, client, monkeypatch):
    _set(app, 'security_contact_email', 'security@wrrf.org')
    _set(app, 'security_policy_url', 'https://wrrf.org/p/security')
    assert 'Policy: https://wrrf.org/p/security\n' in client.get('/.well-known/security.txt').get_data(as_text=True)
    _set(app, 'security_policy_url', 'http://insecure.example/policy')
    assert 'Policy:' not in client.get('/.well-known/security.txt').get_data(as_text=True)


def test_relative_policy_uses_site_url_in_production(make_app):
    app = make_app(WRRF_ENV='production', SITE_URL='https://wrrf.org')
    _set(app, 'security_contact_email', 'security@wrrf.org')
    _set(app, 'security_policy_url', '/p/security')
    body = app.test_client().get('/.well-known/security.txt', base_url='https://wrrf.org').get_data(as_text=True)
    assert 'Canonical: https://wrrf.org/.well-known/security.txt' in body
    assert 'Policy: https://wrrf.org/p/security' in body


def test_expires_is_computed_at_request_time(app):
    from app.routes.wellknown import security_txt_body
    _set(app, 'security_contact_email', 'security@wrrf.org')
    with app.test_request_context('/'):
        a = security_txt_body(datetime(2027, 1, 1, tzinfo=timezone.utc))
        b = security_txt_body(datetime(2027, 6, 1, tzinfo=timezone.utc))
    assert 'Expires: 2027-06-30T00:00:00Z' in a and 'Expires: 2027-11-28T00:00:00Z' in b
