"""Staff lists and edit forms for events, people, custom pages, documents, and photos (Fable 5.2 visual pass, SB-01
to SB-31). Each test holds one fix in place with a rendered or static check; the numbers in the names are the
finding ids."""
from __future__ import annotations

import importlib
import re
from pathlib import Path

from cms_support import admin_client, file, png_bytes, post, text

ROOT = Path(__file__).resolve().parent.parent
STAFF_CSS = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'staff.css').read_text(encoding='utf-8')
JS = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
TPL = ROOT / 'app' / 'templates' / 'admin'
PDF = b'%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n'


def _rule(selector: str) -> str:
    """Declarations of the first rule in staff.css whose selector is exactly `selector`."""
    css = re.sub(r'/\*.*?\*/', '', STAFF_CSS, flags=re.S)
    m = re.search(r'(?:^|[{}])\s*' + re.escape(selector) + r'\s*\{([^{}]*)\}', css)
    assert m, f'no rule for {selector}'
    return m.group(1)


def _event(ac, **extra) -> None:
    data = {'title': 'CalGames 2027 Kickoff', 'kind': 'calgames', 'status': 'upcoming', 'sort': '0'}
    data.update(extra)
    assert post(ac, '/staff/events', data, page='/staff/events/new').status_code == 302


# ------------------------------------------------------------------------------------------------ SB-04, SB-20
def test_sb04_title_link_rule_leaves_the_edit_button_alone():
    """`.admin-table td > a:first-child` also matched the Edit button (first child of the actions cell) and set its
    minimum height to 24px, so Edit was 33px beside a 38px Delete."""
    assert '.admin-table td > a:first-child:not(.btn) { display: inline-flex; align-items: center; min-height: 24px; }' in STAFF_CSS
    assert not re.search(r'\.admin-table td > a:first-child(?!:not\(\.btn\))', STAFF_CSS)


def test_sb20_destructive_buttons_are_outlines_outside_the_dialog():
    for sel in ('.admin-row-actions .btn--danger', '.admin-head-actions .btn--danger'):
        body = _rule(sel)
        assert '--btn-bg: transparent' in body and '--btn-fg: var(--ember-text)' in body and '--btn-bd: var(--ember)' in body
    # the confirm dialog keeps the solid button
    assert "opts.kind === 'danger' ? 'btn--danger'" in JS


# ------------------------------------------------------------------------------------------------ SB-03
def test_sb03_chip_groups_never_rely_on_a_text_space(app):
    ac = admin_client(app)
    _event(ac, featured='on')
    assert post(ac, '/staff/pages', {'title': 'Sponsor Thank-You', 'published': 'on', 'show_in_footer': 'on',
                                     'body': '<p>Thanks.</p>', 'sort': '0'}, page='/staff/pages/new').status_code == 302
    assert post(ac, '/staff/documents', {'title': 'Bylaws', 'visibility': 'public', 'status': 'filed'},
                {'file': file(PDF, 'bylaws.pdf')}, page='/staff/documents').status_code == 302
    for path in ('/staff/events', '/staff/pages', '/staff/documents', '/staff/people'):
        html = text(ac.get(path))
        # two chips side by side are always inside one .admin-chips group
        for m in re.finditer(r'<span class="chip [^"]*">[^<]*</span>\s*<span class="chip ', html):
            before = html[:m.start()]
            opened = before.rfind('class="admin-chips"')
            assert opened != -1 and '</td>' not in before[opened:] and '</li>' not in before[opened:], (path, m.group(0)[:80])
    gap = _rule('.admin-chips')
    assert 'gap: var(--space-3) var(--space-2)' in gap, 'stacked chips keep 12px, neighbors 8px'
    # under running text a chip row keeps a full step (24px: a 16px margin on top of the card's 8px gap)
    assert 'margin-block-start: var(--space-5)' in _rule('.admin-doc-row .admin-chips')
    assert 'margin-block-start: var(--space-4)' in _rule('.admin-thumb > .admin-chips')
    assert 'gap: var(--space-2)' in _rule('.admin-thumb')
    # the button row under the chips keeps the same full step (it sat 16px under them)
    assert 'margin-block-start: var(--space-4)' in _rule('.admin-thumb > .admin-row-actions')
    # the Media Release text keeps a full step over its tick box (it sat 16px over it)
    assert 'margin-block: 0 var(--space-5)' in _rule('.admin-release > .caption')


