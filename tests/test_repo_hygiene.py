"""Repository hygiene: nothing secret, no database, backup or export can be committed.

Runs with the suite and from the pre-commit hook (.githooks/pre-commit; enable it once with
`git config core.hooksPath .githooks`). It checks every file git would commit: tracked files plus untracked files
that .gitignore does not exclude. Skips cleanly where git is not installed or this is not a git checkout.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MAX_SCAN_BYTES = 2 * 1024 * 1024


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, timeout=60, check=check)


def _git_ready() -> bool:
    if shutil.which('git') is None:
        return False
    try:
        return _git('rev-parse', '--is-inside-work-tree', check=False).stdout.strip() == b'true'
    except (OSError, subprocess.SubprocessError):
        return False


pytestmark = pytest.mark.skipif(not _git_ready(), reason='git is not available or this is not a git checkout')


def committable_files() -> list[str]:
    """Tracked files that still exist plus untracked files that are not ignored (what `git add -A` would take)."""
    out = []
    for args in (('ls-files', '-z', '--cached'), ('ls-files', '-z', '--others', '--exclude-standard')):
        for raw in _git(*args).stdout.split(b'\0'):
            name = raw.decode('utf-8', 'replace')
            if name and name not in out and (ROOT / name).is_file():
                out.append(name)
    return out


# path rules: (why, pattern on the repo-relative path with forward slashes)
FORBIDDEN_PATHS = [
    ('environment file with secrets', re.compile(r'(^|/)\.env(\.(?!example$)[^/]*)?$|(^|/)[^/]+\.env$')),
    ('database file', re.compile(r'\.(db|db-wal|db-shm|db-journal|sqlite3?|sqlite-wal|sqlite-shm)$', re.I)),
    ('runtime data folder', re.compile(r'^data/')),
    ('backup', re.compile(r'(^|/)backups?/|\.(bak|backup|dump)$', re.I)),
    ('spreadsheet export', re.compile(r'(^|/)exports/|\.(csv|tsv|xlsx)$', re.I)),
    ('key or certificate', re.compile(r'\.(pem|key|p12|pfx|jks|keystore|crt)$|(^|/)id_(rsa|ed25519)', re.I)),
    ('cloud credentials', re.compile(r'(service[-_]?account|client_secret|credentials)[^/]*\.json$', re.I)),
]

# content rules: (why, pattern). Written so that this file does not match itself.
SECRET_SIGNATURES = [
    ('private key block', re.compile(r'-----BEGIN [A-Z ]{0,20}PRIVATE KEY-----')),
    ('Google service account key', re.compile(r'"type"\s*:\s*"service_account"')),
    ('Google API key', re.compile(r'AIza[0-9A-Za-z_\-]{35}')),
    ('Google OAuth client secret', re.compile(r'GOCSPX-[0-9A-Za-z_\-]{20,}')),
    ('AWS access key', re.compile(r'\bAKIA[0-9A-Z]{16}\b')),
    ('GitHub token', re.compile(r'\bgh[pousr]_[A-Za-z0-9]{36,}\b')),
    ('Slack token', re.compile(r'\bxox[abposr]-[A-Za-z0-9-]{10,}')),
    ('payment live key', re.compile(r'\b[sr]k_live_[0-9A-Za-z]{16,}')),
    ('password hash', re.compile(r'\$2[aby]\$\d\d\$[./A-Za-z0-9]{53}')),
]
# assignments of real values in settings-style files (.env.example must keep these blank)
ASSIGNED_SECRET = re.compile(r'(?m)^[ \t]*(?:export[ \t]+)?(SESSION_SECRET|SMTP_PASS|ADMIN_PASSWORD|GOOGLE_[A-Z_]*KEY|'
                             r'[A-Z_]*API_KEY|[A-Z_]*TOKEN)[ \t]*=[ \t]*[^\s#]+')
SETTINGS_FILE = re.compile(r'(^|/)\.env[^/]*$|\.(ini|cfg|conf|toml|ya?ml)$', re.I)


def test_nothing_forbidden_would_be_committed():
    bad = []
    for name in committable_files():
        for why, rule in FORBIDDEN_PATHS:
            if rule.search(name):
                bad.append(f'{name} ({why})')
    assert not bad, 'These files must not be committed (add them to .gitignore or move them out):\n' + '\n'.join(bad)


def test_no_secrets_in_committable_files():
    bad = []
    for name in committable_files():
        path = ROOT / name
        try:
            if path.stat().st_size > MAX_SCAN_BYTES:
                continue
            data = path.read_bytes()
        except OSError:
            continue
        if b'\0' in data[:8192]:
            continue  # binary (images, fonts)
        text = data.decode('utf-8', 'replace')
        for why, rule in SECRET_SIGNATURES:
            if rule.search(text):
                bad.append(f'{name}: {why}')
        if SETTINGS_FILE.search(name):
            for m in ASSIGNED_SECRET.finditer(text):
                bad.append(f'{name}: a value is assigned to {m.group(1)}')
    assert not bad, 'Possible secrets in files git would commit:\n' + '\n'.join(bad)


IGNORED = [
    '.env', '.env.local', '.env.production', 'deploy/prod.env', 'data/wrrf.db', 'data/backups/wrrf-x/wrrf.db',
    'app/wrrf.db', 'scratch/copy.sqlite', 'old/site.sqlite3', 'wrrf.db-wal', 'backups/wrrf-2026/wrrf.db',
    'backup/wrrf.db', 'exports/messages.csv', 'messages.csv', 'people.xlsx', 'site.bak', 'cert.p12', 'server.key',
    'tls/cert.pem', 'wrrf-service-account.json', 'keys/service_account_123.json', 'client_secret_42.json',
    'credentials.json',
]
NOT_IGNORED = ['.env.example', 'README.md', 'DEPLOYMENT.md', 'SECURITY.md', 'app/__init__.py', 'app/data/history.py',
               'app/data/calgames_archive.json', 'public/assets/img/og/og-wrrf.png', 'ops/costs.yml',
               '.githooks/pre-commit', 'tests/test_repo_hygiene.py', 'requirements.txt']


@pytest.mark.parametrize('path', IGNORED)
def test_gitignore_covers(path):
    assert _git('check-ignore', '-q', '--no-index', path, check=False).returncode == 0, f'{path} is not ignored'


@pytest.mark.parametrize('path', NOT_IGNORED)
def test_gitignore_keeps(path):
    assert _git('check-ignore', '-q', '--no-index', path, check=False).returncode == 1, f'{path} is ignored'


def test_pre_commit_hook_runs_this_test():
    hook = ROOT / '.githooks' / 'pre-commit'
    assert hook.is_file()
    text = hook.read_text(encoding='utf-8')
    assert text.startswith('#!/bin/sh') and 'tests/test_repo_hygiene.py' in text
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    assert 'git config core.hooksPath .githooks' in readme


def test_private_repository_notice_and_no_open_license():
    """The repository is private: README carries the rights line and no open-source license file exists."""
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    assert 'All rights reserved, Western Region Robotics Forum' in readme
    for name in ('LICENSE', 'LICENSE.md', 'LICENSE.txt', 'COPYING', 'LICENSE-CONTENT.md'):
        assert not (ROOT / name).exists(), f'{name}: the repository is private; do not add an open license'
