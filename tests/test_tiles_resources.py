"""Fluid tiles on the Resources group: Team Resources, the Document Library, Merch, Calendar, and Search.

Owner: "Fix all tiles to have dynamic widths, flexible number of columns, flexible sentence length without early
wrapping". tests/test_fluid_tiles.py holds the shared engine; these tests hold what the pages of this group do with it:

  R1  no tile family of these pages keeps a pixel width or a width a viewport breakpoint sets;
  R2  every row declares the text column it promises (--tile-text, in ch) and the container decides the columns.
      Where a family changes its look when it stacks (compact picture rows, a figure beside its label), the switch is a
      container query that repeats the engine's own sum, so the two can never disagree;
  R3  text inside the tiles wraps greedily: no balance, no pretty, no ch cap narrower than the tile.

The rendered pages are measured by the tile audit (20 widths, both databases). These checks replay the stylesheet's
own numbers so the decisions cannot drift.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import do_login
from test_fluid_tiles import _layout, _switches

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
PAGES = CSS_DIR / 'pages'
TEMPLATES = ROOT / 'app' / 'templates'
CH = 0.566          # the advance of "0" in Barlow, in em (tiles-spec.md): 1ch of body text


def _css(name: str) -> str:
    path = CSS_DIR / name if name == 'styles.css' else PAGES / name
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)


def _rule(css: str, selector: str) -> str:
    m = re.search(r'(?:^|[};])\s*' + re.escape(selector) + r' \{([^}]*)\}', css)
    assert m, selector
    return m.group(1)


def _token(name: str) -> str:
    m = re.search(r'--' + re.escape(name) + r':\s*([^;]+);', _css('styles.css'))
    assert m, name
    return m.group(1).strip()


def _px(value: str, vw: float) -> float:
    """A CSS length expression in px at a viewport width: calc, clamp, min, max, var(--token), px, rem, vw, and ch
    (of body text: the fluid base size times the advance of a zero)."""
    for _ in range(6):                                           # tokens may name tokens
        value = re.sub(r'var\(--([\w-]+)\)', lambda m: '(' + _token(m.group(1)) + ')', value)
    assert 'var(' not in value, value
    base = _eval(_token('fs-base'), vw, 0)
    return _eval(value, vw, CH * base)


def _eval(value: str, vw: float, ch: float) -> float:
    expr = value.replace('calc(', '(').replace('clamp(', '_clamp(')
    expr = re.sub(r'(\d+(?:\.\d+)?)px', r'\1', expr)
    expr = re.sub(r'(\d+(?:\.\d+)?)rem', r'(\1*16)', expr)
    expr = re.sub(r'(\d+(?:\.\d+)?)vw', r'(\1*VW/100)', expr)
    expr = re.sub(r'(\d+(?:\.\d+)?)ch', r'(\1*CHPX)', expr)
    assert re.fullmatch(r'[\d\s.+\-*/(),_a-zA-Z]*', expr), expr
    return float(eval(expr, {'__builtins__': {}}, {      # noqa: S307 (a stylesheet value of this repository, checked above)
        '_clamp': lambda lo, mid, hi: max(lo, min(mid, hi)), 'min': min, 'max': max, 'VW': vw, 'CHPX': ch}))


def _query(css: str, prelude: str) -> str:
    """The length a container query compares the box to: '@container name (width < LENGTH) {'."""
    start = css.index(prelude) + len(prelude)
    depth, end = 1, start
    while depth:
        depth += {'(': 1, ')': -1}.get(css[end], 0)
        end += 1
    return css[start:end - 1]


VIEWPORTS = range(320, 2561, 20)


# ------------------------------------------------------------------------------------------- R1 and R2: the page sheets
def test_no_tile_family_of_these_pages_is_sized_by_the_viewport_or_in_pixels():
    """What the tile audit named on these pages before the conversion: calendar months at one pixel width (300px
    basis, 440px cap), search results on a 540px minimum, and seven --cols or --cap rules under viewport breakpoints."""
    for name in ('resources.css', 'merch.css', 'calendar.css', 'search.css', 'faq.css'):
        css = _css(name)
        assert not re.search(r'--(?:cols|cap)\s*:', css), f'{name} still writes the old column properties'
        assert not re.search(r'auto-fi(?:t|ll), minmax\([^)]*\d+px', css), f'{name}: a pixel minimum for a row of tiles'
    calendar = _css('calendar.css')
    assert '300px' not in calendar and '440px' not in calendar
    assert 'flex:' not in _rule(calendar, '.cal-month') and 'max-width' not in _rule(calendar, '.cal-month')
    assert '540px' not in _css('search.css')
    resources = _css('resources.css')
    # (the page-head picture keeps its own 1920px rule: a picture, not a tile)
    for old in ('.documents-list:has(> .documents-group:not(.is-filtered-out) ~ .documents-group:not(.is-filtered-out)) { display: block; columns: 2; ',
                '@media (max-width: 479.98px)', '@media (min-width: 1280px)', '#resources-grid', '.resources-start--row .steps { grid-auto-flow'):
        assert old not in resources, old
    for ctx, body in re.findall(r'(@media[^{]*(?:min|max)-width[^{]*)\{((?:[^{}]|\{[^{}]*\})*)\}', resources):
        # (a document row keeps its own inner columns from 640px: the parts of one row, not a count of tiles)
        assert not re.search(r'\.resources-(grid|programs|start|costs|grants)\b[^{]*\{[^}]*(grid-template-columns|grid-auto-flow|--tile-)', body) \
            and not re.search(r'\.documents-list\b[^{]*\{[^}]*(?<![-\w])columns:', body), \
            f'a viewport breakpoint sets the columns of a tile family: {ctx.strip()}'
    merch = _css('merch.css')
    for old in ('@media (min-width: 600px)', '@media (max-width: 599.98px)', '@media (min-width: 1100px)', '@media (min-width: 520px)'):
        assert old not in merch, old
    search = _css('search.css')
    assert '@media (max-width: 959.98px)' not in search and '.search-links-grid { --cap' not in search


@pytest.mark.parametrize('sheet, selector, text, ceiling', [
    ('resources.css', '.resources-grid', '32ch', None),              # "Free browser-based CAD for student teams."
    ('resources.css', '.resources-programs', '28ch', None),          # "FIRST Robotics Competition" in the title's type
    ('resources.css', '.resources-start-steps .steps', '22ch', '1'),  # a list until the box holds every step across
    ('resources.css', '.resources-costs-grid', '22ch', None),        # "FIRST LEGO LEAGUE CHALLENGE" in small capitals
    ('resources.css', '.resources-grants-grid', '34ch', None),      # "School, community, and independent teams" beside its check
    ('merch.css', '.merch-cats', '24ch', '3'),
    ('merch.css', '.merch-uses', '16ch', None),                      # "Volunteer meals" in the label's larger type
    ('merch.css', '.merch-pair', '40ch', None),
    ('calendar.css', '.cal-months', '36ch', None),                   # "21 WRRF Workshop Series 2026: Hardware Day"
    ('search.css', '.result-list.tiles', '44ch', '3'),
    ('search.css', '.search-links-grid', '22ch', None),              # "Dates, rules, and registration"
])
def test_every_row_declares_the_text_column_it_promises(sheet, selector, text, ceiling):
    rule = _rule(_css(sheet), selector)
    assert f'--tile-text: {text}' in rule, f'{selector} does not declare --tile-text: {text}'
    if ceiling:
        assert f'--tile-max-cols: {ceiling}' in rule


def test_the_templates_put_these_rows_on_the_engine(app, client):
    do_login(client)                                               # signed in: the hidden team grants preview too
    html = client.get('/resources').get_data(as_text=True)
    # grid--center (lead's decision, repair round 2): a lone last card keeps the column width and sits centered
    for markup in ('<div class="grid grid--center resources-grid" id="resources-grid"', '<div class="grid grid--max-3 grid--center resources-programs">',
                   '<ol class="steps grid">', '<div class="grid grid--min-sm stats stats--tiles resources-costs-grid">',
                   '<div class="grid grid--max-3 grid--center resources-grants-grid">', '<div class="resources-start-box">'):
        assert markup in html, markup
    merch = client.get('/merch').get_data(as_text=True)
    assert re.search(r'<div class="merch-cats-box">\s*<div class="grid merch-cats">', merch)
    assert '<ul class="grid grid--min-sm merch-uses">' in merch and 'class="grid grid--max-2 merch-pair' in merch
    assert '<ol class="result-list search-page-results tiles" id="search-results">' in client.get('/search?q=calgames').get_data(as_text=True)
    assert 'class="grid grid--min-sm grid--max-3 search-links-grid"' in client.get('/search').get_data(as_text=True)
    calendar = (TEMPLATES / 'pages' / 'calendar.html').read_text(encoding='utf-8')
    assert '<ol class="cal-months tiles">' in calendar


# ----------------------------------------------------------------- R2: the layout a row gets, replayed from the sheets
# container width of a full-width band at a viewport (tiles-spec.md, section 3.1)
BAND = {390: 358, 768: 707, 1000: 920, 1280: 1178, 1440: 1320, 1920: 1680, 2560: 2080}


def _rows(n: int, vw: int, text_ch: float, chrome: str, max_cols: int, container: float | None = None) -> list[int]:
    off, lone = _switches()
    tile_min = _px(f'calc({text_ch}ch + {chrome})', vw)
    return _layout(n, container or BAND[vw], tile_min, _px('var(--grid-gap)', vw), max_cols, off, lone)


def test_resource_cards_follow_the_container_and_keep_a_sentence_on_one_line():
    """Thirteen cards: one per row on a phone, two across in a narrow desktop window (the three-across squeeze at
    1000px is what broke lines early), three from a laptop, four on the widest screens. In every state with two or
    more columns the text column is at least the 32ch the row promises."""
    card = '2 * var(--pad-card)'
    assert _rows(13, 390, 32, card, 4) == [1] * 13
    assert _rows(13, 1000, 32, card, 4) == [2, 2, 2, 2, 2, 2, 1]
    assert _rows(13, 1280, 32, card, 4) == [3, 3, 3, 2, 2]
    assert _rows(13, 1920, 32, card, 4) == [3, 3, 3, 2, 2]
    assert _rows(13, 2560, 32, card, 4) == [4, 4, 3, 2]
    for vw, width in BAND.items():
        cols = _rows(13, vw, 32, card, 4)[0]
        gap, pad = _px('var(--grid-gap)', vw), _px('var(--pad-card)', vw)
        column = (width - (cols - 1) * gap) / cols - 2 * pad
        assert cols == 1 or column >= _px('32ch', vw) - 0.5, (vw, cols, column)


def test_a_live_filter_never_leaves_a_narrow_and_a_wide_card_side_by_side():
    """The equal-row and lone-tile switches count every child, also the cards a live filter hides (main.js sets
    .is-filtered-out): with "Events" chosen on Resources, three visible cards sat as one narrow and one wide card. While
    any tile is filtered out both switches are off, so every card that shows has one width."""
    css = _css('styles.css')
    rows = ':is(.tiles, .grid, .card-grid, .social-grid, .person-grid, .stat-strip, .gallery, .sponsor-grid, .faq-grid, .admin-grid)'
    off = _rule(css, rows + ':has(> .is-filtered-out):has(> .is-filtered-out)')
    tiles = _rule(css, rows + ':has(> .is-filtered-out) > :nth-child(n):nth-child(n)')
    for k in range(2, 9):
        assert f'--_d{k}: initial' in off and f'--_x{k}: initial' in tiles, k
    # (the doubled pseudo-classes outrank every count rule above them: (0,2,0) and more against (0,1,0) and (0,2,0))
    assert css.index(rows + ':has(> .is-filtered-out)') > css.index(rows + ':has(> :last-child:nth-child(8n + 9))')
    assert "row.classList.toggle('is-filtered-out', !ok)" in (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')


def test_three_program_cards_sit_three_across_where_every_name_keeps_one_line():
    """Three across at 1000px left 260px for "FIRST Robotics Competition" (268px): the name broke in two in one card
    of three. The row now waits until three cards of 28ch fit (a laptop), and up to there the third card sits centered
    under the other two at their width (grid--center: a lone last card is never stretched across the row)."""
    card = '2 * var(--pad-card)'
    assert _rows(3, 390, 28, card, 3) == [1, 1, 1]
    assert _rows(3, 768, 28, card, 3) == [2, 1]          # the third card on its own row, centered at the column width
    assert _rows(3, 1000, 28, card, 3) == [2, 1]
    assert _rows(3, 1280, 28, card, 3) == [3]
    assert _rows(3, 2560, 28, card, 3) == [3]


def test_calendar_months_share_a_row_capped_in_ch_not_in_pixels():
    """Two busy months: one per row while the row cannot hold two pills of typical length on one line, then side by
    side. The ROW is capped at as many tiles of 46ch as it holds (one, two, or three months), so the tiles still
    fill their share and no month keeps a pixel width."""
    css = _css('calendar.css')
    chrome = re.search(r'--tile-chrome: ([^;]+);', _rule(css, '.cal-months')).group(1)
    assert chrome == 'calc(2 * var(--space-4) + 27px)'              # the tile padding, then the pill's padding and border
    for n, cap in ((1, 'var(--cal-month-max)'), (2, 'calc(2 * var(--cal-month-max) + var(--grid-gap))'),
                   (3, 'calc(3 * var(--cal-month-max) + 2 * var(--grid-gap))')):
        assert f'max-inline-size: {cap}' in _rule(css, f'.cal-months:has(> :last-child:nth-child({n}))')
    assert 'margin-inline: auto' in _rule(css, '.tiles.cal-months')     # two classes: ol[class] { margin: 0 } outranks one
    for vw, want in ((390, [1, 1]), (768, [1, 1]), (1000, [2]), (1440, [2]), (2560, [2])):
        row = min(BAND[vw], _px('calc(2 * 46ch + var(--grid-gap))', vw))
        assert _rows(2, vw, 36, chrome, 4, container=row) == want, vw


def test_search_results_sit_one_two_or_three_across_by_the_container():
    css = _css('search.css')
    chrome = re.search(r'--tile-chrome: ([^;]+);', _rule(css, '.result-list.tiles')).group(1)
    assert 'display: flex' in _rule(css, '.result-list.tiles'), 'the base .result-list (a grid) comes after the engine'
    off, lone = _switches()
    for vw, cols in ((390, 1), (1000, 1), (1280, 2), (1920, 2), (2560, 3)):
        tile_min = _px(f'calc(44ch + {chrome})', vw)
        rows = _layout(33, BAND[vw], tile_min, _px('var(--space-3)', vw), 3, off, lone)
        assert rows[0] == cols, (vw, rows)
        assert rows[-1] == cols or cols == 2, 'only at two columns does a lone last result take the row'


# ------------------------------------------------- R2: a family that changes its look when it stacks asks its container
def _same_sum(threshold: str, tiles: int, text_ch: float, chrome: str, gap: str = 'var(--grid-gap)'):
    """The container query's length is the engine's own sum for `tiles` columns at every viewport: the row stacks in
    exactly the state the query styles."""
    for vw in VIEWPORTS:
        engine = tiles * _px(f'calc({text_ch}ch + {chrome})', vw) + (tiles - 1) * _px(gap, vw)
        assert abs(_px(threshold, vw) - engine) < 0.01, (vw, _px(threshold, vw), engine)


def test_merch_cards_are_three_across_or_compact_rows_never_two_and_one():
    """Three picture cards: the old viewport rules were "three across from 600px" (174px cards) and "compact rows
    under 600px". Now the box decides: while three cards of 24ch fit, the engine seats them; below that sum the same
    query sets the ceiling to one and turns each card into a compact row, so a lone full-width picture cannot occur."""
    css = _css('merch.css')
    assert '.merch-cats-box { container: merch-cats / inline-size; }' in css
    _same_sum(_query(css, '@container merch-cats (width < '), 3, 24, '2 * var(--pad-card)')
    block = css[css.index('@container merch-cats (width < '):]
    block = block[:block.index('\n}')]
    assert '.merch-cats { --tile-max-cols: 1; }' in block
    assert re.search(r'\.merch-card \{ display: grid; grid-template-columns: clamp\(88px, \d+cqi, \d+px\) minmax\(0, 1fr\)', block)
    assert _rows(3, 1000, 24, '2 * var(--pad-card)', 3) == [3]


def test_cost_tiles_stack_with_the_figure_beside_the_label_exactly_when_two_no_longer_fit():
    css = _css('resources.css')
    assert 'container: resources-costs / inline-size' in _rule(css, '.resources-costs')
    small = _rule(_css('styles.css'), '.tiles--sm, .grid--min-sm, .stat-strip')
    chrome = re.search(r'--tile-chrome: ([^;]+);', small).group(1)             # the stat tile's own padding
    _same_sum(_query(css, '@container resources-costs (width < '), 2, 22, chrome)
    assert _rows(4, 1000, 22, chrome, 6) == [2, 2] and _rows(4, 1280, 22, chrome, 6) == [4]
    block = css[css.index('@container resources-costs (width < '):]
    block = block[:block.index('\n}')]
    assert '.resources-costs-grid { --tile-max-cols: 1; }' in block
    assert 'grid-template-columns: minmax(0, 6.5rem) minmax(0, 1fr)' in block


def test_quick_link_cards_stack_exactly_when_two_no_longer_fit():
    css = _css('search.css')
    _same_sum(_query(css, '@container search-links (width < '), 2, 22, '2 * var(--pad-card)')


def test_merch_uses_turn_into_compact_rows_exactly_when_two_no_longer_fit():
    css = _css('merch.css')
    assert 'container: merch-uses / inline-size' in _rule(css, '.merch-uses')
    small = _rule(_css('styles.css'), '.tiles--sm, .grid--min-sm, .stat-strip')
    chrome = re.search(r'--tile-chrome: ([^;]+);', small).group(1)
    _same_sum(_query(css, '@container merch-uses (width < '), 2, 16, chrome)
    assert _rows(4, 390, 16, chrome, 6) == [2, 2]                  # two and two on a phone, four across on a tablet
    assert _rows(4, 1000, 16, chrome, 6) == [4]


def test_start_steps_run_across_only_where_every_step_fits_and_never_two_and_one():
    """Three numbered steps beside the join card: a list (ceiling one) until the box holds all of them across in
    three quarters of its width. The query uses the engine's sum at its largest number column and gap, so at every
    viewport the steps fit when the ceiling lifts."""
    css = _css('resources.css')
    steps = _rule(css, '.resources-start-steps .steps')
    assert '--tile-max-cols: 1' in steps and 'row-gap: var(--space-5)' in steps
    number = re.search(r'--tile-chrome: ([^;]+);', _rule(_css('styles.css'), '.steps:is(.grid, .tiles)')).group(1)
    assert '@container resources-start (min-width: calc(88ch + 440px)) {' in css
    assert '@container resources-start (min-width: calc(66ch + 310px)) {' in css
    assert '@container resources-start (min-width: calc(60ch + 120px)) {' in css
    for vw in VIEWPORTS:
        gap = _px('var(--grid-gap)', vw)
        column = 0.75 * _px('calc(88ch + 440px)', vw) - gap / 4      # the steps' share of the box at the query's width
        assert column >= 3 * _px(f'calc(22ch + {number})', vw) + 2 * gap, vw
        alone = _px('calc(66ch + 310px)', vw)                        # no join card: the whole box
        assert alone >= 3 * _px(f'calc(22ch + {number})', vw) + 2 * gap, vw
    # beside the join card (7 to 5) the longest default step keeps one line: 34.3ch of text plus the number column
    for vw in VIEWPORTS:
        box_px = _px('calc(60ch + 120px)', vw)
        column = 7 / 12 * (box_px - _px('clamp(22px, 3.4vw, 64px)', vw)) - _px(number, vw)
        assert column >= _px('34.3ch', vw) or vw > 1000, (vw, column)


def test_merch_pair_moves_its_icon_by_the_width_of_the_row():
    css = _css('merch.css')
    assert 'container: merch-pair / inline-size' in _rule(css, '.merch-pair')
    m = re.search(r'@container merch-pair \(\(min-width: (calc\(.*?\))\) and \(width < (calc\(.*?\))\)\) or \(min-width: (calc\(.*?\))\) \{', css)
    assert m, 'the icon stands beside the text in two states: one wide card per row, or two wide cards per row'
    one, pair, two = m.groups()
    icon = re.search(r'--tile: ([^;]+);', _rule(_css('styles.css'), '.icon-tile--lg')).group(1)
    card = f'40ch + 2 * var(--pad-card) + {icon} + var(--space-5)'      # a card that keeps 40ch of text beside its icon
    for vw in VIEWPORTS:
        assert abs(_px(one, vw) - _px(f'calc({card})', vw)) < 0.01, vw
        assert abs(_px(pair, vw) - (2 * _px('calc(40ch + 2 * var(--pad-card))', vw) + _px('var(--grid-gap)', vw))) < 0.01, vw
        assert abs(_px(two, vw) - (2 * _px(f'calc({card})', vw) + _px('var(--grid-gap)', vw))) < 0.01, vw


def test_document_folders_run_in_two_columns_by_the_width_of_the_list():
    css = _css('resources.css')
    several = '.documents-list:has(> .documents-group:not(.is-filtered-out) ~ .documents-group:not(.is-filtered-out))'
    assert 'columns: 2 70ch' in _rule(css, several)
    # one column on a laptop, two on a very wide screen: two columns need 140ch and the gap between them
    need = lambda vw: _px('calc(140ch + var(--space-8))', vw)     # noqa: E731
    assert need(1440) > BAND[1440] and need(1920) <= BAND[1920] and need(2560) <= BAND[2560]


def test_the_preview_notice_and_the_empty_library_share_one_width(app, client):
    """VB-10: signed in, an empty library showed a full-width preview notice over a 68ch empty box. Above the empty box
    the notice takes the same 68ch, in the box's own font (its small type is on the text inside it)."""
    css = _css('resources.css')
    assert 'width: min(100%, 68ch)' in _rule(css, '.documents-empty-box')
    notice = _rule(css, '.documents-preview:has(~ .documents-empty)')
    assert 'width: min(100%, 68ch)' in notice and 'font-size: inherit' in notice and 'font-style: normal' in notice
    assert 'font-size: var(--fs-sm)' in _rule(css, '.documents-preview:has(~ .documents-empty) > span')
    html = (ROOT / 'app' / 'templates' / 'pages' / 'documents.html').read_text(encoding='utf-8')
    assert "<p class=\"staff-hint documents-preview\">{{ icon('eye-off', 18) }} <span>{{ blocks.documents_preview_note }}</span></p>" in html


