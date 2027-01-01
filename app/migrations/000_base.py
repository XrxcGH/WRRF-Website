"""Base migration: schema, added columns, content block sync and one-time data fixes.

Safe to run on every boot and on the Node-era database. It never overwrites content that staff
edited: a block row is "untouched" while updated_by IS NULL (seed and migrations never set it,
staff saves always do), or while its value equals one of the block's SUPERSEDED old defaults
(the text itself, or 'sha256:' and its hash).
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from datetime import date

from .. import content
from ..db import now_iso
from . import once

USER_COLUMNS = [
    ('session_version', 'INTEGER NOT NULL DEFAULT 0'),
    ('failed_logins', 'INTEGER NOT NULL DEFAULT 0'),
    ('locked_until', 'TEXT'),
    ('password_changed_at', 'TEXT'),
    ('last_failed_login_at', 'TEXT'),   # lets failed_logins decay, so old failures never add up to a lock
]


def run(db) -> None:
    db.apply_schema('001_base.sql')
    for col, decl in USER_COLUMNS:
        db.add_column('users', col, decl)
    sync_content(db)
    fix_unchanged_saves(db)
    fix_events(db)
    fix_people(db)
    fix_doc_categories(db)


# ---------------------------------------------------------------- content blocks
def _html_to_text(value: str) -> str:
    value = re.sub(r'(?i)<br\s*/?>', '\n', value or '')
    value = re.sub(r'(?i)</p>\s*<p[^>]*>', '\n\n', value)
    value = re.sub(r'<[^>]+>', '', value)
    return html.unescape(value).strip()


def sync_content(db) -> dict:
    """Insert missing blocks, refresh metadata, and bring untouched rows to the current default."""
    now = now_iso()
    stats = {'inserted': 0, 'upgraded': 0}
    rows = {r['key']: r for r in db.all('SELECT key, type, value, updated_by FROM content_blocks')}
    for b in content.CONTENT_BLOCKS:
        key = b['key']
        default = content.stored_default(key)
        row = rows.get(key)
        if row is None:
            db.run('INSERT INTO content_blocks (key, page, label, type, value, hint, sort, updated_at, updated_by) '
                   'VALUES (?,?,?,?,?,?,?,?,NULL)',
                   [key, b['page'], b['label'], b['type'], default, b['hint'], b['sort'], now])
            stats['inserted'] += 1
            continue
        db.run('UPDATE content_blocks SET page = ?, label = ?, type = ?, hint = ?, sort = ? WHERE key = ?',
               [b['page'], b['label'], b['type'], b['hint'], b['sort'], key])
        value = row['value'] if row['value'] is not None else ''
        olds = content.SUPERSEDED.get(key, ())
        untouched = (row['updated_by'] is None or value in olds
                     or 'sha256:' + hashlib.sha256(value.encode('utf-8')).hexdigest() in olds)
        if untouched:
            if value != default:
                db.run('UPDATE content_blocks SET value = ?, updated_at = ?, updated_by = NULL WHERE key = ?',
                       [default, now, key])
                stats['upgraded'] += 1
            continue
        # Staff edited this row. Keep their words, but convert them if the block changed type.
        old_type, new_type = row['type'], b['type']
        if old_type != new_type and old_type in ('html', 'markdown') and new_type in ('text', 'textarea', 'url'):
            converted = _html_to_text(value)
            if new_type != 'textarea':
                converted = ' '.join(converted.split())
            db.run('UPDATE content_blocks SET value = ? WHERE key = ?', [converted, key])
        elif new_type == 'list':
            try:
                ok = isinstance(json.loads(value), list)
            except ValueError:
                ok = False
            if not ok:
                db.run('UPDATE content_blocks SET value = ? WHERE key = ?', [default, key])
    if stats['upgraded']:
        n = stats['upgraded']
        db.audit(None, 'migration_content_defaults',
                 f"{n} untouched block{'' if n == 1 else 's'} brought to current defaults")
    return stats


def fix_unchanged_saves(db) -> None:
    """Once: html defaults used to be stored unsanitised ('&reg;'), so saving an untouched editor form stored
    the sanitised text ('®') and marked unrelated blocks as staff-edited. Rows whose saved value is exactly
    today's default go back to "not edited", so they follow future default updates again."""
    if not once(db, 'content-unchanged-saves-v1'):
        return
    for row in db.all('SELECT key, type, value FROM content_blocks WHERE updated_by IS NOT NULL'):
        b = content.BY_KEY.get(row['key'])
        if not b or b['type'] not in ('html', 'list'):
            continue
        value = row['value'] or ''
        if b['type'] == 'list':
            try:
                same = json.loads(value) == b['value']
            except ValueError:
                same = False
        else:
            same = value == content.stored_default(row['key'])
        if same:
            db.run('UPDATE content_blocks SET updated_by = NULL WHERE key = ?', [row['key']])


