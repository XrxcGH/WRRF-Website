"""Seed a database with the site's starting content. Safe to run repeatedly.

* runs every migration (schema, content blocks, one-time fixes)
* admin account: ADMIN_EMAIL / ADMIN_PASSWORD. Without ADMIN_PASSWORD a random temporary password is
  printed once and must be changed at first sign-in. In production both variables are required.
* people, events and document folders are inserted only when their table is empty, so later
  staff edits are never overwritten.
"""
from __future__ import annotations

from . import db
from .data.conference_data import SERIES_EVENTS, SESSIONS_2025_COUNT
from .db import now_iso
from .migrations import run_all
from .security import generate_password, hash_password, password_problems

BOARD = [
    # name, role, bio, email, is_lead. Bios are optional; only sourced ones are seeded.
    ('Mike Schmit', 'President',
     'A working software engineer in Silicon Valley and a longtime FIRST® mentor, Mike has spent more than a decade '
     'working with a FIRST team in San Jose. He helped establish WRRF to bring experience-based STEM learning to more '
     'students across the Bay Area and California.', 'president@wrrf.org', 1),
    ('Alvin Cheng', 'Secretary', '', 'secretary@wrrf.org', 0),
    ('Laura Hall', 'Treasurer', '', 'treasurer@wrrf.org', 0),
    ('Ceal Craig, Ph.D.', 'Director',
     'A retired researcher and technology executive and a Society of Women Engineers Fellow, Ceal is a longtime '
     'contributor to WRRF and a frequent Conference presenter.', '', 0),
    ('Sanjeev Agarwal', 'Director', '', '', 0),
    ('Chris Kuszmaul', 'Director', '', '', 0),
    ('Jenny Stevens', 'Director', '', '', 0),
]

EVENTS = [
    # title, starts_on, ends_on, date_label, location, description, url, status, featured, sort, kind
    ('CalGames 2027', None, None, '2027 dates to be announced', 'Venue to be announced',
     'Our flagship FIRST® Robotics Competition off-season event. Team registration opens once the dates and '
     'venue are set.', '/calgames', 'upcoming', 1, 0, 'calgames'),
    *SERIES_EVENTS,   # the three WRRF Workshop Series 2026 days (app/data/conference_data.py)
    ('CalGames 2026', '2026-10-16', '2026-10-18', 'October 16 to 18, 2026',
     'Woodside High School, Woodside, CA',
     'CalGames 2026 was presented by WRRF and hosted by Woodside High School. Friday was load-in and inspection, '
     'Saturday practice and qualification matches, Sunday the last qualification matches, playoffs, and awards.',
     '/calgames/2026', 'past', 0, 2, 'calgames'),
    ('CalGames 2025', '2025-10-03', '2025-10-05', 'October 3 to 5, 2025', 'Woodside High School, Woodside, CA',
     'Held at Woodside High School.', '/calgames/2025', 'past', 0, 3, 'calgames'),
    ('WRRF Conference 2025', '2025-09-07', '2025-09-07', 'September 7, 2025', 'Notre Dame High School, San Jose, CA',
     f'Six session blocks with {SESSIONS_2025_COUNT} presentations and workshops, plus a Districts and AB 506 Q&A.',
     '/conference/2025', 'past', 0, 4, 'conference'),
]

FOLDERS = [
    ('Governing Documents and Policies', 'governance', 'Articles, Bylaws, adopted policies, and the filings the public may inspect.'),
    ('Board Minutes', 'meeting-minutes', 'Approved board minutes, published after the redaction step.'),
    ('CalGames', 'calgames', 'Team packet, rules, schedules, and results.'),
    ('Conference', 'conference', 'Call for sessions, schedule, and presenter guide.'),
    ('Programs and Forms', 'programs-forms', 'Program guides and application forms for students and teams.'),
    ('Volunteer Training', 'training', 'Volunteer training materials and the role catalog.'),
    ('Brand Kit', 'brand-kit', 'Logos and brand standards for partners and media.'),
]


