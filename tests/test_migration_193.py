"""Migration 193: three stored rows from the final read-through, changed only where they still hold the old words."""
from __future__ import annotations

import importlib

M = importlib.import_module('app.migrations.193_review_row_text')
M194 = importlib.import_module('app.migrations.194_calgames_2026_days')


def _rerun(conn):
    from app.migrations import run_all
    conn.run("DELETE FROM wrrf_meta WHERE key = 'once:review-row-text-v1'")
    run_all(conn)
    run_all(conn)                                                   # idempotent


def test_migration_193_updates_the_three_old_rows(make_app):
    from app import db
    app = make_app()
    with app.app_context():
        conn = db.get_db()
        pid = conn.run("INSERT INTO people (kind, name, role, bio) VALUES ('board', 'Test Treasurer', 'Treasurer', ?)",
                       [M.OLD_TREASURER_BIO]).lastrowid
        conn.run("UPDATE events SET description = ? WHERE title = 'CalGames 2027'", [M.OLD_CALGAMES_2027])
        conn.run("UPDATE events SET description = ? WHERE title = 'CalGames 2026'", [M.OLD_CALGAMES_2026])
        _rerun(conn)
        bio = conn.scalar('SELECT bio FROM people WHERE id = ?', [pid])
        next_event = conn.scalar("SELECT description FROM events WHERE title = 'CalGames 2027'")
        last_event = conn.scalar("SELECT description FROM events WHERE title = 'CalGames 2026'")
    assert bio.endswith('directed back into events and programming for teams.') and 'grants' not in bio
    assert next_event == M.NEW_CALGAMES_2027 and 'to be announced' not in next_event
    assert last_event.endswith('playoffs, and awards.')


def test_migration_193_keeps_staff_written_text(make_app):
    from app import db
    app = make_app()
    with app.app_context():
        conn = db.get_db()
        pid = conn.run("INSERT INTO people (kind, name, role, bio) VALUES ('board', 'Test Treasurer', 'Treasurer', ?)",
                       ['Laura keeps the books and funds team grants.']).lastrowid
        conn.run("UPDATE events SET description = 'Staff wrote this.' WHERE title = 'CalGames 2027'")
        _rerun(conn)
        assert conn.scalar('SELECT bio FROM people WHERE id = ?', [pid]) == 'Laura keeps the books and funds team grants.'
        assert conn.scalar("SELECT description FROM events WHERE title = 'CalGames 2027'") == 'Staff wrote this.'


def test_a_new_database_is_seeded_with_the_current_event_text(make_app):
    from app import db
    app = make_app()
    with app.app_context():
        conn = db.get_db()
        assert conn.scalar("SELECT description FROM events WHERE title = 'CalGames 2027'") == M.NEW_CALGAMES_2027
        assert conn.scalar("SELECT description FROM events WHERE title = 'CalGames 2026'") == M194.NEW
