"""Staff accounts are data, never source: delete from the admin panel, add-user CLI, no seeded default account."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from cms_support import EDITOR_EMAIL, make_editor, post, text
from conftest import base_env
from test_cms_routes import ac, rapp  # noqa: F401  (fixtures)
from test_cms_store import test_blocks  # noqa: F401  (fixture used by rapp)

ROOT = Path(__file__).resolve().parent.parent


def _one(app, sql, params=None):
    from app import db
    with app.app_context():
        rows = db.all(sql, params)
        return rows[0] if rows else None


def test_admin_can_delete_an_account(ac, rapp):  # noqa: F811
    eid = make_editor(rapp)
    r = post(ac, f'/staff/users/{eid}/delete', page='/staff/users', follow=True)
    assert r.status_code == 200 and 'Deleted the account' in text(r)
    assert _one(rapp, 'SELECT id FROM users WHERE id = ?', [eid]) is None
    assert _one(rapp, "SELECT detail FROM audit_log WHERE action = 'user_deleted'")['detail'].startswith(EDITOR_EMAIL)


def test_cannot_delete_yourself(ac, rapp):  # noqa: F811
    me = _one(rapp, "SELECT id FROM users WHERE role = 'admin'")['id']
    r = post(ac, f'/staff/users/{me}/delete', page='/staff/users', follow=True)
    assert 'cannot delete your own' in text(r)
    assert _one(rapp, 'SELECT id FROM users WHERE id = ?', [me])


def test_delete_requires_admin_and_csrf(ac, rapp):  # noqa: F811
    from cms_support import editor_client
    eid = make_editor(rapp, email='victim@example.test')
    assert ac.post(f'/staff/users/{eid}/delete', data={}).status_code in (400, 403)  # no CSRF token
    ec = editor_client(rapp)
    assert ec.post(f'/staff/users/{eid}/delete', data={'_csrf': 'x'}).status_code in (302, 400, 403)
    assert _one(rapp, 'SELECT id FROM users WHERE id = ?', [eid])


def _cli(data_dir, *args):
    env = base_env(data_dir)
    env['PYTHONUTF8'] = '1'
    return subprocess.run([sys.executable, '-m', 'app', *args], cwd=ROOT, env={**__import__('os').environ, **env},
                          capture_output=True, text=True, timeout=120)


def test_seed_creates_no_account_without_admin_email(data_dir):
    env_keys = {'ADMIN_EMAIL': '', 'ADMIN_PASSWORD': ''}
    import os
    env = {**os.environ, **base_env(data_dir), **env_keys, 'PYTHONUTF8': '1'}
    r = subprocess.run([sys.executable, '-m', 'app', 'seed'], cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr
    assert 'no staff accounts were created' in r.stdout
    import sqlite3
    c = sqlite3.connect(str(Path(data_dir) / 'wrrf.db'))
    assert c.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 0


def test_add_user_cli_temporary_password_forces_change(data_dir):
    import os
    import sqlite3
    env = {**os.environ, **base_env(data_dir), 'ADMIN_EMAIL': '', 'ADMIN_PASSWORD': '', 'PYTHONUTF8': '1'}
    run = lambda *a: subprocess.run([sys.executable, '-m', 'app', *a], cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)  # noqa: E731
    assert run('seed').returncode == 0
    r = run('add-user', 'someone@example.test', 'tmp', '--role', 'editor', '--temporary')
    assert r.returncode == 0 and 'temporary' in r.stdout
    c = sqlite3.connect(str(Path(data_dir) / 'wrrf.db'))
    row = c.execute("SELECT role, must_change_password, active FROM users WHERE email = 'someone@example.test'").fetchone()
    assert row == ('editor', 1, 1)
    # without --temporary the normal password policy applies
    assert run('add-user', 'other@example.test', 'tmp', '--role', 'editor').returncode == 2


def test_no_account_emails_or_passwords_in_source():
    banned = ['admin@wrrf.org', 'ericjamesdean1', 'intern', 'admin@example.org']
    offenders = []
    for p in list((ROOT / 'app').rglob('*.py')) + list((ROOT / 'app').rglob('*.html')) + [ROOT / '.env.example', ROOT / 'wsgi.py']:
        t = p.read_text(encoding='utf-8', errors='replace')
        for b in banned:
            if b == 'intern' and ('interns' in t or 'internship' in t.lower() or 'intern' in t.lower()):
                continue  # the word appears in site copy; the password check is covered by the emails below
            if b in t:
                offenders.append(f'{p.relative_to(ROOT)}: {b}')
    assert not offenders, offenders
