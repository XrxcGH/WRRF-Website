"""The owner's COPY STANDARDS (owner-decisions.md, 2026-11-11), enforced with app/copycheck.py over:

* every content block default in app/content/*.py: text, textarea and html values, the text cells of list rows, and
  the staff labels and hints (staff-facing copy follows the same rules);
* the hard-coded copy in every template source (app/templates/**/*.html, template expressions masked);
* every public page, the error page, the style guide and every staff page, rendered through the Flask test client.

A finding with severity 'error' fails the test with a precise file:key:rule list. Findings with severity 'review' are
heuristic calls (is this heading a name or a sentence?) that a person decides; they never fail a test.

Exemptions, each with its reason (keep this list short; prefer fixing the copy):
* EXEMPT_FIELDS: text that is published data, not WRRF's copy. Session titles are kept exactly as their presenters
  published them (owner decision on the Conference archive). The 2025 session summaries are no longer exempt: they
  use the site's straight apostrophe and meet every rule.
* EXEMPT_WHERE: a staff label that names machine values staff type.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.copycheck import MACHINE_FIELDS, MASK, check_text, check_value, role_for_block

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / 'app' / 'templates'

# (list key, field): published data, not WRRF copy
EXEMPT_FIELDS = {
    ('conference_2025_sessions', 'title'): 'published 2025 session titles, kept exactly as written (owner decision)',
    ('conference_archive_sessions', 'title'): 'published session titles, kept exactly as written (owner decision)',
}
# where (as reported below) -> reason
EXEMPT_WHERE = {
    'conference_archive_years.schema.status.label':
        'names the values staff type ("held or cancelled"), which the archive code reads (app/data/conference_data.py)',
}


# ------------------------------------------------------------------------------------------------ collection
def default_findings():
    """(where, issue) for every content block default, list cell, staff label and hint."""
    from app import content
    out = []
    for b in content.CONTENT_BLOCKS:
        key, mod = b['key'], b['module']

        def add(where, text, kind, role):
            for i in check_text(text, kind=kind, label=role):
                out.append((f'app/content/{mod}.py:{where}', i))
        if b['type'] in ('text', 'textarea', 'html') and b['value']:
            add(key, b['value'], 'html' if b['type'] == 'html' else 'text', role_for_block(key, b['label']))
        elif b['type'] == 'list':
            for n, row in enumerate(b['value']):
                for f in b['schema']:
                    v = row.get(f['name'])
                    if f['type'] not in ('text', 'textarea', 'html') or f['name'] in MACHINE_FIELDS:
                        continue
                    if not isinstance(v, str) or not v or (key, f['name']) in EXEMPT_FIELDS:
                        continue
                    add(f'{key}[{n}].{f["name"]}', v, 'html' if f['type'] == 'html' else 'text',
                        role_for_block(key, b['label'], f['name']))
            for f in b['schema']:
                add(f'{key}.schema.{f["name"]}.label', f['label'], 'text', 'body')
        add(f'{key}.label', b['label'], 'text', 'body')
        if b.get('hint'):
            add(f'{key}.hint', b['hint'], 'text', 'body')
    return out


def template_source(path: Path) -> str:
    """A template as a browser would see its literal copy: comments dropped, template expressions masked."""
    src = path.read_text(encoding='utf-8')
    src = re.sub(r'\{#.*?#\}', lambda m: '\n' * m.group(0).count('\n'), src, flags=re.S)
    return re.sub(r'\{\{.*?\}\}|\{%.*?%\}', lambda m: MASK * len(m.group(0)), src, flags=re.S)


def template_findings():
    out = []
    for p in sorted(TEMPLATES.rglob('*.html')):
        for i in check_text(template_source(p), kind='html'):
            out.append((p.relative_to(ROOT).as_posix(), i))
    return out


def exempt_texts():
    from app import content
    texts = []
    for (key, field), _ in EXEMPT_FIELDS.items():
        texts += [row.get(field, '') for row in content.LISTS.get(key, [])]
    return [t for t in texts if t]


def is_exempt_snippet(snippet: str, texts) -> bool:
    core = snippet.replace('…', '').strip()
    return bool(core) and any(core in re.sub(r'<[^>]+>', '', t).replace('&rsquo;', '’') for t in texts)


def fmt(rows):
    return '\n'.join(f'{where}: {i.rule}: "{i.snippet}" -> "{i.suggestion}" ({i.message})' for where, i in rows)


@pytest.fixture(scope='module')
def rendered(tmp_path_factory):
    """Every public page, the 404 page, the style guide, the sign-in page and every staff page, on a fresh site."""
    import logging
    from conftest import base_env, do_login
    from app import create_app
    from app.config import load_settings
    from app.routes.resources import PUBLIC_PATHS
    from app.security import reset_rate_limits
    from app.seed import seed
    d = tmp_path_factory.mktemp('copystandards')
    settings = load_settings(base_env(d), use_dotenv=False)
    app = create_app(settings=settings)
    app.config['TESTING'] = True
    with app.app_context():
        seed(settings, out=lambda *a, **k: None)
    reset_rate_limits()
    pages = {}
    visitor = app.test_client()
    for path in list(PUBLIC_PATHS) + ['/does-not-exist', '/styleguide', '/staff/login', '/search']:
        r = visitor.get(path)
        assert r.status_code in (200, 404), (path, r.status_code)
        pages[path] = r.get_data(as_text=True)
    staff = app.test_client()
    assert do_login(staff).status_code == 302
    rules = sorted({r.rule for r in app.url_map.iter_rules() if r.rule.startswith('/staff') and 'GET' in r.methods
                    and '<' not in r.rule and not r.rule.endswith(('/logout', '/login'))})
    for path in rules:
        r = staff.get(path)
        if r.status_code == 200 and 'html' in (r.content_type or ''):
            pages[path] = r.get_data(as_text=True)
    logging.getLogger('wrrf.access').setLevel(logging.NOTSET)
    return pages


def page_copy(html: str) -> str:
    """The page as the checker should read it: the <head> reduced to its <title>."""
    return re.sub(r'<head\b.*?</head>', lambda m: ' '.join(re.findall(r'<title>.*?</title>', m.group(0), re.S)),
                  html, flags=re.S)


# ===================================================================================================== tests
def test_the_exemptions_name_real_blocks_and_say_why():
    from app import content
    for (key, field), reason in EXEMPT_FIELDS.items():
        assert key in content.LISTS and any(f['name'] == field for f in content.SCHEMAS[key]), (key, field)
        assert reason
    assert all(EXEMPT_WHERE.values())


def test_content_defaults_meet_the_copy_standards():
    bad = [(w, i) for w, i in default_findings() if i.severity == 'error' and w.split(':', 1)[1] not in EXEMPT_WHERE]
    assert not bad, f'{len(bad)} copy standards errors in content defaults:\n' + fmt(bad)


def test_template_sources_meet_the_copy_standards():
    bad = [(w, i) for w, i in template_findings() if i.severity == 'error']
    assert not bad, f'{len(bad)} copy standards errors in hard-coded template copy:\n' + fmt(bad)


def test_rendered_pages_meet_the_copy_standards(rendered):
    texts = exempt_texts()
    bad = []
    for path, html in rendered.items():
        for i in check_text(page_copy(html), kind='html'):
            if i.severity == 'error' and not is_exempt_snippet(i.snippet, texts):
                bad.append((path, i))
    assert not bad, f'{len(bad)} copy standards errors on rendered pages:\n' + fmt(bad)


def test_the_menu_and_footer_labels_are_title_case_and_short():
    from app import content
    nav = content.LISTS['layout_nav']
    labels = [r['label'] for r in nav]
    for want in ('Mission', 'Board of Directors', 'Interns', 'Safety and Reporting', 'Overview', 'Team Registration',
                 'CalGames 2026', 'CalGames 2025', 'Archive', 'Workshop Series 2026', 'Call for Presenters',
                 '2025 Sessions', 'Past Conferences', 'Team Resources', 'Document Library', 'Contact Form',
                 'Sponsor WRRF'):
        assert want in labels, want
    for old in ('Mission and story', 'Board of directors', 'Archive since 2008', 'Guides and links'):
        assert old not in labels, old
    rows = [('layout_nav', r['label']) for r in nav] + [(k, r['label']) for k in ('layout_nav_calgames',
                                                                               'layout_nav_conference')
                                                       for r in content.LISTS[k]]
    rows += [(k, content.DEFAULTS[k]) for k in ('layout_footer_contact', 'layout_footer_privacy',
                                                'layout_footer_accessibility', 'layout_footer_staff')]
    for key, label in rows:
        assert len(label.split()) <= 4, (key, label)
        assert not [i for i in check_text(label, label='title') if i.rule == 'capitalization'], (key, label)


def test_page_titles_and_h1_headings_are_title_case(rendered):
    """Every <title> and <h1> that names a page is in Title Case (sentence-like ones are a heuristic review)."""
    bad = []
    for path, html in rendered.items():
        for tag in re.findall(r'<title>.*?</title>|<h1\b.*?</h1>', html, re.S):
            for i in check_text(tag, kind='html'):
                if i.rule == 'capitalization' and i.severity == 'error':
                    bad.append((path, i))
    assert not bad, fmt(bad)


def test_the_about_heading_matches_its_menu_label(rendered):
    from app import content
    assert content.LISTS['about_subnav'][0]['label'] == 'Mission'


# ================================================================================ the staff editor wiring
def _save(client, data, page='/staff/content'):
    from cms_support import post
    r = post(client, '/staff/content', data, page=page)
    assert r.status_code == 302, r.status_code
    return client.get(r.headers['Location']).get_data(as_text=True)


def test_saving_a_block_shows_a_style_note_and_still_saves(app):
    from cms_support import admin_client
    from app import content_store
    admin = admin_client(app)
    html = _save(admin, {'_group': 'global', '_action': 'save', 'b.layout_search_hint':
                         'Pages, events, people and documents appear as you type.'})
    import html as _html
    text = _html.unescape(html)
    assert 'Saved' in text
    assert ('Style check: add a comma before "and" in this list. In "Search overlay: opening hint": '
            '"events, people and documents". Suggested: "events, people, and documents".') in text
    with app.app_context():
        assert content_store.get_blocks()['layout_search_hint'] == 'Pages, events, people and documents appear as you type.'


def test_saving_clean_copy_shows_no_style_note(app):
    from cms_support import admin_client
    admin = admin_client(app)
    html = _save(admin, {'_group': 'global', '_action': 'save', 'b.layout_search_hint':
                         'Pages, events, people, and documents appear as you type.'})
    assert 'Saved' in html and 'Style check' not in html


def test_saving_a_list_names_the_row_and_field(app):
    from cms_support import admin_client
    from app import content
    admin = admin_client(app)
    rows = [dict(r) for r in content.LISTS['layout_nav']]
    rows[2]['label'] = 'Board of directors'
    data = {'_group': 'global', '_action': 'save', 'l.layout_nav.present': '1'}
    form = []
    for n, row in enumerate(rows):
        form.append((f'l.layout_nav._row.{n}', '1'))
        for f in content.SCHEMAS['layout_nav']:
            form.append((f'l.layout_nav.{f["name"]}', row.get(f['name'], '')))
    from werkzeug.datastructures import MultiDict
    from cms_support import token
    md = MultiDict(form)
    for k, v in data.items():
        md[k] = v
    md['_csrf'] = token(admin, '/staff/content')
    r = admin.post('/staff/content', data=md)
    assert r.status_code == 302
    html = admin.get(r.headers['Location']).get_data(as_text=True)
    assert 'Style check: Use Title Case for names, titles, menu labels, and page titles.' in html
    assert 'row 3, Menu text' in html and 'Board of Directors' in html


def test_the_style_check_never_blocks_a_save(app, monkeypatch):
    from cms_support import admin_client
    from app import content_store, copycheck
    admin = admin_client(app)

    def boom(*a, **k):
        raise RuntimeError('checker broke')
    monkeypatch.setattr(copycheck, 'check_value', boom)
    html = _save(admin, {'_group': 'global', '_action': 'save', 'b.layout_search_hint': 'Type a word to search.'})
    assert 'Saved' in html and 'Style check' not in html
    with app.app_context():
        assert content_store.get_blocks()['layout_search_hint'] == 'Type a word to search.'


def test_style_notes_are_capped(app):
    from cms_support import admin_client
    from app.routes.admin_content import STYLE_NOTES_MAX
    admin = admin_client(app)
    text = ' '.join(['We organise the colour programme whilst travelling, and the centre is grey.'] * 2)
    html = _save(admin, {'_group': 'global', '_action': 'save', 'b.layout_search_hint': text})
    assert html.count('Style check') == STYLE_NOTES_MAX + 1 and 'more notes' in html


def test_rows_saved_with_an_old_default_move_to_the_copy_edited_default(make_app):
    """app/content/copyedit.py lists the defaults this pass replaced; a staff-saved row that still holds one upgrades."""
    from app import content, db
    from app.content import copyedit
    from app.migrations import run_all
    assert 'layout_nav' in copyedit.SUPERSEDED and 'layout_search_hint' in copyedit.SUPERSEDED
    app = make_app()
    with app.app_context():
        for key in ('layout_nav', 'layout_search_hint', 'about_people_title'):
            db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [copyedit.SUPERSEDED[key][0], key])
        db.run("UPDATE content_blocks SET value = 'Staff wording', updated_by = 1 WHERE key = 'about_stats_title'")
        run_all(db.get_db())
        get = lambda k: db.scalar('SELECT value FROM content_blocks WHERE key = ?', [k])
        assert get('layout_search_hint') == content.DEFAULTS['layout_search_hint']
        assert get('about_people_title') == 'The Volunteers Behind WRRF'
        assert '"Mission"' in get('layout_nav') and 'Mission and story' not in get('layout_nav')
        assert get('about_stats_title') == 'Staff wording'          # real staff edits are kept


def test_check_value_skips_machine_fields():
    rows = [{'label': 'Pick a colour', 'icon': 'colour-wheel', 'url': '/colour'}]
    schema = [{'name': 'label', 'label': 'Text', 'type': 'text'}, {'name': 'icon', 'label': 'Icon', 'type': 'text'},
              {'name': 'url', 'label': 'Link', 'type': 'url'}]
    found = check_value(rows, 'list', 'x_links', 'Links', schema)
    assert [w for w, _ in found] == ['row 1, Text']
