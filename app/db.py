"""SQLite access: one connection per app context, rows as plain dicts.

    from app import db
    db.all('SELECT * FROM events WHERE status = ?', ['upcoming'])   -> list[dict]
    db.get('SELECT * FROM users WHERE id = ?', [5])                 -> dict | None
    db.run('UPDATE ...', [...])                                     -> sqlite3.Cursor (lastrowid, rowcount)
    with db.transaction(): ...                                      (BEGIN IMMEDIATE / COMMIT / ROLLBACK)
    db.audit(user_id, 'action', 'detail')

The connection is opened lazily inside a Flask app context (requests, CLI commands and migrations
all run in one) and closed when the context ends. Autocommit mode: every statement commits on its
own unless it runs inside `transaction()`. Works with the Node-era database file unchanged.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from flask import current_app, g, has_app_context

BUSY_TIMEOUT_MS = 5000


def now_iso() -> str:
    """UTC timestamp in the same ISO format the Node app wrote (2026-11-11T10:20:30.123Z)."""
    t = datetime.now(timezone.utc)
    return t.strftime('%Y-%m-%dT%H:%M:%S.') + f'{t.microsecond // 1000:03d}Z'


def _dict_factory(cursor: sqlite3.Cursor, row: tuple) -> dict:
    return {col[0]: row[i] for i, col in enumerate(cursor.description)}


def connect(path: Path | str) -> sqlite3.Connection:
    """Open a configured connection (dict rows, WAL, busy timeout, foreign keys, autocommit)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=BUSY_TIMEOUT_MS / 1000, isolation_level=None,
                           check_same_thread=False)
    conn.row_factory = _dict_factory
    conn.execute(f'PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}')
    try:
        conn.execute('PRAGMA journal_mode = WAL')
    except sqlite3.OperationalError:
        pass  # another process holds a lock; WAL is persistent, it was set before
    conn.execute('PRAGMA foreign_keys = ON')
    conn.execute('PRAGMA synchronous = NORMAL')
    return conn


def _params(params: Any) -> Iterable:
    if params is None:
        return ()
    if isinstance(params, (list, tuple, dict)):
        return params
    return (params,)


class Database:
    """A thin wrapper around one connection. Migrations receive one of these as `db`."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self._depth = 0

    # --- queries -------------------------------------------------------
    def run(self, sql: str, params: Any = None) -> sqlite3.Cursor:
        return self.conn.execute(sql, _params(params))

    def get(self, sql: str, params: Any = None) -> dict | None:
        return self.conn.execute(sql, _params(params)).fetchone()

    def all(self, sql: str, params: Any = None) -> list[dict]:
        return self.conn.execute(sql, _params(params)).fetchall()

    def scalar(self, sql: str, params: Any = None, default: Any = None) -> Any:
        row = self.conn.execute(sql, _params(params)).fetchone()
        if not row:
            return default
        return next(iter(row.values()))

    def executescript(self, sql: str) -> None:
        """Run a multi-statement SQL script statement by statement.

        Unlike sqlite3's executescript this does not COMMIT first, so it is safe inside transaction().
        """
        buf = ''
        for line in sql.splitlines(keepends=True):
            buf += line
            if sqlite3.complete_statement(buf):
                self.conn.execute(buf)
                buf = ''
        rest = '\n'.join(ln for ln in buf.splitlines() if not ln.strip().startswith('--')).strip()
        if rest:
            self.conn.execute(buf)

    def apply_schema(self, filename: str) -> None:
        """Run app/schemas/<filename> (CREATE ... IF NOT EXISTS statements)."""
        path = Path(__file__).resolve().parent / 'schemas' / filename
        self.executescript(path.read_text(encoding='utf-8'))

    @contextmanager
    def transaction(self):
        """Nestable: only the outermost block issues BEGIN/COMMIT."""
        if self._depth:
            self._depth += 1
            try:
                yield self
            finally:
                self._depth -= 1
            return
        self.conn.execute('BEGIN IMMEDIATE')
        self._depth = 1
        try:
            yield self
        except BaseException:
            self._depth = 0
            self.conn.execute('ROLLBACK')
            raise
        else:
            self._depth = 0
            self.conn.execute('COMMIT')

    def audit(self, user_id: int | None, action: str, detail: str | None = None) -> None:
        try:
            self.run('INSERT INTO audit_log (user_id, action, detail, created_at) VALUES (?,?,?,?)',
                     [user_id or None, action, (detail or None) and str(detail)[:1000], now_iso()])
        except sqlite3.Error:
            current_app.logger.exception('audit write failed') if has_app_context() else None

    # --- schema helpers (for migrations) ----------------------------------
    def table_exists(self, name: str) -> bool:
        return bool(self.get("SELECT 1 AS x FROM sqlite_master WHERE type = 'table' AND name = ?", [name]))

    def columns(self, table: str) -> set[str]:
        return {r['name'] for r in self.all(f'PRAGMA table_info("{table}")')}

    def add_column(self, table: str, column: str, decl: str) -> bool:
        """ALTER TABLE ... ADD COLUMN if the column is missing. Returns True when added."""
        if column in self.columns(table):
            return False
        self.run(f'ALTER TABLE "{table}" ADD COLUMN "{column}" {decl}')
        return True

    def close(self) -> None:
        try:
            self.conn.close()
        except sqlite3.Error:
            pass


def db_path() -> Path:
    return Path(current_app.config['DB_PATH'])


def get_db() -> Database:
    """The connection for the current app context (opened on first use)."""
    if 'wrrf_db' not in g:
        g.wrrf_db = Database(connect(db_path()))
    return g.wrrf_db


def close_db(_exc=None) -> None:
    dbo = g.pop('wrrf_db', None)
    if dbo is not None:
        dbo.close()


# Module-level shortcuts so callers can write `db.all(...)`.
def run(sql: str, params: Any = None) -> sqlite3.Cursor:
    return get_db().run(sql, params)


def get(sql: str, params: Any = None) -> dict | None:
    return get_db().get(sql, params)


def all(sql: str, params: Any = None) -> list[dict]:  # noqa: A001 - mirrors the Node API
    return get_db().all(sql, params)


def scalar(sql: str, params: Any = None, default: Any = None) -> Any:
    return get_db().scalar(sql, params, default)


def transaction():
    return get_db().transaction()


def audit(user_id: int | None, action: str, detail: str | None = None) -> None:
    get_db().audit(user_id, action, detail)


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