# ---------------------------------------------------------------------------------------------- R3: wrapping policy
def test_tile_text_on_these_pages_wraps_greedily():
    """The rules the tile audit named: balance on resource cards, steps, captions, the grants cards, the empty
    library box, the staff preview notes, the merch pair, the next-event title, the calendar pills, and every search
    snippet (220 early wraps on one page); pretty on the library title and description; a 70ch cap on the
    description inside a row twice as wide."""
    for name in ('resources.css', 'merch.css', 'calendar.css', 'faq.css'):
        assert not re.search(r'text-wrap(?:-style)?:\s*(?:balance|pretty)', _css(name)), name
    search = _css('search.css')
    assert re.findall(r'([^{}]+)\{[^{}]*text-wrap:\s*balance', search)[0].strip() == 'ul.search-suggest-list', \
        'only the centered row of suggestion chips (outside every tile) balances its rows'
    assert len(re.findall(r'text-wrap:\s*(?:balance|pretty)', search)) == 1
    assert 'text-wrap' not in _rule(search, '.result-snippet')
    calendar = _css('calendar.css')
    assert 'text-wrap' not in _rule(calendar, '.cal-pill') and 'text-wrap' not in _rule(calendar, '.cal-next-title')
    resources = _css('resources.css')
    desc = _rule(resources, '.documents-desc')
    assert 'max-width' not in desc and 'text-wrap' not in desc and '-webkit-line-clamp: 4' in desc
    assert '.documents-name .doc-title { text-wrap' not in resources
    assert 'text-wrap' not in _rule(resources, '.documents-name .chip')
    assert '.documents-empty-box > p' not in resources
    assert 'text-wrap' not in _rule(resources, '.documents-preview, .resources-preview')
    assert 'text-wrap' not in _rule(_css('merch.css'), '.merch-pair-card > p')
    # centered notes that stand outside every tile still balance, through the shared switch a tile turns off
    for sheet, selector in (('resources.css', '.resources-first-note, .documents-first-note'),
                            ('resources.css', '.resources-costs-note'), ('calendar.css', '.cal-subscribe .lead')):
        assert 'text-wrap: var(--wrap-display, balance)' in _rule(_css(sheet), selector), selector


def test_the_grants_facts_share_one_label_column_sized_by_the_longest_label():
    """ "Limit per Team" broke in two in a fixed 34 percent column of a narrow card (the audit's squeezed finding)."""
    css = _css('resources.css')
    facts = _rule(css, '.resources-grants-facts')
    assert 'grid-template-columns: fit-content(50%) minmax(0, 1fr)' in facts
    row = _rule(css, '.resources-grants-facts > div')
    assert 'grid-column: 1 / -1' in row and 'grid-template-columns: subgrid' in row
