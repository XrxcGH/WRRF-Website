"""Fluid tiles on the trust pages: Contact, Sponsor WRRF, Safety and Reporting, Accessibility, Privacy Policy, custom
pages, the error pages, staff sign-in, the mailing-list pages, and the printable sheets.

Owner: "Fix all tiles to have dynamic widths, flexible number of columns, flexible sentence length without early
wrapping". The shared engine and the wrapping policy are held by tests/test_fluid_tiles.py; these checks hold what the
trust pages do with them:
  R1  no tile row of these pages takes its columns or a tile its width from a viewport breakpoint or a pixel width;
  R2  every row declares the text column a tile promises, in ch, and the engine turns it into columns by the room the
      row's container has (replayed below for the Safety steps);
  R3  text inside the tiles of these pages carries no balance, no pretty, and no ch cap narrower than its tile.
The rendered pages are measured by the tile audit (20 widths, both databases); these tests keep the decisions.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import do_login

ROOT = Path(__file__).resolve().parent.parent
STYLES = ROOT / 'public' / 'assets' / 'css' / 'styles.css'
PAGES = ROOT / 'public' / 'assets' / 'css' / 'pages'
TEMPLATES = ROOT / 'app' / 'templates'


def _css(path: Path) -> str:
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8').replace('\r\n', '\n'), flags=re.S)


def _blocks(css: str, ctx: str = ''):
    """(at-rule context, selector, declarations) for every style rule; @media and @container wrappers become context."""
    pos = 0
    while True:
        start = css.find('{', pos)
        if start < 0:
            return
        prelude = ' '.join(css[pos:start].split(';')[-1].split())
        depth, end = 1, start + 1
        while depth:
            depth += {'{': 1, '}': -1}.get(css[end], 0)
            end += 1
        body = css[start + 1:end - 1]
        if prelude.startswith(('@media', '@container', '@supports', '@layer')):
            yield from _blocks(body, f'{ctx} {prelude}'.strip())
        elif not prelude.startswith('@'):
            yield ctx, prelude, body
        pos = end


def _rules(name: str):
    return list(_blocks(_css(PAGES / name if name != 'styles.css' else STYLES)))


def _rule(name: str, selector: str) -> str:
    found = [body for _ctx, sel, body in _rules(name) if sel == selector]
    assert found, f'no rule for {selector} in {name}'
    return ' '.join(found)


# ------------------------------------------------------------------------------------- R2: what each row declares
# (stylesheet, row selector, the text column one tile promises, the ceiling or None for the engine's default)
ROWS = [
    ('trust.css', '.trust-steps', '22ch', '4'),
    ('trust.css', '.icon-row.trust-points', '32ch', '2'),
    ('trust.css', '.trust-principles, .trust-standards, .trust-tiers, .trust-shelf, .trust-verify', '30ch', None),
    ('trust.css', '.trust-tiers', '24ch', '3'),
    ('trust.css', '.trust-logos', '30ch', '5'),
    ('contact.css', '.contact-info', '30ch', None),
    ('sponsor.css', '.sponsor-funds-grid', '20ch', None),
    ('sponsor.css', '.sponsor-ways-grid', '32ch', '3'),
    ('sponsor.css', '.sponsor-promise-grid', '28ch', None),
    ('privacy.css', '.privacy-points', '30ch', '3'),
    ('privacy.css', '.privacy-stats', '24ch', None),
    ('cms.css', '.error-help-grid', '28ch', '5'),
    ('collateral.css', '.sheet-stats', '17.5ch', '6'),
    ('collateral.css', '.sheet-role-cols', '18ch', '3'),
    ('collateral.css', '.sheet-ways ul', '28ch', '2'),
    ('collateral.css', '.sheet-steps ol', '12ch', '4'),
]


@pytest.mark.parametrize('sheet, selector, text, ceiling', ROWS)
def test_every_tile_row_declares_its_text_column_in_ch_and_no_columns(sheet, selector, text, ceiling):
    """The row says how much text a tile promises (ch, so zoom and a large base font drop a column instead of squeezing
    the text) and never a column count or a column template; the engine in styles.css does the rest."""
    found = [(ctx, body) for ctx, sel, body in _rules(sheet) if sel == selector and '@media print' not in ctx]
    assert found, f'no rule for {selector} in {sheet}'
    for ctx, body in found:
        assert ctx == '', f'{sheet}: {selector} is set inside {ctx}'
        assert 'grid-template-columns' not in body and 'display: grid' not in body, f'{sheet}: {selector}'
    body = ' '.join(b for _c, b in found)
    assert f'--tile-text: {text}' in body, f'{sheet}: {selector}'
    if ceiling:
        assert f'--tile-max-cols: {ceiling}' in body, f'{sheet}: {selector}'


TRUST_SHEETS = ('trust.css', 'contact.css', 'sponsor.css', 'privacy.css', 'cms.css', 'auth.css', 'collateral.css')
# the tile families of these pages: none of them may be laid out, sized, or capped by a viewport width
FAMILIES = ('.trust-steps', '.trust-step', '.trust-points', '.trust-logos', '.trust-tier', '.trust-principles', '.trust-standards',
            '.trust-shelf', '.trust-verify', '.contact-info', '.contact-safety', '.sponsor-funds-grid', '.sponsor-ways-grid',
            '.sponsor-way', '.sponsor-promise-grid', '.privacy-points', '.privacy-point', '.privacy-stats', '.privacy-draft',
            '.privacy-sections', '.error-help-grid', '.sheet-stats', '.sheet-role-cols', '.sheet-ways ul', '.sheet-steps ol')


def test_no_viewport_breakpoint_lays_out_a_tile_family_of_these_pages():
    """R1: a tile never keeps a width, and a row never a column count, only because a viewport breakpoint says so."""
    bad = []
    for sheet in TRUST_SHEETS:
        for ctx, sel, body in _rules(sheet):
            if '@media' not in ctx or 'print' in ctx or not re.search(r'\((?:min|max)-width', ctx):
                continue
            parts = [s.strip() for s in sel.split(',')]
            hit = [p for p in parts if any(p == f or p.startswith(f + ' >') or p.endswith(' ' + f) for f in FAMILIES)]
            if hit and re.search(r'grid-template-columns|flex-basis|flex:|max-width|max-inline-size|--tile-|--cap|--cols|text-wrap', body):
                bad.append(f'{sheet}: {ctx} {{ {sel} }}')
    assert not bad, bad
    # the two rules this replaces: role stats one per row under 480px, and the shared row width only from 1600px
    assert '@media (max-width: 479.98px) { .sponsor-funds-grid' not in _css(PAGES / 'sponsor.css')
    assert '@media (min-width: 1600px)' not in _css(PAGES / 'contact.css')


def test_tile_minimums_of_these_pages_are_in_font_units_not_pixels():
    """R1: no tile, and no cap on a list of tiles, is a fixed pixel width: the head cards, the document and issue
    lists, the lone join card, and the printable sheet follow the type."""
    trust = _css(PAGES / 'trust.css')
    assert 'max-width: 46ch' in _rule('trust.css', '.trust-emergency') and 'clamp(400px' not in trust
    assert 'max-width: 80ch' in _rule('trust.css', '.trust-docs') and 'max-width: 80ch' in _rule('trust.css', '.trust-issues')
    assert '760px' not in trust and 'min(100%, 40ch)' in _rule('trust.css', '.trust-head-facts')
    assert 'max-width: 44ch' in _rule('sponsor.css', '.sponsor-taxcard')
    assert 'min(100%, 80ch)' in _rule('collateral.css', '.lists-links .grid > .join-card:only-child')
    sheet = _rule('collateral.css', '.sheet-tools, .sheet, .sheet-page')
    assert 'max-width: 100ch' in sheet and '816px' not in _css(PAGES / 'collateral.css')
    for name, selector in (('contact.css', '.contact-safety-copy'), ('contact.css', '.contact-press-copy')):
        assert 'flex: 1 1 32ch' in _rule(name, selector), selector


# ------------------------------------------------------------------------------------------ R3: no early wrap
# text inside a tile of these pages: no rule that names it may balance, prettify, or cap it in ch
TILE_TEXT = {
    'trust.css': ('.trust-step', '.trust-principles', '.trust-standards', '.trust-tier', '.trust-split', '.trust-kit', '.trust-shelf',
                  '.trust-verify', '.trust-boundary', '.trust-emergency', '.trust-target-value', '.trust-head-facts',
                  '.trust-status--light', '.trust-pending', '.trust-points', '.trust-preview-note'),
    'contact.css': ('.form-sent', '.contact-facts', '.contact-direct-note', '.contact-safety', '.trust-pending'),
    'sponsor.css': ('.sponsor-way', '.sponsor-taxcard', '.sponsor-levels-table', '.sponsor-checks', '.sponsor-list'),
    'privacy.css': ('.privacy-point', '.privacy-draft', '.privacy-stats', '.privacy-body'),
    'cms.css': ('.custom-page-prose', '.link-list', '.custom-page-cta-card'),
    'collateral.css': ('.sheet', '.lists-confirm-card', '.lists-form', '.lists-checks', '.lists-problems'),
}


def test_text_inside_the_tiles_of_these_pages_wraps_greedily():
    bad = []
    for sheet, names in TILE_TEXT.items():
        for ctx, sel, body in _rules(sheet):
            for part in (s.strip() for s in sel.split(',')):
                if not any(re.search(re.escape(n) + r'(?![\w-])', part) or (n == '.sheet' and '.sheet-' in part) for n in names):
                    continue
                if '.custom-page-cta-inner p' in sel:           # the closing band line, outside a tile: may balance
                    continue                                    # (its twin in the aside card is reset below)
                if re.search(r'text-wrap(?:-style)?:\s*(?:balance|pretty)', body):
                    bad.append(f'{sheet}: {ctx} {part} balances or prettifies tile text')
                cap = re.search(r'max-(?:width|inline-size):\s*(\d+)ch', body)
                if cap and re.search(r'(?:^|\s|>)\s*(?:p|li|dd|span)\b|-(?:note|text|lead|mission)\b', part.rsplit(' ', 1)[-1]):
                    if int(cap.group(1)) < 60:
                        bad.append(f'{sheet}: {ctx} {part} caps tile text at {cap.group(1)}ch')
    assert not bad, '\n'.join(bad)
    card = _rule('cms.css', '.custom-page-cta-card p')
    assert 'max-width: none' in card and 'text-wrap: wrap' in card, 'in the aside card the line fills the card'
    # the rules the tile audit named on these pages are gone, not just changed
    assert '.trust-step > p:not(.trust-step-when)' not in _css(PAGES / 'trust.css')
    assert '.privacy-body > p, .privacy-body > ul' not in _css(PAGES / 'privacy.css')
    assert '.sponsor-taxcard-note { max-width' not in _css(PAGES / 'sponsor.css')
    assert '.form-sent-sentence {' not in _css(PAGES / 'contact.css'), 'no per-sentence inline blocks'


def test_boxes_outside_the_shared_tile_list_switch_display_text_to_greedy():
    """A boxed family that the tile-root list of styles.css does not name declares the switch itself, so a heading
    inside it (the sheet title, the sent title) wraps greedily like the text around it."""
    for sheet, selector in (('trust.css', '.trust-emergency, .trust-logo'), ('contact.css', '.form-sent, .contact-address'),
                            ('collateral.css', '.sheet')):
        body = _rule(sheet, selector)
        assert '--wrap-display: wrap' in body and 'text-wrap: wrap' in body and '--text-cap: none' in body, selector


def test_long_prose_caps_the_tile_not_the_text():
    """Privacy sections: the list of sections is the reading measure and the text fills its section to the edge."""
    sections = _rule('privacy.css', '.privacy-sections')
    assert re.search(r'max-inline-size: calc\(76ch \+ 2 \* var\(--space-5\)\)', sections) and 'margin-inline: auto' in sections
    assert 'max-width: none' in _rule('privacy.css', '.privacy-body')
    # the callout on Contact: the shared row width caps the box; a row close to the container's width takes all of it
    row = _rule('contact.css', '.contact-safety, .contact-press')
    assert row.count('var(--contact-row)') == 2 and '2 * var(--space-8) - 100%' in row and ', 100%)' in row


# ------------------------------------------------------------------------------------- the equal-rows modifier
def test_even_rows_modifier_switches_off_every_part_row():
    """grid--even (numbered sequences): for 3 to 8 tiles, every column count that does not divide the count is off, so
    three steps sit 3 or one per row (never 2 + 1) and five sit 5 or one per row."""
    css = _css(STYLES)
    for n in range(3, 9):
        m = re.search(r':is\(\.tiles--even, \.grid--even\):has\(> :last-child:nth-child\(%d\)\) \{([^}]*)\}' % n, css)
        assert m, n
        off = sorted(int(k) for k in re.findall(r'--_d(\d): 99999px', m.group(1)))
        assert off == [k for k in range(2, n) if n % k], f'{n} tiles: {off}'
    # it stands after the engine's own equal-rows rules, which it extends
    assert css.index('.tiles--even, .grid--even') > css.index(':has(> :last-child:nth-child(24))')


def _px(width: float, lo: float, slope_vw: float, hi: float, base: float = 0.0) -> float:
    return min(hi, max(lo, base + slope_vw * width / 100))


def test_safety_steps_sit_three_across_only_where_three_text_columns_fit():
    """Replays the engine for the three reporting steps with the row's own numbers (trust.css): from a 900px window
    up the band holds three tiles of 22ch plus chrome (at 26ch the steps stacked at 1000px, three full-width cards of
    one centered line each); at 768px it does not, and because two columns are off for three even tiles the steps
    then sit one per row: never three squeezed columns, never 2 + 1."""
    row = _rule('trust.css', '.trust-steps')
    text = float(re.search(r'--tile-text: ([\d.]+)ch', row).group(1))
    assert '--tile-chrome: calc(2 * clamp(16px, 1.8vw, 28px) + 2px)' in row and '--grid-gap: clamp(20px, 2.6vw, 56px)' in row
    assert 'overflow-x: clip' in row, 'the first card of every row loses its connector at the row edge'

    def columns(viewport: float, container: float) -> int:
        font = _px(viewport, 16, 0.28, 21, base=14.4)             # --fs-base: clamp(1rem, 0.9rem + 0.28vw, 1.3125rem)
        ch = 0.566 * font                                         # Barlow's zero
        chrome = 2 * _px(viewport, 16, 1.8, 28) + 2
        gap = _px(viewport, 20, 2.6, 56)
        tile = text * ch + chrome
        fits = [k for k in (3, 1) if k * tile + (k - 1) * gap <= container]      # 2 is switched off (grid--even)
        return max(fits)

    assert columns(1440, 1320) == 3 and columns(1920, 1680) == 3 and columns(2560, 2080) == 3
    assert columns(1000, 920) == 3 and columns(900, 828) == 3
    assert columns(768, 707) == 1 and columns(390, 358) == 1
    connector = _rule('trust.css', '.trust-step:not(:first-child)::before')
    # one pixel short of the clip edge, so a stacked card never shows the end of a connector beside it
    assert 'inset-inline-end: calc(100% + var(--space-2) + 1px)' in connector
    assert 'width: calc(var(--grid-gap) - var(--space-2) - 1px)' in connector
    assert not any('::after' in sel and '.trust-step' in sel for _c, sel, _b in _rules('trust.css')), 'no connector that assumes a column count'


# ------------------------------------------------------------------------------------------------ rendered pages
def test_rendered_rows_ride_on_the_engine(app, client):
    safety = client.get('/safety').get_data(as_text=True)
    assert '<ol class="trust-steps grid grid--even">' in safety and '<ul class="grid trust-principles">' in safety
    access = client.get('/accessibility').get_data(as_text=True)
    assert '<ol class="trust-steps trust-steps--dark grid grid--even">' in access
    assert '<ul class="icon-row grid trust-points">' in access and 'icon-row--stack' not in access
    assert '<div class="contact-info grid grid--max-2">' in client.get('/contact').get_data(as_text=True)
    assert '<ul class="grid grid--center privacy-points">' in client.get('/privacy').get_data(as_text=True)
    missing = client.get('/no-such-page')
    assert missing.status_code == 404
    assert '<div class="grid grid--center error-help-grid">' in missing.get_data(as_text=True)
    sponsor = client.get('/contact/sponsor').get_data(as_text=True)
    assert '<div class="grid sponsor-ways-grid">' in sponsor
    do_login(client)
    # the gift tiers are a short-sentence family: a lone third tier keeps the column width and is centered (lead's
    # decision, repair round 2), so the largest amount is not drawn as a wider, emphasized card
    resp = client.get('/donate')
    assert resp.status_code == 200, 'the hidden donate page renders as a preview to a signed-in user'
    donate = resp.get_data(as_text=True)
    assert 'id="amounts"' in donate and donate.count('class="card card--accent-gold icon-card trust-tier"') >= 2, \
        'the gift tiers render in the signed-in preview (default database)'
    assert '<ul class="grid grid--center trust-tiers">' in donate
    flyer = client.get('/volunteer/flyer').get_data(as_text=True)
    assert '<ul class="sheet-stats grid">' in flyer or 'sheet-stats' not in flyer
    assert '<div class="sheet-role-cols grid">' in flyer or 'sheet-role-cols' not in flyer
    assert '<ol class="grid grid--even">' in flyer or 'sheet-steps' not in flyer
    one = client.get('/sponsor/one-pager').get_data(as_text=True)
    assert '<ul class="sheet-stats grid">' in one or 'sheet-stats' not in one
    assert re.search(r'<section class="sheet-section sheet-ways">\s*<h2[^>]*>[^<]*</h2>\s*<ul class="grid">', one)


def test_paper_keeps_its_rows():
    """On paper the sheet rows are grids again (the engine's flex rows are for the screen), one row each."""
    css = (PAGES / 'collateral.css').read_text(encoding='utf-8').replace('\r\n', '\n')
    paper = css[css.index('@media print {'):]
    for rule in ('.sheet-stats { display: grid; grid-template-columns: none; grid-auto-flow: column;',
                 '.sheet-role-cols { display: grid; grid-template-columns: repeat(3, 1fr);',
                 '.sheet-steps ol { display: grid; grid-auto-flow: column;',
                 '.sheet-split:not(:has(> .sheet-promise)) .sheet-ways ul { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));'):
        assert rule in paper, rule


def test_sign_in_points_stay_a_list_on_phones():
    """Three icon-over-text tiles across a phone left each sentence a 12 to 15 character column (three lines each). The
    points are one list at every width: an icon and one line."""
    css = _css(PAGES / 'auth.css')
    assert 'repeat(3, minmax(0, 1fr))' not in css
    for ctx, sel, body in _rules('auth.css'):
        if sel == '.auth-points li':
            assert 'flex-direction: column' not in body, ctx
    html = (TEMPLATES / 'auth' / 'login.html').read_text(encoding='utf-8')
    assert '<ul class="auth-points">' in html


def test_a_long_custom_page_title_wraps_in_the_breadcrumb_instead_of_being_cut():
    """R4: nothing cut off. Staff may type a long page title; the shared breadcrumb cuts its current crumb with an
    ellipsis (the tile audit counted it clipped from 320 to 820px). On a custom page the crumb wraps under itself and
    "Home" stays level with its first line; the separator still belongs to the crumb before it (one flex line)."""
    crumb = _rule('cms.css', '.custom-page-head .breadcrumb li:last-child > [aria-current]')
    assert 'white-space: normal' in crumb and 'overflow: visible' in crumb and 'text-overflow: clip' in crumb
    assert 'align-items: baseline' in _rule('cms.css', '.custom-page-head .breadcrumb ol')
    assert 'flex-wrap: nowrap' in _rule('styles.css', '.breadcrumb ol')


def test_the_steps_row_clips_a_space_outside_the_cards():
    """The steps row clips sideways (that removes the connector of the first card of each row), a space-2 outside the
    cards so their shadows stay whole. The margin and padding must outrank the list reset ol[class] { padding: 0;
    margin: 0 } in styles.css: on a single class they lost, and the spacing audit found the cards flush with the clip."""
    assert 'overflow-x: clip' in _rule('trust.css', '.trust-steps')
    row = _rule('trust.css', 'ol.trust-steps')
    assert 'margin-inline: calc(-1 * var(--space-2))' in row and 'padding-inline: var(--space-2)' in row


def test_accessibility_points_start_their_titles_on_one_line():
    """VB-08: the 'What the target covers' points were centered in their row, so a point whose text took three lines
    sat its title about 15px above its neighbour's. Every point starts at the top, so titles side by side line up."""
    assert 'align-items: flex-start' in _rule('trust.css', '.trust-points > li')


def test_contact_topic_chips_wrap_greedily_on_a_phone():
    """VA1-07: in the phone-width form two chips share a row and their words may wrap inside a chip, greedily (tile
    rule R3): the literal text-wrap: balance on the chip text is gone."""
    chips = [body for ctx, sel, body in _rules('contact.css') if sel == '.contact-topic-chip' and 'white-space: normal' in body]
    assert chips and all('white-space: normal' in b and 'text-wrap' not in b for b in chips)
