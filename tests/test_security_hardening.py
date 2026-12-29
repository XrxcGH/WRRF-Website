"""Review fixes: session revocation and lifetime, lockout that strangers cannot trigger, temporary passwords,
oversized ids, CSRF scheme check, weak legacy passwords, data folder permissions, waitress body limit."""
from __future__ import annotations

import time

import pytest

from app import db
from app.security import hash_password
from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, do_login, get_csrf


def _session_cookie(client):
    c = client.get_cookie('wrrf_session')
    return c.value if c else None


# ------------------------------------------------------------------ SEC-01 logout revokes
def test_logout_revokes_a_copied_cookie(app):
    a = app.test_client()
    assert do_login(a).status_code == 302
    stolen = _session_cookie(a)
    token = get_csrf(a, '/staff/account')
    assert a.post('/staff/logout', data={'_csrf': token}).status_code == 302
    thief = app.test_client()
    thief.set_cookie('wrrf_session', stolen)
    r = thief.get('/staff')
    assert r.status_code == 302 and '/staff/login' in r.headers['Location']


# ------------------------------------------------------------- SEC-02 absolute lifetime
def test_session_has_an_absolute_lifetime(app, monkeypatch):
    c = app.test_client()
    do_login(c)
    assert c.get('/staff/account').status_code == 200
    with c.session_transaction() as s:            # re-signed now, but signed in 13 hours ago
        s['at'] = int(time.time()) - 13 * 3600
    r = c.get('/staff/account')
    assert r.status_code == 302 and '/staff/login' in r.headers['Location']


def test_session_without_sign_in_time_is_rejected(app):
    c = app.test_client()
    do_login(c)
    with c.session_transaction() as s:
        s.pop('at', None)
    assert c.get('/staff/account').status_code == 302


def test_renewing_the_cookie_does_not_extend_the_lifetime(app):
    c = app.test_client()
    do_login(c)
    with c.session_transaction() as s:
        at = s['at']
    token = get_csrf(c, '/staff/account')
    c.post('/staff/account/password', data={'_csrf': token, 'current_password': 'wrong',
                                            'new_password': 'x', 'confirm_password': 'x'})
    c.get('/staff/account')
    with c.session_transaction() as s:
        assert s['at'] == at


# ------------------------------------------------- SEC-03 strangers cannot lock someone out
def _attempt(app, ip, password, email=ADMIN_EMAIL):
    c = app.test_client()
    token = get_csrf(c, '/staff/login')
    return c.post('/staff/login', data={'_csrf': token, 'email': email, 'password': password},
                  environ_base={'REMOTE_ADDR': ip})


def test_attacker_failures_do_not_lock_out_the_real_user(app):
    for i in range(12):                       # well past the lock and the per-email limit
        r = _attempt(app, '203.0.113.9', f'wrong-guess-{i}')
        assert r.status_code in (401, 429)
    with app.app_context():
        row = db.get('SELECT failed_logins, locked_until FROM users WHERE email = ?', [ADMIN_EMAIL])
        assert row['locked_until'] and row['failed_logins'] >= 5      # admins can still see the attack
        assert db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'login_locked'") >= 1
    # the attacker's own client stays locked out, even with the right password
    assert _attempt(app, '203.0.113.9', ADMIN_PASSWORD).status_code in (401, 429)
    # the real person, from their own connection, gets in
    r = _attempt(app, '198.51.100.20', ADMIN_PASSWORD)
    assert r.status_code == 302 and r.headers['Location'].endswith('/staff')
    with app.app_context():
        assert db.scalar('SELECT failed_logins FROM users WHERE email = ?', [ADMIN_EMAIL]) == 0


def test_a_client_that_failed_is_still_refused_while_the_account_is_locked(app):
    for i in range(5):
        _attempt(app, '203.0.113.9', f'wrong-{i}')
    assert _attempt(app, '203.0.113.9', ADMIN_PASSWORD).status_code == 401


