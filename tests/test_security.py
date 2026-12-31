"""CSRF, lazy cookies, headers and CSP, rate limiting and IP spoofing, passwords, sessions and guards."""
from __future__ import annotations

import bcrypt
import pytest

from app import db
from app.security import (RateLimiter, client_ip_from, content_security_policy, frame_sources, hash_password,
                          password_needs_rehash, password_problems, valid_frame_origin, verify_password)
from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, do_login, get_csrf


def _cookie_names(resp):
    return [h.split('=', 1)[0] for h in resp.headers.getlist('Set-Cookie')]


# ----------------------------------------------------------------------- lazy cookies
@pytest.mark.parametrize('path', ['/', '/about', '/calgames', '/calendar', '/search?q=calgames', '/robots.txt'])
def test_anonymous_pages_without_forms_set_no_cookie(client, path):
    r = client.get(path)
    assert r.status_code == 200
    assert 'wrrf_session' not in _cookie_names(r)


def test_form_page_sets_cookie(client):
    r = client.get('/contact')
    assert 'wrrf_session' in _cookie_names(r)
    cookie = [h for h in r.headers.getlist('Set-Cookie') if h.startswith('wrrf_session')][0]
    assert 'HttpOnly' in cookie and 'SameSite=Lax' in cookie


# ----------------------------------------------------------------------------- CSRF
def _contact(token=None, **extra):
    data = {'form': 'contact', 'name': 'A', 'email': 'a@example.org', 'topic': 'CalGames', 'message': 'Hi'}
    if token is not None:
        data['_csrf'] = token
    data.update(extra)
    return data


def test_csrf_missing_and_wrong_tokens_are_refused(client):
    get_csrf(client)
    assert client.post('/contact', data=_contact()).status_code == 403
    assert client.post('/contact', data=_contact('garbage')).status_code == 403
    r = client.post('/contact', data=_contact('garbage'))
    assert 'expired' in r.get_data(as_text=True) or 'form' in r.get_data(as_text=True)


def test_csrf_token_bound_to_session(app):
    a, b = app.test_client(), app.test_client()
    token_a = get_csrf(a)
    get_csrf(b)
    assert b.post('/contact', data=_contact(token_a)).status_code == 403
    assert a.post('/contact', data=_contact(token_a)).status_code == 302


def test_csrf_without_session_cookie(app):
    a = app.test_client()
    token = get_csrf(a)
    fresh = app.test_client()
    assert fresh.post('/contact', data=_contact(token)).status_code == 403


def test_csrf_expired_token(app, monkeypatch):
    import app.security as sec
    c = app.test_client()
    token = get_csrf(c)
    monkeypatch.setattr(sec, 'CSRF_MAX_AGE', -1)
    r = c.post('/contact', data=_contact(token))
    assert r.status_code == 403 and 'This form expired' in r.get_data(as_text=True)


def test_csrf_origin_and_referer_checks(client):
    token = get_csrf(client)
    assert client.post('/contact', data=_contact(token), headers={'Origin': 'https://evil.example'}).status_code == 403
    assert client.post('/contact', data=_contact(token), headers={'Origin': 'null'}).status_code == 403
    assert client.post('/contact', data=_contact(token), headers={'Referer': 'https://evil.example/x'}).status_code == 403
    r = client.post('/contact', data=_contact(token), headers={'Origin': 'http://localhost'})
    assert r.status_code == 302


def test_csrf_token_accepted_from_header(client):
    token = get_csrf(client)
    assert client.post('/contact', data=_contact(), headers={'X-CSRF-Token': token}).status_code == 302


def test_post_to_unknown_url_is_404_not_403(client):
    assert client.post('/no-such-page').status_code == 404
    assert client.post('/about').status_code == 405


