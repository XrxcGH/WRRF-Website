"""Regression tests for the Fable 5.2 visual pass on the resources group: Team Resources, Document Library, Merch,
Privacy Policy, Safety and Reporting, Accessibility, Donate, Public Records, Sponsor WRRF, and the mailing-list pages.

Each test names the finding it pins (fv-resources-NN, fv-trust-hidden-NN). Static checks read the page sheets and the
templates; rendered checks go through the test client on a fresh seeded database.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app import content
from page_support import main_html, visible_text

ROOT = Path(__file__).resolve().parent.parent
PAGES_CSS = ROOT / 'public' / 'assets' / 'css' / 'pages'
TEMPLATES = ROOT / 'app' / 'templates' / 'pages'


def _css(name: str) -> str:
    return re.sub(r'/\*.*?\*/', '', (PAGES_CSS / name).read_text(encoding='utf-8'), flags=re.S)


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def _get(client, path, status=200):
    r = client.get(path)
    assert r.status_code == status, (path, r.status_code)
    return r.get_data(as_text=True)


def _add_doc(app, title, name, mime='application/pdf', category='governance', status='reference', adopted_on=None,
             uploaded='2026-11-13T09:00:00'):
    """A public document WITH its file on disk, so /files/<id> can be fetched."""
    from app import cms_store, db
    stored = re.sub(r'[^a-z0-9]+', '-', title.lower()) + '.bin'
    (Path(app.config['UPLOAD_DIR']) / stored).write_bytes(b'sample file\n' * 16)
    with app.app_context():
        cat = db.scalar('SELECT id FROM doc_categories WHERE slug = ?', [category])
        db.run('INSERT INTO documents (category_id, title, stored_name, original_name, mime, size, visibility, '
               'uploaded_at, status, adopted_on) VALUES (?, ?, ?, ?, ?, 193, ?, ?, ?, ?)',
               [cat, title, stored, name, mime, 'public', uploaded, status, adopted_on])
        cms_store.invalidate()
        return db.scalar('SELECT id FROM documents WHERE title = ?', [title])


def _row(html, title):
    m = re.search(r'<li class="doc-row"[^>]*>(?:(?!</li>).)*?' + re.escape(title) + r'.*?</li>', html, re.S)
    assert m, title
    return m.group(0)


# ============================================================ source hygiene (the cause of two broken helpers)
def test_no_control_characters_in_app_or_asset_sources():
    """A regular expression lost its backslashes once (a backspace where \\b was meant, \\x01 where \\1 was meant), so
    the pattern could never match. No source file the site runs may hold a control character."""
    files = [*(ROOT / 'app').rglob('*.py'), *(ROOT / 'app' / 'templates').rglob('*.html'),
             *(ROOT / 'public' / 'assets' / 'css').rglob('*.css'), ROOT / 'public' / 'assets' / 'js' / 'main.js']
    bad = [str(f.relative_to(ROOT)) for f in files
           if any(b < 9 or 13 < b < 32 for b in set(f.read_bytes()))]
    assert not bad, bad


# ============================================================ fv-resources-01: team grants are a proposal
def test_merch_does_not_name_team_grants_until_the_proposal_is_published(app, client):
    body = main_html(_get(client, '/merch'))
    labels = re.findall(r'class="merch-use-label">([^<]+)<', body)
    assert labels == ['Field rental', 'Venue costs', 'Event supplies', 'Volunteer meals']
    assert 'grant' not in visible_text(body).lower()
    assert 'grant' not in content.DEFAULTS['meta_merch_description'].lower()
    _set(app, 'grants_show', 'on')
    assert 'Team grants' in re.findall(r'class="merch-use-label">([^<]+)<', main_html(_get(client, '/merch')))


def test_old_merch_and_privacy_defaults_that_named_team_grants_are_superseded():
    import json
    olds = [json.loads(v) for v in content.SUPERSEDED['merch_uses']]
    assert any(any(r.get('label') == 'Team grants' and not r.get('feature_key') for r in rows) for rows in olds)
    row = next(r for r in content.LISTS['merch_uses'] if r['label'] == 'Team grants')
    assert row['feature_key'] == 'grants_show'
    assert any('and team grants' in v for v in content.SUPERSEDED['privacy_sections'])
    assert not any('team grants' in r['body'].lower() for r in content.LISTS['privacy_sections'])


# ============================================================ fv-resources-07: a card is a link only with link text
def test_merch_cards_without_link_text_hold_no_link_and_only_linked_cards_zoom(client):
    body = main_html(_get(client, '/merch'))
    cards = re.findall(r'<article class="card [^"]*merch-card">(.*?)</article>', body, re.S)
    assert len(cards) == 3 and not any('<a ' in c for c in cards)
    css = _css('merch.css')
    assert '.merch-card:has(.card-link):hover .merch-card-media .media { transform: scale(1.05); }' in css
    assert '.merch-card:not(:has(.card-link)):hover .merch-card-media .media { transform: none; }' in css


# ============================================================ fv-resources-13 and 16: product art and the field motif
def test_merch_phone_thumbnail_is_square_and_the_motif_keeps_clear_of_the_labels():
    css = _css('merch.css')
    # Fluid tiles (November 2026): the compact rows were a phone breakpoint (max-width: 599.98px). They are now the
    # state in which three cards no longer fit their box (a container query; tests/test_tiles_resources.py holds
    # the query to the engine's own sum). Still pinned: the thumbnail in that state is square.
    phone = css[css.index('@container merch-cats (width < '):]
    assert 'aspect-ratio: var(--ratio-1-1, 1)' in phone[:phone.index('\n}')]
    assert '@media (max-width: 599.98px)' not in css
    assert re.search(r'\.merch-uses-band\.band--art-sides::before \{[^}]*transparent 13%, transparent 87%', css)


# ============================================================ fv-resources-05, 20: sizes and dates never break inside
def test_document_facts_and_dates_stay_whole():
    css = _css('resources.css')
    assert '.documents-facts span { white-space: nowrap; }' in css
    # Owner decision 3 (November 2026, "simplify to reduce redundancy") changed the row: the Download control is one
    # icon button at the end of the row, so on phones the size and date no longer sit above a full-width button;
    # they share one line under the title, with a dot between them. That is the base rule now (it was a phone-only
    # block), and from 640px they stand right-aligned in a column of their own with no dot. Still pinned: neither
    # a size nor a date breaks inside, and the dot exists only where the two share a line.
    shared = re.search(r'\.resources-featured-list \.doc-meta, \.documents-facts \{([^}]*)\}', css).group(1)
    assert 'display: flex' in shared and 'flex-wrap: wrap' in shared
    # the dot sits in each item's own leading space, which the row hides at the start of a line: a dot never starts
    # or ends a line ("62 KB" over ". Adopted January 1, 2015" at 320px)
    assert 'margin-inline-start: -1em' in shared and 'clip-path: inset(0 0 0 1em)' in shared
    assert '.documents-facts > span::before { content: "\\00B7";' in css
    assert 'grid-area: facts' in re.search(r'\n\.documents-facts \{([^}]*)\}', css).group(1)
    wide = css[css.index('@media (min-width: 640px) {\n  .documents-list .doc-row'):]
    wide = wide[:wide.index('\n}')]
    assert '.documents-facts > span::before { content: none; }' in wide and 'text-align: end' in wide
    assert 'clip-path: none' in wide and 'margin-inline-start: 0' in wide


def test_library_dates_are_wrapped_as_one_unit(app, client):
    _add_doc(app, 'Field Guide', 'field-guide.pdf', category='calgames')
    docs = main_html(_get(client, '/documents'))
    assert re.search(r'class="stat-note">Updated <span class="nowrap">November 13, 2026</span>', docs)
    res = main_html(_get(client, '/resources'))
    meta = re.search(r'<p class="doc-meta">(.*?)</p>', _row(res, 'Field Guide'), re.S).group(1)
    assert '<span class="nowrap">November 13, 2026</span>' in meta and '<span class="nowrap">193 B</span>' in meta


# ============================================================ fv-resources-12: Download downloads
def test_download_button_downloads_and_the_title_opens_the_file(app, client):
    pdf = _add_doc(app, 'Code of Conduct', 'Code-of-Conduct.pdf', status='adopted', adopted_on='2026-07-02')
    txt = _add_doc(app, 'Team Notes', 'notes.txt', mime='text/plain', category='calgames')
    for page in ('/documents', '/resources'):
        row = _row(main_html(_get(client, page)), 'Code of Conduct')
        assert f'class="doc-title" href="/files/{pdf}"' in row, page
        button = re.search(r'<a class="btn [^"]*"[^>]*>', row).group(0)
        assert f'href="/files/{pdf}?download=1"' in button and 'download="Code-of-Conduct.pdf"' in button, page
    for doc_id in (pdf, txt):
        opened = client.get(f'/files/{doc_id}')
        assert opened.status_code == 200 and opened.headers['Content-Disposition'].startswith('inline')
        saved = client.get(f'/files/{doc_id}?download=1')
        assert saved.status_code == 200 and saved.headers['Content-Disposition'].startswith('attachment')
        assert saved.headers['X-Content-Type-Options'] == 'nosniff'


# ============================================================ fv-resources-19: a superseded file is not "new"
def test_superseded_files_are_not_featured_as_new(app, client):
    _add_doc(app, 'Youth Protection Policy', 'ypp.pdf', status='superseded', adopted_on='2025-01-10',
             uploaded='2026-11-14T09:00:00')                       # the newest upload, and still not news
    _add_doc(app, 'Privacy Policy Draft', 'privacy.pdf', status='draft', uploaded='2026-11-13T10:00:00')
    _add_doc(app, 'Bylaws', 'bylaws.pdf', status='adopted', adopted_on='2026-07-02', uploaded='2026-01-05T09:00:00')
    featured = main_html(_get(client, '/resources'))
    featured = featured[featured.index('id="downloads"'):]
    assert 'Bylaws' in featured and 'Privacy Policy Draft' in featured
    assert 'Youth Protection Policy' not in featured
    # the library itself still lists it, under its own heading
    assert 'Youth Protection Policy' in main_html(_get(client, '/documents'))


# ============================================================ fv-resources-18: one look for the same roles
def test_documents_headings_match_their_roles_elsewhere():
    html = (TEMPLATES / 'documents.html').read_text(encoding='utf-8')
    assert '<h2>{{ blocks.documents_missing_title }}</h2>' in html
    assert re.search(r'\.documents-empty-steps h2 \{[^}]*font-size: var\(--fs-h4\); font-style: normal', _css('resources.css'))


# ============================================================ fv-resources-08, 13: the hold filter
def test_hold_filter_keeps_dates_and_hyphenated_words_whole(app):
    with app.test_request_context('/'):
        hold = app.jinja_env.filters['hold']
        out = str(hold('Only pages with a form, and staff sign-in, set one small security cookie.'))
        assert '<span class="nowrap">sign-in,</span>' in out
        out = str(hold('Good-faith reports are protected since June 2, 2003.'))
        assert '<span class="nowrap">Good-faith</span>' in out and '<span class="nowrap">June 2, 2003</span>' in out
        assert '<span class="nowrap">November 2026</span>' in str(hold('The Board is reviewing this policy in November 2026.'))
        assert '&lt;b&gt;' in str(hold('<b>x</b> a-b')) and '<b>' not in str(hold('<b>x</b> a-b'))
        assert str(hold('')) == '' and str(hold(None)) == ''
        assert '<em>FIRST</em>' in str(hold('Link to FIRST files.'))


def test_privacy_cards_and_trust_copy_go_through_hold(app, client):
    body = main_html(_get(client, '/privacy'))
    assert '<span class="nowrap">sign-in,</span>' in body
    # The draft notice named a month ("in November 2026") and went stale with it, so its default names none now
    # (final review pass). The notice still goes through |hold: a date staff type there stays whole.
    assert 'November 2026' not in content.DEFAULTS['privacy_draft_text']
    assert content.DEFAULTS['privacy_draft_text'] in visible_text(body)
    _set(app, 'privacy_draft_text', 'The Board adopted this policy on December 8, 2026.')
    body = main_html(_get(client, '/privacy'))
    assert '<span class="nowrap">December 8, 2026</span>' in body
    safety = main_html(_get(client, '/safety'))
    assert '<span class="nowrap">Good-faith</span>' in safety


# ============================================================ fv-resources-21: stacked policy tables keep their heads
def test_stack_labels_names_every_cell_after_the_first_and_keeps_attributes(app):
    with app.test_request_context('/'):
        stack = app.jinja_env.filters['stack_labels']
        html = ('<p>Before</p><table class="t"><thead><tr><th>What</th><th>Why</th><th>Retention</th></tr></thead>'
                '<tbody><tr class="r"><td><strong>Messages</strong></td><td>To answer you</td><td>Two years</td></tr></tbody></table>')
        out = str(stack(html))
        assert out.startswith('<p>Before</p><table class="t" role="table">')
        assert '<thead role="rowgroup">' in out and '<tbody role="rowgroup">' in out
        assert '<tr class="r" role="row">' in out and out.count('role="columnheader"') == 3
        assert '<td role="cell"><strong>Messages</strong></td>' in out, 'the first cell needs no label'
        assert '<td role="cell" data-label="Why">To answer you</td>' in out
        assert '<td role="cell" data-label="Retention">Two years</td>' in out
        assert str(stack('<p>No table here.</p>')) == '<p>No table here.</p>'


def test_privacy_policy_tables_carry_labels_and_the_sheet_prints_them(client):
    body = main_html(_get(client, '/privacy'))
    assert body.count('<table') >= 1 and body.count('<table') == body.count('role="table"')
    assert re.search(r'<td role="cell" data-label="[A-Z][^"]+">', body)
    css = _css('privacy.css')
    phone = css[css.index('@media (max-width: 639.98px) {\n  .privacy-body'):]
    assert re.search(r'\.privacy-body td\[data-label\]::before \{ content: attr\(data-label\); content: attr\(data-label\) / "";', phone)


# ============================================================ fv-resources-15, 25: privacy polish
def test_privacy_draft_notice_follows_the_type_scale_and_the_badge_shows_on_hover():
    css = _css('privacy.css')
    draft = re.search(r'\.privacy-draft \{([^}]*)\}', css).group(1)
    assert 'max-width: min(100%, 112ch)' in draft and '920px' not in draft
    # tile rule R3 (tests/test_fluid_tiles.py): the label wraps greedily in its tile, and the row promises it 24ch
    assert 'text-wrap' not in re.search(r'\.privacy-stats \.stat-label \{([^}]*)\}', css).group(1)
    assert '--tile-text: 24ch' in re.search(r'\.privacy-stats \{([^}]*)\}', css).group(1)
    assert '.privacy-section:not([open]) > summary:hover .privacy-num { background: var(--white); }' in css


# ============================================================ fv-resources-10, 11, 17: start or join a team
def test_cost_tiles_have_a_heading(client):
    assert content.DEFAULTS['resources_costs_title'] == 'Team Registration Fees'
    assert '' in content.SUPERSEDED['resources_costs_title'], 'a row saved while the heading was blank follows'
    body = main_html(_get(client, '/resources'))
    costs = body[body.index('id="costs"'):]
    assert costs.index('<h3 class="resources-costs-title">Team Registration Fees</h3>') < costs.index('class="stat"')


def test_start_steps_share_the_columns_of_the_cost_tiles():
    css = _css('resources.css')
    assert 'minmax(0, 560px) minmax(320px, 480px)' not in css, 'the fixed, centred 560 + 480 columns are gone'
    assert ('.split.resources-start--row:has(> .resources-join) '
            '{ grid-template-columns: calc(75% - var(--grid-gap) / 4) minmax(0, 1fr); gap: var(--grid-gap); }') in css
    assert ':has(.steps:not(:has(' not in css, ':has() may not be nested: such a rule is dropped whole'
    html = (TEMPLATES / 'resources.html').read_text(encoding='utf-8')
    assert "resources-start{% if steps|length <= 4 %} resources-start--row{% endif %}" in html
    # Fluid tiles (November 2026, owner: "dynamic widths, flexible number of columns"): the two viewport breakpoints
    # that set this layout (600 to 899px and from 1280px) and the one that set three program cards across (720 to
    # 959px, through the old --cols) are replaced by the width of the block's own box. The steps are a row on the
    # tile engine whose ceiling is lifted in a container query, and the programs declare their text column.
    assert '@media (min-width: 600px) and (max-width: 899.98px), (min-width: 1280px)' not in css
    assert '--cols' not in css and '--cap' not in css
    assert '.resources-start-box { container: resources-start / inline-size; }' in css
    wide = css[css.index('@container resources-start (min-width: calc(88ch + 440px)) {'):]
    wide = wide[:wide.index('\n}')]
    assert '.split.resources-start--row:has(> .resources-join)' in wide
    assert '.resources-start--row:has(> .resources-join) .steps { --tile-max-cols: 4; }' in wide
    assert '<div class="resources-start-box">' in html and '<ol class="steps grid">' in html
    assert re.search(r'\.resources-programs \{[^}]*--tile-text: 28ch', css)


def test_resource_cards_keep_one_width_in_every_row_and_filter_state():
    """fv-resources-17 (c): the shared grid widened the last few cards of a count that strands one (13 cards ran
    279, 279, 379, 379 px rows at 1280), and a filter then set a narrow and a wide card side by side.

    Fluid tiles (November 2026) replaced the page's own fix (every card on the grid's --cols, and half-column insets
    under three viewport ranges) with the engine: the grid declares its text column, and while a filter hides cards
    the engine's count rules are off, so every card that shows has one width in every filter state."""
    css = _css('resources.css')
    assert re.search(r'\.resources-grid \{[^}]*--tile-text: 32ch', css)
    assert '#resources-grid' not in css and '--resources-row-inset' not in css and '@media (min-width: 2400px)' not in css
    styles = re.sub(r'/\*.*?\*/', '', (PAGES_CSS.parent / 'styles.css').read_text(encoding='utf-8'), flags=re.S)
    rows = ':is(.tiles, .grid, .card-grid, .social-grid, .person-grid, .stat-strip, .gallery, .sponsor-grid, .faq-grid, .admin-grid)'
    count_off = re.search(re.escape(rows + ':has(> .is-filtered-out):has(> .is-filtered-out)') + r' \{([^}]*)\}', styles)
    step_off = re.search(re.escape(rows + ':has(> .is-filtered-out) > :nth-child(n):nth-child(n)') + r' \{([^}]*)\}', styles)
    assert count_off and step_off, 'the engine has no filtered-state rule'
    for k in range(2, 9):
        assert f'--_d{k}: initial' in count_off.group(1) and f'--_x{k}: initial' in step_off.group(1), k
    # the two rules stand after the count rules they switch off, with at least their specificity
    assert styles.index(':has(> :last-child:nth-child(8n + 9))') < styles.index(':has(> .is-filtered-out)')


