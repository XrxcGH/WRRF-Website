"""Regression tests for the "documents" package of the Fable 5.2 visual pass (November 2026).

Owner decision 3, "Simplify to reduce redundancy": the Document Library lists each folder as a heading with its files
under it, so a row is the file type, the title, an optional one-line description, the size, the date, and one
download button; a status chip shows only where it says something the heading does not (tests/test_doc_status.py
keeps the rule that a draft always carries a chip). The folder name is printed only where a row sits outside its
folder: "New in the Library" on Resources.

The Resources leftovers fixed with it: the third Team Grants card (an empty gap above its button), the Donate staff
checklist (one paragraph whose first sentence ended one word into the second line), the first safety standard (five
lines beside cards of two and three), the boxed Registry line on Donate (a full-width box, half filled), one-word last
lines in the sponsor levels table, and three folder descriptions without the serial comma.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from app import content, copycheck
from cms_support import admin_client
from page_support import main_html, visible_text

ROOT = Path(__file__).resolve().parent.parent
PAGES_CSS = ROOT / 'public' / 'assets' / 'css' / 'pages'
TEMPLATES = ROOT / 'app' / 'templates'


def _css(name: str) -> str:
    return re.sub(r'/\*.*?\*/', '', (PAGES_CSS / name).read_text(encoding='utf-8'), flags=re.S)


def _rule(css: str, selector: str) -> str:
    m = re.search(r'(?:^|\})\s*' + re.escape(selector) + r' \{([^}]*)\}', css)
    assert m, selector
    return m.group(1)


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def _add(app, title, name, category, status='reference', adopted_on=None, visibility='public', description='',
         uploaded='2026-06-01T09:00:00'):
    from app import cms_store, db
    with app.app_context():
        cat = db.scalar('SELECT id FROM doc_categories WHERE slug = ?', [category])
        db.run('INSERT INTO documents (category_id, title, description, stored_name, original_name, mime, size, '
               'visibility, uploaded_at, status, adopted_on) VALUES (?, ?, ?, ?, ?, ?, 96000, ?, ?, ?, ?)',
               [cat, title, description, re.sub(r'[^a-z0-9]+', '-', title.lower()) + '.bin', name, 'application/pdf',
                visibility, uploaded, status, adopted_on])
        cms_store.invalidate()


def _rows(html: str) -> dict:
    """title -> (opening <li> tag, the markup inside it) for every library row."""
    out = {}
    for tag, inner in re.findall(r'(<li class="doc-row"[^>]*>)(.*?)</li>', html, re.S):
        out[re.search(r'<a class="doc-title"[^>]*>(.*?)</a>', inner, re.S).group(1)] = (tag, inner)
    return out


def _library(app):
    _add(app, 'Bylaws', 'Bylaws.pdf', 'governance', status='adopted', adopted_on='2004-05-06')
    _add(app, 'Articles of Incorporation', 'Articles.pdf', 'governance', status='filed')
    _add(app, 'Youth Protection Policy', 'YPP.pdf', 'governance', status='draft',
         description='How WRRF keeps students safe at every event.')
    _add(app, 'Team Packet 2026', 'Packet.pdf', 'calgames')
    _add(app, 'Rule Changes 2026', 'Rules.docx', 'calgames', status='draft')
    return main_html(app.test_client().get('/documents').get_data(as_text=True))


# ============================================================ owner decision 3: the library row
def test_each_folder_is_a_heading_and_no_row_repeats_its_folder(app):
    html = _library(app)
    groups = re.findall(r'<section class="documents-group" data-filter-box aria-labelledby="([^"]+)">\s*'
                        r'<h2 class="documents-group-title" id="([^"]+)">(.*?)</h2>', html, re.S)
    assert [a for a, _b, _c in groups] == [b for _a, b, _c in groups]              # each group is named by its heading
    names = [re.sub(r'<[^>]+>', '', c).strip() for _a, _b, c in groups]
    assert names == ['Governing Documents and Policies', 'Drafts for Board Adoption', 'CalGames']
    rows = _rows(html)
    assert len(rows) == 5 and 'documents-folder-name' not in html
    for title, (tag, inner) in rows.items():
        seen = visible_text(inner)
        assert not any(n in seen for n in ('Governing Documents and Policies', 'Drafts for Board Adoption', 'CalGames ')), (title, seen)
        # the search box still finds a file by its folder: the name rides on the row for the filter only
        assert re.search(r'data-filter-text="[^"]*(Governing Documents and Policies|Drafts for Board Adoption|CalGames)', tag), title
    # what a row is made of: type, title, optional description, size, date (or the adoption date)
    assert visible_text(rows['Team Packet 2026'][1]) == 'PDF Team Packet 2026 94 KB June 1, 2026'
    assert visible_text(rows['Bylaws'][1]) == 'PDF Bylaws 94 KB Adopted May 6, 2004'
    assert visible_text(rows['Youth Protection Policy'][1]) == \
        'PDF Youth Protection Policy Draft How WRRF keeps students safe at every event. 94 KB June 1, 2026'


def test_library_head_does_not_repeat_the_breadcrumb(app):
    html = _library(app)
    head = html[:html.index('id="library"')]
    assert 'class="eyebrow"' not in head                    # it read "Resources", one line under the same breadcrumb word
    assert content.DEFAULTS['documents_eyebrow'] == '' and 'Resources' in content.SUPERSEDED['documents_eyebrow']
    _set(app, 'documents_eyebrow', 'Public Files')          # staff can still set a label of their own
    assert '<p class="eyebrow">Public Files</p>' in app.test_client().get('/documents').get_data(as_text=True)


def test_each_row_has_one_named_download_button_and_no_repeated_word(app):
    html = _library(app)
    for title, (_tag, inner) in _rows(html).items():
        buttons = re.findall(r'<a class="btn [^"]*"[^>]*>.*?</a>', inner, re.S)
        assert len(buttons) == 1, title
        b = buttons[0]
        assert 'btn--icon' in b and 'documents-get' in b and 'data-tooltip="Download"' in b
        assert f'<span class="visually-hidden">Download: {title}</span>' in b        # its accessible name
        assert '?download=1"' in b and ' download="' in b
        assert 'Download' not in visible_text(inner), title                           # the word is not printed 5 times
        assert re.search(r'<a class="doc-title" href="/files/\d+"', inner)            # the title still opens the file
    assert content.DEFAULTS['documents_download'] == 'Download'


def test_library_list_is_one_filter_over_grouped_rows():
    tpl = (TEMPLATES / 'pages' / 'documents.html').read_text(encoding='utf-8')
    assert 'id="doc-rows" data-filter-rows=".doc-row"' in tpl and 'data-filter-box' in tpl
    js = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    assert "list.hasAttribute('data-filter-rows')" in js and "$$('[data-filter-box]', s.list)" in js
    css = _css('resources.css')
    assert 'grid-template-areas: "badge body get" "badge facts get"' in _rule(css, '.documents-list .doc-row')
    wide = css[css.index('@media (min-width: 640px) {\n  .documents-list .doc-row'):]
    assert 'grid-template-areas: "badge body facts get"' in wide[:wide.index('\n}')]
    # very wide lists: two or more folders run in two columns; one folder (or a folder filter) keeps the width.
    # Fluid tiles (November 2026, tile rule R2): this was a viewport breakpoint (min-width: 1920px). The column count
    # now follows the list itself: "columns: 2 70ch" is two columns at most, each at least 70ch wide, so a narrow
    # window, browser zoom, and a large base font keep one column. No media query sets it.
    assert '@media (min-width: 1920px) {\n  .documents-list' not in css and '{ .documents-list' not in css
    several = '.documents-list:has(> .documents-group:not(.is-filtered-out) ~ .documents-group:not(.is-filtered-out))'
    two = _rule(css, several) + _rule(css, several + ' > .documents-group')
    assert 'columns: 2 70ch' in two and 'break-inside: avoid' in two
    assert 'calc(-1' not in two            # no negative margin: it pulled the note under the list up over the last row
    # the last folder that shows ends the list with no space of its own under it
    assert 'margin-block-end: 0' in _rule(css, several + ' > .documents-group:not(:has(~ .documents-group:not(.is-filtered-out)))')
    # the long draft chip wraps inside a 320px row instead of running under the download button
    assert 'white-space: normal' in _rule(css, '.documents-name .chip')
    # a description may run four lines on a phone and two from 640px
    assert '-webkit-line-clamp: 4' in _rule(css, '.documents-desc')
    assert '.documents-desc { -webkit-line-clamp: 2; }' in wide[:wide.index('\n}')]


def test_new_in_the_library_names_the_folder_because_the_row_is_outside_it(app):
    _library(app)
    html = main_html(app.test_client().get('/resources').get_data(as_text=True))
    strip = html[html.index('id="downloads"'):]
    rows = _rows(strip)
    assert len(rows) == 4                                                           # the superseded and the fifth stay out
    for title, (_tag, inner) in rows.items():
        meta = re.search(r'<p class="doc-meta">(.*?)</p>', inner, re.S).group(1)
        spans = re.findall(r'<span[^>]*>(.*?)</span>', meta)
        if title == 'Youth Protection Policy':        # a governing draft: the chip says what its folder name would
            assert spans == ['94 KB', 'June 1, 2026'] and '>Draft for Board Adoption</span>' in inner
        else:
            assert spans[0] in ('Governing Documents and Policies', 'CalGames') and spans[1:] == ['94 KB', 'June 1, 2026']
        assert len(re.findall(r'<a class="btn [^"]*btn--icon[^"]*"', inner)) == 1
        assert f'<span class="visually-hidden">Download: {title}</span>' in inner
    css = _css('resources.css')
    # folder, size, and date are separate items; the dot between them never starts or ends a line
    assert 'clip-path: inset(0 0 0 1em)' in _rule(css, '.resources-featured-list .doc-meta, .documents-facts')
    assert 'content: "\\00B7"' in _rule(css, '.resources-featured-list .doc-meta > span::before, .documents-facts > span::before')


def test_staff_documents_page_describes_the_row_visitors_see(app):
    page = main_html(admin_client(app).get('/staff/documents').get_data(as_text=True))
    assert 'listed on the Document Library page, each under the heading of its folder' in page
    assert 'It always carries a draft chip.' in page and 'which shows in place of a chip' in page
    assert 'is listed under a heading of its own' in page
    assert 'Documents page' not in page                 # the page is called the Document Library everywhere
    assert content.BY_KEY['documents_status_draft_short']['page'] == 'Resources'


# ============================================================ RC1-15: the third Team Grants card
def test_grants_facts_card_has_a_heading_and_no_gap_above_its_button(app):
    _set(app, 'grants_show', 'on')
    html = main_html(app.test_client().get('/resources').get_data(as_text=True))
    card = re.search(r'<article class="card card--accent-gold resources-grants-terms">(.*?)</article>', html, re.S).group(1)
    assert '<h3 class="card-title">What the Board decides</h3>' in card
    assert card.index('card-title') < card.index('resources-grants-facts') < card.index('class="btn ')
    css = _css('resources.css')
    facts = _rule(css, '.resources-grants-facts')
    # the rows share the height the taller cards leave over, so nothing is left empty above the bottom-pinned button
    assert 'flex: 1 1 auto' in facts and 'grid-auto-rows: minmax(min-content, 1fr)' in facts
    assert 'margin: 0 0 var(--space-5)' in facts
    assert 'align-content: center' in _rule(css, '.resources-grants-facts > div')
    # a hyphenated word in the lead is one unit ("per-" never ends a line on a phone)
    assert '<span class="nowrap">per-team</span>' in html
    _set(app, 'resources_grants_facts_title', '')
    html = main_html(app.test_client().get('/resources').get_data(as_text=True))
    card = re.search(r'<article class="card card--accent-gold resources-grants-terms">(.*?)</article>', html, re.S).group(1)
    assert '<h3' not in card and 'resources-grants-facts' in card


# ============================================================ RC1-15: the Donate staff checklist
def test_donate_staff_checklist_is_a_heading_and_one_step_per_line(app):
    default = content.DEFAULTS['staff_donate_checklist']
    lines = default.split('\n')
    assert lines[0] == 'Before publishing:' and len(lines) == 4 and all(len(x) <= 40 for x in lines)
    assert any(v.startswith('Before publishing: add the hosted give link') for v in content.SUPERSEDED['staff_donate_checklist'])
    staff = admin_client(app)
    html = main_html(staff.get('/donate').get_data(as_text=True))
    box = re.search(r'<div class="staff-hint trust-checklist">(.*?)</div>', html, re.S).group(1)
    assert '<p class="trust-checklist-title">Before publishing:</p>' in box
    steps = [visible_text(x) for x in re.findall(r'<li>(.*?)</li>', box, re.S)]
    assert steps == ['Add the hosted give link.', 'Confirm the Registry status.', 'Have the Treasurer confirm the amounts.']
    # one line typed by staff stays a plain note
    _set(app, 'staff_donate_checklist', 'Ask the Treasurer first.')
    html = main_html(staff.get('/donate').get_data(as_text=True))
    assert '<p class="staff-hint">Ask the Treasurer first.</p>' in html and 'trust-checklist' not in html
    # visitors never see it, published or not
    _set(app, 'donate_open', 'on')
    _set(app, 'staff_donate_checklist', default)
    public = app.test_client().get('/donate').get_data(as_text=True)
    assert 'Before publishing' not in public and 'trust-checklist' not in public
    assert 'grid' in _rule(_css('trust.css'), '.trust-checklist')


# ============================================================ other leftovers on the hidden pages
def test_first_safety_standard_is_as_short_as_its_neighbors():
    rows = content.LISTS['safety_standards']
    assert [r['title'] for r in rows] == ['Screening and Training', 'Two Adults Present', 'No Private Messages',
                                          'Photos With Permission']
    assert all(copycheck.is_title_case(r['title']) and len(r['title']) <= 22 for r in rows)
    assert max(len(r['text']) for r in rows) <= 90 and 'AB 506' in rows[0]['text']
    olds = [json.loads(v) for v in content.SUPERSEDED['safety_standards']]
    assert any(o[0]['title'] == 'Screened, Trained Adults' and o[3]['title'] == 'Photos With Permission' for o in olds)


def test_boxed_status_line_fills_its_box_and_short_table_cells_are_balanced():
    trust = _css('trust.css')
    # tile rule R3 (tests/test_fluid_tiles.py): text in a box wraps greedily, so the status line still fills its box
    # (nothing balances it any more) and the table cells (cards on a phone) carry no balance or pretty rule
    assert '.trust-split .trust-status--light' not in trust and '.trust-split p,' not in trust
    sponsor = _css('sponsor.css')
    assert '.sponsor-levels-table td {' not in sponsor
    assert '.sponsor-why-source em { font-weight: 700; }' in sponsor


def test_folder_descriptions_use_the_serial_comma(app, tmp_path):
    from app.db import Database, connect
    from app.migrations import run_all
    from app.seed import FOLDERS
    for _name, _slug, desc in FOLDERS:
        assert not [i for i in copycheck.check_text(desc) if i.rule == 'serial_comma'], desc
    from app import db
    with app.app_context():                             # a new database is seeded with the corrected text
        assert db.scalar("SELECT description FROM doc_categories WHERE slug = 'calgames'") == \
            'Team packet, rules, schedules, and results.'
    # an existing database: the shipped text moves, a description staff rewrote stays
    old = Database(connect(tmp_path / 'old.db'))
    run_all(old)
    old.run("DELETE FROM wrrf_meta WHERE key = 'once:folder-description-commas'")
    old.run('DELETE FROM doc_categories')
    old.run("INSERT INTO doc_categories (name, slug, description, sort) VALUES "
            "('CalGames', 'calgames', 'Team packet, rules, schedules and results.', 0), "
            "('Conference', 'conference', 'Our own words, kept and not changed.', 1)")
    run_all(old)
    assert old.scalar("SELECT description FROM doc_categories WHERE slug = 'calgames'") == \
        'Team packet, rules, schedules, and results.'
    assert old.scalar("SELECT description FROM doc_categories WHERE slug = 'conference'") == \
        'Our own words, kept and not changed.'
    old.close()
