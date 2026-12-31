"""Review fixes owned by the global layer (styles.css, main.js, partials, layout content).

The behaviour itself was checked in a browser (scroll sweeps, Tab order, phone strips); these tests pin the pieces of
code and markup that carry each fix, so a later edit cannot quietly undo one.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
CSS = (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8')
SHELL = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'shell.css').read_text(encoding='utf-8')


def feature_body(name: str) -> str:
    m = re.search(r"feature\('%s', function \(\) \{(.*?)\n  \}\);" % re.escape(name), JS, flags=re.S)
    assert m, f'main.js has no feature {name}'
    return m.group(1)


def page(client, path='/') -> str:
    resp = client.get(path)
    assert resp.status_code == 200, path
    return resp.get_data(as_text=True)


# ----------------------------------------------------------------------------- CONF-01, CG-03, XS-22: scroll-spy
def test_scrollspy_orders_by_document_position_not_link_order():
    body = feature_body('scrollspy')
    assert 'compareDocumentPosition' in body, 'links are sorted by where their sections sit in the page'
    assert 'offsetTop' in body, 'layout positions, so cards still settling in (scroll reveal) do not reorder a row'
    # side-by-side sections: a later section only wins when it starts lower (tie goes to the first in the document)
    assert re.search(r'top > best \+ 2', body)
    # a section only counts while its band covers the reading line, so nothing is marked between or after them
    assert 'bottom <= line' in body
    # a click marks its link at once and holds it until the reader scrolls on
    assert "on(p.link, 'click'" in body and 'hold' in body


# ----------------------------------------------------------------------------- CONF-02, CG-04, STAFF-10: strips
def test_current_item_of_every_scrolling_strip_is_centred_even_without_anchors():
    body = feature_body('strip-current')
    for sel in ('[data-scrollspy] [aria-current]', '.admin-nav [aria-current]', '[data-scroll-current] [aria-current]'):
        assert sel in body
    # it is its own feature, so a sub-brand bar with no same-page links (the 2025 and archive pages) still runs it
    assert JS.index("feature('strip-current'") < JS.index("feature('scrollspy'")
    assert 'scrollLeft' in JS and 'stripOf(' in JS
    # the staff tab strip shows that it scrolls (edge fade), like the sub-brand strip
    assert re.search(r'\.admin-sidebar \.admin-nav \{[^}]*mask-image', CSS)


# ----------------------------------------------------------------------------- A11Y-01, H1: drawer is modal
def test_drawer_makes_the_page_inert_and_cycles_tab_through_its_links():
    body = feature_body('nav')
    assert "setAttribute('inert', '')" in body and "removeAttribute('inert')" in body
    assert 'setInert(true)' in body and 'setInert(false)' in body
    # the Tab cycle listens on the document (the menu button sits after the drawer in the source order)
    assert re.search(r"on\(doc, 'keydown', function \(e\) \{\s*if \(e\.key !== 'Tab' \|\| !drawerOpen\(\)\) return;", body)
    # links in a closed accordion (visibility hidden) are not counted as focusable
    assert "visibility !== 'hidden'" in JS


# ----------------------------------------------------------------------------- A11Y-03: search overlay
def test_search_overlay_announces_the_count_and_its_list_is_not_a_tab_stop(client):
    html = page(client)
    overlay = re.search(r'<dialog class="search-overlay".*?</dialog>', html, flags=re.S).group(0)
    assert re.search(r'<div class="search-results" id="search-overlay-results" role="listbox" tabindex="-1"', overlay)
    m = re.search(r'data-text-count="([^"]+)"', overlay)
    assert m and '{count}' in m.group(1), 'a staff-editable count message with a {count} slot'
    body = feature_body('search')
    assert "setStatus(fill(txt('count')" in body
    assert "setStatus('');\n      } else" not in body


# ----------------------------------------------------------------------------- H3, XS-18, A11Y-16: count-up
def test_count_up_never_shows_wrong_years_and_never_labels_a_span():
    body = feature_body('count-up')
    assert "setAttribute('aria-label'" not in body, 'no aria-label on a generic span'
    assert 'visually-hidden' in body and "setAttribute('aria-hidden', 'true')" in body
    assert re.search(r'target >= 1900 && target <= 2100\) \|\| Math\.abs\(target\) < 10\) return;', body), 'years stay static'
    assert 'target * 0.8' in body and 'dur = 700' in body


# ----------------------------------------------------------------------------- AB-07, GLB-02, VC-14, XS-19: ")("
def test_parenthesis_pairs_are_separated_without_letter_spacing():
    body = feature_body('paren-pairs')
    assert '\\u2060\\u2006\\u2060' in body, 'a six-per-em space bound by word joiners (no line break inside 501(c)(3))'
    assert 'textarea' in body and 'code' in body, 'form fields and code are left alone'
    assert 'letter-spacing' not in body


# ----------------------------------------------------------------------------- A11Y-14: stacked tables
def test_stacked_tables_keep_table_roles_and_visible_sort_controls():
    body = feature_body('sort-table')
    for role in ("'role', 'table'", "'role', 'rowgroup'", "'role', 'row'", "'columnheader'", "'cell'"):
        assert role in body
    assert 'content: attr(data-label) / "";' in CSS
    assert re.search(r'table\[data-stack\]:has\(\.th-sort\) thead \{[^}]*position: static', CSS)


# ----------------------------------------------------------------------------- H9: resize ghosts
def test_menus_do_not_animate_while_the_window_is_resized():
    assert "root.classList.add('is-resizing')" in JS
    assert re.search(r'html\.is-resizing :is\([^)]*\.nav-menu[^)]*\) \{ transition: none !important; \}', CSS)


# ----------------------------------------------------------------------------- H14, A11Y-17: back to top
def test_back_to_top_steps_aside_while_reading_down_and_keeps_focus_clear():
    body = feature_body('chrome')
    assert 'topWanted' in body and 'dy > 4' in body
    assert 'html:has(> body.has-back-to-top) { scroll-padding-bottom: 76px; }' in CSS
    assert re.search(r'\.back-to-top \{[^}]*width: 44px; height: 44px;', CSS)


# ----------------------------------------------------------------------------- A11Y-06, A11Y-07, A11Y-18
def test_short_screens_touch_targets_and_forced_colours():
    assert re.search(r'@media \(max-height: 500px\) \{\s*\.site-header, \.subbrand \{ position: relative;', CSS)
    assert "/sticky|fixed/.test(win.getComputedStyle(header).position)" in JS
    touch = re.search(r'@media \(pointer: coarse\), \(max-width: 767\.98px\) \{(.*?)\n\}', CSS, flags=re.S).group(1)
    for sel in ('.link-arrow', '.card-link', '.breadcrumb a', '.footer-links a', '.cal-pill', '.contact-method-email'):
        assert sel in touch
    assert 'min-height: 44px' in touch
    forced = ''.join(part.split('\n}', 1)[0] for part in CSS.split('@media (forced-colors: active) {')[1:])
    assert '.nav-link, .nav-menu-link { forced-color-adjust: auto; color: ButtonText; }' in forced
    assert 'svg.icon' in forced and 'CanvasText' in forced


# ----------------------------------------------------------------------------- A11Y-15: label in name
def test_logo_link_name_contains_the_words_on_the_logo(client):
    html = page(client)
    for cls in ('site-logo-link', 'site-logo-link footer-home'):
        m = re.search(r'<a class="%s" href="/" aria-label="([^"]+)"' % cls, html)
        assert m and 'Western Region Robotics Forum' in m.group(1), cls


# ----------------------------------------------------------------------------- XS-12: one sponsor label
def test_every_link_to_the_sponsor_section_on_these_pages_says_sponsor_wrrf(client):
    for path in ('/', '/about', '/merch', '/conference'):
        main = page(client, path).split('<main', 1)[1].split('</main>', 1)[0]
        labels = {re.sub(r'<[^>]+>', '', m).strip() for m in re.findall(r'href="/contact/sponsor"[^>]*>(.*?)</a>', main, flags=re.S)}
        labels = {re.sub(r'\s+', ' ', x) for x in labels}
        assert labels and labels <= {'Sponsor WRRF', 'Start a conversation'}, (path, labels)


# ----------------------------------------------------------------------------- staff layout (STAFF-01..07, 12, 14, 16, 21, H7)
STAFF_CLASSES = ['admin-sponsor-list', 'admin-sponsor-main', 'admin-logo', 'admin-user-list', 'admin-user-main', 'admin-avatar',
                 'admin-inline-edit', 'admin-folder-list', 'admin-folder-row', 'admin-folder-name', 'admin-image-row',
                 'admin-image-preview', 'admin-image-fields', 'admin-image-empty', 'admin-messages', 'admin-message-text',
                 'facts--inline', 'callout--gold', 'password-rules', 'admin-table--events', 'admin-person', 'admin-move']


@pytest.mark.parametrize('cls', STAFF_CLASSES)
def test_staff_classes_have_styles(cls):
    assert re.search(r'\.%s\b[^{]*\{' % re.escape(cls), CSS), f'.{cls} is used by a staff template but has no CSS'


def test_staff_rows_footer_and_save_bar_rules():
    assert re.search(r'\.admin-block-foot \{ justify-content: space-between; \}', CSS)
    assert re.search(r'\.admin-logo \{[^}]*width: 120px; height: 72px;[^}]*object-fit: contain', CSS)
    assert re.search(r'\.admin-image-preview, \.admin-image-empty \{[^}]*max-width: 200px', CSS)
    # tile rule R1 (tests/test_staff_tiles.py): the editor has no rem cap any more; its blocks pair up two to a row as
    # soon as the form has the room (a container query in ch in staff.css), which is where a field stops growing
    assert not re.search(r'\.admin-content-form[^{]*\{[^}]*max-width', CSS), 'the editor is as wide as the page until its second column fits'
    assert re.search(r'body\.has-savebar \.toast-region \{', CSS), 'toasts rise above the sticky save bar'
    assert re.search(r'\.admin-main summary:not\(\.btn, \.admin-panel-head\) \{[^}]*min-height: 44px', CSS)
    assert re.search(r'\.admin-sponsor > \.admin-inline-edit\[open\][^{]*\{ order: 3; flex: 1 1 100%; \}', CSS)


def test_events_tables_keep_matching_natural_column_widths(client, ac=None):
    """Both events tables use natural column widths (a fixed layout with percentage columns clipped the Delete button
    at 768 to 1440 and broke "WRRF Confere/nce" mid-word); the Event column absorbs the wrapping and the minimum
    widths keep the Upcoming and Past tables lined up."""
    tpl = (ROOT / 'app' / 'templates' / 'admin' / 'events.html').read_text(encoding='utf-8')
    assert 'admin-table--events' in tpl
    assert not re.search(r'\.admin-table--events \{ table-layout: fixed; \}', CSS)
    assert re.search(r'\.admin-table--events td:first-child \{ min-width: 10rem; \}', CSS)
    assert re.search(r'\.admin-table--events td:nth-child\(2\) \{ min-width: 9\.5rem; \}', CSS)


# ----------------------------------------------------------------------------- VC-07, AB-11: wide page heads
def test_page_head_art_scales_on_large_monitors():
    assert '--page-head-art-max: 720px' in CSS and '--page-head-art-max: 880px' in CSS
    assert re.search(r'\.page-head-aside > :is\(\.media-frame, \.media, figure\) \{[^}]*max-width: var\(--page-head-art-max\)', CSS)
    for name in ('volunteer', 'contact', 'calendar', 'about'):
        css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / f'{name}.css').read_text(encoding='utf-8')
        # a fixed desktop cap (480 to 599px) would stop the art growing; smaller caps for phones are fine
        assert not re.search(r'head-aside \.media(-frame)? \{[^}]*max-width: (4[89]\d|5\d\d)px', css), f'{name}.css caps the head art'


def test_search_head_has_its_own_art(client):
    html = page(client, '/search?q=calgames')
    head = re.search(r'<section class="page-head page-head--night search-head">.*?</section>', html, flags=re.S).group(0)
    assert '/assets/img/art/hero-search.svg' in head


# ----------------------------------------------------------------------------- XS-03: distinct art per page
@pytest.mark.parametrize('path, art, not_art', [
    ('/board', 'hero-board', 'hero-about'),
    ('/interns', 'hero-interns', 'hero-volunteer'),
    ('/documents', 'hero-documents', 'hero-resources'),
    ('/calgames/archive', 'hero-archive', 'hero-calendar'),
    ('/conference/archive', 'hero-history', 'hero-calendar'),
    ('/calgames/2026', 'hero-season', 'hero-calgames'),
])
def test_each_sub_page_has_its_own_head_art(client, path, art, not_art):
    if path == '/documents':      # the Document Library exists only while a public document does
        from app import db
        with client.application.app_context():
            db.run("INSERT INTO documents (title, stored_name, original_name, mime, size, visibility, uploaded_at) "
                   "VALUES ('Art check', 'x1.bin', 'art.pdf', 'application/pdf', 10, 'public', '2026-06-01T09:00:00')")
    main = page(client, path).split('<main', 1)[1].split('</main>', 1)[0]
    assert f'/assets/img/art/{art}.svg' in main
    assert f'/assets/img/art/{not_art}.svg' not in main


# ----------------------------------------------------------------------------- CONF-11: seam between a dark band and the footer
def test_a_dark_last_band_meets_the_footer_with_a_rule_not_a_gap():
    assert re.search(r'main > :last-child:is\(\.band--night, \.band--purple, \.band--green\) \{ padding-block-end:', CSS)


# ----------------------------------------------------------------------------- GLB-01, H4, H5: footer rhythm
def test_footer_lists_share_one_rhythm_and_show_on_phones():
    assert '.footer-group' not in SHELL, 'the compact footer has no link groups (see tests/test_footer_compact.py)'
    assert 'footer-links--keep' not in SHELL and 'display: contents' not in SHELL, 'sub-links are not hidden on phones'
