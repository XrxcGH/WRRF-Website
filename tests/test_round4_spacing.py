"""Static guards for the round 4 visual fixes (low-severity findings left by the round 3 verifier).

Owner: "Check for spacing issues, like the box being so close to the bottom of the text", and "lines wrapping where
they would look better as one line". The rendered pages are checked by the spacing audit at eight widths; these
checks hold the CSS and template decisions behind each fix so they do not drift back.
"""
from __future__ import annotations

import re
from pathlib import Path

from cms_support import admin_client

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
STYLES = CSS_DIR / 'styles.css'
PAGES = CSS_DIR / 'pages'
TEMPLATES = ROOT / 'app' / 'templates'
SPACE = {f'var(--space-{n})': px for n, px in ((1, 4), (2, 8), (3, 12), (4, 16), (5, 24), (6, 32), (7, 48), (8, 64))}


def _css(path: Path) -> str:
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)


def _rules(path: Path):
    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', _css(path)):
        yield ' '.join(m.group(1).split()), m.group(2)


def _rule(path: Path, selector: str) -> str:
    found = [body for sel, body in _rules(path) if sel == selector]
    assert found, f'no rule for {selector} in {path.name}'
    return ' '.join(found)


def _media_block(css: str, opener: str) -> str:
    rest = css.split(opener + '\n', 1)[1]
    return rest[:rest.index('\n}')]


# v3-01: the custom page closing band ------------------------------------------------------------------------------
def test_custom_page_cta_line_fits_and_its_button_keeps_24px():
    """The default line ("Write to the WRRF team and we will point you the right way.") needs about 440px; at 44ch
    it wrapped with "right way." alone. The button sat 16px under the text (grid gap 12 plus 4)."""
    cms = PAGES / 'cms.css'
    line = _rule(cms, '.custom-page-cta-inner p, .custom-page-cta-card p')
    assert 'max-width: 60ch' in line and 'text-wrap: balance' in line
    grid_gap = SPACE[re.search(r'gap: (var\(--space-\d\))', _rule(cms, '.custom-page-cta-inner, .custom-page-cta-card')).group(1)]
    extra = SPACE[re.search(r'margin-top: (var\(--space-\d\))', _rule(cms, '.custom-page-cta-actions')).group(1)]
    assert grid_gap + extra >= 20


# v3-02: staff-typed text on custom pages -------------------------------------------------------------------------
def test_custom_page_text_wraps_greedily():
    """Was "breaks evenly" (text-wrap: balance on every paragraph and list item). The tile rules replace that policy
    (tests/test_fluid_tiles.py, R3): running text wraps greedily, so a line never breaks while the next word still fits."""
    cms = _css(PAGES / 'cms.css')
    assert '.custom-page-prose :is(p, li)' not in cms and 'text-wrap: pretty' not in cms


# v3-03: five or more footer links ----------------------------------------------------------------------------------
def test_footer_link_row_never_strands_a_fifth_link():
    """A custom page marked "show in footer" makes five links. Below 1440px they take a full-width row of their own
    (as on tablets); from 1440px five fit beside the logo and icons with 16px gaps, six or more take their own row.
    Below 1280px the default four only fit with 12px gaps."""
    css = _css(PAGES / 'shell.css')
    narrow = _media_block(css, '@media (min-width: 1200px) and (max-width: 1279.98px) {')
    assert '.footer-inner { column-gap: var(--space-3); }' in narrow
    assert '.footer-links ul { column-gap: var(--space-3); }' in narrow
    laptop = _media_block(css, '@media (min-width: 1200px) and (max-width: 1439.98px) {')
    assert '.footer-inner:has(.footer-links li:nth-child(5)) { grid-template-columns: auto minmax(0, 1fr); }' in laptop
    assert '.footer-inner:has(.footer-links li:nth-child(5)) > .footer-links { grid-column: 1 / -1; grid-row: 2; }' in laptop
    wide = _media_block(css, '@media (min-width: 1440px) {')
    assert '.footer-links ul:has(> li:nth-child(5)) { column-gap: var(--space-4); }' in wide
    assert '.footer-inner:has(.footer-links li:nth-child(6)) > .footer-links { grid-column: 1 / -1; grid-row: 2; }' in wide
    # the default four-link layout is unchanged from 1280px up
    assert '.footer-inner { grid-template-columns: auto minmax(0, 1fr) auto; }' in _media_block(css, '@media (min-width: 1200px) {')


# v3-04: a form inside a staff panel footer -------------------------------------------------------------------------
def test_panel_footer_form_puts_its_caption_on_the_button_line():
    staff = PAGES / 'staff.css'
    form = _rule(staff, '.admin-panel-foot > form')
    assert 'display: flex' in form and 'flex-wrap: wrap' in form and 'align-items: center' in form
    assert 'gap: var(--space-5) var(--space-4)' in form, 'a caption wrapped above the button keeps 24px from it'
    assert 'flex: 1 1 16rem' in _rule(staff, '.admin-panel-foot > form > .caption')
    assert 'margin-inline-start: auto' in _rule(staff, '.admin-panel-foot > form > .btn')
    html = (TEMPLATES / 'admin' / 'maillists.html').read_text(encoding='utf-8')
    foot = html.split('<footer class="admin-panel-foot">', 1)[1].split('</footer>', 1)[0]
    assert '<form method="post"' in foot and foot.index('<span class="caption">') < foot.index('<button')