def test_links_that_leave_the_site_carry_the_up_right_arrow(client):
    body = main_html(_get(client, '/resources'))
    cards = re.findall(r'<a class="card-link ([^"]+)" href="([^"]+)"[^>]*>(.*?)</a>', body, re.S)
    assert len(cards) >= 10
    for cls, href, inner in cards:
        if href.startswith('http'):
            assert cls == 'resources-out' and inner.count('<svg class="icon"') == 1, href   # the up-right arrow icon
        else:
            assert cls == 'link-arrow' and '<svg' not in inner, href


# ============================================================ fv-trust-hidden-04: Donate always has a way to give
def test_published_donate_page_without_a_give_link_offers_the_contact_form(app, client):
    _set(app, 'donate_open', 'on')
    body = main_html(_get(client, '/donate'))
    asks = re.findall(r'<a class="btn [^"]*" href="/contact\?topic=sponsor#message">Ask how to give</a>', body)
    assert len(asks) == 2, 'one in the page head, one under the amounts'
    assert content.DEFAULTS['donate_ask_note'] in visible_text(body)
    assert 'Give online' not in body
    _set(app, 'donate_url', 'https://give.example.org/wrrf')
    body = main_html(_get(client, '/donate'))
    assert body.count('href="https://give.example.org/wrrf"') == 2
    assert 'Ask how to give' not in body and content.DEFAULTS['donate_ask_note'] not in body