def test_old_failures_decay(app):
    for i in range(3):
        _attempt(app, '203.0.113.1', f'wrong-{i}')
    with app.app_context():
        db.run("UPDATE users SET last_failed_login_at = '2020-01-01T00:00:00.000Z' WHERE email = ?", [ADMIN_EMAIL])
    _attempt(app, '203.0.113.2', 'wrong-again')
    with app.app_context():
        assert db.scalar('SELECT failed_logins FROM users WHERE email = ?', [ADMIN_EMAIL]) == 1


# --------------------------------------------- SEC-05 temporary password = anonymous outside /staff
def _add_staff_document(app, title):
    from pathlib import Path
    with app.app_context():
        (Path(app.config['UPLOAD_DIR']) / 'staffdoc.txt').write_text('secret body', encoding='utf-8')
        cur = db.run('INSERT INTO documents (title, stored_name, original_name, mime, size, visibility, uploaded_at) '
                     "VALUES (?, 'staffdoc.txt', 'staffdoc.txt', 'text/plain', 11, 'staff', ?)", [title, db.now_iso()])
        try:
            from app.cms_store import invalidate
            invalidate()
        except Exception:
            pass
        return cur.lastrowid


def test_temporary_password_cannot_reach_staff_documents_or_search(app):
    doc_id = _add_staff_document(app, 'Staffdoc zqxdraftword')
    with app.app_context():
        db.run('UPDATE users SET must_change_password = 1 WHERE email = ?', [ADMIN_EMAIL])
    c = app.test_client()
    r = do_login(c)
    assert r.headers['Location'].endswith('/staff/account')
    assert c.get(f'/files/{doc_id}').status_code in (403, 404) or \
        '/staff/login' in c.get(f'/files/{doc_id}').headers.get('Location', '')
    assert c.get('/search/suggest?q=zqxdraftword').get_json()['results'] == []
    assert f'/files/{doc_id}' not in c.get('/search?q=zqxdraftword').get_data(as_text=True)
    assert c.get('/staff/account').status_code == 200          # the account page still works
    # once they choose a password, the staff document opens
    token = get_csrf(c, '/staff/account')
    c.post('/staff/account/password', data={'_csrf': token, 'current_password': ADMIN_PASSWORD,
                                            'new_password': 'Brand-new-phrase-7', 'confirm_password': 'Brand-new-phrase-7'})
    assert c.get(f'/files/{doc_id}').status_code == 200


# --------------------------------------------------------------- SEC-07 huge integers
@pytest.mark.parametrize('path', ['/files/99999999999999999999999', '/calendar/99999999999999999999999.ics'])
def test_huge_ids_are_404_not_500(client, path):
    r = client.get(path)
    assert r.status_code == 404
    assert 'Traceback' not in r.get_data(as_text=True)


def test_huge_page_numbers_in_staff_lists_are_not_500(app):
    c = app.test_client()
    do_login(c)
    for path in ('/staff/messages?page=99999999999999999999999', '/staff/activity?page=99999999999999999999999'):
        assert c.get(path).status_code in (200, 404), path


# ----------------------------------------------------------- SEC-09 Origin scheme counts
def test_csrf_origin_scheme_must_match(make_app):
    app = make_app(SITE_URL='https://wrrf.org')
    c = app.test_client()
    token = get_csrf(c)
    data = {'form': 'contact', 'name': 'A', 'email': 'a@example.org', 'topic': 'CalGames', 'message': 'Hi', '_csrf': token}
    assert c.post('/contact', data=data, headers={'Origin': 'http://wrrf.org'}).status_code == 403
    assert c.post('/contact', data=data, headers={'Origin': 'https://wrrf.org'}).status_code == 302


# -------------------------------------------------- SEC-11 weak legacy passwords must change
def test_known_default_password_forces_a_change(app):
    with app.app_context():
        db.run('UPDATE users SET password_hash = ? WHERE email = ?', [hash_password('wrrf-admin-2026', 4), ADMIN_EMAIL])
    c = app.test_client()
    r = do_login(c, password='wrrf-admin-2026')
    assert r.status_code == 302 and r.headers['Location'].endswith('/staff/account')
    with app.app_context():
        assert db.scalar('SELECT must_change_password FROM users WHERE email = ?', [ADMIN_EMAIL]) == 1
    r = c.get('/staff/users')
    assert r.status_code == 302 and r.headers['Location'].endswith('/staff/account')


