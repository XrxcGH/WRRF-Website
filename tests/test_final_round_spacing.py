"""Static guards for the last round of visual fixes (final recheck findings, owner direction).

Owner: "Check for spacing issues, like the box being so close to the bottom of the text, or objects being cut off",
and "lines wrapping where they would look better as one line". The rendered pages are checked by the spacing audit;
these checks hold the CSS and template decisions that fixed each finding so they do not drift back.
"""
from __future__ import annotations

import re
from pathlib import Path

from conftest import do_login

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
STYLES = CSS_DIR / 'styles.css'
MAIN_JS = ROOT / 'public' / 'assets' / 'js' / 'main.js'
TEMPLATES = ROOT / 'app' / 'templates'
SPACE = {f'var(--space-{n})': px for n, px in ((1, 4), (2, 8), (3, 12), (4, 16), (5, 24), (6, 32), (7, 48), (8, 64))}


def _css(path: Path) -> str:
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)


def _rules(path: Path):
    """(selector, declarations) for every innermost rule block, at-rule wrappers flattened."""
    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', _css(path)):
        yield ' '.join(m.group(1).split()), m.group(2)


def _rule(path: Path, selector: str) -> str:
    found = [body for sel, body in _rules(path) if sel == selector]
    assert found, f'no rule for {selector} in {path.name}'
    return ' '.join(found)


def _media_blocks(css: str, opener: str):
    """The text of every multi-line block that opens with this media query (up to its closing brace at column 0)."""
    for m in re.finditer(re.escape(opener) + r'\n', css):
        rest = css[m.end():]
        yield rest[:rest.index('\n}')]


def _row_gap_px(body: str) -> int:
    m = re.search(r'(?:^|[;\s])(?:row-)?gap:\s*(var\(--space-\d\))', body)
    assert m, body
    return SPACE[m.group(1)]


# global-r2-01: sticky staff chrome follows the auto-hiding header ---------------------------------------------
def test_sticky_parts_use_the_visible_chrome_height():
    """Below 1100px the header slides away on the way down. Sticky page parts sit under --chrome-vis (the chrome that
    is actually on screen), which drops to the sub-brand bar alone while the header is hidden, so the staff "jump
    to" strip and sidebar do not float under an empty gap where the header was."""
    css = _css(STYLES)
    assert re.search(r'--chrome-vis:\s*var\(--chrome-h\)', css)
    assert any('html.header-hidden:not(.nav-open) { --chrome-vis: var(--chrome-sub, 0px); }' in block
               and 'html.header-hidden:not(.nav-open) .site-header' in block
               # the header breakpoint is written in em since the Fable visual pass (HS-06): 68.7488em is 1099.98px at
               # a 16px browser font size, so a larger default font size falls back to the drawer
               for block in _media_blocks(css, '@media (max-width: 68.7488em) {'))
    staff = CSS_DIR / 'pages' / 'staff.css'
    assert 'var(--chrome-vis' in _rule(staff, '.admin-jump')
    assert 'var(--chrome-vis' in _rule(STYLES, '.admin-sidebar')
    # scroll targets still clear the whole header, which comes back on the way up. The offset lives in ONE place, the
    # page's scroll-padding-top: the blanket [id] { scroll-margin-top } that repeated it was removed (about-11: the two
    # added up and every anchor landed about 115px too low)
    assert re.search(r'html \{[^}]*scroll-padding-top:\s*calc\(var\(--chrome-h\) \+ var\(--space-5\)\)', css)
    assert not re.search(r'(?m)^\[id\]\s*\{[^}]*scroll-margin-top', css)
    # main.js publishes the sub-brand share of the chrome next to --chrome-h
    js = MAIN_JS.read_text(encoding='utf-8')
    assert "root.style.setProperty('--chrome-sub', sub + 'px')" in js


def test_reduced_motion_and_short_screens_keep_the_full_offset():
    """Where the header does not slide away (reduced motion, short screens), sticky parts keep clearing all of it."""
    css = _css(STYLES)
    for query in ('@media (max-height: 500px) {', '@media (prefers-reduced-motion: reduce) {'):
        assert any('html.header-hidden:not(.nav-open) { --chrome-vis: var(--chrome-h); }' in block
                   for block in _media_blocks(css, query)), query


# global-r2-02, staff-r2-02: stacked chips and buttons ----------------------------------------------------------
def test_filter_chip_rows_and_staff_head_buttons_keep_12px_between_rows():
    assert _row_gap_px(_rule(STYLES, '.chip-group')) >= 12
    assert _row_gap_px(_rule(STYLES, '.admin-head-actions')) >= 12
    assert _row_gap_px(_rule(CSS_DIR / 'pages' / 'search.css', '.search-chips .chip-group')) >= 12


# global-r2-03, conf-r2-01, res-r2-03, staff-r2-03: no lone word on a last line ---------------------------------
def test_short_blocks_break_evenly():
    # tile rule R3 (tests/test_fluid_tiles.py): callouts and accordions are tiles, and text inside a tile wraps greedily,
    # so the two shared rules that balanced it are gone
    styles = _css(STYLES)
    assert '.preview-notice p {' not in styles and '.accordion-body :is(p, li, dd)' not in styles
    conf = CSS_DIR / 'pages' / 'conference.css'
    # the session summary and the year format line sit in cards (tiles): greedy too, so their balance rules are gone
    assert '.conference-session-summary :is(p, li)' not in _css(conf)
    assert 'text-wrap' not in _rule(conf, '.conference-session-summary')
    assert 'text-wrap' not in _rule(conf, '.conference-year-format')
    # the Mailing Lists checklist and its setup problems sit in staff panels (tiles): greedy too. A long setting name
    # still breaks inside its box.
    col = CSS_DIR / 'pages' / 'collateral.css'
    checks, problems = _rule(col, '.lists-checks li > span:not(.visually-hidden)'), _rule(col, '.lists-problems li')
    assert 'text-wrap' not in checks and 'text-wrap' not in problems
    assert 'overflow-wrap: anywhere' in checks and 'overflow-wrap: anywhere' in problems
    assert '<ul class="lists-problems">' in (TEMPLATES / 'admin' / 'maillists.html').read_text(encoding='utf-8')