def test_donate_ask_button_can_be_switched_off_and_follows_the_topic_list(app, client):
    from page_support import set_list
    _set(app, 'donate_open', 'on')
    set_list(app, 'contact_form_topics', [t for t in content.LISTS['contact_form_topics'] if t['key'] != 'sponsor'])
    assert 'href="/contact#message">Ask how to give</a>' in main_html(_get(client, '/donate'))
    _set(app, 'donate_ask_button', '')
    assert 'Ask how to give' not in main_html(_get(client, '/donate'))


# ============================================================ fv-trust-hidden-05, 06, 17, 20: the mailing-list pages
@pytest.mark.usefixtures('mailing_list')   # the list ships with no join link now, so link mode needs a list saved first
def test_link_mode_sign_up_page_promises_only_what_it_offers(app, client):
    _set(app, 'maillists_api_enabled', 'on')          # no SMTP and no Google settings: the buttons open Google Groups
    html = _get(client, '/lists/join')
    body = main_html(html)
    assert 'name="email"' not in body
    assert content.DEFAULTS['maillists_page_summary_links'] in body
    assert content.DEFAULTS['maillists_page_summary'] not in body, 'no "enter your email" without a form'
    assert '<div class="lists-links">' in body and 'class="breadcrumb"' in body
    assert re.search(r'<nav[^>]*class="breadcrumb".*?href="/contact"', body, re.S)


