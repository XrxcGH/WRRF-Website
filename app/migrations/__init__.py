"""Migration loader.

Every module in this folder whose name starts with digits (000_base.py, 100_cms.py, ...) defines
`run(db)` where `db` is an app.db.Database. They run in filename order at every boot and from
`python -m app seed`, so each one must be idempotent (check before changing anything) and must
never overwrite data that staff edited. One-time data fixes use `once(db, name)` so they never
re-run after staff change the row they touched.
"""
from __future__ import annotations

import importlib
import logging
import re
import sqlite3
import time
from pathlib import Path

from ..db import now_iso

log = logging.getLogger('wrrf.migrations')
HERE = Path(__file__).resolve().parent
NAME_RE = re.compile(r'^(\d{3})_[a-z0-9_]+\.py$')


def migration_names() -> list[str]:
    return sorted(p.stem for p in HERE.glob('*.py') if NAME_RE.match(p.name))


def ensure_meta(db) -> None:
    db.run('CREATE TABLE IF NOT EXISTS wrrf_meta (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT)')


def once(db, name: str) -> bool:
    """True the first time `name` is seen for this database (and records it); False afterwards."""
    ensure_meta(db)
    if db.get('SELECT 1 AS x FROM wrrf_meta WHERE key = ?', ['once:' + name]):
        return False
    db.run('INSERT OR IGNORE INTO wrrf_meta (key, value, updated_at) VALUES (?,?,?)', ['once:' + name, 'done', now_iso()])
    return True


def run_all(db, attempts: int = 5) -> list[str]:
    """Run every migration in order. A briefly locked database is retried instead of crashing boot."""
    ensure_meta(db)
    done = []
    for name in migration_names():
        module = importlib.import_module(f'{__name__}.{name}')
        fn = getattr(module, 'run', None)
        if not callable(fn):
            continue
        for attempt in range(1, attempts + 1):
            try:
                with db.transaction():
                    fn(db)
                break
            except sqlite3.OperationalError as exc:
                if 'locked' not in str(exc).lower() or attempt == attempts:
                    raise
                log.warning('database busy during migration %s, retrying (%s)', name, exc)
                time.sleep(0.5 * attempt)
        done.append(name)
    return done
