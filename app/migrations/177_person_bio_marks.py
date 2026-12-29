"""177: the trademark mark on the first FIRST in a person's bio.

The seeded bios carry the registered mark on the first mention of FIRST ("a longtime FIRST® mentor"); a database that was
built before the seed gained it still holds the bare word. Only a bio that mentions FIRST as a whole upper-case word and
has no FIRST® anywhere yet changes, and only its first mention. Runs once per database (`once`), so a later staff edit is
never fought. Idempotent.
"""
from __future__ import annotations

import re

from . import once

_FIRST = re.compile(r'\bFIRST\b(?!\s*(?:®|&reg;|&#174;|\(R\)))')


def run(db) -> None:
    if not once(db, 'person-bio-marks-v1'):
        return
    if not db.table_exists('people'):
        return
    changed = []
    for row in db.all('SELECT id, bio FROM people WHERE bio IS NOT NULL'):
        bio = row['bio'] or ''
        if 'FIRST®' in bio or 'FIRST &reg;' in bio or '&reg;' in bio or not _FIRST.search(bio):
            continue
        fixed = _FIRST.sub('FIRST®', bio, count=1)
        db.run('UPDATE people SET bio = ? WHERE id = ?', [fixed, row['id']])
        changed.append(f'person {row["id"]}')
    if changed:
        db.audit(None, 'migration_person_bio_marks', 'Registered mark on the first FIRST in a bio: ' + ', '.join(changed))