def test_sign_up_form_title_is_a_second_level_heading_with_room_below():
    html = (TEMPLATES / 'lists-join.html').read_text(encoding='utf-8')
    assert '<h2 class="h3 lists-form-title">' in html and '<h3 class="lists-form-title">' not in html
    css = _css('collateral.css')
    assert '.lists-form-title { margin-block: 0 var(--space-5); }' in css
    assert '@media (max-width: 899.98px) { .lists-head-aside { display: none; } }' in css
    confirm = (TEMPLATES / 'lists-confirm.html').read_text(encoding='utf-8')
    assert 'page-head-aside' not in confirm, 'the confirmation page is a compact title band'
    assert 'partials/breadcrumb.html' in confirm


def test_confirmed_state_offers_a_next_step(app):
    from app.routes.lists import _confirm_page
    with app.test_request_context('/lists/confirm'):
        html, status = _confirm_page('done', row={'label': 'WRRF News'})
    assert status == 200
    card = main_html(html)
    assert '<a class="btn btn--outline-purple btn--arrow" href="/calendar">See the calendar</a>' in card
    with app.test_request_context('/lists/confirm'):
        html, _ = _confirm_page('confirm', row={'label': 'WRRF News'}, token='t')
    assert 'See the calendar' not in html


def test_mailing_list_copy_spells_out_three_days():
    for key in ('maillists_sent_text', 'maillists_expired_text', 'maillists_mail_action'):
        assert 'three days' in content.DEFAULTS[key] and '3 days' not in content.DEFAULTS[key], key
        assert any('3 days' in old for old in content.SUPERSEDED[key]), key
    from app.routes.lists import CONFIRM_MAX_AGE
    assert CONFIRM_MAX_AGE == 3 * 24 * 3600, 'the words and the link lifetime still agree'