# ------------------------------------------------------------------------------------------------ SB-05, SB-06, SB-26
def test_sb05_sibling_tables_share_set_column_widths(app):
    ac = admin_client(app)
    html = text(ac.get('/staff/events'))
    assert html.count('admin-table admin-table--list admin-table--events') >= 1
    for cls in ('admin-col-when', 'admin-col-kind', 'admin-col-status', 'admin-col-actions'):
        assert f'class="{cls}"' in html
        assert re.search(r'\.admin-table--list th\.%s \{ width: ' % cls, STAFF_CSS)
    people = text(ac.get('/staff/people'))
    for cls in ('admin-col-role', 'admin-col-site', 'admin-col-order', 'admin-col-actions'):
        assert f'class="{cls}"' in people
    # the layout stays automatic (a fixed layout clipped the Delete button once): widths only, never table-layout
    assert not re.search(r'\.admin-table--(list|events|people|pages)[^{]*\{[^}]*table-layout', STAFF_CSS)
    assert 'vertical-align: middle' in _rule('.admin-table--list thead th')
    # on a wide screen an event's two chips sit side by side: at 1920px a 14% Status column was 199px for a 226px
    # pair, so the chips stacked beside 170px of empty title column. The width is a share like its neighbors: a
    # length beside shares let the Upcoming and Past tables place their columns 113px apart.
    assert 'width: 17%' in _rule('.admin-table--events th.admin-col-status')
    # a title, a venue or a role that wraps fills its cell first: tile rule R3 (tests/test_staff_tiles.py) replaced
    # the balanced cells and the "pretty" title, which broke a line while the next word still fitted. No list-table
    # cell sets a wrapping style at all (the text-wrap shorthand on a cell also turned wrapping back on for the
    # buttons of a row, and Edit and Remove then stacked as two "even" lines at 1920px).
    for sel, body in re.findall(r'([^{}]+)\{([^{}]*)\}', re.sub(r'/\*.*?\*/', '', STAFF_CSS, flags=re.S)):
        if '.admin-table--list' in sel or '.admin-cell-' in sel:
            assert not re.search(r'text-wrap(?:-style)?:\s*(?:balance|pretty|wrap)', body), ' '.join(sel.split())
    assert 'display: block' in _rule('.admin-table--list td.admin-cell-main > .caption')
    # the kind of an event ("WRRF Conference") stays on one line in the table (it broke in two at 1440px)
    kind = _rule('.admin-table--list.admin-table--events tbody td[data-label="Kind"]')
    assert 'white-space: nowrap' in kind and 'text-wrap: nowrap' in kind
    assert '<td data-label="Kind">' in html


def test_sb06_between_phone_and_desktop_a_row_is_two_lines_with_its_buttons_side_by_side():
    css = re.sub(r'/\*.*?\*/', '', STAFF_CSS, flags=re.S)
    block = css.split('@media (min-width: 640px) and (max-width: 1439.98px) {', 1)[1]
    assert '.admin-table--list tbody tr { display: flex; flex-wrap: wrap;' in block
    actions = re.search(r'\.admin-table--list tbody td\.admin-row-actions \{([^}]*)\}', block).group(1)
    assert 'flex-wrap: nowrap' in actions and 'gap: var(--space-2)' in actions and 'white-space: nowrap' in actions
    assert '.admin-table--list tbody tr::before { content: ""; order: 4; flex: 0 0 100%;' in block


def test_sb26_sort_pills_are_labeled_and_show_the_column_in_use(app):
    html = text(admin_client(app).get('/staff/events'))
    assert '<thead><tr data-sort-label="Sort by">' in html
    assert '.admin-table--list thead tr[data-sort-label]::before { content: attr(data-sort-label);' in STAFF_CSS
    assert re.search(r'\.admin-table--list th\[aria-sort\]:not\(\[aria-sort="none"\]\) \.th-sort \{[^}]*background: var\(--purple\)', STAFF_CSS)
    # the first cell of a phone card is its title: no label, the whole width
    assert 'table[data-stack].admin-table--list td.admin-cell-main::before { display: none; }' in STAFF_CSS


