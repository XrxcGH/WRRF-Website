"""121: the WRRF Workshop Series 2026 and the Conference archive load (owner decisions of 2026-11-11).

Events (existing databases only; a new database gets the same rows from seed.py):
  * the undated "WRRF Conference" row (or its older name "WRRF Conference 2026") is removed, but only while staff
    have never edited it (updated_by IS NULL) and it still has no date;
  * the three Workshop Series 2026 days are added (kind conference, upcoming), each only when no row has its title.
Content (list blocks staff may have saved):
  * a list still equal to an earlier default (saved unchanged) moves to the new default and follows future ones;
  * a list staff really edited keeps every value. It is only reshaped to the new fields: presenter names move to the
    staff-only field (they are never shown), missing team, topic and source fields are filled from the defaults by
    title, and the archive years gain the years and fields they lack (empty fields only).
A year staff removed from the years list is not added back: the migration records the years it has put into the
list (wrrf_meta key seeded:conference_archive_years; before it ran, only the three starting years 2025, 2024 and 2023
had ever been there) and adds a dataset year only when it is missing AND was never recorded, the way the CalGames
archive migration leaves a staff deletion alone.
Both parts run once per database (`once`), so later staff edits are never fought. Idempotent.
"""
from __future__ import annotations

import hashlib
import html
import json
import re

from . import once
from ..data import conference_data as cd
from ..db import now_iso

OLD_NEXT_LINKS = [{'label': 'Present a session', 'url': '/conference#present'},
                  {'label': 'Volunteer', 'url': '/conference#volunteer'},
                  {'label': 'Host a Conference', 'url': '/conference#host'}]


def run(db) -> None:
    _events(db)
    _content(db)
    _set_aside(db)


# ------------------------------------------------------------------------------------------- events
def _events(db) -> None:
    if not db.table_exists('events') or not once(db, 'workshop-series-2026-events'):
        return
    if not db.scalar('SELECT COUNT(*) FROM events', default=0):
        return          # a new database: seed.py inserts the starting events, Workshop Series included
    cols = db.columns('events')
    untouched = ' AND updated_by IS NULL' if 'updated_by' in cols else ''
    removed = 0
    for title in cd.OLD_UNDATED_TITLES:
        cur = db.run("DELETE FROM events WHERE title = ? AND (starts_on IS NULL OR starts_on = '')" + untouched, [title])
        removed += cur.rowcount or 0
    added = 0
    for e in cd.SERIES_EVENTS:
        if db.get('SELECT 1 AS x FROM events WHERE title = ?', [e[0]]):
            continue
        if 'kind' in cols:
            db.run('INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, '
                   'featured, sort, kind) VALUES (?,?,?,?,?,?,?,?,?,?,?)', list(e))
        else:
            db.run('INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, '
                   'featured, sort) VALUES (?,?,?,?,?,?,?,?,?,?)', list(e[:10]))
        added += 1
    if removed or added:
        db.audit(None, 'migration_workshop_series',
                 f'Workshop Series 2026: {added} days added, {removed} undated Conference row removed')


# ------------------------------------------------------------------------------------------- content
def _norm(value):
    """Compare list values the way they were stored: html defaults were sanitised before storing."""
    if isinstance(value, str) and ('<' in value or '&' in value):
        from ..content import normalise_html
        return normalise_html(value)
    return value


def _same(stored: list, old: list[dict]) -> bool:
    if len(stored) != len(old):
        return False
    for s, o in zip(stored, old):
        if not isinstance(s, dict):
            return False
        if any(v is not None and _norm(str(s.get(k) or '')) != _norm(v) for k, v in o.items()):
            return False
    for column, digest in cd.OLD_COLUMN_SHA256.items():
        if old and column in old[0]:
            text = '\n'.join(str(s.get(column) or '') for s in stored)
            if hashlib.sha256(text.encode('utf-8')).hexdigest() != digest:
                return False
    return True


def _key(title: str) -> str:
    text = html.unescape(re.sub(r'<[^>]+>', '', title or ''))
    return re.sub(r'[^a-z0-9]+', '', text.lower().replace('’', "'"))


def _plain(value: str) -> str:
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', '', value or '')).replace('’', "'").replace('®', '').split())


def _reshape_sessions(rows: list) -> list:
    """An edited 2025 session list in the old shape (speaker, html title, track): names move to the staff-only
    field, the published team and topic come from the defaults by title. Every other value stays."""
    by_title = {}
    for old, new in zip(cd.OLD_SESSIONS_2025, cd.SESSIONS_2025):
        by_title[_key(old[1])] = new
        by_title[_key(new['title'])] = new
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        r = dict(r)
        match = by_title.get(_key(r.get('title', '')), {})
        speaker = str(r.pop('speaker', '') or '').strip()
        r.pop('track', None)
        if speaker and speaker not in (r.get('presenter_names') or ''):
            r['presenter_names'] = '\n'.join(x for x in (r.get('presenter_names', ''), speaker) if x)
        if '<' in str(r.get('title', '')) or '&' in str(r.get('title', '')):
            r['title'] = _plain(r['title'])
        for field in ('presenter', 'topic', 'source', 'staff_note'):
            if not str(r.get(field) or '').strip() and match.get(field):
                r[field] = match[field]
        out.append(r)
    return out