# ============================================================ fv-trust-hidden-07, 16, 19: Safety and Reporting
def test_safety_step_cards_share_one_height_and_the_address_row_follows_them(client):
    css = _css('trust.css')
    # the steps are a row on the fluid tile engine now (no 900px breakpoint): side by side they still share one height
    wide = re.search(r'^\.trust-steps \{([^}]*)\}', css, re.M).group(1)
    assert 'align-items: stretch' in wide and 'align-items: start' not in wide and 'grid-template-columns' not in wide
    assert re.search(r'\.trust-step-extra \{[^}]*margin-block-start: auto;', css)
    body = main_html(_get(client, '/safety'))
    steps = re.findall(r'<li class="trust-step">(.*?)</li>', body, re.S)
    assert len(steps) == 3 and not any('trust-address' in s or '<a class="btn' in s for s in steps)
    assert body.index('</ol>') < body.index('id="tell-wrrf"') < body.index('id="concerns"')
    assert '<section class="band band--fog band--tight" id="concerns">' in body
    assert re.search(r'\.trust-split--callout > \.media-frame \{ max-width: clamp\(200px, 16vw, 280px\); \}', css)


def test_hotline_line_stays_inside_its_step_card(app, client):
    _set(app, 'safety_hotline', '555 0100')
    body = main_html(_get(client, '/safety'))
    steps = re.findall(r'<li class="trust-step">(.*?)</li>', body, re.S)
    assert sum('trust-step-extra' in s for s in steps) == 1 and '555 0100' in steps[1]