# ------------------------------------------------------------------------------------------------ SB-08
def test_sb08_events_filter_says_when_nothing_matches_and_counts_what_shows(app):
    ac = admin_client(app)
    _event(ac)
    html = text(ac.get('/staff/events'))
    assert '<tbody data-empty-text="No events match.">' in html
    assert 'data-filter-count="#ev-upcoming tbody" data-count-text="{shown} of {total}" data-count-all-text="{total}"' in html
    assert "c.getAttribute('data-count-all-text')" in JS
    assert ':not(:has(tbody > tr:not(.is-filtered-out))) { display: none; }' in STAFF_CSS


# ------------------------------------------------------------------------------------------------ SB-10
def test_sb10_browser_and_server_use_the_same_words(app):
    """Each required field prints the server's own sentence for the browser check, and both summaries share a title."""
    ac = admin_client(app)
    cases = [('/staff/events/new', '/staff/events', {'title': ''}, 'f-title'),
             ('/staff/people/new', '/staff/people', {'name': ''}, 'f-name'),
             ('/staff/pages/new', '/staff/pages', {'title': '', 'slug': 'field-notes'}, 'f-title')]
    for form_path, post_path, data, field_id in cases:
        form = text(ac.get(form_path))
        tag = re.search(r'<input id="%s"[^>]*>' % field_id, form).group(0)
        client_words = re.search(r'data-error-required="([^"]*)"', tag).group(1).replace('&#39;', "'")
        assert 'data-error-plain' in tag
        assert 'data-error-title="Please fix {count} fields (nothing was saved):"' in form
        assert 'data-error-title-one="Please fix this field (nothing was saved):"' in form
        r = post(ac, post_path, data, page=form_path)
        assert r.status_code == 400
        page = text(r).replace('&#39;', "'")
        summary = page.split('class="error-summary"', 1)[1].split('</div>', 1)[0]
        assert client_words in summary, (form_path, client_words)
        assert '<strong>Please fix this field</strong> (nothing was saved):' in summary
        assert ' autofocus' in page.split('class="error-summary"', 1)[1].split('>', 1)[0], 'the summary takes focus on load'
        # the sentence shows in the summary, under the field, and in the browser-check attribute: no toast repeats it
        assert page.count(client_words) == 3, (form_path, page.count(client_words))
    assert "f.hasAttribute('data-error-plain')" in JS


def test_sb10_error_comes_before_the_hint(app):
    ac = admin_client(app)
    r = post(ac, '/staff/events', {'title': '', 'ends_on': '2026-12-01', 'starts_on': '2026-12-10'}, page='/staff/events/new')
    page = text(r)
    assert page.index('id="e-title"') < page.index('id="h-f-title"')
    assert 'The end date is before the start date.' in page
    form = text(ac.get('/staff/events/new'))
    assert 'data-date-order="The end date is before the start date."' in form
    assert "form.getAttribute('data-date-order')" in JS and 'if (orderText) b = null;' in JS, 'the preview never swaps the dates'


def test_sb10_a_refused_save_raises_no_duplicate_toast(app):
    ac = admin_client(app)
    r = post(ac, '/staff/events', {'title': ''}, page='/staff/events/new')
    page = text(r)
    assert page.count('Give the event a title.') == 3, 'the summary, the field, and the browser-check attribute only'


# ------------------------------------------------------------------------------------------------ SB-11
def test_sb11_an_empty_photo_upload_reports_every_problem_at_once(app):
    from app import cms_store
    ac = admin_client(app)
    r = post(ac, '/staff/photos', {'alt': ''}, page='/staff/photos')
    page = text(r)
    assert r.status_code == 400
    summary = page.split('class="error-summary"', 1)[1].split('</div>', 1)[0]
    assert 'Please fix 3 fields' in summary
    for key in ('image_file', 'alt', 'release_confirmed'):
        assert f'href="#f-new-{key}"' in summary
        assert cms_store.PHOTO_MESSAGES[key].split(':')[0] in summary
    assert 'admin-release is-error' in page
    # the browser check carries the same three sentences
    form = text(ac.get('/staff/photos'))
    add = form.split('id="add-photo"', 1)[1].split('</form>', 1)[0]
    assert 'data-validate' in add
    assert add.count('data-error-plain') == 3
    assert 'data-error-required="Choose a photo to upload."' in add


