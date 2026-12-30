"""183: the four sample intern rows an older database seeded read as unfinished data in Staff, People.

They were all named "Intern Name" (initials "IN"), carried the made-up address firstname@wrrf.org, and wrote their
roles with an ampersand ("Events & Operations Intern"), which the copy standards write as "and". Each row that is
still exactly as seeded (that name, that address, never edited by staff, hidden) becomes an open position:

    name   "Open Position"
    role   "Events and Operations Intern" (every " & " becomes " and ")
    email  empty (the address never existed, and an intern's address is never shown)

The rows stay hidden, so nothing changes on the public site. A row staff have edited, renamed, or shown is left
alone. Runs once per database (`once`), so a later staff edit is never fought. A new database has no such rows.
"""
from __future__ import annotations

from . import once

OLD_NAME = 'Intern Name'
OLD_EMAIL = 'firstname@wrrf.org'
NEW_NAME = 'Open Position'


def run(db) -> None:
    if not once(db, 'intern-placeholders-open-position'):
        return
    if not db.table_exists('people'):
        return
    rows = db.all("SELECT id, role FROM people WHERE kind = 'intern' AND name = ? AND email = ? "
                  "AND updated_by IS NULL AND active = 0", [OLD_NAME, OLD_EMAIL])
    for row in rows:
        role = (row['role'] or '').replace(' & ', ' and ')
        db.run("UPDATE people SET name = ?, role = ?, email = '' WHERE id = ?", [NEW_NAME, role, row['id']])
    if rows:
        db.audit(None, 'migration_intern_placeholders', f'{len(rows)} sample intern rows renamed to "{NEW_NAME}"')