# ------------------------------------------------------------------------ events
CALGAMES_2026_DESC = ('CalGames 2026 was presented by WRRF and hosted by Woodside High School. Friday was load-in and '
                      'practice matches, Saturday qualification matches, Sunday the last qualification matches, '
                      'playoffs, and awards.')
CALGAMES_2027_DESC = ('Our flagship FIRST® Robotics Competition off-season event. Team registration opens once the '
                      'dates and venue are set.')
OLD_CALGAMES_2026_DESCS = (
    'Our flagship FRC off-season competition, presented by Woodside High School. Friday is load-in and afternoon practice matches; qualification and elimination play run Saturday and Sunday.',
    'Our flagship FIRST Robotics Competition off-season event, presented by the Western Region Robotics Forum. Friday is load-in and afternoon practice matches; qualification and elimination play run Saturday and Sunday.',
)


def fix_events(db) -> None:
    if once(db, 'events-flat-urls'):
        for old, new in (('/calgames-2025', '/calgames/2025'), ('/calgames-archive', '/calgames/archive'),
                         ('/conference-2025', '/conference/2025'), ('/conference-archive', '/conference/archive')):
            db.run('UPDATE events SET url = ? WHERE url = ?', [new, old])
        db.run("UPDATE events SET description = replace(description, ' Team registration opening soon.', '') "
               "WHERE description LIKE '% Team registration opening soon.'")

    if once(db, 'events-2026-refresh'):
        today = date.today().isoformat()
        # The seeded "CalGames 2026" save-the-date row: the event is over.
        for ev in db.all("SELECT * FROM events WHERE title = 'CalGames 2026'"):
            last_day = ev['ends_on'] or ev['starts_on'] or ''
            if last_day and last_day < today:
                desc = CALGAMES_2026_DESC if (ev['description'] or '') in OLD_CALGAMES_2026_DESCS else ev['description']
                url = '/calgames/2026' if (ev['url'] or '') in ('', '/calgames') else ev['url']
                db.run("UPDATE events SET status = 'past', featured = 0, url = ?, description = ? WHERE id = ?",
                       [url, desc, ev['id']])
        # Past CalGames rows that still point at the main page go to their year page.
        for ev in db.all("SELECT id, title FROM events WHERE url = '/calgames' AND status = 'past'"):
            m = re.search(r'\b(20\d{2})\b', ev['title'] or '')
            if m:
                db.run('UPDATE events SET url = ? WHERE id = ?', [f'/calgames/{m.group(1)}', ev['id']])
        # Brand rule: no en dashes in date text ("October 16–18, 2026" -> "October 16 to 18, 2026").
        for ev in db.all("SELECT id, date_label FROM events WHERE date_label LIKE '%–%' OR date_label LIKE '%—%'"):
            label = re.sub(r'\s*[–—]\s*', ' to ', ev['date_label'])
            db.run('UPDATE events SET date_label = ? WHERE id = ?', [label, ev['id']])
        db.run("UPDATE events SET date_label = 'Dates to be announced' WHERE date_label = 'Fall 2026 (dates TBA)'")
        db.run("UPDATE events SET description = ? WHERE title = 'WRRF Conference 2025' AND description = ?",
               ['Six session blocks with 29 presentations and workshops, plus a Districts and AB 506 Q&A.',
                'Six session blocks across 30+ presentations and workshops, plus a Districts and AB 506 Q&A.'])
        # Upgraded databases: make sure the next CalGames is announced as coming (a fresh one is seeded).
        has_events = db.scalar('SELECT COUNT(*) FROM events', default=0)
        if has_events and not db.get("SELECT 1 AS x FROM events WHERE title LIKE 'CalGames 2027%'"):
            db.run('INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, featured, sort) '
                   "VALUES ('CalGames 2027', NULL, NULL, '2027 dates to be announced', 'Venue to be announced', ?, '/calgames', 'upcoming', 1, 0)",
                   [CALGAMES_2027_DESC])

    if once(db, 'events-location-venue-city'):
        # Event rows show "venue, city" everywhere; the seeded CalGames 2026 row alone carried a street address.
        db.run("UPDATE events SET location = 'Woodside High School, Woodside, CA' "
               "WHERE location = 'Woodside High School, 199 Churchill Ave, Woodside, CA'")

    if date.today().isoformat() >= '2026-11-01' and once(db, 'events-conference-undated'):
        # The seeded undated "WRRF Conference 2026" row: 2026 is nearly over and no date was set.
        db.run("UPDATE events SET title = 'WRRF Conference', date_label = 'Date and venue to be announced' "
               "WHERE title = 'WRRF Conference 2026' AND (starts_on IS NULL OR starts_on = '') "
               "AND date_label IN ('Dates to be announced', 'Fall 2026 (dates TBA)')")


