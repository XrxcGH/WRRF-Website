"""Backups that prove themselves: make, verify, prune and report.

    python -m app backup [--dest DIR] [--keep N]   online copy + integrity check + row counts + manifest.json
    python -m app verify-backup <folder>           re-check a copy (the June restore test, or any time)
    python -m app check                            runs the same verify_database() on the live database

WRRF's Website Deploy and Backup Runbook (06 Technology / 01 Procedures) asks for a backup before every deploy and
a log line per backup with "date, what, where, verification result", because "an unverified backup is a hope".
Each backup folder therefore carries a manifest.json with what was copied, the row count of every table, the
checksum of the database copy and the result of the checks, so a folder can be judged without the live site.

The staff dashboard calls latest_backup_info() (no table, it reads the newest manifest.json) and flags a backup
older than BACKUP_STALE_DAYS (default 35, an environment variable).

A backup folder holds every password hash and contact message: keep it out of any served path and off personal
accounts. `backup --dest` refuses a folder that resolves under public/, the static folder or DATA_DIR/media. On POSIX the folder is made private to the account that runs the site.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path

MANIFEST = 'manifest.json'
FAILED_NOTE = 'FAILED.txt'
DEFAULT_KEEP = 12
STALE_DAYS_DEFAULT = 35
REQUIRED_TABLES = ('users', 'content_blocks')

RESTORE_STEPS = [
    'Stop the site.',
    'Move the current DATA_DIR aside (rename it). Do not delete it until the restore is verified.',
    'Create a new DATA_DIR and copy wrrf.db, uploads/ and media/ from this backup folder into it.',
    'Make sure no wrrf.db-wal or wrrf.db-shm file sits beside the restored wrrf.db (delete any left there).',
    'Start the site, then run: python -m app check',
    'Verify by hand: staff sign-in, /documents, one public and one staff-only download.',
]


def stale_days() -> int:
    """Age in days after which the newest backup counts as stale (env BACKUP_STALE_DAYS, default 35)."""
    try:
        value = int((os.environ.get('BACKUP_STALE_DAYS') or '').strip() or STALE_DAYS_DEFAULT)
    except ValueError:
        value = STALE_DAYS_DEFAULT
    return max(1, value)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _parse_iso(value: str) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _scalar(conn: sqlite3.Connection, sql: str, params=()):
    row = conn.execute(sql, params).fetchone()
    if row is None:
        return None
    if isinstance(row, dict):
        return next(iter(row.values()))
    return row[0]


def _column(conn: sqlite3.Connection, sql: str, params=()) -> list:
    out = []
    for row in conn.execute(sql, params).fetchall():
        out.append(next(iter(row.values())) if isinstance(row, dict) else row[0])
    return out


def table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    """Row count of every ordinary table (sqlite's own tables excluded), sorted by name."""
    names = _column(conn, "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    return {n: int(_scalar(conn, f'SELECT COUNT(*) FROM "{n}"') or 0) for n in names}


def open_readonly(path: Path) -> sqlite3.Connection:
    """Open a database copy without writing anything beside it (no -wal or -shm is created)."""
    uri = Path(path).resolve().as_uri() + '?mode=ro&immutable=1'
    return sqlite3.connect(uri, uri=True)


def verify_database(conn: sqlite3.Connection, upload_dir: Path | None = None,
                    expected_counts: dict | None = None) -> dict:
    """The checks `check` and `verify-backup` share. Never raises for a bad database: problems are listed.

    Returns {'integrity', 'counts', 'active_admins', 'content_blocks', 'missing_files', 'problems'}."""
    result = {'integrity': 'not run', 'counts': {}, 'active_admins': 0, 'content_blocks': 0, 'missing_files': [],
              'problems': []}
    problems = result['problems']
    try:
        rows = _column(conn, 'PRAGMA integrity_check')
        result['integrity'] = '; '.join(str(r) for r in rows) or 'no answer'
    except sqlite3.Error as exc:
        result['integrity'] = f'error: {exc}'
    if result['integrity'] != 'ok':
        problems.append(f"integrity check: {result['integrity']}")
    try:
        counts = table_counts(conn)
    except sqlite3.Error as exc:
        problems.append(f'cannot read the tables: {exc}')
        return result
    result['counts'] = counts
    for t in REQUIRED_TABLES:
        if t not in counts:
            problems.append(f'table {t} is missing')
    if 'users' in counts:
        result['active_admins'] = int(_scalar(conn, "SELECT COUNT(*) FROM users WHERE role = 'admin' AND active = 1") or 0)
        if not result['active_admins']:
            problems.append('no active admin account (python -m app add-admin <email> <password>)')
    if 'content_blocks' in counts:
        result['content_blocks'] = counts['content_blocks']
        if not counts['content_blocks']:
            problems.append('no content blocks (python -m app seed)')
    if upload_dir is not None and 'documents' in counts:
        names = _column(conn, 'SELECT stored_name FROM documents')
        missing = [n for n in names if not n or not (Path(upload_dir) / n).is_file()]
        result['missing_files'] = missing
        if missing:
            problems.append(f'{len(missing)} document file(s) missing from {upload_dir}')
    if expected_counts:
        for name, want in sorted(expected_counts.items()):
            got = counts.get(name)
            if got != want:
                problems.append(f'row count for {name}: expected {want}, found {"no table" if got is None else got}')
    return result


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def _file_list(folder: Path) -> list[dict]:
    if not folder.is_dir():
        return []
    return [{'name': p.relative_to(folder).as_posix(), 'size': p.stat().st_size}
            for p in sorted(folder.rglob('*')) if p.is_file()]


def app_version() -> str:
    """The git commit the code came from, when git can tell (else 'unknown')."""
    root = Path(__file__).resolve().parent.parent
    try:
        out = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=root, capture_output=True, text=True,
                             timeout=5)
        return out.stdout.strip() or 'unknown'
    except (OSError, subprocess.SubprocessError):
        return 'unknown'


def _private(path: Path) -> None:
    if os.name == 'posix':
        try:
            os.chmod(path, 0o700)
        except OSError:
            pass


def _new_folder(backup_dir: Path, now: datetime) -> Path:
    stamp = now.astimezone().strftime('%Y-%m-%d_%H%M%S')
    dest = backup_dir / f'wrrf-{stamp}'
    n = 2
    while dest.exists():
        dest = backup_dir / f'wrrf-{stamp}-{n}'
        n += 1
    return dest


class UnsafeDestination(ValueError):
    """The backup folder would sit where the web server can serve files from."""


def served_roots(settings) -> list[tuple[str, Path]]:
    """Folders the site serves files from, as (label, resolved path): the repository's public/ folder, the app's
    static folder (public/assets), and the media folder (DATA_DIR/media, served at /media)."""
    from .config import REPO_ROOT
    roots = [('the public folder', REPO_ROOT / 'public'), ('the static folder', REPO_ROOT / 'public' / 'assets'),
             ('the media folder', settings.media_dir)]
    return [(label, path.resolve()) for label, path in roots]


def _is_inside(path: Path, root: Path) -> bool:
    a, b = os.path.normcase(str(path)), os.path.normcase(str(root))
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:    # different drives
        return False


def check_destination(settings, dest) -> None:
    """Refuse a backup folder that resolves (after symlinks and ../) to or under a served folder: a backup holds
    every password hash and contact message and must never be reachable by URL. Raises UnsafeDestination."""
    target = Path(dest).expanduser().resolve()
    for label, root in served_roots(settings):
        if _is_inside(target, root):
            raise UnsafeDestination(f'{target} is inside {label} ({root}), which the web server can serve. '
                                    'A backup holds every password hash and message: choose a folder outside it.')


def make_backup(settings, dest: Path | None = None, keep: int | None = DEFAULT_KEEP, audit: bool = True) -> dict:
    """Copy the live database (sqlite's online backup API, consistent while the site runs), uploads and media,
    then verify the copy against the counts read in the same snapshot and write manifest.json.

    Raises UnsafeDestination (nothing written) when the folder is under public/, the static folder or the media
    folder. Returns {'path', 'verified', 'problems', 'counts', 'removed'}. Old wrrf-* folders in DATA_DIR/backups beyond
    the newest `keep` verified ones are removed, only after this backup verified and only when it went there."""
    now = _utc_now()
    in_backup_dir = dest is None
    dest = Path(dest) if dest else _new_folder(settings.backup_dir, now)
    check_destination(settings, dest)     # before anything is created or copied
    dest.mkdir(parents=True, exist_ok=True)
    _private(dest.parent if in_backup_dir else dest)
    _private(dest)
    copy_path = dest / 'wrrf.db'
    if copy_path.exists():
        copy_path.unlink()

    src = sqlite3.connect(str(settings.db_path), timeout=10, isolation_level=None)
    try:
        src.execute('BEGIN')              # one read snapshot for the counts and the copy
        source_counts = table_counts(src)
        out = sqlite3.connect(str(copy_path))
        try:
            src.backup(out)
            out.execute('PRAGMA journal_mode = DELETE')   # the copy is one self-contained file
        finally:
            out.close()
        src.execute('COMMIT')
    finally:
        src.close()
    for name in ('uploads', 'media'):
        folder = settings.data_dir / name
        if folder.is_dir():
            shutil.copytree(folder, dest / name, dirs_exist_ok=True)

    conn = open_readonly(copy_path)
    try:
        check = verify_database(conn, dest / 'uploads', expected_counts=source_counts)
    finally:
        conn.close()
    verified = not check['problems']
    manifest = {
        'format': 1,
        'created_at': _iso(now),
        'app_version': app_version(),
        'source': str(settings.db_path),
        'database': {'file': 'wrrf.db', 'size': copy_path.stat().st_size, 'sha256': sha256_file(copy_path)},
        'tables': source_counts,
        'uploads': _file_list(dest / 'uploads'),
        'media': _file_list(dest / 'media'),
        'checks': {'integrity': check['integrity'], 'active_admins': check['active_admins'],
                   'content_blocks': check['content_blocks'], 'missing_files': check['missing_files']},
        'verified': verified,
        'problems': check['problems'],
        'restore': RESTORE_STEPS,
    }
    (dest / MANIFEST).write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    if not verified:
        (dest / FAILED_NOTE).write_text('This backup FAILED its checks. Do not rely on it.\n\n'
                                        + '\n'.join(check['problems']) + '\n', encoding='utf-8')
        if in_backup_dir:
            failed = dest.with_name(dest.name + '-FAILED')
            try:
                dest.rename(failed)
                dest = failed
            except OSError:
                pass
    removed = []
    if verified and in_backup_dir and keep:
        removed = prune_backups(settings.backup_dir, keep, protect=dest)
    if audit:
        _audit(settings.db_path, 'backup' if verified else 'backup_failed',
               f'{dest.name}: ' + ('verified' if verified else '; '.join(check['problems']))[:900])
    return {'path': dest, 'verified': verified, 'problems': check['problems'], 'counts': source_counts,
            'removed': removed}


def _audit(db_path: Path, action: str, detail: str) -> None:
    try:
        from .db import now_iso
        conn = sqlite3.connect(str(db_path), timeout=10)
        try:
            conn.execute('INSERT INTO audit_log (user_id, action, detail, created_at) VALUES (NULL, ?, ?, ?)',
                         [action, detail, now_iso()])
            conn.commit()
        finally:
            conn.close()
    except sqlite3.Error:
        pass


def read_manifest(folder: Path) -> dict | None:
    try:
        data = json.loads((Path(folder) / MANIFEST).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _backup_folders(backup_dir: Path) -> list[Path]:
    if not backup_dir.is_dir():
        return []
    return sorted((p for p in backup_dir.iterdir() if p.is_dir() and p.name.startswith('wrrf-')),
                  key=lambda p: p.name, reverse=True)


def prune_backups(backup_dir: Path, keep: int, protect: Path | None = None) -> list[Path]:
    """Walk wrrf-* folders newest first; once `keep` verified ones are kept, remove the rest. Failed or
    manifest-less folders newer than that point stay, so a run of failures never deletes good copies."""
    kept_verified, removed = 0, []
    for folder in _backup_folders(backup_dir):
        if protect is not None and folder.resolve() == Path(protect).resolve():
            m = read_manifest(folder)
            kept_verified += 1 if (m and m.get('verified')) else 0
            continue
        if kept_verified < keep:
            m = read_manifest(folder)
            if m and m.get('verified'):
                kept_verified += 1
            continue
        shutil.rmtree(folder, ignore_errors=True)
        removed.append(folder)
    return removed


def verify_backup(folder: Path) -> dict:
    """Re-check a backup folder: database checksum, integrity, row counts against the manifest, every document
    file present, an active admin and content blocks. Opens the copy read-only; writes nothing."""
    folder = Path(folder)
    out = {'path': folder, 'manifest': None, 'counts': {}, 'expected': {}, 'problems': [], 'verified': False}
    db_file = folder / 'wrrf.db'
    if not db_file.is_file():
        out['problems'].append(f'no wrrf.db in {folder}')
        return out
    manifest = read_manifest(folder)
    out['manifest'] = manifest
    expected = None
    if manifest is None:
        out['problems'].append('no manifest.json: this copy was not made by `python -m app backup`, so row counts '
                               'cannot be compared')
    else:
        expected = manifest.get('tables') if isinstance(manifest.get('tables'), dict) else None
        out['expected'] = expected or {}
        want = (manifest.get('database') or {}).get('sha256')
        if want and want != sha256_file(db_file):
            out['problems'].append('wrrf.db does not match the checksum in manifest.json (changed or damaged)')
        for f in manifest.get('uploads') or []:
            p = folder / 'uploads' / str(f.get('name', ''))
            if not p.is_file():
                out['problems'].append(f"uploads/{f.get('name')} listed in the manifest is missing")
            elif f.get('size') is not None and p.stat().st_size != f.get('size'):
                out['problems'].append(f"uploads/{f.get('name')} has a different size than recorded")
    try:
        conn = open_readonly(db_file)
    except sqlite3.Error as exc:
        out['problems'].append(f'cannot open wrrf.db: {exc}')
        return out
    try:
        check = verify_database(conn, folder / 'uploads', expected_counts=expected)
    finally:
        conn.close()
    out['counts'] = check['counts']
    out['problems'].extend(p for p in check['problems'] if p not in out['problems'])
    out['verified'] = not out['problems']
    return out


def latest_backup_info(settings=None, now: datetime | None = None) -> dict | None:
    """The newest backup folder under DATA_DIR/backups, for the staff dashboard and `check`.

    Returns None when there is none, else {'path', 'created_at' (ISO, UTC), 'age_days' (float, one decimal),
    'verified' (bool), 'problems' (list of str), 'stale' (bool), 'stale_after_days' (int)}. Never raises."""
    try:
        if settings is None:
            try:
                from flask import current_app, has_app_context
                settings = current_app.config['WRRF_SETTINGS'] if has_app_context() else None
            except (ImportError, KeyError):
                settings = None
            if settings is None:
                from .config import load_settings
                settings = load_settings()
        now = now or _utc_now()
        best = None
        for folder in _backup_folders(Path(settings.backup_dir)):
            m = read_manifest(folder)
            created = _parse_iso(m.get('created_at')) if m else None
            if created is None:
                try:
                    created = datetime.fromtimestamp(folder.stat().st_mtime, timezone.utc)
                except OSError:
                    continue
            if best is None or created > best[0]:
                best = (created, folder, m)
        if best is None:
            return None
        created, folder, m = best
        if m is None:
            problems = ['no manifest.json (made before verified backups, or by hand)']
            verified = False
        else:
            problems = [str(p) for p in (m.get('problems') or [])]
            verified = bool(m.get('verified')) and not problems
        age = max(0.0, (now - created).total_seconds() / 86400)
        limit = stale_days()
        return {'path': str(folder), 'created_at': _iso(created), 'age_days': round(age, 1), 'verified': verified,
                'problems': problems, 'stale': age > limit, 'stale_after_days': limit}
    except Exception:  # the dashboard must never break over a backup folder
        return None
