"""192: the serial comma in three document folder descriptions (owner copy standards, November 2026).

Three of the folder descriptions the site ships with were lists of three or more without the serial comma
("Team packet, rules, schedules and results."). Staff who are not administrators read them on Staff, Documents, and
administrators see them in the rename form. app/seed.py and app/migrations/000_base.py now carry the corrected text
for a new database; this migration moves an existing folder to it.

Only a folder that still has its shipped slug AND still holds the old description exactly is changed, so a
description staff rewrote is never touched. Runs once per database (`once`).
"""
from __future__ import annotations

from . import once

FIXES = [
    ('governance', 'Articles, Bylaws, adopted policies and the filings the public may inspect.',
     'Articles, Bylaws, adopted policies, and the filings the public may inspect.'),
    ('calgames', 'Team packet, rules, schedules and results.', 'Team packet, rules, schedules, and results.'),
    ('conference', 'Call for sessions, schedule and presenter guide.', 'Call for sessions, schedule, and presenter guide.'),
]


def run(db) -> None:
    if not db.table_exists('doc_categories') or not once(db, 'folder-description-commas'):
        return
    for slug, old, new in FIXES:
        db.run('UPDATE doc_categories SET description = ? WHERE slug = ? AND description = ?', [new, slug, old])
