"""README.md, DEPLOYMENT.md and SECURITY.md stay true to the code: every command they show exists, nothing tells a
volunteer to run Node, and the copy follows the WRRF brand rules."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ['README.md', 'DEPLOYMENT.md', 'SECURITY.md']


def _subcommands() -> set[str]:
    from app.cli import main
    import argparse
    seen = set()
    real = argparse.ArgumentParser.parse_args

    def capture(self, args=None, namespace=None):
        for action in self._actions:
            if isinstance(action, argparse._SubParsersAction):
                seen.update(action.choices)
        raise SystemExit(0)
    argparse.ArgumentParser.parse_args = capture
    try:
        with pytest.raises(SystemExit):
            main(['--help'])
    finally:
        argparse.ArgumentParser.parse_args = real
    return seen


@pytest.mark.parametrize('name', DOCS)
def test_every_documented_command_exists(name):
    text = (ROOT / name).read_text(encoding='utf-8')
    commands = set(re.findall(r'python -m app ([a-z][a-z-]+)', text))
    commands |= set(re.findall(r'^\| `([a-z][a-z-]+)[ `]', text, re.M)) if name == 'README.md' else set()
    known = _subcommands()
    assert {'backup', 'verify-backup', 'smoke', 'mail-test', 'retention', 'check-links', 'card'} <= known
    assert commands <= known, sorted(commands - known)


@pytest.mark.parametrize('name', DOCS)
def test_docs_follow_brand_and_stack_rules(name):
    text = (ROOT / name).read_text(encoding='utf-8')
    assert '–' not in text and '—' not in text, 'no en or em dashes'
    assert not re.search(r'\bnpm (install|start|run)\b|node server\.js', text), 'the site is Python; no Node steps'
    assert 'Empowering Robotics' not in text, 'the tagline is a proposal kept only in its content block'
    assert 'All rights reserved, Western Region Robotics Forum' in text


def test_readme_covers_what_a_new_maintainer_needs():
    text = (ROOT / 'README.md').read_text(encoding='utf-8')
    for phrase in ('python -m venv .venv', 'pip install -r requirements.txt', 'copy .env.example .env',
                   'python -m app seed', 'python -m app run', 'http://localhost:3000', 'Staff > Staff Accounts',
                   'ADMIN_EMAIL', 'Hidden-Until-Ready', 'feature_on(', 'Readers get no cookie', 'pytest',
                   'Content Editing Model', 'Project Layout'):
        assert phrase in text, phrase


def test_deployment_covers_the_runbook():
    text = ' '.join((ROOT / 'DEPLOYMENT.md').read_text(encoding='utf-8').split())
    for phrase in ('wrrf.db-wal', 'TRUSTED_PROXIES', 'MAX_UPLOAD_MB + 1', 'September 1 to October 25', '/healthz',
                   'uptime monitor', 'newest 12', 'two officers', 'June', '35 days', 'Rollback', 'Launch Checklist',
                   'Symptoms and Fixes', 'Host Notes', '--apply', 'quarterly'):
        assert phrase.lower() in text.lower(), phrase


def test_referenced_files_exist():
    for rel in ('DEPLOYMENT.md', 'SECURITY.md', 'ops/costs.yml', '.githooks/pre-commit', '.env.example',
                'requirements.txt', 'requirements-dev.txt', 'wsgi.py', 'app/features.py',
                'app/templates/partials/preview-notice.html'):
        assert (ROOT / rel).is_file(), rel


def test_cost_ledger_is_an_empty_documented_template():
    text = (ROOT / 'ops' / 'costs.yml').read_text(encoding='utf-8')
    for field in ('name', 'vendor', 'amount_usd', 'period', 'source_url', 'verified_on', 'volatile', 'note'):
        assert re.search(rf'^#\s+{field}\b', text, re.M), field
    assert re.search(r'^costs: \[\]$', text, re.M)
    assert not re.search(r'\$\s?\d|\b\d+\.\d\d\b', text), 'no prices: add only what WRRF actually pays'


def test_dev_only_packages_are_pinned_with_a_reason():
    dev = (ROOT / 'requirements-dev.txt').read_text(encoding='utf-8')
    runtime = (ROOT / 'requirements.txt').read_text(encoding='utf-8')
    for pkg in ('fonttools', 'Brotli'):
        line = next(ln for ln in dev.splitlines() if ln.lower().startswith(pkg.lower() + '=='))
        assert '#' in line
        assert pkg.lower() not in runtime.lower()