# ------------------------------------------------------------------------ people
def fix_people(db) -> None:
    if once(db, 'people-placeholder-interns'):
        db.run("UPDATE people SET active = 0 WHERE kind = 'intern' AND name = 'Intern Name' AND email = 'firstname@wrrf.org'")


# ----------------------------------------------------------------- document folders
NEW_FOLDERS = [
    ('Governing Documents and Policies', 'governance', 'Articles, Bylaws, adopted policies, and the filings the public may inspect.'),
    ('Board Minutes', 'meeting-minutes', 'Approved board minutes, published after the redaction step.'),
    ('CalGames', 'calgames', 'Team packet, rules, schedules, and results.'),
    ('Conference', 'conference', 'Call for sessions, schedule, and presenter guide.'),
    ('Programs and Forms', 'programs-forms', 'Program guides and application forms for students and teams.'),
    ('Volunteer Training', 'training', 'Volunteer training materials and the role catalog.'),
    ('Brand Kit', 'brand-kit', 'Logos and brand standards for partners and media.'),
]
OLD_FOLDERS = {  # old slug -> (old name, new slug)
    'bylaws-policies': ('Bylaws & Policies', 'governance'),
    'meeting-minutes': ('Meeting Minutes', 'meeting-minutes'),
    'event-planning': ('Event Planning (CalGames)', 'calgames'),
    'conference': ('Conference Materials', 'conference'),
    'forms-templates': ('Forms & Templates', 'programs-forms'),
    'branding-media': ('Branding & Media', 'brand-kit'),
}


def fix_doc_categories(db) -> None:
    if not once(db, 'doc-folders-v2'):
        return
    new = {slug: (name, desc, i) for i, (name, slug, desc) in enumerate(NEW_FOLDERS)}
    for old_slug, (old_name, new_slug) in OLD_FOLDERS.items():
        row = db.get('SELECT id, name FROM doc_categories WHERE slug = ?', [old_slug])
        if not row or row['name'] != old_name:
            continue  # renamed by staff, or not the old seed: leave it alone
        if new_slug != old_slug and db.get('SELECT 1 AS x FROM doc_categories WHERE slug = ?', [new_slug]):
            continue
        name, desc, sort = new[new_slug]
        db.run('UPDATE doc_categories SET name = ?, slug = ?, description = ?, sort = ? WHERE id = ?',
               [name, new_slug, desc, sort, row['id']])
    if db.scalar('SELECT COUNT(*) FROM doc_categories', default=0):
        name, desc, sort = new['training']
        db.run('INSERT OR IGNORE INTO doc_categories (name, slug, description, sort) VALUES (?,?,?,?)',
               ['Volunteer Training', 'training', desc, sort])