# ---------------------------------------------------------------- headers and CSP
def test_security_headers(client):
    r = client.get('/')
    csp = r.headers['Content-Security-Policy']
    assert "script-src 'self'" in csp and "object-src 'none'" in csp and 'unsafe-eval' not in csp
    assert "frame-ancestors 'self'" in csp and 'https://www.youtube-nocookie.com' in csp
    assert 'fonts.googleapis' not in csp
    assert r.headers['X-Content-Type-Options'] == 'nosniff'
    assert r.headers['Referrer-Policy'] == 'strict-origin-when-cross-origin'
    assert 'Strict-Transport-Security' not in r.headers  # development and test over plain http


def test_staff_pages_are_not_cached(client):
    r = client.get('/staff/login')
    assert r.headers['Cache-Control'] == 'no-store'


def test_bad_feed_url_cannot_break_the_csp(app):
    with app.app_context():
        for bad in ('https://a.example;script-src *', 'https://a.example, https://b.example', 'https://a.example\n',
                    "https://a.example'", 'https://a b.example'):
            db.run("UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = 'social_instagram_feed_url'",
                   [bad, bad])
            from app.content_store import invalidate
            invalidate()
            with app.test_request_context('/'):
                frames = frame_sources()
            assert all(valid_frame_origin(f) for f in frames)
            assert app.test_client().get('/').status_code == 200
    assert valid_frame_origin('https://widgets.example.com') and not valid_frame_origin('http://x.example')
    assert 'frame-src' in content_security_policy(['https://ok.example', 'bad;'])
    assert 'bad;' not in content_security_policy(['https://ok.example', 'bad;'])


def test_static_assets_cache_headers(make_app):
    dev = make_app()
    r = dev.test_client().get('/assets/css/styles.css')
    if r.status_code == 200:
        assert 'max-age=0' in r.headers.get('Cache-Control', '') or 'no-cache' in r.headers.get('Cache-Control', '')
        assert r.headers.get('ETag')


# ------------------------------------------------------------------ rate limiting
def test_rate_limiter_window():
    lim = RateLimiter('t', 3, 10)
    assert [lim.hit('a', now=t)[0] for t in (0, 1, 2, 3)] == [True, True, True, False]
    assert lim.hit('b', now=3)[0] is True
    assert lim.hit('a', now=10.5)[0] is True  # oldest hit expired


@pytest.mark.parametrize('trusted,xff,remote,expected', [
    (0, '1.2.3.4', '10.0.0.1', '10.0.0.1'),                  # no proxy: header ignored
    (1, '1.2.3.4', '10.0.0.1', '1.2.3.4'),
    (1, 'spoof, 1.2.3.4', '10.0.0.1', '1.2.3.4'),            # client-prepended values ignored
    (1, '9.9.9.9, 8.8.8.8, 1.2.3.4', '10.0.0.1', '1.2.3.4'),
    (2, '1.2.3.4, 172.16.0.2', '10.0.0.1', '1.2.3.4'),
    (2, '6.6.6.6, 1.2.3.4, 172.16.0.2', '10.0.0.1', '1.2.3.4'),
    (2, '1.2.3.4', '10.0.0.1', '10.0.0.1'),                  # too few hops: fall back to the socket
    (1, 'not-an-ip', '10.0.0.1', '10.0.0.1'),
])
def test_client_ip_parsing(trusted, xff, remote, expected):
    assert client_ip_from({'REMOTE_ADDR': remote, 'HTTP_X_FORWARDED_FOR': xff}, trusted) == expected


def test_spoofed_forwarded_for_cannot_dodge_the_limit(make_app):
    app = make_app(TRUSTED_PROXIES='1')
    c = app.test_client()
    token = get_csrf(c)
    codes = []
    for i in range(9):
        r = c.post('/contact', data=_contact(token, message=f'm{i}'),
                   headers={'X-Forwarded-For': f'203.0.113.{i}, 198.51.100.7'},
                   environ_base={'REMOTE_ADDR': '10.0.0.1'})
        codes.append(r.status_code)
    assert codes[:6] == [302] * 6 and codes[6:] == [429] * 3
    r = c.post('/contact', data=_contact(token), environ_base={'REMOTE_ADDR': '10.0.0.1'},
               headers={'X-Forwarded-For': '198.51.100.8'})
    assert r.status_code == 302  # a genuinely different client is not blocked


