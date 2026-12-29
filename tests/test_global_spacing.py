"""Static guards for the shared spacing and wrapping rules (final visual sweep, owner direction).

Owner: "Check for spacing issues, like the box being so close to the bottom of the text, or objects being cut off
like on the timeline", and "lines wrapping where they would look better as one line". These checks read the shared
stylesheets and the browser script; the rendered pages are checked by the spacing audit in the build notes.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
STYLES = CSS_DIR / 'styles.css'
MAIN_JS = ROOT / 'public' / 'assets' / 'js' / 'main.js'

# A table frame scrolls its table edge to edge on purpose: the cells carry the padding, and the frame's own focus ring
# is drawn outside it.
EDGE_TO_EDGE_SCROLLERS = {'.table-wrap'}


def _rules(css):
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', css):
        yield ' '.join(m.group(1).split()), m.group(2)


def _rule(css, selector):
    for sel, body in _rules(css):
        if sel == selector:
            return body
    raise AssertionError(f'no rule for {selector}')


def test_every_scroller_gives_its_contents_room():
    """Every container that scrolls declares padding or scroll-padding, so focus rings, shadows and hover lifts of
    the first and last items are not cut by its edge."""
    bad = []
    for sheet in sorted(CSS_DIR.rglob('*.css')):
        for sel, body in _rules(sheet.read_text(encoding='utf-8')):
            if not re.search(r'overflow(?:-x|-y)?:\s*(?:auto|scroll)', body) or sel in EDGE_TO_EDGE_SCROLLERS:
                continue
            if not re.search(r'(?:^|[;\s])(?:scroll-)?padding(?:-[a-z-]+)?:', body):
                bad.append(f'{sheet.name}: {sel}')
    assert not bad, bad


def test_scroll_strip_fades_follow_the_scroll_position():
    """The sub-brand bar and the staff tabs fade only on a side with more to scroll to (the current item at the end
    of the strip is never washed out)."""
    css = STYLES.read_text(encoding='utf-8')
    assert '[data-at-start] { --fade-start: 0px; }' in css
    assert '[data-at-end] { --fade-end: 0px; }' in css
    for sel, body in _rules(css):
        if 'mask-image' in body and ('subbrand-nav' in sel or 'admin-nav' in sel or sel.startswith('.tab-list')):
            assert 'var(--fade-start' in body and 'var(--fade-end' in body, sel
    js = MAIN_JS.read_text(encoding='utf-8')
    assert "feature('scroll-edges'" in js
    for name in ('data-at-start', 'data-at-end', 'data-overflow'):
        assert f"'{name}'" in js
    # the search results fade at their foot only while more results sit below
    assert '.search-results:not([data-at-end])' in css


def test_running_text_never_ends_on_a_lone_word():
    css = STYLES.read_text(encoding='utf-8')
    # Policy replaced by tile rule R3 (tests/test_fluid_tiles.py): text-wrap: pretty avoided a one-word last line by
    # moving a word down, which broke a line early in every narrow tile (the Judge role card). Running text now wraps
    # greedily, and only display text outside tiles balances, through --wrap-display (a tile switches it to wrap).
    assert 'p, li, dd, figcaption {' not in css and not re.search(r'text-wrap:\s*pretty', css)
    summary = _rule(css, '.page-head-summary, .page-hero .hero-inner > p:not(.breadcrumb)')
    assert 'text-wrap: var(--wrap-display, balance)' in summary
    # the wide-screen measures follow the base rule, or the base 56ch would win at every width
    base_at = css.index('.page-head-summary, .page-hero .hero-inner > p:not(.breadcrumb) {')
    for wide in ('@media (min-width: 1920px) { .page-head-summary { max-width: 62ch; } }',
                 '@media (min-width: 2400px) { .page-head-summary { max-width: 76ch; } }'):
        assert css.index(wide) > base_at, wide
    assert 'text-wrap: var(--wrap-display, balance)' in _rule(css, '.section-head .lead')
    assert 'max-width: 68ch' in _rule(css, '.section-head--center .lead'), 'a centred lede of about 90 characters fits one line'


def test_tight_bands_are_never_cramped_on_phones():
    body = _rule(STYLES.read_text(encoding='utf-8'), '.band--tight')
    assert 'padding-block: max(var(--space-6), calc(var(--section-y) / 2))' in body


def test_header_logo_focus_ring_is_drawn_inside_the_bar():
    body = _rule(STYLES.read_text(encoding='utf-8'), '.site-header .site-logo-link:focus-visible')
    assert 'outline-offset: -3px' in body


def test_preview_notice_lines_up_with_the_page():
    """The staff preview notice placed straight in <main> is a slim band whose text starts at the container edge."""
    body = _rule(STYLES.read_text(encoding='utf-8'), 'main > .preview-notice')
    assert 'padding-inline: max(var(--gutter), (100% - var(--container)) / 2)' in body
    assert 'margin: 0' in body and 'border-radius: 0' in body


def test_countdown_tiles_share_one_row():
    css = STYLES.read_text(encoding='utf-8')
    assert 'flex-wrap: nowrap' in _rule(css, '.countdown.is-running')


def test_stacked_table_cells_keep_their_content_together():
    """On phones a stacked table cell is one flowing value next to its label, so a chip after a word (President
    LEAD) never drops into the label column."""
    css = STYLES.read_text(encoding='utf-8')
    body = _rule(css, 'table[data-stack] td, table[data-stack] tbody th')
    assert 'display: flow-root' in body and 'display: grid' not in body
    label = _rule(css, 'table[data-stack] td::before, table[data-stack] tbody th::before')
    assert 'float: inline-start' in label and 'position: absolute' not in label