def test_sb11_a_replacement_without_the_release_still_keeps_the_photo(app):
    ac = admin_client(app)
    assert post(ac, '/staff/photos', {'alt': 'Robots on the field', 'section': 'calgames', 'active': 'on',
                                      'release_confirmed': 'on'}, {'image_file': file(png_bytes(), 'a.png')},
                page='/staff/photos').status_code == 302
    from app import db
    with app.app_context():
        pid = db.scalar('SELECT id FROM gallery_photos WHERE alt = ?', ['Robots on the field'])
    r = post(ac, f'/staff/photos/{pid}', {'alt': '', 'section': 'calgames'}, {'image_file': file(png_bytes(), 'b.png')},
             page='/staff/photos')
    page = text(r)
    assert r.status_code == 400 and 'Please fix 2 fields' in page
    assert f'id="edit-photo-{pid}"' in page and 'hidden' not in re.search(r'<form id="edit-photo-%d"[^>]*>' % pid, page).group(0)


# ------------------------------------------------------------------------------------------------ SB-01, SB-13
def test_sb01_sb13_photo_card_actions_and_full_width_editor(app):
    ac = admin_client(app)
    assert post(ac, '/staff/photos', {'alt': 'Robots on the field', 'section': 'calgames', 'active': 'on',
                                      'release_confirmed': 'on'}, {'image_file': file(png_bytes(), 'a.png')},
                page='/staff/photos').status_code == 302
    page = text(ac.get('/staff/photos'))
    card = page.split('class="admin-thumb', 1)[1].split('</li>', 1)[0]
    actions = card.split('class="admin-row-actions"', 1)[1].split('</div>', 1)[0]
    # Edit first, then the move pair, the quiet delete last
    assert actions.index('data-reveal="#edit-photo-') < actions.index('admin-move') < actions.index('admin-danger-quiet')
    assert 'btn--danger' not in actions
    assert re.search(r'<form id="edit-photo-\d+" class="form admin-inline-form"[^>]* hidden>', card), 'the editor opens under the card'
    assert '.admin-thumb:has(> .admin-inline-form:not([hidden])) { grid-column: 1 / -1;' in STAFF_CSS
    assert 'grid-template-rows: auto 1fr auto auto' in _rule('.admin-thumb')
    assert '@container (max-width: 34rem) { .admin-inline-form .admin-field-grid { grid-template-columns: minmax(0, 1fr); } }' in STAFF_CSS


# ------------------------------------------------------------------------------------------------ SB-02
def test_sb02_save_bar_berth_is_padding_not_a_margin_on_the_sticky_bar():
    """A sticky bar cannot rise above its own top margin: the 68px margin pushed the phone bar below the fold."""
    assert 'margin-block-start: 0' in _rule('form.admin-panel > .admin-savebar')
    assert re.search(r'@media \(max-width: 1279\.98px\) \{ form\.admin-panel:has\(> \.admin-savebar\) > \.admin-panel-body '
                     r'\{ padding-block-end: var\(--btt-clear\); \} \}', STAFF_CSS)
    phone = STAFF_CSS.split('form.admin-panel > .admin-savebar { flex-wrap: wrap; justify-content: flex-end;', 1)[1][:900]
    assert '.btn-row { flex-wrap: nowrap;' in phone, 'Cancel and Save stay side by side on a phone'