def test_no_proxy_ignores_forwarded_for(client):
    token = get_csrf(client)
    codes = [client.post('/contact', data=_contact(token, message=f'm{i}'),
                         headers={'X-Forwarded-For': f'203.0.113.{i}'}).status_code for i in range(8)]
    assert codes.count(429) == 2
    r = client.post('/contact', data=_contact(token))
    assert r.status_code == 429 and r.headers.get('Retry-After')
    assert 'wait' in r.get_data(as_text=True).lower()


def test_login_rate_limit(client):
    token = get_csrf(client, '/staff/login')
    codes = [client.post('/staff/login', data={'_csrf': token, 'email': f'x{i}@example.org', 'password': 'nope'}).status_code
             for i in range(21)]
    assert codes[:20] == [401] * 20 and codes[20] == 429


# ---------------------------------------------------------------------- passwords
def test_legacy_bcryptjs_hash_verifies_and_is_upgraded(app):
    legacy = bcrypt.hashpw(b'Legacy-password-1', bcrypt.gensalt(4)).decode().replace('$2b$', '$2a$', 1)
    with app.app_context():
        db.run('UPDATE users SET password_hash = ? WHERE email = ?', [legacy, ADMIN_EMAIL])
    assert verify_password('Legacy-password-1', legacy) and not verify_password('wrong', legacy)
    assert password_needs_rehash(legacy)
    c = app.test_client()
    assert do_login(c, password='Legacy-password-1').status_code == 302
    with app.app_context():
        assert db.scalar('SELECT password_hash FROM users WHERE email = ?', [ADMIN_EMAIL]).startswith('$2b$')


def test_password_helpers():
    assert verify_password('x', None) is False and verify_password('x', 'not-a-hash') is False
    long_pw = 'é' * 100  # 200 bytes: bcrypt 5 would raise; we hash the first 72 bytes like bcryptjs did
    assert verify_password(long_pw, hash_password(long_pw, rounds=4))
    assert password_problems('short')
    assert password_problems('aaaaaaaaaaaa')
    assert password_problems(ADMIN_EMAIL, ADMIN_EMAIL)
    assert password_problems('é' * 40)  # over 72 bytes
    assert password_problems('A perfectly fine phrase') == []


# ------------------------------------------------------------------- sign-in flows
def test_login_logout(client):
    r = do_login(client)
    assert r.status_code == 302 and r.headers['Location'].endswith('/staff')
    assert client.get('/staff/account').status_code == 200
    assert client.get('/staff/logout').status_code == 405  # sign-out is POST only
    token = get_csrf(client, '/staff/account')
    assert client.post('/staff/logout', data={'_csrf': token}).status_code == 302
    r = client.get('/staff/account')
    assert r.status_code == 302 and '/staff/login' in r.headers['Location']


def test_wrong_password_shows_message_and_redirect_target_is_kept(client):
    r = client.get('/staff/account')
    assert 'next=%2Fstaff%2Faccount' in r.headers['Location']
    token = get_csrf(client, '/staff/login?next=/staff/account')
    r = client.post('/staff/login', data={'_csrf': token, 'email': ADMIN_EMAIL, 'password': 'wrong', 'next': '/staff/account'})
    assert r.status_code == 401 and 'Incorrect email or password' in r.get_data(as_text=True)
    r = client.post('/staff/login', data={'_csrf': token, 'email': ADMIN_EMAIL, 'password': ADMIN_PASSWORD,
                                          'next': '/staff/account'})
    assert r.headers['Location'].endswith('/staff/account')


def test_open_redirect_after_login_is_blocked(client):
    token = get_csrf(client, '/staff/login')
    r = client.post('/staff/login', data={'_csrf': token, 'email': ADMIN_EMAIL, 'password': ADMIN_PASSWORD,
                                          'next': '//evil.example/x'})
    assert r.headers['Location'].endswith('/staff') and 'evil' not in r.headers['Location']


