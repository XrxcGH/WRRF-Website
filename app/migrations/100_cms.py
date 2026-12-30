"""CMS migration: the gallery, sponsors, custom pages and media tables, plus small column additions.

Idempotent (runs at every boot and from `python -m app seed`); never overwrites staff edits.
"""
from __future__ import annotations

import re

from . import once

EVENT_COLUMNS = [
    ('kind', "TEXT NOT NULL DEFAULT 'other'"),   # calgames | conference | workshop | meeting | other
    ('updated_at', 'TEXT'),
    ('updated_by', 'INTEGER'),
]
PEOPLE_COLUMNS = [
    ('updated_at', 'TEXT'),
    ('updated_by', 'INTEGER'),
]


def run(db) -> None:
    db.apply_schema('002_cms.sql')
    if db.table_exists('events'):
        for col, decl in EVENT_COLUMNS:
            db.add_column('events', col, decl)
        if once(db, 'cms-event-kinds'):
            backfill_event_kinds(db)
    if db.table_exists('people'):
        for col, decl in PEOPLE_COLUMNS:
            db.add_column('people', col, decl)


def guess_kind(title: str) -> str:
    t = (title or '').lower()
    if re.search(r'\bcal\s?games\b', t):
        return 'calgames'
    if 'conference' in t:
        return 'conference'
    if 'workshop' in t:
        return 'workshop'
    if 'meeting' in t:
        return 'meeting'
    return 'other'


def backfill_event_kinds(db) -> None:
    for ev in db.all("SELECT id, title FROM events WHERE kind IS NULL OR kind = '' OR kind = 'other'"):
        kind = guess_kind(ev['title'])
        if kind != 'other':
            db.run('UPDATE events SET kind = ? WHERE id = ?', [kind, ev['id']])