# ------------------------------------------------------------------------------------------------ SB-12
def test_sb12_page_text_opens_one_block_per_line_and_round_trips(app):
    from app.routes.admin_pages import pretty_html
    from app.sanitize import clean_html
    stored = clean_html('<h2>Parking</h2><p>Park in the lot.</p><ul><li>Venue host</li><li>Check-in</li></ul>'
                        '<h3>Get Involved</h3><p>Ask about <a href="/contact">roles</a> and <strong>more</strong>.</p>')
    shown = pretty_html(stored)
    assert shown.split('\n') == ['<h2>Parking</h2>', '<p>Park in the lot.</p>', '<ul>', '  <li>Venue host</li>',
                                 '  <li>Check-in</li>', '</ul>', '', '<h3>Get Involved</h3>',
                                 '<p>Ask about <a href="/contact">roles</a> and <strong>more</strong>.</p>']
    assert pretty_html(shown) == shown, 'formatting twice changes nothing'
    assert pretty_html(clean_html(shown)) == shown, 'a save and a reload change nothing'
    assert re.sub(r'\s+', '', clean_html(shown)) == re.sub(r'\s+', '', stored), 'only whitespace between blocks differs'
    assert pretty_html('<pre>a\n  b</pre><p>x</p>') == '<pre>a\n  b</pre><p>x</p>', 'preformatted text is left alone'


def test_sb12_page_form_has_format_buttons_and_a_live_preview(app):
    ac = admin_client(app)
    form = text(ac.get('/staff/pages/new'))
    assert 'data-format-bar="#f-body"' in form and 'data-html-preview="#page-preview"' in form
    for tag in ('h2', 'h3', 'p', 'strong', 'em', 'ul', 'a'):
        assert f'data-format="{tag}"' in form
    assert 'id="page-preview"' in form
    assert "feature('format-bar'" in JS and 'DOMParser' in JS
    assert post(ac, '/staff/pages', {'title': 'Field Notes', 'body': '<h2>One</h2><p>Two</p>', 'sort': '0'},
                page='/staff/pages/new').status_code == 302
    edit = text(ac.get('/staff/pages/1'))
    assert '&lt;h2&gt;One&lt;/h2&gt;\n&lt;p&gt;Two&lt;/p&gt;' in edit, 'the editor shows one block per line'


# ------------------------------------------------------------------------------------------------ SB-14, SB-17, SB-22
def test_sb14_sb17_field_grids_and_placeholders(app):
    ac = admin_client(app)
    ev = text(ac.get('/staff/events/new'))
    assert 'class="admin-field-grid admin-field-grid--2"' in ev, 'Kind beside Status, Start date beside End date'
    assert 'placeholder="From the dates"' in ev
    pg = text(ac.get('/staff/pages/new'))
    assert 'placeholder="From the title"' in pg
    settings = pg.split('id="page-publishing"', 1)[1].split('</div>\n      <div class="admin-preview">', 1)[0]
    assert 'name="sort"' in settings, 'the order field sits with the publishing settings, not alone in the field grid'
    docs = text(ac.get('/staff/documents'))
    assert 'Filter by title or file name' not in re.sub(r'<label[^>]*>[^<]*</label>', '', docs)


def test_sb22_status_meanings_are_a_list_not_one_paragraph(app):
    docs = text(admin_client(app).get('/staff/documents'))
    key = docs.split('id="key-new-status"', 1)[1].split('</div>', 1)[0]
    assert key.count('<li>') == 5
    # a two-line meaning fills its first line: tile rule R3 (tests/test_staff_tiles.py) replaced the balanced break
    assert 'text-wrap' not in _rule('.admin-key-list > li')
    assert 'aria-describedby="key-new-status"' in docs
    assert '<label for="f-new-status">Document status</label>' in docs


# ------------------------------------------------------------------------------------------------ SB-18, SB-19
def test_sb18_sb19_document_rows_and_folders(app):
    ac = admin_client(app)
    assert post(ac, '/staff/documents', {'title': 'Bylaws', 'visibility': 'public', 'status': 'filed'},
                {'file': file(PDF, 'bylaws.pdf')}, page='/staff/documents').status_code == 302
    docs = text(ac.get('/staff/documents'))
    row = docs.split('class="doc-row admin-doc-row"', 1)[1].split('</li>', 1)[0]
    actions = row.split('class="doc-action admin-row-actions"', 1)[1].split('</div>', 1)[0]
    assert actions.index('data-reveal="#edit-doc-') < actions.index('aria-label="Download ') < actions.index('btn--danger')
    body = _rule('.admin-doc-row')
    assert 'align-items: start' in body and 'var(--pad-card)' in body
    # every folder row keeps a slot for its remove button, so the move arrows line up down the list
    folders = docs.split('id="folders"', 1)[1].split('</section>', 1)[0]
    rows = folders.split('<li class="admin-folder"')[1:]
    assert rows and all(('admin-danger-quiet' in r) != ('class="admin-slot"' in r) for r in rows)
    assert all('aria-label="Rename or describe ' in r for r in rows)
    assert 'inline-size: 38px' in _rule('.admin-slot')