def test_login_lockout_after_repeated_failures(client, app):
    token = get_csrf(client, '/staff/login')
    for _ in range(5):
        client.post('/staff/login', data={'_csrf': token, 'email': ADMIN_EMAIL, 'password': 'wrong-password'})
    r = client.post('/staff/login', data={'_csrf': token, 'email': ADMIN_EMAIL, 'password': ADMIN_PASSWORD})
    assert r.status_code == 401  # locked for a while even with the right password
    with app.app_context():
        assert db.scalar('SELECT locked_until FROM users WHERE email = ?', [ADMIN_EMAIL])


def test_repeated_login_fields_do_not_crash(client):
    token = get_csrf(client, '/staff/login')
    r = client.post('/staff/login', data={'_csrf': token, 'email': [ADMIN_EMAIL, 'x'], 'password': ['a', 'b']})
    assert r.status_code == 401


def test_password_change_signs_out_other_sessions(app):
    a, b = app.test_client(), app.test_client()
    do_login(a)
    do_login(b)
    token = get_csrf(a, '/staff/account')
    r = a.post('/staff/account/password', data={'_csrf': token, 'current_password': ADMIN_PASSWORD,
                                                'new_password': 'Brand-new-phrase-7', 'confirm_password': 'Brand-new-phrase-7'})
    assert r.status_code == 302
    assert a.get('/staff/account').status_code == 200          # this session stays signed in
    r = b.get('/staff/account')
    assert r.status_code == 302 and '/staff/login' in r.headers['Location']  # the other one is out


def test_password_change_validation(client):
    do_login(client)
    token = get_csrf(client, '/staff/account')
    r = client.post('/staff/account/password', data={'_csrf': token, 'current_password': 'wrong',
                                                     'new_password': 'Brand-new-phrase-7', 'confirm_password': 'Brand-new-phrase-7'})
    assert r.status_code == 400 and 'incorrect' in r.get_data(as_text=True)
    r = client.post('/staff/account/password', data={'_csrf': token, 'current_password': ADMIN_PASSWORD,
                                                     'new_password': 'Brand-new-phrase-7', 'confirm_password': 'different-1234'})
    assert r.status_code == 400 and 'do not match' in r.get_data(as_text=True)


def test_deactivated_user_is_signed_out_cleanly(app):
    c = app.test_client()
    do_login(c)
    with app.app_context():
        db.run('UPDATE users SET active = 0 WHERE email = ?', [ADMIN_EMAIL])
    r = c.get('/staff/account')
    assert r.status_code == 302 and '/staff/login' in r.headers['Location']
    assert c.get('/').status_code == 200


def test_forced_password_change(app):
    with app.app_context():
        db.run('UPDATE users SET must_change_password = 1 WHERE email = ?', [ADMIN_EMAIL])
    c = app.test_client()
    r = do_login(c)
    assert r.headers['Location'].endswith('/staff/account')
    for path in ('/staff', '/staff/content', '/staff/users', '/staff/messages'):
        r = c.get(path)
        assert r.status_code in (302, 404), path
        if r.status_code == 302:
            assert r.headers['Location'].endswith('/staff/account'), path
    assert c.get('/staff/account').status_code == 200
    assert c.get('/').status_code == 200  # the public site still works
    token = get_csrf(c, '/staff/account')
    c.post('/staff/account/password', data={'_csrf': token, 'current_password': ADMIN_PASSWORD,
                                            'new_password': 'Brand-new-phrase-7', 'confirm_password': 'Brand-new-phrase-7'})
    with app.app_context():
        assert db.scalar('SELECT must_change_password FROM users WHERE email = ?', [ADMIN_EMAIL]) == 0
    r = c.get('/staff')
    assert not (r.status_code == 302 and r.headers['Location'].endswith('/staff/account'))


def test_tampered_session_cookie_is_ignored(client):
    client.set_cookie('wrrf_session', 'eyJ1aWQiOjF9.forged.signature')
    r = client.get('/staff/account')
    assert r.status_code == 302
