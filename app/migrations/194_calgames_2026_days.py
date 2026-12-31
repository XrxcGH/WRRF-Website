"""194: the CalGames 2026 event description names the days of the published schedule (calgames.org, 2026-09-30).

It said "Friday was load-in and inspection, Saturday practice and qualification matches", against Home and the
schedule PDF. The text shows in the calendar feed and in search. Event rows are not content blocks, so a stored row
changes here, and only while it still holds the exact old text. Runs once per database (`once`).
"""
from __future__ import annotations

from . import once

OLD = ('CalGames 2026 was presented by WRRF and hosted by Woodside High School. Friday was load-in and inspection, '
       'Saturday practice and qualification matches, Sunday the last qualification matches, playoffs, and awards.')
NEW = ('CalGames 2026 was presented by WRRF and hosted by Woodside High School. Friday was load-in and practice '
       'matches, Saturday qualification matches, Sunday the last qualification matches, playoffs, and awards.')


def run(db) -> None:
    if not once(db, 'calgames-2026-days-v1') or not db.table_exists('events'):
        return
    if db.run('UPDATE events SET description = ? WHERE description = ?', [NEW, OLD]).rowcount:
        db.audit(None, 'migration_calgames_2026_days', 'CalGames 2026 description: days match the published schedule')
