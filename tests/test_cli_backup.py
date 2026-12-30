"""Verified backups: manifest, integrity, row counts, --keep, verify-backup, latest_backup_info and check."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from conftest import base_env


@pytest.fixture
def seeded(data_dir, monkeypatch):
    from app.cli import main
    for k, v in base_env(data_dir).items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv('BACKUP_STALE_DAYS', raising=False)
    assert main(['seed']) == 0
    (data_dir / 'uploads').mkdir(exist_ok=True)
    (data_dir / 'uploads' / 'doc-1.pdf').write_bytes(b'%PDF-1.4 test')
    conn = sqlite3.connect(str(data_dir / 'wrrf.db'))
    conn.execute("INSERT INTO documents (title, stored_name, original_name, visibility, uploaded_at) "
                 "VALUES ('Rules', 'doc-1.pdf', 'rules.pdf', 'public', '2026-11-01T00:00:00.000Z')")
    conn.commit()
    conn.close()
    return data_dir


def _settings():
    from app.config import load_settings
    return load_settings()


def _folders(data_dir: Path) -> list[Path]:
    return sorted(p for p in (data_dir / 'backups').iterdir() if p.is_dir())


def test_backup_writes_verified_manifest(seeded, capsys):
    from app.cli import main
    assert main(['backup']) == 0
    out = capsys.readouterr().out
    assert 'written and verified' in out
    [folder] = _folders(seeded)
    assert folder.name.startswith('wrrf-')
    m = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
    assert m['verified'] is True and m['problems'] == []
    assert m['tables']['users'] == 1 and m['tables']['documents'] == 1 and m['tables']['content_blocks'] > 100
    assert m['database']['file'] == 'wrrf.db' and len(m['database']['sha256']) == 64
    assert m['uploads'] == [{'name': 'doc-1.pdf', 'size': 13}]
    assert m['checks']['integrity'] == 'ok' and m['checks']['active_admins'] == 1
    assert any('wrrf.db-wal' in step for step in m['restore'])
    assert not (folder / 'wrrf.db-wal').exists()   # the copy is one self-contained file
    conn = sqlite3.connect(str(seeded / 'wrrf.db'))
    actions = [r[0] for r in conn.execute('SELECT action FROM audit_log')]
    conn.close()
    assert 'backup' in actions


def test_backup_positional_and_dest_option_still_work(seeded):
    from app.cli import main
    assert main(['backup', str(seeded / 'bk1')]) == 0
    assert main(['backup', '--dest', str(seeded / 'bk2')]) == 0
    for name in ('bk1', 'bk2'):
        assert (seeded / name / 'wrrf.db').is_file() and (seeded / name / 'manifest.json').is_file()


def test_keep_prunes_oldest_verified(seeded):
    from app.cli import main
    backups = seeded / 'backups'
    backups.mkdir()
    for stamp in ('2026-01-01_000000', '2026-02-01_000000', '2026-03-01_000000'):
        old = backups / f'wrrf-{stamp}'
        old.mkdir()
        (old / 'manifest.json').write_text(json.dumps({'verified': True, 'created_at': stamp[:10] + 'T00:00:00Z'}))
    legacy = backups / 'wrrf-2025-12-01_000000'   # no manifest: made before verified backups
    legacy.mkdir()
    assert main(['backup', '--keep', '2']) == 0
    names = [p.name for p in _folders(seeded)]
    assert len(names) == 2 and 'wrrf-2026-03-01_000000' in names
    assert 'wrrf-2025-12-01_000000' not in names
    assert main(['backup', '--keep', '0']) == 2


def test_failed_backup_is_marked_and_prunes_nothing(seeded, monkeypatch, capsys):
    from app import verify
    from app.cli import main
    real = verify.verify_database

    def broken(conn, upload_dir=None, expected_counts=None):
        result = real(conn, upload_dir, expected_counts)
        result['problems'].append('row count for users: expected 1, found 0')
        return result
    monkeypatch.setattr(verify, 'verify_database', broken)
    old = seeded / 'backups' / 'wrrf-2020-01-01_000000'
    old.mkdir(parents=True)
    assert main(['backup', '--keep', '1']) == 1
    assert 'FAILED' in capsys.readouterr().err
    names = [p.name for p in _folders(seeded)]
    assert 'wrrf-2020-01-01_000000' in names
    failed = [p for p in _folders(seeded) if p.name.endswith('-FAILED')]
    assert failed and (failed[0] / 'FAILED.txt').is_file()
    assert json.loads((failed[0] / 'manifest.json').read_text())['verified'] is False


def test_verify_backup_passes_then_catches_damage(seeded, capsys):
    from app.cli import main
    assert main(['backup', str(seeded / 'bk')]) == 0
    capsys.readouterr()
    assert main(['verify-backup', str(seeded / 'bk')]) == 0
    out = capsys.readouterr().out
    assert 'verified OK' in out and 'content_blocks' in out
    (seeded / 'bk' / 'uploads' / 'doc-1.pdf').unlink()
    assert main(['verify-backup', str(seeded / 'bk')]) == 1
    out = capsys.readouterr().out
    assert 'missing' in out and 'FAILED' in out
    with open(seeded / 'bk' / 'wrrf.db', 'ab') as fh:
        fh.write(b'\0' * 16)
    assert main(['verify-backup', str(seeded / 'bk')]) == 1
    assert 'checksum' in capsys.readouterr().out
    assert main(['verify-backup', str(seeded / 'nowhere')]) == 2


def test_verify_backup_without_manifest_is_not_verified(seeded, capsys):
    from app.cli import main
    folder = seeded / 'handmade'
    folder.mkdir()
    src = sqlite3.connect(str(seeded / 'wrrf.db'))
    out = sqlite3.connect(str(folder / 'wrrf.db'))
    src.backup(out)
    out.close()
    src.close()
    assert main(['verify-backup', str(folder)]) == 1
    assert 'no manifest.json' in capsys.readouterr().out


def test_verify_database_lists_problems(tmp_path):
    from app.verify import verify_database
    conn = sqlite3.connect(':memory:')
    conn.execute("CREATE TABLE users (id INTEGER, role TEXT, active INTEGER)")
    conn.execute("CREATE TABLE documents (stored_name TEXT)")
    conn.execute("INSERT INTO documents VALUES ('gone.pdf')")
    result = verify_database(conn, tmp_path, expected_counts={'users': 3})
    text = ' '.join(result['problems'])
    assert result['integrity'] == 'ok'
    assert 'content_blocks is missing' in text and 'no active admin' in text
    assert '1 document file(s) missing' in text and 'row count for users: expected 3, found 0' in text


def test_latest_backup_info_shape_and_staleness(seeded, monkeypatch):
    from app.cli import main
    from app.verify import latest_backup_info
    assert latest_backup_info(_settings()) is None
    assert main(['backup']) == 0
    info = latest_backup_info(_settings())
    assert set(info) >= {'path', 'created_at', 'age_days', 'verified', 'problems'}
    assert info['verified'] is True and info['problems'] == [] and info['age_days'] < 1 and info['stale'] is False
    later = datetime.now(timezone.utc) + timedelta(days=36)
    assert latest_backup_info(_settings(), now=later)['stale'] is True
    monkeypatch.setenv('BACKUP_STALE_DAYS', '60')
    assert latest_backup_info(_settings(), now=later)['stale'] is False


def test_latest_backup_info_in_request_context_and_bad_folder(app):
    from app.verify import latest_backup_info
    settings = app.config['WRRF_SETTINGS']
    folder = settings.backup_dir / 'wrrf-2026-01-01_000000'
    folder.mkdir(parents=True)
    (folder / 'manifest.json').write_text('{not json')
    with app.test_request_context('/staff'):
        info = latest_backup_info()
    assert info['verified'] is False and info['problems']


def test_check_reports_backup_age(seeded, capsys):
    from app.cli import main
    assert main(['check']) == 0
    assert 'backup      : none yet' in capsys.readouterr().out
    assert main(['backup']) == 0
    capsys.readouterr()
    assert main(['check']) == 0
    out = capsys.readouterr().out
    assert 'integrity   : ok' in out and 'days old, verified' in out