class SeedError(RuntimeError):
    pass


def ensure_admin(settings, out=print) -> None:
    email = (settings.admin_email or '').strip().lower()
    password = settings.admin_password or ''
    if settings.production and (not email or not password):
        raise SeedError('In production, set ADMIN_EMAIL and ADMIN_PASSWORD before seeding.')
    if not email:
        if db.scalar("SELECT COUNT(*) FROM users WHERE role = 'admin' AND active = 1", default=0):
            out('- admin account: one already exists (ADMIN_EMAIL not set)')
            return
        out('- no staff accounts were created: set ADMIN_EMAIL (and ADMIN_PASSWORD) in .env, or run '
            "'python -m app add-user <email> <password> --role admin --temporary'.")
        return
    existing = db.get('SELECT id FROM users WHERE email = ?', [email])
    if existing:
        out(f'- admin account already exists: {email}')
        return
    if password:
        problems = password_problems(password, email)
        if problems:
            raise SeedError('ADMIN_PASSWORD is not acceptable: ' + ' '.join(problems))
        must_change = 0
    else:
        password = generate_password()
        must_change = 1
    db.run('INSERT INTO users (email, name, password_hash, role, active, must_change_password, created_at) '
           "VALUES (?, 'WRRF Administrator', ?, 'admin', 1, ?, ?)",
           [email, hash_password(password), must_change, now_iso()])
    db.audit(None, 'seed_admin_created', email)
    out(f'- created admin account: {email}')
    if must_change:
        out(f'  temporary password (shown once; you must change it at first sign-in): {password}')


def _has_column(table: str, column: str) -> bool:
    return column in db.get_db().columns(table)


def seed_people(out=print) -> None:
    if db.scalar('SELECT COUNT(*) FROM people', default=0):
        out('- people already present, skipping')
        return
    for i, (name, role, bio, email, lead) in enumerate(BOARD):
        db.run('INSERT INTO people (kind, name, role, bio, email, is_lead, sort, active) VALUES (?,?,?,?,?,?,?,1)',
               ['board', name, role, bio, email, lead, i])
    out(f'- seeded people ({len(BOARD)} board members; interns are added by staff)')


def seed_events(out=print) -> None:
    if db.scalar('SELECT COUNT(*) FROM events', default=0):
        out('- events already present, skipping')
        return
    with_kind = _has_column('events', 'kind')
    for e in EVENTS:
        if with_kind:
            db.run('INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, '
                   'featured, sort, kind) VALUES (?,?,?,?,?,?,?,?,?,?,?)', list(e))
        else:
            db.run('INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, '
                   'featured, sort) VALUES (?,?,?,?,?,?,?,?,?,?)', list(e[:10]))
    out(f'- seeded events ({len(EVENTS)})')


def seed_folders(out=print) -> None:
    if db.scalar('SELECT COUNT(*) FROM doc_categories', default=0):
        out('- document folders already present, skipping')
        return
    for i, (name, slug, desc) in enumerate(FOLDERS):
        db.run('INSERT INTO doc_categories (name, slug, description, sort) VALUES (?,?,?,?)', [name, slug, desc, i])
    out(f'- seeded document folders ({len(FOLDERS)})')


def seed(settings, out=print) -> None:
    """Run inside an app context."""
    run_all(db.get_db())
    from . import content
    out(f'- content blocks ready ({len(content.CONTENT_BLOCKS)})')
    with db.transaction():
        ensure_admin(settings, out)
        seed_people(out)
        seed_events(out)
        seed_folders(out)
    try:  # cms sample collections (gallery, sponsors), when the cms store offers them
        from . import cms_store  # noqa: F401
        fn = getattr(cms_store, 'seed_samples', None)
        if callable(fn):
            fn(out)
    except ImportError:
        pass
    from .content_store import invalidate
    invalidate()
    out('Seed complete.')