# ------------------------------------------------------------------------------------------------ SB-21
def test_sb21_confirm_dialog_asks_once(app):
    ac = admin_client(app)
    _event(ac)
    html = text(ac.get('/staff/events'))
    form = re.search(r'<form[^>]*data-confirm-title="Delete &#34;CalGames 2027 Kickoff&#34;\?"[^>]*>', html).group(0)
    body = re.search(r'data-confirm="([^"]*)"', form).group(1)
    assert body == 'It comes off the calendar and every page that lists it. This cannot be undone.'
    assert 'Delete' not in body, 'the title asks; the text says what follows'
    macros = (TPL / '_macros.html').read_text(encoding='utf-8')
    assert 'data-confirm="{{ label }} {{ what }}? This cannot be undone."' not in macros


# ------------------------------------------------------------------------------------------------ SB-24
def test_sb24_one_capitalization_and_one_title_pattern(app):
    ac = admin_client(app)
    _event(ac, starts_on='2020-01-01')
    people = text(ac.get('/staff/people'))
    assert 'data-label="On the Site"' in people and 'data-label="On the site"' not in people
    events = text(ac.get('/staff/events'))
    assert 'Dates are over' not in events and '>Ended<' in events
    assert 'In Footer' in (TPL / 'pages.html').read_text(encoding='utf-8')
    assert '>Add a Person</li>' in text(ac.get('/staff/people/new'))
    for path, title in (('/staff/events/1', 'Edit Event'), ('/staff/people/1', 'Edit Person')):
        page = text(ac.get(path))
        assert f'<h1>{title}</h1>' in page and re.search(r'<title>%s\b' % title, page), path
    assert 'Media Release' in (TPL / 'gallery.html').read_text(encoding='utf-8')


# ------------------------------------------------------------------------------------------------ SB-27
def test_sb27_an_address_made_from_a_long_title_ends_on_a_whole_word(app):
    from app import cms_store
    title = 'Workshop Series 2026 Parking, Check-In, and Building Access Notes for Volunteers'
    assert cms_store.page_slug(title) == 'workshop-series-2026-parking-check-in-and-building-access'
    assert cms_store.page_slug('Sponsor Thank-You') == 'sponsor-thank-you'
    assert len(cms_store.page_slug('a' * 90)) == 60, 'one very long word is still cut at the limit'
    ac = admin_client(app)
    assert post(ac, '/staff/pages', {'title': title, 'body': '<p>x</p>', 'sort': '0'}, page='/staff/pages/new').status_code == 302
    assert '/p/workshop-series-2026-parking-check-in-and-building-access<' in text(ac.get('/staff/pages'))
    # a typed address is kept as typed (up to the limit)
    assert post(ac, '/staff/pages', {'title': 'Other', 'slug': 'my-own-address', 'body': '', 'sort': '0'},
                page='/staff/pages/new').status_code == 302
    assert '/p/my-own-address<' in text(ac.get('/staff/pages'))


# ------------------------------------------------------------------------------------------------ SB-28
def test_sb28_fields_follow_the_choice_beside_them(app):
    ac = admin_client(app)
    intern = text(ac.get('/staff/people/new?kind=intern'))
    assert re.search(r'<div class="field field--full" data-show-when="kind=board,lead">\s*<label for="f-email">', intern)
    assert 'placeholder="Events Intern"' in intern and 'data-placeholder-from="kind"' in intern
    assert 'placeholder="President"' in text(ac.get('/staff/people/new'))
    docs = text(ac.get('/staff/documents'))
    assert re.search(r'data-show-when="status=adopted,superseded">\s*<label for="f-new-adopted_on">', docs)
    assert "feature('show-when'" in JS
    # hidden, never disabled: the value is still sent
    block = JS.split("feature('show-when'", 1)[1].split("feature('format-bar'", 1)[0]
    assert 'box.hidden =' in block and '.disabled' not in block