def test_step_cards_and_cost_tiles_answer_the_pointer_and_respect_reduced_motion():
    for name, hover, move in (('trust.css', '.trust-step:hover { box-shadow: var(--shadow-2); border-color: var(--line-strong); }',
                               '.trust-step:hover { transform: translateY(-3px); }'),
                              ('sponsor.css', '.sponsor-funds-grid > .stat:hover { box-shadow:',
                               '.sponsor-funds-grid > .stat:hover { transform: translateY(-3px); }'),
                              ('resources.css', '.resources-costs-grid > .stat:hover { box-shadow:',
                               '.resources-costs-grid > .stat:hover { transform: translateY(-3px); }')):
        css = _css(name)
        assert hover in css, name
        at = css.index(move)
        guard = css.rfind('@media', 0, at)
        assert 'prefers-reduced-motion: no-preference' in css[guard:at], f'{name}: the lift only without reduced motion'


def test_safety_principle_titles_are_all_sentences_and_standards_are_all_names(client):
    """fv-trust-hidden-20: one style inside each card group. The principles read as sentences (sentence case); the
    standards name a practice (Title Case). "No retaliation" was the one name-like title among the sentences."""
    from app import copycheck
    principles = [r['title'] for r in content.LISTS['safety_principles']]
    standards = [r['title'] for r in content.LISTS['safety_standards']]
    assert 'No retaliation' not in principles and 'Retaliation is never allowed' in principles
    assert all(t == copycheck.to_sentence_case(t) for t in principles), principles
    assert all(copycheck.is_title_case(t) for t in standards), standards
    import json
    olds = [json.loads(v) for v in content.SUPERSEDED['safety_principles']]
    assert any([r['title'] for r in rows][-1] == 'No retaliation' for rows in olds)
    assert '>Retaliation is never allowed</h3>' in main_html(_get(client, '/safety'))


