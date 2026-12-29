"""CalGames archive: bring the verified dataset (2026-11-11) into databases made before it.

The archive is the list block `calgames_archive_years`. Before this release each row held only year, status, dates,
venue, notes and recap page; now it also holds the game, team count, alliances, awards, links and staff-only
sources (data/history.ARCHIVE_SCHEMA).

* A row staff never edited (updated_by IS NULL) already follows the new default: 000_base brings it there.
* A list staff saved unchanged (still the old starting rows) is one of the block's SUPERSEDED values, so 000_base
  upgrades it too.
* A list staff EDITED is merged here, once, year by year, and nothing staff typed is lost:
    - a field that is missing or empty in the staff row is filled from the dataset;
    - a field that still holds the old starting value for that year (history.OLD_ARCHIVE_ROWS) takes the verified value
      (so "Woodside High School, Woodside" becomes "Woodside High School" with the city in its own field);
    - every other value a staff member typed is kept as it is;
    - rows for years the dataset does not cover (for example a 2027 row) are kept untouched, and a year staff removed
      is not added back.
  When the merged list is exactly the new default, the row is marked untouched again (updated_by NULL), so it keeps
  following later default changes.
"""
from __future__ import annotations

import json
import re

from ..data.history import ARCHIVE_FIELDS, ARCHIVE_KEY, OLD_ARCHIVE_ROWS, archive_rows
from ..db import now_iso
from . import once

ONCE_NAME = 'calgames-archive-dataset-2026-11-11'


def _year(row: dict) -> str:
    m = re.search(r'\b(19|20)\d\d\b', str(row.get('year') or ''))
    return m.group(0) if m else ''


def merge(saved: list, new_rows: list[dict], old_rows: list[dict] = OLD_ARCHIVE_ROWS) -> list:
    """The staff list with the dataset merged in (see the module docstring). Pure function: easy to test."""
    new_by = {r['year']: r for r in new_rows}
    old_by = {r['year']: r for r in old_rows}
    out = []
    for row in saved:
        if not isinstance(row, dict):
            continue
        year = _year(row)
        new = new_by.get(year)
        if not new:
            out.append(row)
            continue
        old = old_by.get(year, {})
        merged = {}
        for k in ARCHIVE_FIELDS:
            cur = row.get(k)
            cur = '' if cur is None else str(cur)
            if k == 'year':
                merged[k] = cur or year
            elif not cur.strip() or (k in old and cur.strip() == str(old[k]).strip()):
                merged[k] = new[k]
            else:
                merged[k] = cur
        merged.update({k: v for k, v in row.items() if k not in merged})   # any other key a staff save kept
        out.append(merged)
    return out


def run(db) -> None:
    row = db.get('SELECT value, updated_by FROM content_blocks WHERE key = ?', [ARCHIVE_KEY])
    if not row or row['updated_by'] is None:
        return          # missing (000_base inserts it) or untouched (000_base keeps it at the default)
    if not once(db, ONCE_NAME):
        return
    try:
        saved = json.loads(row['value'] or '[]')
    except ValueError:
        return
    if not isinstance(saved, list):
        return
    default = archive_rows()
    merged = merge(saved, default)
    if merged == default:
        db.run('UPDATE content_blocks SET value = ?, updated_at = ?, updated_by = NULL WHERE key = ?',
               [json.dumps(default, ensure_ascii=False), now_iso(), ARCHIVE_KEY])
    elif merged != saved:
        db.run('UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = ?',
               [json.dumps(merged, ensure_ascii=False), now_iso(), ARCHIVE_KEY])
    db.audit(None, 'migration_calgames_archive',
             f'CalGames archive: verified dataset merged into the staff list ({len(merged)} years kept)')
