"""Static checks on the templates the cms agent owns (staff, auth, errors, custom page)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

TEMPLATES = Path(__file__).resolve().parent.parent / 'app' / 'templates'
OWNED = sorted([*TEMPLATES.glob('admin/*.html'), *TEMPLATES.glob('auth/*.html'), *TEMPLATES.glob('errors/*.html'),
                TEMPLATES / 'pages' / 'custom-page.html'])
IDS = [str(p.relative_to(TEMPLATES)) for p in OWNED]


def _src(p: Path) -> str:
    return p.read_text(encoding='utf-8')


def _no_comments(s: str) -> str:
    return re.sub(r'\{#.*?#\}', '', s, flags=re.S)


def test_owned_templates_exist():
    names = set(IDS)
    for need in ('admin/dashboard.html', 'admin/content.html', 'admin/events.html', 'admin/event-form.html', 'admin/people.html',
                 'admin/person-form.html', 'admin/documents.html', 'admin/gallery.html', 'admin/sponsors.html',
                 'admin/pages.html', 'admin/page-form.html', 'admin/messages.html', 'admin/users.html', 'admin/activity.html',
                 'auth/login.html', 'auth/account.html', 'pages/custom-page.html', 'errors/error.html',
                 *(f'errors/{c}.html' for c in (400, 403, 404, 405, 413, 429, 500))):
        assert need.replace('/', '\\') in names or need in names, need


@pytest.mark.parametrize('path', OWNED, ids=IDS)
def test_no_inline_script_handlers_or_styles(path):
    s = _no_comments(_src(path))
    assert not re.search(r'\son[a-z]+\s*=', s, re.I), 'inline event handler'
    assert '<script' not in s.lower(), 'inline script'
    assert 'javascript:' not in s.lower()
    assert not re.search(r'\sstyle\s*=', s, re.I), 'inline style attribute'
    assert 'letter-spacing' not in s


@pytest.mark.parametrize('path', OWNED, ids=IDS)
def test_never_marks_data_safe(path):
    s = _no_comments(_src(path))
    assert '|safe' not in s.replace(' ', '') and 'Markup(' not in s, 'use |rich for staff HTML, never |safe'
    assert 'autoescape false' not in s


@pytest.mark.parametrize('path', OWNED, ids=IDS)
def test_every_post_form_carries_csrf(path):
    s = _no_comments(_src(path))
    for m in re.finditer(r'<form\b[^>]*method="post"[^>]*>(.*?)</form>', s, re.S | re.I):
        body = m.group(1)
        assert 'csrf()' in body or 'csrf_token()' in body, m.group(0)[:120]


@pytest.mark.parametrize('path', OWNED, ids=IDS)
def test_no_em_or_en_dashes_in_copy(path):
    assert '–' not in _src(path) and '—' not in _src(path)


@pytest.mark.parametrize('path', [p for p in OWNED if 'admin' in p.parts], ids=[i for i in IDS if i.startswith('admin')])
def test_destructive_buttons_confirm(path):
    s = _no_comments(_src(path))
    for m in re.finditer(r'<(form|button)\b[^>]*>', s):
        tag = m.group(0)
        if '/delete' in tag or 'value="remove:' in tag or 'value="reset:' in tag:
            assert 'data-confirm=' in tag, tag[:160]
    assert 'btn--danger' not in s or 'data-confirm' in s
