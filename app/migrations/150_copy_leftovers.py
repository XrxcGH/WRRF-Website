"""150: the copy-standards leftovers (owner's revised capitalization rule; the site's straight apostrophes).

Only values that still hold the exact old text change; anything staff wrote differently is left alone:
  * events: the three WRRF Workshop Series 2026 rows "...: Hardware day / Software day / Business day" are renamed
    "...: Hardware Day / Software Day / Business Day" (day names are names: Title Case). A row is renamed only when
    no row already has the new title;
  * conference_days_name_pattern: a saved "{name} day" becomes "{name} Day" (an unsaved row follows the default);
  * conference_2025_committee: a row whose group is exactly "Co-chairs" becomes "Co-Chairs";
  * conference_2025_sessions: the three summaries with a typographic apostrophe (Ohm's Law, Dean's List, each
    year's), still exactly as they were, get the straight apostrophe the rest of the site uses.
Runs once per database (`once`), so a later staff edit back to the old wording is never fought. Idempotent.
"""
from __future__ import annotations

import json

from . import once
from ..data import conference_data as cd

TITLE_PREFIX = 'WRRF Workshop Series 2026: '
OLD_TO_NEW_TITLES = {TITLE_PREFIX + f'{name} day': TITLE_PREFIX + f'{name} Day'
                     for name in ('Hardware', 'Software', 'Business')}
OLD_NAME_PATTERN, NEW_NAME_PATTERN = '{name} day', '{name} Day'
OLD_GROUP, NEW_GROUP = 'Co-chairs', 'Co-Chairs'


def _summary_fixes() -> dict[str, str]:
    """Old stored summary (as typed, or as a staff save normalised it) -> the current default."""
    fixes = {}
    for row in cd.SESSIONS_2025:
        new = row['summary']
        if "'" not in new:
            continue
        for curly in ('&rsquo;', '’'):
            fixes[new.replace("'", curly)] = new
    return fixes


def run(db) -> None:
    if not once(db, 'copy-leftovers-v1'):
        return
    _events(db)
    _content(db)


def _events(db) -> None:
    if not db.table_exists('events'):
        return
    renamed = 0
    for old, new in OLD_TO_NEW_TITLES.items():
        if db.get('SELECT 1 AS x FROM events WHERE title = ?', [new]):
            continue
        cur = db.run('UPDATE events SET title = ? WHERE title = ?', [new, old])
        renamed += cur.rowcount or 0
    if renamed:
        db.audit(None, 'migration_copy_leftovers', f'Workshop Series 2026: {renamed} day titles set in Title Case')


def _load_list(db, key):
    row = db.get('SELECT value FROM content_blocks WHERE key = ?', [key])
    if not row:
        return None
    try:
        value = json.loads(row['value'] or '[]')
    except ValueError:
        return None
    return value if isinstance(value, list) else None


def _save_list(db, key, rows) -> None:
    db.run('UPDATE content_blocks SET value = ? WHERE key = ?', [json.dumps(rows, ensure_ascii=False), key])


def _content(db) -> None:
    if not db.table_exists('content_blocks'):
        return
    db.run('UPDATE content_blocks SET value = ? WHERE key = ? AND value = ?',
           [NEW_NAME_PATTERN, 'conference_days_name_pattern', OLD_NAME_PATTERN])

    committee = _load_list(db, 'conference_2025_committee')
    if committee is not None:
        changed = False
        for r in committee:
            if isinstance(r, dict) and r.get('group') == OLD_GROUP:
                r['group'] = NEW_GROUP
                changed = True
        if changed:
            _save_list(db, 'conference_2025_committee', committee)

    sessions = _load_list(db, 'conference_2025_sessions')
    if sessions is not None:
        fixes = _summary_fixes()
        changed = False
        for r in sessions:
            if isinstance(r, dict) and isinstance(r.get('summary'), str) and r['summary'] in fixes:
                r['summary'] = fixes[r['summary']]
                changed = True
        if changed:
            _save_list(db, 'conference_2025_sessions', sessions)