# ============================================================ fv-trust-hidden-08, 09, 10, 21: page heads
def test_trust_page_heads_stack_the_same_way_and_boxes_fit_their_text():
    trust = _css('trust.css')
    stacked = trust[trust.index('@media (max-width: 899.98px) {\n  .trust-head-aside'):]
    stacked = stacked[:stacked.index('\n}') + 2]
    assert '.trust-head-aside > .trust-emergency, .trust-head-aside > .facts { width: 100%; max-width: none; }' in stacked
    assert '.trust-head-aside:has(.trust-head-art) { display: none; }' in stacked
    # the box still fits its text; its text wraps greedily (tile rule R3: pretty broke a line early)
    assert '.trust-head .staff-hint, .trust-status--light { width: fit-content; max-width: 100%; }' in trust
    assert '.trust-head-facts > div { grid-column: 1 / -1; grid-template-columns: subgrid; }' in trust
    sponsor = _css('sponsor.css')
    card = re.search(r'\.sponsor-taxcard \{([^}]*)\}', sponsor).group(1)
    # the card's width follows the type (ch, not px or vw), and the note and link inside wrap at the card's edge
    assert 'max-width: 44ch' in card and 'min(100%, 380px)' not in card and 'vw, ' not in card.split('max-width')[1].split(';')[0]
    assert 'text-wrap' not in re.search(r'\.sponsor-taxcard-link \{([^}]*)\}', sponsor).group(1)
    assert 'max-width' not in re.search(r'\.sponsor-taxcard-note \{([^}]*)\}', sponsor).group(1)
    assert re.search(r'@media \(max-width: 899\.98px\) \{\s*\.sponsor-head-aside \{ justify-content: stretch; \}\s*'
                     r'\.sponsor-taxcard \{ max-width: none; \}', sponsor)


