"""Regression guards for the shared-shell findings of the Fable 5.2 visual pass (global owner, round 1).

Each test names the finding it holds. Rendered checks go through the test client; layout decisions that only a browser
can measure are held by the CSS or script text that fixed them (the measurements are in the round report).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from conftest import do_login

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
STYLES = CSS_DIR / 'styles.css'
SHELL = CSS_DIR / 'pages' / 'shell.css'
MAIN_JS = ROOT / 'public' / 'assets' / 'js' / 'main.js'
TEMPLATES = ROOT / 'app' / 'templates'


def _css(path: Path = STYLES) -> str:
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)


def _rule(selector: str, path: Path = STYLES) -> str:
    found = [m.group(2) for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', _css(path)) if ' '.join(m.group(1).split()) == selector]
    assert found, f'no rule for {selector} in {path.name}'
    return ' '.join(found)


def _js() -> str:
    return MAIN_JS.read_text(encoding='utf-8')


def _html(client, path: str, status: int = 200) -> str:
    r = client.get(path)
    assert r.status_code == status, f'{path}: {r.status_code}'
    return r.get_data(as_text=True)


@pytest.fixture
def staff(app):
    c = app.test_client()
    assert do_login(c).status_code in (302, 303)
    return c


def _set(app, **blocks):
    from app import cms_store
    with app.app_context():
        for key, value in blocks.items():
            cms_store.save_block(key, value, None)


# fv-trust-hidden-01: the 911 link dials ---------------------------------------------------------------------------
def test_three_digit_service_codes_are_tel_links(client):
    from app.views import phone_href
    assert phone_href('911') == 'tel:911' and phone_href('988') == 'tel:988' and phone_href('211') == 'tel:211'
    assert phone_href('12345') == '' and phone_href('123') == '' and phone_href('') == ''
    assert phone_href('(408) 555-0100') == 'tel:4085550100'
    html = _html(client, '/safety')
    assert 'href="tel:911"' in html
    assert 'href=""' not in html, 'an unlinkable number must print as text, never as an empty link'


# fv-trust-hidden-02, FV-CG-04, fv-resources-09, fv-trust-hidden-12: stat tiles ---------------------------------------
def test_stat_values_stay_inside_their_tiles():
    tile = _rule('.stats--band > .stat, .stats--tiles > .stat')
    assert 'container-type: inline-size' in tile and 'justify-content: flex-start' in tile
    number = _rule('.stats--band .stat-number, .stats--tiles .stat-number')
    assert 'overflow-wrap: anywhere' in number and 'max-inline-size: 100%' in number
    assert 'cqi' in _rule('.stats--words .stat-number')
    # tile rule R3 (tests/test_fluid_tiles.py): a line never breaks while the next word fits, so the rule that balanced
    # stat notes and as-of lines is gone and the number rule keeps only its overflow guards
    assert '.stat-asof { text-wrap' not in _css() and 'text-wrap' not in number
    sponsor = _rule('.sponsor-funds-grid .stat-number', CSS_DIR / 'pages' / 'sponsor.css')
    assert 'nowrap' not in sponsor and 'cqi' in sponsor and 'vw' not in sponsor


# fv-trust-hidden-03: a status chip alone on its line wraps instead of leaving the screen ---------------------------
def test_standalone_chip_wraps_inside_its_line():
    body = _rule('.section-head .chip, :where(p, li, dd) > :is(.chip, .pill):only-child')
    assert 'max-inline-size: 100%' in body and 'white-space: normal' in body


# FV-CG-03: the row a link jumps to is highlighted as one piece ------------------------------------------------------
def test_row_target_highlight_is_on_the_row_not_on_each_cell():
    css = _css()
    row = _rule('.table tbody tr:target, table.data-table tbody tr:target, .table tbody tr.is-flash')
    assert 'var(--gold-tint)' in row and 'inset 4px 0 0 var(--gold)' in row
    cells = _rule('.table tbody tr:target > :is(td, th), table.data-table tbody tr:target > td, .table tbody tr.is-flash > :is(td, th)')
    assert 'background: none' in cells and 'box-shadow: none' in cells
    assert 'inset 0 2px 0 var(--gold), inset 0 -2px 0 var(--gold)' not in css


# FVSC-11: one "preview for staff" note, linked to its switch ---------------------------------------------------------
def test_preview_notes_share_one_component_and_link_to_the_switch(app, staff):
    faq = _html(staff, '/volunteer')
    note = re.search(r'<p class="staff-hint staff-hint--preview[^"]*faq-preview"[^>]*>.*?</p>', faq, re.S)
    assert note, 'the Quick Answers preview note is not the shared staff-hint component'
    assert 'href="/staff/content?group=global#block-faq_show"' in note.group(0) and '<svg class="icon"' in note.group(0)
    press = _html(staff, '/contact')
    note = re.search(r'<p class="staff-hint staff-hint--preview"[^>]*>.*?</p>', press, re.S)
    assert note and '#block-presskit_open' in note.group(0)
    page = _html(staff, '/donate')
    banner = re.search(r'<div class="callout callout--gold preview-notice".*?</div>', page, re.S).group(0)
    assert '#block-donate_open' in banner and 'href="/staff/content"' not in banner
    # visitors never see either
    public = _html(app.test_client(), '/volunteer') + _html(app.test_client(), '/contact')
    assert 'staff-hint--preview' not in public and 'Open its switch' not in public
    assert 'faq-preview' not in (CSS_DIR / 'pages' / 'faq.css').read_text(encoding='utf-8')
    assert 'width: fit-content' in _rule('.staff-hint--preview')
    # VB-05: above the Quick Answers list the note has the list's edges (76ch in the list's own font) at every width
    faq_css = CSS_DIR / 'pages' / 'faq.css'
    assert 'max-width: 76ch' in _rule('.faq-band .faq-list', faq_css)
    hint = _rule('.faq-band .staff-hint--preview', faq_css)
    assert 'width: auto' in hint and 'max-width: 76ch' in hint and 'font-size: inherit' in hint and 'font-style: normal' in hint
    assert 'font-size: var(--fs-sm)' in _rule('.faq-band .staff-hint--preview > span', faq_css)


def test_feature_switch_url_names_the_block(app):
    from app.views import feature_switch_url
    with app.test_request_context('/'):
        assert feature_switch_url('faq_show') == '/staff/content?group=global#block-faq_show'
        assert feature_switch_url('no_such_switch') == '/staff/content'
        assert feature_switch_url(None) == '/staff/content'


# FVSC-12: "Edit This Page" in the staff bar ------------------------------------------------------------------------
@pytest.mark.parametrize('path, target', [
    ('/', '/staff/content?group=home'),
    ('/about', '/staff/content?group=about'),
    ('/board', '/staff/content?group=about&amp;sub=board'),
    ('/interns', '/staff/content?group=about&amp;sub=interns'),
    ('/calgames/archive', '/staff/content?group=calgames&amp;sub=archive'),
    ('/conference/2025', '/staff/content?group=conference&amp;sub=conference-2025'),
    ('/volunteer', '/staff/content?group=volunteer'),
    ('/contact/sponsor', '/staff/content?group=contact'),
    ('/privacy', '/staff/content?group=privacy'),
])
def test_staff_bar_links_to_the_group_that_edits_the_page(staff, path, target):
    html = _html(staff, path)
    bar = html[html.index('<div class="staffbar">'):html.index('<header class="site-header"')]
    assert f'class="staffbar-edit" href="{target}"' in bar, bar
    assert 'Edit This Page' in bar
    assert ('href="/staff/people"' in bar) == (path in ('/board', '/interns'))


def test_staff_bar_edit_link_is_for_public_pages_and_staff_only(app, staff):
    assert 'staffbar-edit' not in _html(staff, '/staff')
    assert 'staffbar-edit' not in _html(staff, '/staff/content')
    assert 'staffbar' not in _html(app.test_client(), '/about')
    from app.views import staff_edit_url
    with app.test_request_context('/'):
        assert staff_edit_url('/staff/events') == '' and staff_edit_url('/p/some-page') == '/staff/pages'
        assert staff_edit_url('/calgames/2026', 'calgames_2026') == '/staff/content?group=calgames&sub=calgames-2026'
        assert staff_edit_url('/no-such-place') == ''
    # the targets exist
    for url in ('/staff/content?group=about&sub=board', '/staff/content?group=home', '/staff/people', '/staff/pages'):
        assert staff.get(url).status_code == 200, url


# HS-04: one long footer link cannot push the phone footer off the screen -------------------------------------------
def test_phone_footer_columns_cannot_outgrow_the_screen():
    css = _css(SHELL)
    assert 'grid-template-columns: repeat(2, minmax(0, max-content))' in css
    assert 'grid-template-columns: repeat(2, max-content)' not in css
    assert 'max-inline-size: 100%' in css and '.footer-links li > a > span { text-wrap: balance; }' in css


# HS-05: a menu with one row is a plain link ----------------------------------------------------------------------
def test_one_row_menu_is_a_plain_link(app, client):
    html = _html(client, '/')
    nav = html[html.index('<nav class="site-nav"'):html.index('</nav>', html.index('<nav class="site-nav"'))]
    # no public document yet, so the Document Library row is hidden and Resources has a single row left
    assert re.search(r'<a class="nav-link" href="/resources"[^>]*><span>Resources</span></a>', nav)
    assert 'class="nav-menu-link" href="/resources"' not in nav
    # every drop-down that remains has two rows or more
    for menu in re.findall(r'<div class="nav-menu"[^>]*>.*?</div>', nav, re.S):
        assert menu.count('class="nav-menu-link"') >= 2, menu
    # the drop-down comes back by itself once the library has something public
    from app import cms_store, db
    with app.app_context():
        db.run('INSERT INTO documents (category_id, title, stored_name, original_name, mime, size, visibility, uploaded_at, status) '
               "VALUES (?, 'Public test file', 'x-test.bin', 'public-test-file.pdf', 'application/pdf', 1200, 'public', '2026-06-01T09:00:00', 'final')",
               [db.scalar('SELECT id FROM doc_categories LIMIT 1')])
        cms_store.invalidate()
    html = _html(app.test_client(), '/')
    nav = html[html.index('<nav class="site-nav"'):html.index('</nav>', html.index('<nav class="site-nav"'))]
    assert 'class="nav-menu-link" href="/resources"' in nav and 'class="nav-menu-link" href="/documents"' in nav


# HS-06: the header breakpoint follows the browser's font size --------------------------------------------------------
def test_header_breakpoint_is_in_em_everywhere():
    css, shell, js = _css(), _css(SHELL), _js()
    assert '@media (min-width: 68.75em) {' in css and '@media (max-width: 68.7488em) {' in css
    assert "matchMedia('(min-width: 68.75em)')" in js and "matchMedia('(min-width: 1100px)')" not in js
    assert '1099.98px' not in shell and '(min-width: 1100px)' not in shell
    assert '@media (max-width: 68.7488em) {' in (TEMPLATES / 'layout.html').read_text(encoding='utf-8')
    # the drawer and the desktop bar switch at the same point: no header rule is left on the px breakpoint
    for block in re.findall(r'@media \((?:max-width: 1099\.98px|min-width: 1100px)\) \{[^@]*', css):
        assert '.nav-' not in block and '.site-nav' not in block and '.header-' not in block, block[:200]


# HS-07, conf-09: no decorative rule under the sub-brand bar ---------------------------------------------------------
def test_sub_brand_bar_has_no_decorative_rule():
    assert '.subbrand::after' not in _css()


# HS-08: the reading layout pins its aside to the container edge ---------------------------------------------------
def test_reading_layout_aside_sits_at_the_container_edge():
    css = _css()
    rules = re.findall(r'\.with-aside:has\(> \.with-aside-main\.prose\) \{([^}]*)\}', css)
    assert rules and 'justify-content: space-between' in rules[0]
    assert all('1fr)' not in r.split('minmax(0, calc(var(--measure) + 2ch))')[1] for r in rules), rules


# SB-09, fv-resources-14: the search field's clear control is drawn from the palette --------------------------------
def test_search_clear_button_is_not_the_native_blue_x():
    body = _rule('input[type="search"]::-webkit-search-cancel-button')
    assert 'appearance: none' in body and 'var(--purple)' in body and 'var(--icon-close)' in body
    assert '--icon-close: url(' in _css()


# VC-09: tablets keep the page head picture beside the heading ------------------------------------------------------
def test_page_head_picture_stays_beside_the_heading_on_tablets():
    css = _css()
    m = re.search(r'@media \(min-width: 640px\) and \(max-width: 899\.98px\) \{\s*\.page-head-inner:has\(> \.page-head-aside > :is\(\.media-frame, \.media, figure\):only-child\) \{([^}]*)\}', css)
    assert m and 'grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr)' in m.group(1)
    assert re.search(r'@media \(max-width: 639\.98px\) \{ \.page-head-aside > :is\(\.media-frame, \.media, figure\) \{ margin-inline: auto; \} \}', css)


# about-10: the empty roster is centred as a whole -----------------------------------------------------------------
def test_empty_board_state_is_centred_with_its_button(app):
    from app import db
    with app.app_context():
        db.run("DELETE FROM people WHERE kind = 'board'")
        from app.content_store import invalidate
        invalidate()
    html = _html(app.test_client(), '/board')
    assert '<div class="empty empty--center">' in html
    assert 'flex-direction: column' in _rule('.empty--center') and 'margin-inline: auto' in _rule('.empty--center .btn')


# conf-04, VC-20: the page head is not a scroll container ------------------------------------------------------------
def test_page_head_clips_without_scrolling():
    assert _rule('.page-head, .hero').rstrip().endswith('overflow: clip; background: var(--purple); color: var(--white);') \
        or 'overflow: hidden; overflow: clip' in _rule('.page-head, .hero')


# fv-resources-02, conf-10, SB-29: the hidden header takes its shadow with it -----------------------------------------
def test_hidden_header_drops_its_shadow():
    assert 'box-shadow: none' in _rule('html.header-hidden:not(.nav-open) .site-header')


# fv-resources-03, fv-resources-22, staff-a-06: component lists keep their own spacing over the list reset ---------------
def test_component_lists_outrank_the_list_reset():
    assert 'padding-left: 34px' in _rule('.timeline, ol.timeline, ul.timeline')
    assert 'var(--space-4)' in _rule('.rule-list, ul.rule-list, ol.rule-list')
    assert 'margin: var(--space-2) 0' in _rule('.password-rules, ul.password-rules')
    note = _rule('.password-rules li:not([data-rule])::before, .rule-list li:not([data-rule])::before')
    assert 'border: 0' in note   # advice the page cannot test is a dot, not an unmet circle


# fv-resources-04: a capped grid balances by its cap ----------------------------------------------------------------
def test_capped_grid_does_not_strand_one_item():
    css = _css()
    # The fluid tile engine (tests/test_fluid_tiles.py) replaced the viewport grid and its per-breakpoint --cols rules.
    # A cap is now a ceiling the engine reads (--tile-max-cols), and ONE generic rule per column count steps the last
    # k + 1 tiles down a column when the count would leave one tile over, whatever the cap is.
    assert '--tile-max-cols: 3' in _rule('.tiles--max-3, .grid--max-3')
    assert '--tile-max-cols: 4' in _rule('.tiles--max-4, .grid--max-4')
    assert ':has(> :last-child:nth-child(3n + 4)) > :nth-last-child(-n + 4) { --_x3: var(--_q4); }' in css
    assert ':has(> :last-child:nth-child(4n + 5)) > :nth-last-child(-n + 5) { --_x4: var(--_q5); }' in css


# fv-resources-06: pressing a filter chip does not change its width ---------------------------------------------------
def test_pressed_filter_chip_keeps_its_width():
    # Changed in the shell visual pass (the numbers, not the rule that a pressed chip keeps its width): the check's
    # room used to come evenly out of both 16px sides, calc(16px - (0.95em + 6px) / 2), which left under 6px between
    # the words and the round end of the pill ("All years" on the CalGames archive). The same 32px are now shared
    # out as 4px + a 12px check + a 4px gap + the words + 12px, so the width is unchanged and the words keep 12px.
    pressed = _rule('.chip-filter[aria-pressed="true"]').strip()
    assert pressed == 'gap: var(--space-1); padding-inline: var(--space-1) var(--space-3);'
    check = _rule('.chip-filter[aria-pressed="true"]::before')
    assert 'width: 12px; height: 12px' in check and 'flex: none' in check
    base = _rule('.chip-filter')
    assert 'padding: 6px 16px' in base   # unpressed: 16px + words + 16px
    space = {int(n): int(v) for n, v in re.findall(r'--space-(\d): (\d+)px;', _css())}
    assert space[1] + 12 + space[1] + space[3] == 16 + 16, 'pressed and unpressed measure the same'
    assert space[3] >= 12, 'the words keep at least 12px before the pill end'


# staff-a-06: the password checklist knows the "distinct" rule ------------------------------------------------------
def test_password_checklist_tests_every_rule_the_pages_name():
    js = _js()
    tests_block = js[js.index('var TESTS = {'):js.index('};', js.index('var TESTS = {'))]
    known = set(re.findall(r'^\s{6}(\w+): function', tests_block, re.M))
    used = set()
    for path in TEMPLATES.rglob('*.html'):
        used |= {m.split(':')[0] for m in re.findall(r'data-rule="([^"]+)"', path.read_text(encoding='utf-8'))}
    assert used and used <= known, f'rules with no test in main.js: {sorted(used - known)}'
    assert 'distinct' in known


# staff-a-13, fv-trust-hidden-18: validation timing, wording and summary place --------------------------------------
def test_validator_reports_required_after_a_submit_attempt_only():
    js = _js()
    assert "if (empty && !f.hasAttribute('data-touched') && !form.hasAttribute('data-submit-tried')) return;" in js
    assert "form.setAttribute('data-submit-tried', '');" in js
    assert "!f.hasAttribute('data-touched') && !f.required" not in js
    # the summary goes inside a staff panel's body or under the form heading, where the server prints its own
    assert 'panelBody.insertBefore(summary, panelBody.firstChild)' in js and 'form.insertBefore(summary, first.nextSibling)' in js


def test_validation_messages_are_editable_blocks(client):
    html = _html(client, '/contact')
    ui = json.loads(re.search(r"data-ui='([^']*)'", html).group(1).replace('&#34;', '"').replace('&#39;', "'").replace('&amp;', '&'))
    assert ui['fieldRequired'] == 'Fill in this field.' and ui['fieldChoice'] == 'Choose an option.'
    assert ui['fieldEmail'].startswith('Enter a full email address') and ui['fieldUrl'].startswith('Enter a full web address')
    js = _js()
    assert "t(choice ? 'fieldChoice' : 'fieldRequired', '')" in js and "t('fieldEmail', '')" in js


# staff-a-14: one mismatch message --------------------------------------------------------------------------------
def test_match_note_hides_while_the_field_shows_its_error():
    assert 'display: none' in _rule('.field:has(.field-error:not([hidden]):not(:empty)) > .match-note')


# staff-a-15: no error toast over the page's own error summary ------------------------------------------------------
def test_error_toast_is_skipped_when_the_page_lists_the_errors():
    js = _js()
    assert "var summarized = !!$('main .error-summary:not([data-generated])');" in js
    assert "!(summarized && kind === 'error')" in js


# FVSC-24: staff bar tap targets ------------------------------------------------------------------------------------
def test_staff_bar_links_are_44px_on_touch():
    assert re.search(r'@media \(pointer: coarse\) \{ \.staffbar a, \.staffbar \.linklike \{ min-height: 44px; \} \}', _css())


# FVSC-28, SB-30, staff-a-29: a form post does not log a view transition error ---------------------------------------
def test_form_posts_skip_the_page_cross_fade_quietly():
    js = _js()
    assert "on(win, 'pageswap', function (e) {" in js and 'vt.skipTransition()' in js
    assert "on(win, 'pagereveal', function (e) { if (e && e.viewTransition) quietTransition(e.viewTransition); });" in js
    assert "vt[name].catch(function () {})" in js
    assert "if (e && e.formData) postedAt = Date.now();" in js


# HS-11, HS-21: the search overlay on phones --------------------------------------------------------------------------
def test_search_overlay_fits_a_phone(client):
    html = _html(client, '/')
    button = re.search(r'<button class="btn btn--purple btn--sm search-submit" type="submit">(.*?)</button>', html, re.S)
    assert button and '<svg class="icon"' in button.group(1) and '<span>Search</span>' in button.group(1)
    css = _css()
    assert 'input:placeholder-shown { text-overflow: ellipsis; }' in css
    assert re.search(r'@media \(max-width: 599\.98px\) \{ \.search-overlay::backdrop \{ background: rgb\(var\(--night-rgb\) / 0\.98\); \} \}', css)
    phone = re.search(r'@media \(max-width: 479\.98px\) \{\s*\.search-form \{[^@]*', css).group(0)
    assert '.search-submit > span { position: absolute; width: 1px;' in phone and '.search-form > svg { display: none; }' in phone


# HS-12: the nav underline follows the labels -----------------------------------------------------------------------
def test_nav_indicator_is_measured_again_when_the_labels_move():
    js = _js()
    assert 'var indicatorWatch = new ResizeObserver(' in js and 'indicatorWatch.observe(list);' in js


# HS-18: the breadcrumb is one line and never starts a line with its separator ---------------------------------------
def test_breadcrumb_separator_belongs_to_the_crumb_before_it():
    css = _css()
    assert '.breadcrumb li:not(:last-child)::after' in css and '.breadcrumb li + li::before' not in css
    assert 'flex-wrap: nowrap' in _rule('.breadcrumb ol')
    assert 'text-overflow: ellipsis' in _rule('.breadcrumb li:last-child > [aria-current]')


# HS-19: the focused skip link covers the logo -----------------------------------------------------------------------
def test_skip_link_covers_the_logo_it_sits_on():
    assert 'min-height: calc(var(--header-h) - 8px)' in _rule('.skip-link')


# VC-15: ghost buttons in a button row -------------------------------------------------------------------------------
def test_ghost_button_label_starts_near_the_content_edge():
    assert 'padding-inline-start: 0.4em' in _rule('.btn-row > .btn--ghost:not(.btn--icon)')
    assert 'margin-inline-end: 0.6em' in _rule('.btn-row > :has(+ .btn--ghost:not(.btn--icon))')


# VC-18: straight quotes in the overlay, like the results page --------------------------------------------------------
def test_script_uses_straight_quotes():
    js = _js()
    assert '“' not in js and '”' not in js
    assert """(txt('all') || '') + ' "' + q + '"'""" in js


# conf-11: a hash in the address marks its link ---------------------------------------------------------------------
def test_scrollspy_holds_the_link_named_by_the_address():
    js = _js()
    spy = js[js.index("feature('scrollspy'"):js.index("feature('feeds'")]
    assert 'function holdHash() {' in spy and "on(win, 'hashchange', holdHash);" in spy and 'holdHash();\n    update();' in spy.replace('\r\n', '\n')
    assert "on(win, 'wheel', release, { passive: true });" in spy and "on(win, 'touchmove', release, { passive: true });" in spy


# about-26, SB-29: back to top -----------------------------------------------------------------------------------------
def test_back_to_top_keeps_clear_of_text_ends_and_form_panels():
    css = _css()
    assert '@media (max-width: 359.98px) { .back-to-top { right: var(--space-1); } }' in css
    # the page with a save bar is marked body.has-savebar by main.js (a :has() on <body> restyled the whole page on
    # every node added or removed anywhere in it)
    assert 'body.has-savebar .back-to-top { width: 44px; height: 44px; right: max(3px, calc((var(--gutter) - 44px) / 2)); }' in css
    assert 'body:has(' not in css, 'no :has() test on <body> in the shared stylesheet'
    assert "doc.body.classList.add('has-savebar')" in _js()
    # below 1100px the gutter cannot hold the button, so it sits inside the panel (measured at 1024: 927 to 975 with the
    # panel edge at 983; it used to span 956 to 1004, half over the border)
    inside = 'body.has-savebar .back-to-top { right: calc(var(--gutter) + var(--space-2)); }'
    assert '@media (max-width: 1099.98px) { ' + inside + ' }' in css
    assert '@media (min-width: 1100px) and (max-width: 1279.98px) and (pointer: coarse) { ' + inside + ' }' in css


# SB-29: the staff sidebar holds its longest label on one line -----------------------------------------------------
def test_staff_sidebar_is_wide_enough_for_one_line_labels():
    css = _css()
    assert '.admin-shell { grid-template-columns: clamp(256px, 20vw, 320px) minmax(0, 1fr); }' in css
    assert '.admin-sidebar .admin-nav a { border-color: transparent; white-space: nowrap; }' in css


# fv-resources-23: table heads, pagination, person card ------------------------------------------------------------
def test_plain_column_heads_share_the_sort_buttons_centre_line():
    assert 'vertical-align: middle' in _rule('.table thead:has(.th-sort) th, table.data-table thead:has(.th-sort) th')


def test_person_bio_is_a_centred_reading_column():
    bio = _rule('.person-bio')
    # tile rule R3: the card is the measure, so the 60ch cap on the text inside the card is gone (a cap narrower than
    # its tile broke lines early); the bio is still left-aligned and centered under the name
    assert 'max-width' not in bio and 'text-align: left' in bio and 'align-self: center' in bio


@pytest.mark.parametrize('pages, page, desktop, phone', [
    (5, 3, '< 1 2 [3] 4 5 >', '< 1 . [3] . 5 >'),
    (5, 2, '< 1 [2] 3 4 5 >', '< 1 [2] . 5 >'),
    (5, 1, '< [1] 2 3 4 5 >', '< [1] . 5 >'),
    (12, 6, '< 1 . 5 [6] 7 . 12 >', '< 1 . [6] . 12 >'),
    (12, 3, '< 1 2 [3] 4 . 12 >', '< 1 . [3] . 12 >'),
    (2, 1, '< [1] 2 >', '< [1] 2 >'),
])
def test_pagination_folds_to_one_row_on_phones(app, pages, page, desktop, phone):
    from flask import render_template
    with app.test_request_context('/search'):
        html = render_template('partials/pagination.html', page=page, pages=pages, page_base='/search?q=x')
    items = re.findall(r'<li([^>]*)>(.*?)</li>', html, re.S)
    assert len(items) >= 4

    def text(inner):
        if 'pagination-gap' in inner:
            return '.'
        number = re.sub(r'<span class="visually-hidden">.*?</span>', '', inner, flags=re.S)
        number = re.sub(r'<svg.*?</svg>', '', number, flags=re.S)
        number = re.sub(r'<[^>]+>', '', number).strip()
        if not number:
            return None   # an arrow
        return f'[{number}]' if 'aria-current' in inner else number

    def row(skip):
        cells = [text(inner) for cls, inner in items if skip not in cls]
        return ' '.join(['<'] + [c for c in cells[1:-1] if c] + ['>'])

    assert row('pagination-gap-li--sm') == desktop     # wide screens: the phone-only gaps are hidden
    assert row('pagination-mid') == phone              # phones: the pages between are hidden
    css = _css()
    assert re.search(r'@media \(max-width: 419\.98px\) \{\s*\.pagination ul \{ flex-wrap: nowrap; gap: 4px; \}\s*\.pagination-mid \{ display: none; \}\s*\.pagination-gap-li--sm \{ display: block; \}', css)
    assert '.pagination-gap-li--sm { display: none; }' in css


# HS-08 (round 1, second pass): a rail that holds only the contents list hugs the far edge ----------------------------
def test_lone_contents_rail_sits_flush_with_the_far_edge():
    rail = _rule('.with-aside:has(> .with-aside-main.prose) > .with-aside-side:has(> .toc:only-child)')
    assert 'justify-self: end' in rail and 'inline-size: min(100%, 18rem)' in rail
    assert 'justify-self: start' in _rule('.with-aside--left:has(> .with-aside-main.prose) > .with-aside-side:has(> .toc:only-child)')


# HS-11 (second pass): a narrow phone gets a short example in the search field instead of a cut-off sentence ----------
def test_search_overlay_has_a_short_example_for_narrow_screens(client):
    from app import content
    short = content.DEFAULTS['layout_search_placeholder_short']
    assert short and len(short) <= 24 < len(content.DEFAULTS['layout_search_placeholder'])
    html = _html(client, '/')
    field = re.search(r'<input class="search-input"[^>]*>', html, re.S).group(0)
    assert f'data-placeholder-short="{short}"' in field
    assert f'placeholder="{content.DEFAULTS["layout_search_placeholder"]}"' in field   # the full one stays the default
    js = _js()
    assert "input.getAttribute('data-placeholder-short')" in js and 'function fitExample() {' in js
    assert 'ruler.measureText(fullExample).width + 2 > room ? shortExample : fullExample' in js
    opened = js[js.index('function open(prefill) {'):js.index('function close() {', js.index('function open(prefill) {'))]
    assert 'fitExample();' in opened


# HS-10: the "not allowed" page names the sign-in page with the footer's words ---------------------------------------
def test_sign_in_button_on_the_403_page_matches_the_footer_link(app):
    from app import content
    assert content.DEFAULTS['layout_staff_login'] == content.DEFAULTS['layout_footer_staff'] == 'Staff Sign-In'
    assert 'Staff sign-in' in content.SUPERSEDED['layout_staff_login']
    assert "or 'Staff Sign-In'" in (TEMPLATES / 'errors' / '403.html').read_text(encoding='utf-8')
    r = app.test_client().post('/staff/login', data={'email': 'x'})   # a staff form post without its token: the 403 page
    assert r.status_code == 403
    page = r.get_data(as_text=True)
    assert 'Staff Sign-In</a>' in page and 'Staff sign-in' not in page