# v3-05: the shared stacked phone table ---------------------------------------------------------------------------
def test_stacked_table_cell_grows_with_a_two_line_label():
    """The label used to sit absolutely in the cell's padding, so a label that wrapped ("Group address" at 320px)
    ran out of its 39px cell into the next label. It now floats there and the cell is a flow root."""
    cell = _rule(STYLES, 'table[data-stack] td, table[data-stack] tbody th')
    assert 'display: flow-root' in cell and '--stack-label: max(5.5rem, 36cqi)' in cell
    assert 'calc(12px + var(--stack-label) + var(--space-3))' in cell
    label = _rule(STYLES, 'table[data-stack] td::before, table[data-stack] tbody th::before')
    assert 'float: inline-start' in label and 'position: absolute' not in label
    assert 'width: var(--stack-label)' in label
    assert 'margin-inline-start: calc(-1 * (var(--stack-label) + var(--space-3)))' in label
    assert 'container-type: inline-size' in _rule(STYLES, 'table[data-stack] tr')
    # the CalGames year cards print the label above the value, so they switch the float off
    cg = _rule(PAGES / 'calgames.css', '.calgames-table tbody tr > td::before')
    assert 'float: none' in cg and 'margin: 0 0 2px' in cg


# v3-06, v3-07: staff content page --------------------------------------------------------------------------------
def test_content_page_has_one_right_edge_and_roomy_hints():
    """Tile rule R3 (tests/test_fluid_tiles.py, tests/test_staff_tiles.py) replaced the measures this test used to
    pin (an 80rem stop on the page, an 88ch cap on hints, balanced callout text): text inside a tile fills the tile,
    so a line never breaks while the next word still fits. The page still has one right edge: the page's own."""
    staff = PAGES / 'staff.css'
    css = _css(staff)
    assert '.admin-main:has(.admin-content-form) > *' not in css, 'no 80rem stop: the editor and everything above it end at the page edge'
    assert '.admin-block > .field-hint' not in css, 'a hint fills its block'
    for sel, body in _rules(staff):
        # the text INSIDE the callout or a block (a descendant selector); a cap on the box itself would be a tile cap
        if re.search(r'\.admin-hidden-banner[ >]|\.admin-block >', sel):
            assert not re.search(r'text-wrap(?:-style)?:\s*(?:balance|pretty)', body), sel
            assert not re.search(r'max-(?:width|inline-size):\s*\d+ch', body), sel
    assert 'display: block' in _rule(staff, '.admin-hidden-banner li > .caption')


def test_not_published_callout_keeps_preview_with_its_label(app):
    html = admin_client(app).get('/staff/content?group=global').get_data(as_text=True)
    banner = html.split('admin-hidden-banner', 1)[1].split('</ul>', 1)[0]
    if 'Preview<span' in banner:
        assert '</a>&nbsp;<span aria-hidden="true">&middot;</span>&nbsp;<a href=' in banner
        assert '</a> <span aria-hidden="true">&middot;</span>' not in banner
    assert '<br><span class="caption">' not in banner, 'the note is a block; a line break before it adds an empty line'


# v3-08: style guide demo text ------------------------------------------------------------------------------------
def test_style_guide_demo_text_breaks_evenly(client):
    css = _css(STYLES)
    # tile rule R3 (tests/test_fluid_tiles.py): the demo text sits in cards, and tile text wraps greedily
    assert '.page-styleguide main :is(p, li, dd)' not in css
    assert 'max-width: 72ch' in _rule(STYLES, '.page-styleguide .section-head .lead')
    body = client.get('/styleguide').get_data(as_text=True)
    assert re.search(r'<body class="[^"]*\bpage-styleguide\b', body)


# v3-10: error pages at tablet width --------------------------------------------------------------------------------
def test_error_summary_uses_the_text_column_when_stacked():
    css = _css(PAGES / 'cms.css')
    blocks = [b.split('\n}', 1)[0] for b in css.split('@media (max-width: 899.98px) {\n')[1:]]
    assert any('.error-head .page-head-summary { max-width: var(--measure); }' in b and '.error-art' in b for b in blocks)


# v3-11: search overlay footer on phones ----------------------------------------------------------------------------
def test_search_overlay_has_no_empty_footer_strip_on_phones():
    css = _css(STYLES)
    phones = re.search(r'@media \(max-width: 599\.98px\) \{([^\n]*\.search-keys \{ display: none; \}[^\n]*)\}', css).group(1)
    assert '.search-foot:has(> [data-search-all][hidden]) { display: none; }' in phones
    # the desktop footer still carries the keyboard hints and the "See all results" link
    assert 'display: flex' in _rule(STYLES, '.search-foot')
    overlay = (TEMPLATES / 'partials' / 'search-overlay.html').read_text(encoding='utf-8')
    foot = overlay.split('<div class="search-foot">', 1)[1]
    assert 'data-search-all hidden' in foot and '<p class="search-keys"' in foot