def _reshape_committee(rows: list) -> list:
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        r = dict(r)
        name = str(r.pop('name', '') or '').strip()
        if name and not str(r.get('name_staff') or '').strip():
            r['name_staff'] = name
        out.append(r)
    return out


SEEDED_KEY = 'seeded:conference_archive_years'


def _seeded(db) -> set[str]:
    """Years this migration (or the starting data) has already put into the years list."""
    row = db.get('SELECT value FROM wrrf_meta WHERE key = ?', [SEEDED_KEY])
    if row:
        try:
            years = json.loads(row['value'] or '[]')
            if isinstance(years, list):
                return {str(y) for y in years}
        except ValueError:
            pass
    return {r['year'] for r in cd.OLD_ARCHIVE_YEARS}


def _remember_seeded(db, years) -> None:
    value = json.dumps(sorted({str(y) for y in years}))
    db.run('INSERT INTO wrrf_meta (key, value, updated_at) VALUES (?,?,?) '
           'ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at',
           [SEEDED_KEY, value, now_iso()])


def _merge_years(rows: list, seeded=frozenset()) -> list:
    """Add the dataset's years and fields to an edited years list without changing any value staff typed. A year in
    `seeded` that is missing from the list was removed by staff, so it is not added back."""
    rows = [dict(r) for r in rows if isinstance(r, dict)]
    by_year = {}
    for r in rows:
        m = re.search(r'\b(19|20)\d\d\b', str(r.get('year') or ''))
        if m and m.group(0) not in by_year:
            by_year[m.group(0)] = r
    for d in cd.ARCHIVE_YEARS:
        r = by_year.get(d['year'])
        if r is None:
            if d['year'] not in seeded:
                rows.append(dict(d))
            continue
        for k, v in d.items():
            if not str(r.get(k) or '').strip():
                r[k] = v
    rows.sort(key=lambda r: str(r.get('year') or ''), reverse=True)
    return rows


LISTS = [
    # key, earlier defaults, reshape for a list staff really edited
    ('conference_2025_sessions', [cd.OLD_SESSIONS_2025_ROWS], _reshape_sessions),
    ('conference_2025_committee', [cd.OLD_COMMITTEE_ROWS], _reshape_committee),
    ('conference_archive_years', [cd.OLD_ARCHIVE_YEARS], _merge_years),
    ('conference_2025_next_links', [OLD_NEXT_LINKS], None),
]


def _content(db) -> None:
    if not db.table_exists('content_blocks') or not once(db, 'conference-archive-load-v1'):
        return
    from .. import content
    all_years = {d['year'] for d in cd.ARCHIVE_YEARS}
    for key, olds, reshape in LISTS:
        row = db.get('SELECT value, updated_by FROM content_blocks WHERE key = ?', [key])
        if key == 'conference_archive_years' and (not row or row['updated_by'] is None):
            _remember_seeded(db, _seeded(db) | all_years)      # untouched: it follows the default, every year is in
        if not row or row['updated_by'] is None or key not in content.BY_KEY:
            continue            # never edited: the content sync already brought it to the current default
        try:
            stored = json.loads(row['value'] or '[]')
        except ValueError:
            continue
        if not isinstance(stored, list):
            continue
        if any(_same(stored, old) for old in olds):
            db.run('UPDATE content_blocks SET value = ?, updated_by = NULL WHERE key = ?',
                   [content.stored_default(key), key])
            continue
        if reshape:
            if key == 'conference_archive_years':
                seeded = _seeded(db)
                new = reshape(stored, seeded)
                _remember_seeded(db, seeded | all_years)
            else:
                new = reshape(stored)
            if new != stored:
                db.run('UPDATE content_blocks SET value = ? WHERE key = ?', [json.dumps(new, ensure_ascii=False), key])


# ------------------------------------------------------------------------------------------- texts to check
SET_ASIDE = {'conference_2025_thanks': None, 'conference_2025_sessions': 'presenter_names',
             'conference_2025_committee': 'name_staff'}


def _set_aside(db) -> None:
    """Once: keep a full copy of these texts as staff saved them in wrrf_meta (no page or staff screen reads it), then
    empty the line, or that one field of the list. Everything else staff wrote stays, and later saves are kept."""
    if not db.table_exists('content_blocks') or not once(db, 'conference-2025-set-aside'):
        return
    for key, field in SET_ASIDE.items():
        row = db.get('SELECT value FROM content_blocks WHERE key = ? AND updated_by IS NOT NULL', [key])
        if not row or not row['value']:
            continue
        value = ''
        if field:
            try:
                rows = json.loads(row['value'])
            except ValueError:
                continue
            if not isinstance(rows, list) or not any(isinstance(r, dict) and r.get(field) for r in rows):
                continue
            value = json.dumps([dict(r, **{field: ''}) if isinstance(r, dict) else r for r in rows], ensure_ascii=False)
        db.run('INSERT OR IGNORE INTO wrrf_meta (key, value, updated_at) VALUES (?,?,?)',
               ['set-aside:' + key, json.dumps({'note': 'Check for names, then save again or delete.',
                                                'value': row['value']}, ensure_ascii=False), now_iso()])
        db.run('UPDATE content_blocks SET value = ? WHERE key = ?', [value, key])
        db.audit(None, 'migration_workshop_series', f'{key}: saved text set aside to be checked')
