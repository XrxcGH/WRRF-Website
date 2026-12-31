"""Migration 194: the CalGames 2026 description names the days of the published schedule."""
from __future__ import annotations

import importlib

import pytest

M = importlib.import_module('app.migrations.194_calgames_2026_days')
M193 = importlib.import_module('app.migrations.193_review_row_text')


@pytest.mark.parametrize('stored, expected', [
    (M.OLD, M.NEW),
    (M193.OLD_CALGAMES_2026, M.NEW),                                # an older database passes through 193 first
    ('Staff wrote this.', 'Staff wrote this.'),
])
def test_migration_194_changes_only_the_old_text(make_app, stored, expected):
    from app import db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        conn = db.get_db()
        conn.run("UPDATE events SET description = ? WHERE title = 'CalGames 2026'", [stored])
        conn.run("DELETE FROM wrrf_meta WHERE key IN ('once:review-row-text-v1', 'once:calgames-2026-days-v1')")
        run_all(conn)
        run_all(conn)                                               # idempotent
        assert conn.scalar("SELECT description FROM events WHERE title = 'CalGames 2026'") == expected


def test_the_seed_and_the_base_migration_use_the_new_text():
    from app.seed import EVENTS
    base = importlib.import_module('app.migrations.000_base')
    assert next(e[5] for e in EVENTS if e[0] == 'CalGames 2026') == M.NEW == base.CALGAMES_2026_DESC
