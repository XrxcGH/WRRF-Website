"""python -m app retention: dry run by default, --apply deletes in one transaction, audits and names who ran it."""
from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from conftest import base_env


def _insert(db_path, rows_messages, rows_audit):
    conn = sqlite3.connect(str(db_path))
    for subject, created in rows_messages:
        conn.execute('INSERT INTO contact_messages (name, email, subject, message, created_at) VALUES (?,?,?,?,?)',
                     ['A', 'a@example.test', subject, 'hello', created])
    for action, created in rows_audit:
        conn.execute('INSERT INTO audit_log (action, created_at) VALUES (?, ?)', [action, created])
    conn.commit()
    conn.close()


@pytest.fixture
def seeded(data_dir, monkeypatch):
    from app.cli import main
    for k, v in base_env(data_dir).items():
        monkeypatch.setenv(k, v)
    assert main(['seed']) == 0
    _insert(data_dir / 'wrrf.db',
            [('Question', '2019-05-01T10:00:00.000Z'), ('Question', '2026-10-01T10:00:00.000Z'),
             ('Volunteer interest', '2020-01-02T10:00:00.000Z'), ('Volunteer interest', '2026-09-01T10:00:00.000Z'),
             (None, '2018-03-03 09:00:00')],
            [('content_updated', '2021-01-01T00:00:00.000Z'), ('login', '2026-11-01T00:00:00.000Z')])
    return data_dir


def _count(db_path, sql):
    conn = sqlite3.connect(str(db_path))
    try:
        return conn.execute(sql).fetchone()[0]
    finally:
        conn.close()


def test_retention_table_is_single_source_with_policy_comments():
    from pathlib import Path

    from app.retention import RETENTION
    assert set(RETENTION) == {'contact_messages', 'volunteer_messages', 'audit_log'}
    assert all(rule['years'] == 3 for rule in RETENTION.values())
    source = Path(__file__).resolve().parent.parent.joinpath('app', 'retention.py').read_text(encoding='utf-8')
    assert 'Volunteer rosters and shift records' in source and 'Email, general' in source
    assert 'DRAFT FOR BOARD ADOPTION' in source


def test_cutoff_handles_leap_day():
    from app.retention import cutoff_for
    assert cutoff_for(3, date(2028, 2, 29)) == date(2025, 2, 28)
    assert cutoff_for(3, date(2026, 11, 12)) == date(2023, 11, 12)


def test_dry_run_counts_and_deletes_nothing(seeded, capsys):
    from app.cli import main
    before = _count(seeded / 'wrrf.db', 'SELECT COUNT(*) FROM contact_messages')
    assert main(['retention']) == 0
    out = capsys.readouterr().out
    assert 'Contact form messages: keep 3 years; 2 row(s) past the period' in out
    assert 'Volunteer form sign-ups: keep 3 years; 1 row(s) past the period' in out
    assert 'Staff audit log: keep 3 years; 1 row(s) past the period' in out
    assert 'Dry run' in out and 'legal hold' in out and 'waivers' in out and 'draft for Board adoption' in out
    assert _count(seeded / 'wrrf.db', 'SELECT COUNT(*) FROM contact_messages') == before


def test_apply_needs_a_name(seeded, capsys):
    from app.cli import main
    assert main(['retention', '--apply']) == 2
    assert '--by' in capsys.readouterr().err


def test_apply_deletes_old_rows_and_audits(seeded, capsys):
    from app.cli import main
    assert main(['retention', '--apply', '--by', 'Pat Admin']) == 0
    out = capsys.readouterr().out
    assert '2 row(s) deleted' in out and 'recorded in the audit log' in out
    db = seeded / 'wrrf.db'
    assert _count(db, 'SELECT COUNT(*) FROM contact_messages') == 2
    assert _count(db, "SELECT COUNT(*) FROM contact_messages WHERE created_at < '2023'") == 0
    assert _count(db, "SELECT COUNT(*) FROM audit_log WHERE created_at < '2023'") == 0
    assert _count(db, "SELECT COUNT(*) FROM audit_log WHERE action = 'login'") == 1
    conn = sqlite3.connect(str(db))
    detail = conn.execute("SELECT detail FROM audit_log WHERE action = 'retention'").fetchone()[0]
    conn.close()
    assert detail.startswith('by Pat Admin:') and 'contact_messages 2' in detail and 'volunteer_messages 1' in detail
    # a second run finds nothing
    assert main(['retention']) == 0
    assert 'Contact form messages: keep 3 years; 0 row(s)' in capsys.readouterr().out


def test_apply_rolls_back_on_error(app, monkeypatch):
    from app import db, retention
    with app.app_context():
        _insert(app.config['DB_PATH'], [('Question', '2010-01-01T00:00:00.000Z')], [])
        dbo = db.get_db()
        real_audit = dbo.audit

        def boom(*a, **k):
            raise RuntimeError('disk full')
        monkeypatch.setattr(dbo, 'audit', boom)
        with pytest.raises(RuntimeError):
            retention.apply(dbo, 'Pat')
        monkeypatch.setattr(dbo, 'audit', real_audit)
        assert db.scalar("SELECT COUNT(*) FROM contact_messages WHERE created_at < '2011'") == 1
