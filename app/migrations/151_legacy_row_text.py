"""151: bring two kinds of old stored text in line with the copy standards (found by the final end-to-end recheck).

Only values that still hold the exact old text change, so anything staff wrote differently is left alone:
  * people.bio: typographic apostrophes (WRRF's, board's, organization's) become the straight apostrophes the rest of
    the site uses. Applies to every person whose bio still contains one; nothing else in the bio changes;
  * events: the CalGames 2027 description that an older database seeded ("... Dates, venue and team registration will
    be announced here first.") is replaced by the current seed text (serial comma, and FIRST(R) so it renders in italics).
Runs once per database (`once`), so a later staff edit is never fought. Idempotent.
"""
from __future__ import annotations

from . import once

OLD_CALGAMES_2027 = ('Our flagship FIRST Robotics Competition off-season event. '
                     'Dates, venue and team registration will be announced here first.')
NEW_CALGAMES_2027 = ('Our flagship FIRST® Robotics Competition off-season event. Dates, venue, and team '
                     'registration are to be announced.')
CURLY = {'’': "'", '‘': "'", '&rsquo;': "'", '&#8217;': "'"}


def _straight(text: str) -> str:
    for old, new in CURLY.items():
        text = text.replace(old, new)
    return text


def run(db) -> None:
    if not once(db, 'legacy-row-text-v1'):
        return
    changed = []
    if db.table_exists('people'):
        for row in db.all('SELECT id, bio FROM people WHERE bio IS NOT NULL'):
            bio = row['bio'] or ''
            fixed = _straight(bio)
            if fixed != bio:
                db.run('UPDATE people SET bio = ? WHERE id = ?', [fixed, row['id']])
                changed.append(f'person {row["id"]}')
    if db.table_exists('events'):
        cur = db.run('UPDATE events SET description = ? WHERE description = ?', [NEW_CALGAMES_2027, OLD_CALGAMES_2027])
        if cur.rowcount:
            changed.append('CalGames 2027 description')
    if changed:
        db.audit(None, 'migration_legacy_row_text', 'Straight apostrophes and serial comma: ' + ', '.join(changed))