# ------------------------------------------------------------------------------------------------ SB-31
def test_sb31_sample_intern_rows_become_open_positions_once(app):
    from app import db
    mig = importlib.import_module('app.migrations.183_intern_placeholders')
    with app.app_context():
        database = db.get_db()
        db.run("DELETE FROM wrrf_meta WHERE key = 'once:intern-placeholders-open-position'")
        db.run("INSERT INTO people (kind, name, role, email, active, sort) VALUES ('intern', 'Intern Name', "
               "'Events & Operations Intern', 'firstname@wrrf.org', 0, 0)")
        db.run("INSERT INTO people (kind, name, role, email, active, sort) VALUES ('intern', 'Intern Name', "
               "'Shown & Kept Intern', 'firstname@wrrf.org', 1, 1)")
        mig.run(database)
        rows = db.all("SELECT name, role, email, active FROM people WHERE kind = 'intern' ORDER BY sort")
        assert (rows[0]['name'], rows[0]['role'], rows[0]['email'], rows[0]['active']) == \
            ('Open Position', 'Events and Operations Intern', '', 0)
        assert rows[1]['name'] == 'Intern Name', 'a row staff chose to show is left alone'
        db.run("UPDATE people SET name = 'Intern Name', email = 'firstname@wrrf.org' WHERE name = 'Open Position'")
        mig.run(database)
        assert db.scalar("SELECT COUNT(*) FROM people WHERE name = 'Open Position'") == 0, 'runs once per database'


# ------------------------------------------------------------------------------------------------ second look
def test_sb23_a_settings_note_sits_under_its_label_and_the_preview_fills_its_box():
    """In the settings box of an edit form the note of a tick box or switch sat beside its label at 768px and 2560px
    (4px off its baseline) and under it at 1280px; the page preview stopped at the prose measure and left a blank
    strip inside its dashed box."""
    assert 'flex: 1 1 100%' in _rule('.admin-aside-settings .field--check > .field-hint')
    assert 'max-inline-size: none' in _rule('.admin-page-preview')


def test_sb25_upload_note_carries_the_mark_it_asks_for(app):
    from app import content
    note = text(admin_client(app).get('/staff/documents')).split('<p class="admin-note">', 1)[1].split('</p>', 1)[0]
    assert re.match(r'Do not upload <em>FIRST</em>(®|&reg;|&#174;) manuals', note), note
    assert note.count('®') + note.count('&reg;') + note.count('&#174;') == 1, 'the mark goes on the first use only'
    old = [v for v in content.SUPERSEDED['documents_staff_upload_hint'] if 'Do not upload <em>FIRST</em> manuals' in v]
    assert old, 'a database that holds the old note follows the new default'
    assert 'font-style: normal' in _rule('.admin-note em, .admin-note i')


def test_event_form_hints_fit_their_columns(app):
    """At 1280px the Title hint broke inside the quoted example ("CalGames / 2027") and the End date hint took two
    lines in a 210px column. Both are one short sentence now."""
    form = text(admin_client(app).get('/staff/events/new'))
    assert 'Put the year after the name: &#34;CalGames 2027&#34;.' in form
    assert '>Leave empty for one day.<' in form


def test_sb10_date_order_and_link_errors_read_the_same_in_the_browser_and_from_the_server(app):
    """The browser's summary said "End date: The end date is before the start date." where the server's said the
    sentence alone, and the link error read "Link: links must start with ..."."""
    ac = admin_client(app)
    form = text(ac.get('/staff/events/new'))
    end = re.search(r'<input id="f-ends_on"[^>]*>', form).group(0)
    assert 'data-error-plain' in end
    assert "f.hasAttribute('data-error-plain') && (f.validity.valueMissing || f.validity.customError)" in JS
    r = post(ac, '/staff/events', {'title': 'CalGames 2027 Kickoff', 'url': 'ftp://example.org/x'}, page='/staff/events/new')
    page = text(r)
    assert r.status_code == 400
    assert 'Link: start it with https://, mailto:, tel:, or / (a page on this site).' in page
    assert 'links must start with' not in page
