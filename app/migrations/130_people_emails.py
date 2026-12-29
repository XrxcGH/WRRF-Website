"""Clear personal email addresses from the people table (owner, 2026-11-11: never show a personal address).

Older databases gave every director a first.last@wrrf.org address (mike.schmit@wrrf.org). WRRF addresses are single-word
role proposals (president@wrrf.org), and the site never shows a personal one. This clears people.email on every row
whose address has the first.last@wrrf.org shape AND that staff never edited (updated_by is empty). Each cleared value is
written to the audit log first (Staff, Activity), so it can be put back by hand. A row staff edited is left alone, and
the board cards still never show a dotted address (app/views.py, role_email). Idempotent: a cleared row no longer
matches, so running it again changes nothing.
"""
from __future__ import annotations

import re

PERSONAL = re.compile(r"^[a-z][a-z'-]*\.[a-z][a-z'-]*@wrrf\.org$", re.I)


def run(db) -> None:
    if not db.table_exists('people'):
        return
    edited = 'updated_by IS NOT NULL' if 'updated_by' in db.columns('people') else '0'
    rows = db.all(f"SELECT id, name, email, ({edited}) AS edited FROM people "
                  "WHERE email IS NOT NULL AND email != '' AND lower(email) LIKE '%@wrrf.org'")
    for row in rows:
        address = (row['email'] or '').strip()
        if row['edited'] or not PERSONAL.match(address):
            continue
        db.audit(None, 'migration_people_email_cleared',
                 f"Person #{row['id']} ({row['name']}): removed the personal address {address} (backup of the old value)")
        db.run("UPDATE people SET email = '' WHERE id = ? AND email = ?", [row['id'], row['email']])
