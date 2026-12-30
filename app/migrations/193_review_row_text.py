"""193: three stored rows found by the final read-through before outside review (November 29, 2026).

Rows in the people and events tables are not content blocks, so a new default in app/seed.py never reaches a
database that already has them. Each fix below changes a row only while it still holds the exact old text, so
anything staff wrote differently is left alone:

  * people.bio, Treasurer: the bio said money goes to "events, grants, and programming for teams". Team grants are a
    proposal the site keeps hidden (grants_show is off), and this was the one public sentence that named them (it also
    made a search for "grants" return the Board page). It now ends "events and programming for teams.";
  * events, CalGames 2027: the description said the venue is to be announced and the location line under it said so
    again. The description now says what happens next, in the words the CalGames page already uses;
  * events, CalGames 2026: the serial comma in "playoffs, and awards" (shown in the calendar feed and in search).

Runs once per database (`once`), so a later staff edit is never fought. Idempotent.
"""
from __future__ import annotations

from . import once

OLD_TREASURER_BIO = ("Laura oversees WRRF's finances, ensuring that registration fees, sponsorships, and donations are "
                     'directed back into events, grants, and programming for teams.')
NEW_TREASURER_BIO = ("Laura oversees WRRF's finances, ensuring that registration fees, sponsorships, and donations are "
                     'directed back into events and programming for teams.')

OLD_CALGAMES_2027 = ('Our flagship FIRST® Robotics Competition off-season event. Dates, venue, and team '
                     'registration are to be announced.')
NEW_CALGAMES_2027 = ('Our flagship FIRST® Robotics Competition off-season event. Team registration opens once the '
                     'dates and venue are set.')

OLD_CALGAMES_2026 = ('CalGames 2026 was presented by WRRF and hosted by Woodside High School. Friday was load-in and '
                     'inspection, Saturday practice and qualification matches, Sunday the last qualification matches, '
                     'playoffs and awards.')
NEW_CALGAMES_2026 = ('CalGames 2026 was presented by WRRF and hosted by Woodside High School. Friday was load-in and '
                     'inspection, Saturday practice and qualification matches, Sunday the last qualification matches, '
                     'playoffs, and awards.')


def run(db) -> None:
    if not once(db, 'review-row-text-v1'):
        return
    changed = []
    if db.table_exists('people'):
        # an older database may still hold the typographic apostrophe if migration 151 never met this row
        for old in (OLD_TREASURER_BIO, OLD_TREASURER_BIO.replace("'", '’')):
            cur = db.run('UPDATE people SET bio = ? WHERE bio = ?', [NEW_TREASURER_BIO, old])
            if cur.rowcount:
                changed.append('Treasurer bio')
    if db.table_exists('events'):
        for label, old, new in (('CalGames 2027 description', OLD_CALGAMES_2027, NEW_CALGAMES_2027),
                                ('CalGames 2026 description', OLD_CALGAMES_2026, NEW_CALGAMES_2026)):
            cur = db.run('UPDATE events SET description = ? WHERE description = ?', [new, old])
            if cur.rowcount:
                changed.append(label)
    if changed:
        db.audit(None, 'migration_review_row_text', 'Final read-through: ' + ', '.join(changed))
