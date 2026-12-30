"""The operations docs describe the mailing-list setup and the requirements files as the code really has them."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _text(name: str) -> str:
    return (ROOT / name).read_text(encoding='utf-8')


def test_deployment_has_a_mailing_lists_section_that_matches_the_code():
    from app import groups
    text = _text('DEPLOYMENT.md')
    assert re.search(r'^## Mailing Lists$', text, re.M)
    section = text.split('## Mailing Lists', 1)[1].split('\n## ', 1)[0]
    for needle in (groups.ENV_KEY_FILE, groups.ENV_ADMIN, 'requirements-optional.txt', 'maillists_api_enabled',
                   'Admin SDK API', 'Domain-wide delegation',
                   'FakeProvider', 'Double opt-in', 'members.insert', *groups.SCOPES):
        assert needle in section, needle
    assert 'not live' in section and 'proposal' in section


def test_google_variables_are_in_env_example_commented_with_placeholders_only():
    from app import groups
    lines = _text('.env.example').splitlines()
    for name in (groups.ENV_KEY_FILE, groups.ENV_ADMIN):
        hits = [ln for ln in lines if name in ln and '=' in ln]
        assert hits and all(ln.startswith('#') for ln in hits), name
    assert not re.search(r'^[^#\n]*GOOGLE_GROUPS', _text('.env.example'), re.M)
    assert 'BEGIN PRIVATE KEY' not in _text('.env.example')


def test_readme_lists_segno_and_the_optional_requirements():
    text = _text('README.md')
    runtime = _text('requirements.txt')
    assert 'segno==' in runtime and 'segno' in text
    assert 'requirements-optional.txt' in text and 'DEPLOYMENT.md#mailing-lists' in text


def test_optional_requirements_are_not_pulled_in_by_the_runtime_file():
    assert 'google-auth' not in _text('requirements.txt')
    assert 'google-auth==' in _text('requirements-optional.txt')


def test_gitignore_has_no_node_block_left():
    text = _text('.gitignore')
    assert 'node_modules' not in text and 'npm-debug' not in text and 'Previous Node app' not in text


def test_docs_name_no_staff_account_or_temporary_password():
    for name in ('README.md', 'DEPLOYMENT.md', 'SECURITY.md', '.env.example'):
        text = _text(name)
        assert not re.search(r'(?i)temporary password\s*[:=]\s*\S', text), name
