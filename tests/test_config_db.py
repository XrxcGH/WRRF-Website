"""Config, .env parsing, database wrapper and CLI commands."""
from __future__ import annotations

import sqlite3

import pytest

from app import create_app, db
from app.cli import main as cli_main
from app.config import ConfigError, load_dotenv, load_settings
from conftest import ADMIN_EMAIL, base_env


def test_dotenv_parser(tmp_path, monkeypatch):
    f = tmp_path / '.env'
    f.write_text('# comment\nexport A_ONE=1\nB="two words"\nC=three # note\nbad line\n=nokey\nD=\'q\'\n', encoding='utf-8')
    for k in ('A_ONE', 'B', 'C', 'D'):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv('D', 'from-env')
    parsed = load_dotenv(f)
    assert parsed == {'A_ONE': '1', 'B': 'two words', 'C': 'three', 'D': 'q'}
    import os
    assert os.environ['D'] == 'from-env'  # the real environment wins
    assert load_dotenv(tmp_path / 'missing.env') == {}


def test_settings_defaults_and_bounds(data_dir):
    s = load_settings(base_env(data_dir, PORT='99999', TRUSTED_PROXIES='abc', MAX_UPLOAD_MB='0'), use_dotenv=False)
    assert s.port == 65535 and s.trusted_proxies == 0 and s.max_upload_mb == 1
    assert s.db_path == data_dir / 'wrrf.db'
    assert not s.production


def test_development_secret_is_generated_and_persisted(data_dir):
    env = base_env(data_dir, WRRF_ENV='development', SESSION_SECRET='')
    a = load_settings(env, use_dotenv=False)
    b = load_settings(env, use_dotenv=False)
    assert len(a.session_secret) >= 32 and a.session_secret == b.session_secret


def test_production_refuses_without_secret(data_dir):
    s = load_settings(base_env(data_dir, WRRF_ENV='production', SESSION_SECRET=''), use_dotenv=False)
    with pytest.raises(ConfigError):
        create_app(settings=s)


def test_production_secure_cookie_and_cache(make_app):
    app = make_app(WRRF_ENV='production', SITE_URL='https://wrrf.org')
    assert app.config['SESSION_COOKIE_SECURE'] is True
    c = app.test_client()
    r = c.get('/assets/css/styles.css?v=1')
    if r.status_code == 200:
        assert 'immutable' in r.headers['Cache-Control'] and 'max-age=31536000' in r.headers['Cache-Control']
        assert c.get('/assets/css/styles.css').headers['Cache-Control'] == 'public, max-age=3600'
    r = app.test_client().get('/robots.txt')
    assert 'Sitemap: https://wrrf.org/sitemap.xml' in r.get_data(as_text=True)


def test_db_pragmas_and_dict_rows(db_ctx):
    d = db.get_db()
    assert db.scalar('PRAGMA journal_mode') == 'wal'
    assert db.scalar('PRAGMA foreign_keys') == 1
    assert db.scalar('PRAGMA busy_timeout') == 5000
    row = db.get('SELECT 1 AS one, ? AS two', ['x'])
    assert row == {'one': 1, 'two': 'x'}
    assert isinstance(db.all('SELECT * FROM events'), list)
    assert d.table_exists('content_blocks') and not d.table_exists('nope')


def test_transaction_rolls_back_and_nests(db_ctx):
    before = db.scalar('SELECT COUNT(*) FROM audit_log')
    with pytest.raises(RuntimeError):
        with db.transaction():
            db.audit(None, 'x', 'y')
            with db.transaction():
                db.audit(None, 'x2', None)
            raise RuntimeError('boom')
    assert db.scalar('SELECT COUNT(*) FROM audit_log') == before
    with db.transaction():
        db.get_db().executescript('CREATE TABLE IF NOT EXISTS t1 (a);\n-- comment\nINSERT INTO t1 VALUES (1);')
    assert db.scalar('SELECT COUNT(*) FROM t1') == 1
    assert db.get_db().add_column('t1', 'b', 'TEXT') is True
    assert db.get_db().add_column('t1', 'b', 'TEXT') is False


def test_cli_seed_check_backup_add_admin(data_dir, monkeypatch, capsys):
    for k, v in base_env(data_dir).items():
        monkeypatch.setenv(k, v)
    assert cli_main(['seed']) == 0
    assert cli_main(['seed']) == 0  # idempotent
    assert cli_main(['check']) == 0
    out = capsys.readouterr().out
    assert 'integrity   : ok' in out and 'OK' in out
    assert cli_main(['backup', str(data_dir / 'bk')]) == 0
    conn = sqlite3.connect(str(data_dir / 'bk' / 'wrrf.db'))
    assert conn.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 1
    conn.close()
    assert cli_main(['add-admin', 'second@example.test', 'short']) == 2
    assert cli_main(['add-admin', 'second@example.test', 'A-much-better-pass1']) == 0
    assert cli_main(['add-admin', ADMIN_EMAIL, 'Another-good-pass2']) == 0  # resets an existing account
    assert cli_main(['routes']) == 0
    assert '/search/suggest' in capsys.readouterr().out


def test_seed_without_password_prints_temporary_one(data_dir, monkeypatch, capsys):
    for k, v in base_env(data_dir, ADMIN_PASSWORD='').items():
        monkeypatch.setenv(k, v)
    assert cli_main(['seed']) == 0
    out = capsys.readouterr().out
    assert 'temporary password' in out
    conn = sqlite3.connect(str(data_dir / 'wrrf.db'))
    assert conn.execute('SELECT must_change_password FROM users').fetchone()[0] == 1
    conn.close()


def test_seed_in_production_requires_admin_credentials(data_dir, monkeypatch):
    for k, v in base_env(data_dir, WRRF_ENV='production', ADMIN_PASSWORD='').items():
        monkeypatch.setenv(k, v)
    assert cli_main(['seed']) == 2
    monkeypatch.setenv('ADMIN_PASSWORD', 'weak')
    assert cli_main(['seed']) == 2


def test_reset_db_refused_in_production(data_dir, monkeypatch):
    for k, v in base_env(data_dir, WRRF_ENV='production').items():
        monkeypatch.setenv(k, v)
    assert cli_main(['reset-db', '--yes']) == 2