# ============================================================ fv-trust-hidden-14, 15: Accessibility
def test_accessibility_venue_button_names_what_it_opens(client):
    assert content.DEFAULTS['accessibility_venue_link'] == 'CalGames at a Glance'
    assert content.DEFAULTS['accessibility_venue_url'] == '/calgames#info'
    assert content.SUPERSEDED['accessibility_venue_link'] == ['CalGames venue details']
    assert content.SUPERSEDED['accessibility_venue_url'] == ['/calgames']
    body = main_html(_get(client, '/accessibility'))
    assert '<a class="btn btn--outline" href="/calgames#info">CalGames at a Glance</a>' in body
    assert re.search(r'<section[^>]*\bid="info"', _get(client, '/calgames')), 'the target section exists'
    # the points are a row on the fluid tile engine: two columns by the room beside the picture, not from 1280px
    points = re.search(r'^\.icon-row\.trust-points \{([^}]*)\}', _css('trust.css'), re.M).group(1)
    assert '--tile-text: 32ch' in points and '--tile-max-cols: 2' in points and 'grid-template-columns' not in points
    assert '<ul class="icon-row grid trust-points">' in body


# ============================================================ fv-trust-hidden-22: each page keeps its own picture
def test_trust_pages_do_not_share_fallback_artwork():
    slots = {}
    for name in ('safety.html', 'accessibility.html', 'donate.html', 'records.html', 'sponsor.html', 'lists-join.html'):
        text = (TEMPLATES / name).read_text(encoding='utf-8')
        text = re.sub(r'\{#.*?#\}', '', text, flags=re.S)
        for card in re.findall(r"(?:media|art)\([^)]*'(card-\d+)'", text):
            slots.setdefault(card, []).append(name)
    shared = {card: pages for card, pages in slots.items() if len(pages) > 1}
    assert not shared, shared
    assert len(slots) >= 6


# ============================================================ fv-resources-24: style guide demo copy
def test_styleguide_demo_names_are_title_case_and_show_no_undated_conference():
    text = (TEMPLATES / 'styleguide.html').read_text(encoding='utf-8')
    for old in ('Card title {{', '>Volunteer handbook<', '>Budget summary<', '<strong>WRRF Conference</strong>'):
        assert old not in text, old
    assert 'Workshop Series 2026: Business Day' in text


# ============================================================ fv-resources-25: the pressed chip slides into view
def test_pressed_filter_chip_scrolls_its_row_only():
    js = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    at = js.index("s.attrs[attr] = btn.getAttribute('data-filter-value') || '';")
    block = js[at:at + 900]
    assert 'group.scrollBy(' in block and 'reduceQuery.matches' in block and 'scrollIntoView' not in block