# global-r2-04: shared tab list pads its scrolling row ----------------------------------------------------------
def test_tab_list_pads_its_first_and_last_tab():
    assert re.search(r'padding-inline:\s*var\(--space-2\)', _rule(STYLES, '.tab-list'))


def test_prose_table_under_a_heading_is_not_cramped():
    assert 'margin-top: var(--space-3)' in _rule(STYLES, '.prose :is(h2, h3, h4) + :is(table, .table-wrap)')


# vol-r2-01: the sign-up pages use the full-width preview strip --------------------------------------------------
def test_sign_up_pages_put_the_preview_notice_straight_in_main():
    for name in ('lists-join.html', 'lists-confirm.html', 'flyer-volunteer.html', 'flyer-sponsor.html'):
        text = (TEMPLATES / 'pages' / name).read_text(encoding='utf-8')
        block = text[text.index('{% block content %}'):]
        first = block.split('\n')[1].strip()
        assert first == '{% include "partials/preview-notice.html" %}', name
        assert block.count('partials/preview-notice.html') == 1, name
    # the strip never reaches paper
    assert 'body.print-sheet main > .preview-notice' in _css(CSS_DIR / 'pages' / 'collateral.css')


def test_staff_preview_of_the_confirm_page_shows_the_strip(app, client):
    do_login(client)
    body = client.get('/lists/confirm').get_data(as_text=True)
    main = body[body.index('<main'):]
    if 'preview-notice' in main:
        assert main.index('preview-notice') < main.index('class="page-head')


# vol-r2-02: the confirmation card lede and action ---------------------------------------------------------------
def test_confirm_card_lede_uses_the_card_width_and_the_action_keeps_its_gap():
    col = CSS_DIR / 'pages' / 'collateral.css'
    lead = _rule(col, '.lists-confirm-card .lead')
    assert 'max-width: none' in lead and 'text-wrap' not in lead, 'the card is a tile: its lede wraps greedily (tile rule R3)'
    card_gap = _row_gap_px(_rule(col, '.lists-confirm-card'))
    extra = _rule(col, '.lists-confirm-card > .btn, .lists-confirm-form')
    m = re.search(r'margin-block-start:\s*calc\(var\(--space-5\) - var\(--space-4\)\)', extra)
    assert m and card_gap == 16, 'card gap plus the extra margin make space-5 (24px) above the action'


# res-r2-01, res-r2-02: Code of Conduct chips and the empty library steps ----------------------------------------
def test_conduct_chips_use_the_band_width():
    trust = CSS_DIR / 'pages' / 'trust.css'
    assert 'max-width' not in _rule(trust, '.trust-conduct')
    assert '72ch' in _rule(trust, '.trust-conduct > :not(.trust-rule-list)')


def test_empty_library_button_keeps_space_5_under_the_steps():
    res = CSS_DIR / 'pages' / 'resources.css'
    assert 'calc(var(--space-5) - var(--space-2))' in _rule(res, '.documents-empty-box .documents-empty-steps + .btn')
    assert 'gap: var(--space-2)' in _rule(res, '.documents-empty-box')


# staff-r2-01: sign-in icon row on phones ------------------------------------------------------------------------
def test_sign_in_icon_row_keeps_space_5_under_the_lead():
    auth = CSS_DIR / 'pages' / 'auth.css'
    assert 'margin-top: var(--space-5)' in _rule(auth, '.auth-intro .auth-points')


# cg-r2-02, revised by the Fable visual pass (FV-CG-04, fv-resources-09, fv-trust-hidden-12) ---------------------------
def test_stat_tiles_centre_across_and_start_at_the_top():
    """Stat tiles centre their content across the tile. Down the tile the content now starts at the top: centring it
    down (cg-r2-02) put the big numbers of one row on different lines whenever one tile had a note or a label of two
    lines and its neighbour did not (measured 11 to 34px apart on the CalGames, Resources, Documents, and Sponsor
    pages), so the expectation changed from 'justify-content: center' to 'flex-start'. Each tile is also a size
    container, and a value too long for its tile wraps instead of running into the next tile."""
    body = _rule(STYLES, '.stats--band > .stat, .stats--tiles > .stat')
    assert 'justify-content: flex-start' in body and 'align-items: center' in body
    assert 'container-type: inline-size' in body
    number = _rule(STYLES, '.stats--band .stat-number, .stats--tiles .stat-number')
    assert 'overflow-wrap: anywhere' in number and 'max-inline-size: 100%' in number
    assert 'text-wrap' not in number, 'tile text wraps greedily (tile rule R3)'
    sponsor = _rule(CSS_DIR / 'pages' / 'sponsor.css', '.sponsor-funds-grid .stat-number')
    assert 'nowrap' not in sponsor and 'cqi' in sponsor


# phones: wrapped form actions -----------------------------------------------------------------------------------
def test_form_caption_wrapped_under_the_button_keeps_20px():
    assert _row_gap_px(_rule(STYLES, '.form-actions')) >= 20