def test_good_password_does_not_force_a_change(client, app):
    do_login(client)
    with app.app_context():
        assert db.scalar('SELECT must_change_password FROM users WHERE email = ?', [ADMIN_EMAIL]) == 0


# ---------------------------------------------------------- SEC-12 private data folder
def test_data_folder_permissions_on_posix(tmp_path, monkeypatch):
    import os

    from app import config
    calls = {'umask': [], 'chmod': []}
    monkeypatch.setattr(os, 'umask', lambda m: calls['umask'].append(m) or 0o022)
    monkeypatch.setattr(os, 'chmod', lambda p, m: calls['chmod'].append((str(p), m)))
    s = config.Settings(data_dir=tmp_path)
    for d in (s.upload_dir, s.media_dir, s.log_dir, s.backup_dir):
        d.mkdir()
    config.restrict_data_permissions(s, posix=True)
    assert calls['umask'] == [0o077]
    assert {p for p, m in calls['chmod'] if m == 0o700} >= {str(tmp_path), str(s.upload_dir), str(s.backup_dir)}
    calls['umask'].clear()
    config.restrict_data_permissions(s, posix=False)
    assert calls['umask'] == []


# ---------------------------------------------------- VC-03 Flask answers 413, not waitress
def test_waitress_limit_leaves_room_for_the_branded_413(app):
    from app.cli import waitress_body_limit
    flask_limit = app.config['MAX_CONTENT_LENGTH']
    assert waitress_body_limit(flask_limit) >= flask_limit + 32 * 1024 * 1024


def test_run_passes_the_larger_limit_to_waitress(monkeypatch, data_dir):
    import waitress

    from app import cli
    seen = {}
    monkeypatch.setattr(waitress, 'serve', lambda app, **kw: seen.update(kw, flask=app.config['MAX_CONTENT_LENGTH']))
    monkeypatch.setenv('DATA_DIR', str(data_dir))
    monkeypatch.setenv('WRRF_ENV', 'test')
    assert cli.main(['run', '--port', '4489']) == 0
    assert seen['max_request_body_size'] > seen['flask']


def test_oversized_body_gets_the_branded_413(client):
    token = get_csrf(client)
    big = 'x' * (client.application.config['MAX_CONTENT_LENGTH'] + 10)
    r = client.post('/contact', data={'_csrf': token, 'message': big, 'form': 'contact'})
    assert r.status_code == 413
    html = r.get_data(as_text=True)
    assert '<html' in html.lower() and 'max_body' not in html


# --------------------------------------------------- SEC-08 proxy misconfiguration warnings
def test_trusted_proxies_warnings(data_dir):
    from app.cli import run_warnings
    from app.config import load_settings
    s = load_settings({'DATA_DIR': str(data_dir), 'WRRF_NO_DOTENV': '1', 'TRUSTED_PROXIES': '1', 'HOST': '0.0.0.0',
                       'WRRF_ENV': 'production', 'SESSION_SECRET': 'y' * 40}, use_dotenv=False)
    text = ' '.join(run_warnings(s))
    assert 'TRUSTED_PROXIES=1' in text and '0.0.0.0' in text
    s = load_settings({'DATA_DIR': str(data_dir), 'WRRF_NO_DOTENV': '1', 'TRUSTED_PROXIES': '0', 'HOST': '0.0.0.0',
                       'WRRF_ENV': 'development'}, use_dotenv=False)
    assert any('development mode' in w for w in run_warnings(s))
    s = load_settings({'DATA_DIR': str(data_dir), 'WRRF_NO_DOTENV': '1', 'TRUSTED_PROXIES': '0',
                       'HOST': '127.0.0.1', 'WRRF_ENV': 'development'}, use_dotenv=False)
    assert run_warnings(s) == []


def test_direct_request_with_trusted_proxies_is_logged_once(make_app, caplog):
    import app.security as sec
    app = make_app(TRUSTED_PROXIES='1')
    sec._direct_exposure_warned = False
    c = app.test_client()
    with caplog.at_level('WARNING'):
        for _ in range(3):
            c.get('/contact')
    assert sum('without X-Forwarded-For' in r.getMessage() for r in caplog.records) == 1
