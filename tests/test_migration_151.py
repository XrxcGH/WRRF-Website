"""Migration 151: old stored text brought in line with the copy standards, only where it still holds the old words."""
from __future__ import annotations

OLD_EVENT = ('Our flagship FIRST Robotics Competition off-season event. '
             'Dates, venue and team registration will be announced here first.')


def test_migration_151_straightens_bio_apostrophes_and_updates_the_old_event_text(make_app):
    from app import db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        conn = db.get_db()
        conn.run("DELETE FROM wrrf_meta WHERE key = 'once:legacy-row-text-v1'")
        pid = conn.run("INSERT INTO people (kind, name, role, bio) VALUES ('board', 'Test Person', 'Director', ?)",
                       ['WRRF’s board’s &rsquo;work&rsquo;']).lastrowid
        conn.run("UPDATE events SET description = ? WHERE kind = 'calgames' AND title = 'CalGames 2027'", [OLD_EVENT])
        run_all(conn)
        run_all(conn)                                                   # idempotent
        bio = conn.scalar('SELECT bio FROM people WHERE id = ?', [pid])
        desc = conn.scalar("SELECT description FROM events WHERE title = 'CalGames 2027'")
    assert bio == "WRRF's board's 'work'"
    assert 'venue, and team registration are to be announced' in desc and 'will be announced here first' not in desc


def test_migration_151_keeps_staff_written_event_text(make_app):
    from app import db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        conn = db.get_db()
        conn.run("DELETE FROM wrrf_meta WHERE key = 'once:legacy-row-text-v1'")
        conn.run("UPDATE events SET description = 'Staff wrote this.' WHERE title = 'CalGames 2027'")
        run_all(conn)
        assert conn.scalar("SELECT description FROM events WHERE title = 'CalGames 2027'") == 'Staff wrote this.'
