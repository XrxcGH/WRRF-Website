"""Guards for the fluid tile system.

Owner: "Why do some tiles wrap their text early?" (the Judge role card broke "Interview teams and" / "choose awards."
with room to spare) and then "Fix all tiles to have dynamic widths, flexible number of columns, flexible sentence
length without early wrapping".

The rules these tests hold in place:
  R1  dynamic widths: a tile's width is a share of its row, never a fixed pixel width or a width a breakpoint sets.
  R2  the column count follows the CONTAINER: as many tiles as fit a minimum declared in font units (--tile-text in
      ch), up to a ceiling (--tile-max-cols), with equal rows; in a plain row a tile left alone on the last line takes
      the whole row, and a centered row (grid--center, tiles--center, person-grid) keeps a lone last tile at the
      column width, centered.
  R3  no early wrap: inside a tile a line never breaks while the next word still fits, so tile text wraps greedily
      (no text-wrap: pretty or balance, no ch cap on the text narrower than its tile).

The rendered pages are measured by the tile audit (20 widths, both databases). These checks hold the CSS and markup
decisions so they do not drift back: they read the stylesheets, replay the engine's own rules, and render key pages.
Two budgets at the end of the file count what the page stylesheets still carry from the old system; they only go down.
"""
from __future__ import annotations

import math
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from conftest import do_login

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
STYLES = CSS_DIR / 'styles.css'
PAGES = CSS_DIR / 'pages'
TEMPLATES = ROOT / 'app' / 'templates'
MAIN_JS = ROOT / 'public' / 'assets' / 'js' / 'main.js'

# every class that is a tile row on the engine: the two names and the legacy aliases that keep working
ROW_CLASSES = ('tiles', 'grid', 'card-grid', 'social-grid', 'person-grid', 'stat-strip', 'gallery', 'sponsor-grid', 'faq-grid',
               'admin-grid')
MAX_K = 8            # the largest column count the engine can make
MAX_N = 24           # the largest tile count with its own equal-rows rule


def _css(path: Path) -> str:
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)


def _blocks(css: str, ctx: str = ''):
    """(at-rule context, selector, declarations) for every style rule, with @media and @container wrappers kept as context."""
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


def _rules(path: Path):
    return list(_blocks(_css(path)))


def _rule(path: Path, selector: str) -> str:
    found = [body for _ctx, sel, body in _rules(path) if sel == selector]
    assert found, f'no rule for {selector} in {path.name}'
    return ' '.join(found)


def _decl(body: str, prop: str) -> list[str]:
    return [v.strip() for v in re.findall(r'(?:^|[;\s])' + re.escape(prop) + r':\s*([^;]+)', body)]


def _engine_rules():
    """The engine's own rules: every rule whose selector starts with the row list."""
    out = [(ctx, sel, body) for ctx, sel, body in _rules(STYLES) if sel.startswith((':is(.tiles, .grid,', ':where(.tiles, .grid,'))]
    assert len(out) > 30, 'the fluid tile engine is missing from styles.css'
    return out


def _row_list() -> str:
    return ':is(' + ', '.join('.' + c for c in ROW_CLASSES) + ')'


# ------------------------------------------------------------------------------------------------ R2: the engine
def test_the_engine_reads_its_container_and_no_breakpoint():
    """The columns come from a flex-basis formula on the tiles. No media query, no container query, and no
    container-type (the engine needs none, so a row adds no containment to what it holds)."""
    for ctx, sel, body in _engine_rules():
        assert ctx == '', f'engine rule inside {ctx}: {sel}'
        assert 'container-type' not in body and 'container:' not in body, sel
    row = _rule(STYLES, _row_list())
    for declaration in ('display: flex', 'flex-wrap: wrap', 'gap: var(--grid-gap)',
                        '--tile-text: 28ch', '--tile-chrome: calc(2 * var(--pad-card))',
                        '--tile-min: calc(var(--tile-text) + var(--tile-chrome))', '--tile-max-cols: 4', '--tile-max: none'):
        assert declaration in row, declaration
    tile = _rule(STYLES, _row_list() + ' > *')
    assert 'min-width: 0' in tile
    basis = tile[tile.index('flex: 1 1 calc(min(100%,'):]
    for k in range(2, MAX_K + 1):
        # a tile at k columns, unless k does not fit the container, is over the ceiling, or is switched off for this count
        assert f'max((100% - {k - 1} * var(--grid-gap)) / {k}, var(--_q{k}), var(--_x{k}, 0px))' in basis, k
        penalty = _decl(tile, f'--_q{k}')[0]
        assert f'({k} * var(--tile-min) + {k - 1} * var(--grid-gap) - 100%) * 9999' in penalty, k
        assert f'({k} - var(--tile-max-cols)) * 99999px' in penalty and f'var(--_d{k}, 0px)' in penalty, k
    # an optional upper bound for one tile, at zero specificity so a tile's own max-width still wins
    assert 'max-inline-size: var(--tile-max)' in _rule(STYLES, ':where(' + ', '.join('.' + c for c in ROW_CLASSES) + ') > *')


def _switches():
    """The equal-rows and lone-tile rules as the stylesheet states them: {n: columns switched off}, and
    {k: (step, offset, last, reads)} for ":has(> :last-child:nth-child(step n + offset)) > the last `last` tiles"."""
    off, lone = {}, {}
    for _ctx, sel, body in _engine_rules():
        m = re.fullmatch(re.escape(_row_list()) + r':has\(> :last-child:nth-child\((\d+)\)\)', sel)
        if m:
            off[int(m.group(1))] = sorted(int(k) for k in re.findall(r'--_d(\d): 99999px', body))
        m = re.fullmatch(re.escape(_row_list()) + r':has\(> :last-child:nth-child\((\d+)n \+ (\d+)\)\) > (:last-child|:nth-last-child\(-n \+ (\d+)\))', sel)
        if m:
            x = re.fullmatch(r'\s*--_x(\d): (var\(--_q(\d)\)|99999px);\s*', body)
            assert x, sel
            lone[int(x.group(1))] = (int(m.group(1)), int(m.group(2)), int(m.group(4) or 1), int(x.group(3)) if x.group(3) else None)
    return off, lone


def test_equal_rows_and_lone_tile_rules_match_the_rule():
    """The generated block is checked against the rule it was generated from: for n tiles, a column count that adds
    no row is switched off; when a count leaves one tile over at k columns, the last k + 1 tiles step down a column."""
    off, lone = _switches()
    for n in range(3, MAX_N + 1):
        want = [k for k in range(2, min(MAX_K, n) + 1) if math.ceil(n / (k - 1)) == math.ceil(n / k)]
        assert off.get(n, []) == want, f'{n} tiles: columns switched off {off.get(n)} but the rule says {want}'
    assert lone[2] == (2, 3, 1, 3), 'at two columns the last tile of an odd count takes the row'
    for k in range(3, MAX_K + 1):
        assert lone[k] == (k, k + 1, k + 1, k + 1 if k < MAX_K else None), k


def _layout(n: int, width: float, tile_min: float, gap: float, max_cols: int, off, lone):
    """Replays the engine for n tiles in a container: the row lengths it produces (each tile's basis is the width at
    the largest usable column count; the browser then wraps the tiles)."""
    def fits(k):
        return k <= max_cols and k * tile_min + (k - 1) * gap <= width and k not in off.get(n, [])

    def stepped(k, i):                                   # is column count k switched off for tile i (1-based)?
        if k not in lone:
            return False
        step, offset, last, reads = lone[k]
        hit = n >= offset and (n - offset) % step == 0 and i > n - last
        return hit and (reads is None or not fits(reads))

    rows, used = [0], 0.0
    for i in range(1, n + 1):
        ks = [k for k in range(2, MAX_K + 1) if fits(k) and not stepped(k, i)]
        basis = (width - (max(ks) - 1) * gap) / max(ks) if ks else width
        if rows[-1] and used + gap + basis > width + 0.5:
            rows.append(0)
            used = 0.0
        used += basis + (gap if rows[-1] else 0)
        rows[-1] += 1
    return rows


@pytest.mark.parametrize('tile_min, max_cols', [(290, 4), (360, 4), (130, 6), (420, 3), (200, 8)])
def test_rows_are_balanced_at_every_width_and_count(tile_min, max_cols):
    """Replaying the stylesheet's own rules (plain rows) for 1 to 26 tiles in containers from 280 to 2200px: the first
    row holds the most tiles that fit and add a row's worth, no row is over the ceiling, and no tile is left alone under
    three or more columns (4 tiles sit 4 or 2 + 2, never 3 + 1; 7 at three columns sit 3 + 2 + 2)."""
    off, lone = _switches()
    gap = 20
    for width in range(280, 2201, 40):
        fit = max([k for k in range(1, max_cols + 1) if k * tile_min + (k - 1) * gap <= width] or [1])
        for n in range(1, 27):
            rows = _layout(n, width, tile_min, gap, max_cols, off, lone)
            label = f'{n} tiles in {width}px (minimum {tile_min}px, ceiling {max_cols}): {rows}'
            assert sum(rows) == n and max(rows) <= max_cols, label
            allowed = [k for k in range(1, fit + 1) if k == 1 or k > n or n > MAX_N or math.ceil(n / (k - 1)) > math.ceil(n / k)]
            assert rows[0] == min(n, max(allowed)), label
            assert all(a >= b for a, b in zip(rows, rows[1:])), label
            if len(rows) > 1 and rows[-1] == 1:
                assert rows[0] <= 2, 'a lone last tile under three or more columns: ' + label


CENTERED = ':is(.tiles--center, .grid--center, .person-grid) > :nth-child(n):nth-child(n):nth-child(n)'


def _bases(n: int, width: float, tile_min: float, gap: float, max_cols: int, off, lone):
    """The engine's own sum for every tile: flex-basis = min(100%, t2 ... t8), where tk is the width of a tile at k
    columns unless k does not fit, is over the ceiling, is switched off for n tiles (--_dk), or is stepped off for this
    tile by the no-lone-tile rule (--_xk reads the penalty of k + 1). The smallest usable term wins."""
    def fits(k):
        return k <= max_cols and k * tile_min + (k - 1) * gap <= width and k not in off.get(n, [])

    out = []
    for i in range(1, n + 1):
        terms = [width]
        for k in range(2, MAX_K + 1):
            stepped = False
            if k in lone:
                step, offset, last, reads = lone[k]
                stepped = n >= offset and (n - offset) % step == 0 and i > n - last and (reads is None or not fits(reads))
            if fits(k) and not stepped:
                terms.append((width - (k - 1) * gap) / k)
        out.append(min(terms))
    return out


def test_a_centered_row_keeps_every_tile_at_the_column_width():
    """Lead's decision (fluid tiles repair round 2, VB-02 and VA1-02): a lone last tile of a short-sentence family keeps
    one column width and sits centered under the others; it is never stretched. In grid--center, tiles--center, and
    .person-grid rows the no-lone-tile steps are off (every --_x back to initial, at a specificity above the step rules
    and after them), so for each column count from 2 to 6 and each tile count the lone rule applies to, the last tile
    has the same flex-basis as its siblings. The other rows keep decision 5 (the last tile takes the row at two
    columns, the last k + 1 tiles step down at three or more), and the equal-rows switches apply to both."""
    css = _css(STYLES)
    body = _rule(STYLES, CENTERED)
    for k in range(2, MAX_K + 1):
        assert f'--_x{k}: initial' in body, k
    assert '--_d' not in body, 'the equal-rows switches stay on in a centered row'
    # (0,4,0) like the step rules and the filter rule, and later in the file than all of them
    assert css.index(CENTERED) > css.index(_row_list() + ':has(> :last-child:nth-child(8n + 9))')
    assert css.index(CENTERED) > css.index(_row_list() + ':has(> .is-filtered-out) > :nth-child(n):nth-child(n)')
    assert 'flex-grow: 0' in _rule(STYLES, '.tiles--center > *, .grid--center > *, .person-grid > *')
    off, lone = _switches()
    gap, tile_min, checked = 20.0, 300.0, 0
    for k in range(2, 7):
        width = k * tile_min + (k - 1) * gap + 10                    # k columns fit, k + 1 do not
        step, offset, _last, _reads = lone[k]
        for n in range(offset, MAX_N + 1, step):
            if k in off.get(n, []):
                continue                                             # k is not in use for n tiles: no lone tile at k
            stretched = _bases(n, width, tile_min, gap, k, off, lone)
            centered = _bases(n, width, tile_min, gap, k, off, {})
            column = (width - (k - 1) * gap) / k
            label = f'{n} tiles at {k} columns'
            assert stretched[-1] > column + 1, 'the plain row still steps or stretches its last tile: ' + label
            assert centered[-1] == centered[0] == column, label
            assert len(set(centered)) == 1, 'every tile of a centered row has one width: ' + label
            checked += 1
    assert checked >= 20


def _specificity(sel: str) -> tuple[int, int, int]:
    """Specificity of the selector forms the engine uses: classes, pseudo-classes, :is() and :has() (each counts as
    its most specific argument), :where() (zero), and type selectors."""
    a = b = c = 0
    i = 0
    while i < len(sel):
        ch = sel[i]
        if sel.startswith((':is(', ':has(', ':where(', ':not('), i):
            name = sel[i + 1:sel.index('(', i)]
            depth, j = 1, sel.index('(', i) + 1
            start = j
            while depth:
                depth += {'(': 1, ')': -1}.get(sel[j], 0)
                j += 1
            inner = sel[start:j - 1]
            if name != 'where':
                parts, depth, cur = [], 0, ''
                for x in inner:
                    depth += {'(': 1, ')': -1}.get(x, 0)
                    if x == ',' and depth == 0:
                        parts.append(cur)
                        cur = ''
                    else:
                        cur += x
                parts.append(cur)
                best = max(_specificity(p.strip().lstrip('>').strip()) for p in parts)
                a, b, c = a + best[0], b + best[1], c + best[2]
            i = j
        elif ch == '#':
            a += 1
            i += 1
        elif ch in '.:[':
            b += 1
            i += 1
            if ch == '[':
                i = sel.index(']', i) + 1
            else:
                while i < len(sel) and (sel[i].isalnum() or sel[i] in '-_'):
                    i += 1
                if ch == ':' and i < len(sel) and sel[i] == '(':       # :nth-child(n) and friends: skip the argument
                    i = sel.index(')', i) + 1
        elif ch.isalpha() and (i == 0 or sel[i - 1] in ' >+~('):
            c += 1
            while i < len(sel) and (sel[i].isalnum() or sel[i] in '-_'):
                i += 1
        else:
            i += 1
    return a, b, c


def _row_switches(classes: set[str], n: int, filtered: bool) -> set[int]:
    """Runs the cascade of every rule in styles.css that sets an equal-rows switch (--_dk) on a row: which column
    counts end up switched off for a row with these classes, n children, and (filtered) some of them filtered out.
    The winner of each property is the matching rule with the highest specificity, then the latest in the file."""
    won: dict[int, tuple] = {}
    for order, (ctx, sel, body) in enumerate(_rules(STYLES)):
        if ctx or '--_d' not in body or '>' in sel.replace('(>', '('):
            continue
        for part in [p.strip() for p in re.split(r',\s*(?![^()]*\))', sel)]:
            head = re.match(r':is\(([^)]*)\)', part)
            if not head or not ({x.strip().lstrip('.') for x in head.group(1).split(',')} & classes):
                continue
            hits = re.findall(r':has\(> ([^)]*\)?)\)', part)
            ok = True
            for h in hits:
                count = re.fullmatch(r':last-child:nth-child\((\d+)\)', h)
                if count:
                    ok = ok and int(count.group(1)) == n
                elif h == '.is-filtered-out':
                    ok = ok and filtered
                else:
                    ok = False
            if not ok:
                continue
            key = (_specificity(part), order)
            for k, value in re.findall(r'--_d(\d): ([^;]+);', body):
                if int(k) not in won or key >= won[int(k)][0]:
                    won[int(k)] = (key, value.strip())
    return {k for k, (_key, value) in won.items() if value == '99999px'}


def test_a_live_filter_turns_the_row_switches_off_in_even_rows_too():
    """FD-02: while main.js hides tiles (.is-filtered-out, display: none), the equal-rows switches are chosen from the
    total child count, hidden tiles included, so they would hold the wrong column counts off. The filter reset must
    win over every rule that turns a switch on, the grid--even and tiles--even rules included: same specificity,
    later in the file. Replayed with the engine's own sum: a grid--even list of 3 with 1 filtered out shows its 2
    visible tiles side by side wherever two columns fit (it showed them one per row while the even rule won), and so
    do 5 with 2 filtered out and 7 with 2 filtered out."""
    reset = _row_list() + ':has(> .is-filtered-out):has(> .is-filtered-out)'
    css = _css(STYLES)
    for n in range(3, 9):
        even = f':is(.tiles--even, .grid--even):has(> :last-child:nth-child({n}))'
        assert _specificity(reset) >= _specificity(even), n
        assert css.index(reset) > css.index(even), 'the filter reset comes after the grid--even rules'
    for cls in ({'grid', 'grid--even'}, {'tiles', 'tiles--even'}, {'grid', 'grid--center', 'grid--even'}):
        for n in range(3, MAX_N + 1):
            assert _row_switches(cls, n, True) == set(), (cls, n)
        assert _row_switches(cls, 3, False) == {2}, 'unfiltered, three even steps never sit 2 + 1'
    # the engine's sum for the tiles that show: hidden tiles take no room, the switches are those of the filtered row
    gap, tile_min = 20.0, 300.0
    width = 2 * tile_min + gap + 10                                   # two columns fit, three do not
    for n, hidden in ((3, 1), (5, 2), (7, 2)):
        visible = n - hidden
        off = {visible: sorted(_row_switches({'grid', 'grid--even'}, n, True))}
        bases = _bases(visible, width, tile_min, gap, 4, off, {})
        assert bases == [(width - gap) / 2] * visible, (n, hidden, bases)
        # the bug the order fixes: the even rule's switches for the full count would leave one tile per row
        wrong = {visible: sorted(_row_switches({'grid', 'grid--even'}, n, False))}
        if 2 in wrong[visible]:
            assert _bases(visible, width, tile_min, gap, 4, wrong, {})[0] == width


def test_the_old_names_and_modifiers_still_work():
    """Nothing breaks before a page is converted: the old class names are rows on the same engine, the ceilings and
    size classes set the engine's properties, and the size classes stand before the ceilings so that
    "grid--min-sm grid--max-4" keeps its ceiling of four."""
    css = _css(STYLES)
    for n in range(1, 7):
        assert f'--tile-max-cols: {n};' in _rule(STYLES, f'.tiles--max-{n}, .grid--max-{n}')
    small = _rule(STYLES, '.tiles--sm, .grid--min-sm, .stat-strip')
    wide = _rule(STYLES, '.tiles--lg, .grid--min-lg, .faq-grid')
    assert '--tile-text: 11ch' in small and '--tile-max-cols: 6' in small
    assert '--tile-text: 40ch' in wide and '--tile-max-cols: 3' in wide
    assert css.index('.tiles--sm, .grid--min-sm, .stat-strip {') < css.index('.tiles--max-1, .grid--max-1 {')
    assert 'justify-content: center' in _rule(STYLES, '.tiles--center, .grid--center, .person-grid')
    assert 'flex-grow: 0' in _rule(STYLES, '.tiles--center > *, .grid--center > *, .person-grid > *')
    # the legacy ceilings page CSS still writes act as ceilings only, and a nested row starts clean
    row = _rule(STYLES, _row_list())
    assert '--cols: initial' in row and '--cap: initial' in row
    assert "'.tiles > *'" in MAIN_JS.read_text(encoding='utf-8'), 'tiles reveal on scroll like every other row'


def test_shared_components_sit_on_the_engine():
    """The shared components every page uses: stat rows are sized by their numbers, the people row is centered, staff
    panels and numbered steps are tile rows, and the icon row is an intrinsic row with a minimum in ch."""
    stats = _rule(STYLES, ':is(.tiles, .grid, .stat-strip):has(> .stat)')
    assert '--tile-min: max(' in stats and 'var(--tile-text)' in stats and 'var(--fs-stat)' in stats
    assert '--tile-text: 26ch' in _rule(STYLES, '.person-grid')
    panels = _rule(STYLES, '.admin-grid')
    assert '--tile-text: 40ch' in panels and '--tile-max-cols: 3' in panels and 'grid-template-columns' not in panels
    assert 'display: flex' in _rule(STYLES, '.steps:is(.grid, .tiles)')
    assert 'display: flex' in _rule(STYLES, '.icon-row:is(.grid, .tiles)')
    icons = _rule(STYLES, '.icon-row')
    assert re.search(r'--tile-text: \d+ch', icons) and 'minmax(min(100%, var(--tile-min)), 1fr)' in icons
    # callouts side by side are tiles: the row's gap is the only space between them (their own bottom margin is off)
    assert 'margin-bottom: 0' in _rule(STYLES, ':is(.grid, .tiles) > .callout')


# ------------------------------------------------------------------------------------- R1 and R2: every stylesheet
def _all_sheets():
    return [STYLES] + sorted(PAGES.glob('*.css'))


def test_every_declared_tile_minimum_follows_the_font():
    """Wherever a stylesheet sets the engine's properties, the text column is in ch (so zoom and a large base font drop
    columns instead of squeezing text), the ceiling is a plain number the engine and the audit can read, and a
    minimum set directly is in font units."""
    seen = 0
    for sheet in _all_sheets():
        for _ctx, sel, body in _rules(sheet):
            for value in _decl(body, '--tile-text'):
                seen += 1
                assert re.fullmatch(r'\d+(\.\d+)?ch', value), f'{sheet.name}: {sel} sets --tile-text: {value} (use ch)'
            for value in _decl(body, '--tile-max-cols'):
                assert re.fullmatch(r'[1-8]', value), f'{sheet.name}: {sel} sets --tile-max-cols: {value} (a plain number, 1 to 8)'
            for value in _decl(body, '--tile-min'):
                assert re.search(r'\d(ch|rem|em)\b|var\(--tile-text\)|var\(--fs-', value), f'{sheet.name}: {sel} sets --tile-min: {value}'
                assert '%' not in value and 'vw' not in value, f'{sheet.name}: {sel}: a minimum never depends on the viewport or the row'
    assert seen >= 5


def test_no_engine_property_is_set_by_a_viewport_breakpoint():
    """R1: a tile never keeps a width only because a viewport breakpoint says so. The engine's properties are set once
    per family; a media query that changes them would bring the viewport back in."""
    bad = []
    for sheet in _all_sheets():
        for ctx, sel, body in _rules(sheet):
            if '@media' in ctx and re.search(r'\((?:min|max)-width', ctx) and re.search(r'--tile-(text|min|max-cols|chrome|max):', body):
                bad.append(f'{sheet.name}: {ctx} {{ {sel} }}')
    assert not bad, bad


# rows of form fields, key-and-value pairs, and page layouts are not tile rows (tiles-spec.md, section 5)
NOT_TILE_ROWS = {'.facts--columns', '.admin-field-grid', '.admin-field-grid--2', '.media-duo', '.field-row', '.admin-list-fields'}


def test_core_css_has_no_fixed_column_count_and_no_pixel_minimum_for_tiles():
    """In the shared stylesheet no tile family gets a literal column count, the old --cols and --cap are never set,
    and every intrinsic (auto-fit, auto-fill) row has its minimum in font units."""
    # styles.css only: the footer (shell.css) keeps its hand-set columns so the legal line stays on one line from 1280px
    for ctx, sel, body in _rules(STYLES):
        if any(s.strip() in NOT_TILE_ROWS for s in sel.split(',')):
            continue
        where = f'styles.css: {ctx} {sel}'.strip()
        assert not re.search(r'grid-template-columns:\s*repeat\(\s*\d', body), where + ': a literal column count'
        for value in _decl(body, 'grid-template-columns'):
            if 'auto-fi' in value:
                assert not re.search(r'\d+px', value), where + ': a pixel minimum (use ch or rem)'
    for _ctx, sel, body in _rules(STYLES):
        for prop in ('--cols', '--cap'):
            assert all(v == 'initial' for v in _decl(body, prop)), f'styles.css sets {prop} in {sel}'


# ---------------------------------------------------------------------------------------------- R3: wrapping policy
TILE_ROOTS = ('.grid > *', '.tiles > *', '.card', '.stat', '.callout', '.accordion', '.aside-card', '.facts--card',
              '.timeline-item', '.steps > li', '.event-item', '.doc-row', '.person-card', '.form-card', '.empty',
              '.result-item', '.icon-row > *', '.admin-panel', '.admin-tile', '.admin-block', '.admin-list-row', '.modal-box',
              '[class$="-card"]', '[class$="-tile"]', '[class$="-step"]', '[class$="-way"]', '[class$="-point"]')


def test_tile_text_wraps_greedily_in_the_shared_stylesheet():
    """Running text has no text-wrap rule; display text outside tiles balances through --wrap-display; one rule turns
    that off on every tile root and lifts the reading-measure cap of the shared text classes inside a tile."""
    css = _css(STYLES)
    values = set(re.findall(r'text-wrap(?:-style)?:\s*([^;}]+)', css))
    assert values <= {'var(--wrap-display, balance)', 'wrap', 'nowrap'}, values
    assert 'p, li, dd, figcaption {' not in css, 'the rule behind the Judge card is gone'
    policy = [(sel, body) for _ctx, sel, body in _rules(STYLES) if '--wrap-display: wrap' in body]
    assert len(policy) == 1
    sel, body = policy[0]
    assert sel.startswith(':where('), 'zero specificity: a tile that sets white-space: nowrap on itself still wins'
    listed = [s.strip() for s in sel[len(':where('):-1].split(',')]
    for root in TILE_ROOTS:
        assert root in listed, f'{root} is not a tile root in the wrapping policy'
    assert 'text-wrap: wrap' in body and '--text-cap: none' in body
    for heading in ('h1, h2, h3, h4, h5, h6', '.h1, .h2, .h3, .h4', '.display', '.balance', '.section-head .lead'):
        assert 'text-wrap: var(--wrap-display, balance)' in _rule(STYLES, heading), heading
    assert 'max-width: var(--text-cap, var(--measure))' in _rule(STYLES, '.prose')
    assert 'max-width: var(--text-cap, var(--measure))' in _rule(STYLES, '.measure')
    assert 'max-width: var(--text-cap, 62ch)' in _rule(STYLES, '.lead')


def test_shared_tile_text_has_no_cap_narrower_than_its_tile():
    """The tile is the measure. A ch cap on the text inside a card, a person card, an accordion, or a stat broke its
    lines before the tile's edge; where long prose needs a reading width, the tile (or its list) is capped instead."""
    for ctx, sel, body in _rules(STYLES):
        parts = [s.strip() for s in sel.split(',')]
        if any(re.search(r'\.(card--center|icon-card) > p$|^\.person-bio$|^\.accordion-body\b|\.stat-(number|label|note|asof)$', s) for s in parts):
            assert not re.search(r'max-(width|inline-size):\s*\d+(ch|px)', body), f'{ctx} {sel}'
            assert 'text-wrap' not in body, f'{ctx} {sel}'
    faq = _css(PAGES / 'faq.css')
    assert '.faq-band .accordion-body' not in faq, 'the answer fills its tile'
    assert re.search(r'max-width: \d+ch', _rule(PAGES / 'faq.css', '.faq-band .faq-list')), 'the list of tiles is capped, in ch'


def test_container_queries_have_their_containers():
    """Where a family keeps a container query (or sizes text in cqi), the container exists: a named query names a
    declared container, and the stat tiles that size word-length values in cqi are size containers."""
    declared, used = set(), set()
    for sheet in _all_sheets():
        css = _css(sheet)
        declared |= set(re.findall(r'container-name:\s*([\w-]+)', css)) | set(re.findall(r'container:\s*([\w-]+)\s*/', css))
        used |= {(sheet.name, name) for name in re.findall(r'@container\s+([a-z][\w-]*)\s*\(', css) if name not in ('not', 'and', 'or')}
    missing = sorted(f'{sheet}: {name}' for sheet, name in used if name not in declared)
    assert not missing, missing
    assert 'cqi' in _rule(STYLES, '.stats--words .stat-number')
    assert 'container-type: inline-size' in _rule(STYLES, '.stats--band > .stat, .stats--tiles > .stat')


# --------------------------------------------------------------------------------------------------- rendered pages
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}


class _Node:
    def __init__(self, tag, classes, parent):
        self.tag, self.classes, self.parent, self.kids = tag, classes, parent, []


class _Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node('root', [], None)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        node = _Node(tag, (dict(attrs).get('class') or '').split(), self.cur)
        self.cur.kids.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        self.cur.kids.append(_Node(tag, (dict(attrs).get('class') or '').split(), self.cur))

    def handle_endtag(self, tag):
        node = self.cur
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.cur = node.parent


def _nodes(html: str):
    tree = _Tree()
    tree.feed(html)
    stack = [tree.root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(node.kids)


def _modifiers_defined() -> set[str]:
    return set(re.findall(r'\.((?:grid|tiles)--[\w-]+)', _css(STYLES)))


# Rows of shared tiles that a page stylesheet still lays out by hand. Each is on the conversion list of its page owner
# (tiles-spec.md, section 5): add "grid" to the element, delete its grid-template-columns and @media steps, and remove
# the name from this set.
PENDING_ROWS: set[str] = set()      # every row is converted (the last two were the CalGames alliances and host lists)
KEY_PAGES = ('/', '/volunteer', '/calgames', '/calgames/2026', '/resources', '/contact', '/about', '/conference', '/styleguide')
STAFF_PAGES = ('/staff', '/staff/documents', '/staff/account')
SHARED_TILES = ('card', 'stat', 'person-card', 'admin-panel', 'admin-tile')


def _check_page(html: str, path: str):
    defined = _modifiers_defined()
    rows = 0
    for node in _nodes(html):
        classes = set(node.classes)
        is_row = bool(classes & set(ROW_CLASSES))
        rows += is_row
        for token in classes:
            if token.startswith(('grid--', 'tiles--')):
                assert token in defined, f'{path}: {token} is not a class of the tile engine'
                assert classes & {'grid', 'tiles'}, f'{path}: {token} without grid or tiles on the same element'
        for family in SHARED_TILES:
            if sum(family in kid.classes for kid in node.kids) >= 2 and not is_row:
                assert classes & PENDING_ROWS, f'{path}: {len(node.kids)} .{family} tiles side by side in <{node.tag} class="{" ".join(node.classes)}">, which is not a tile row'
    return rows


def test_key_pages_put_their_tiles_in_engine_rows(app, client):
    """Rendered markup: two or more shared tiles (cards, stats, person cards, staff panels and counters) that sit
    side by side sit in a tile row, and every engine modifier in the markup exists and rides on grid or tiles."""
    for path in KEY_PAGES:
        r = client.get(path)
        assert r.status_code == 200, path
        rows = _check_page(r.get_data(as_text=True), path)
        assert rows >= 1 or path == '/contact', f'{path} has no tile row'      # Contact is a form page with no tile row
    do_login(client)
    for path in KEY_PAGES[:6] + STAFF_PAGES:        # signed in: the hidden-feature previews and the staff pages
        r = client.get(path)
        assert r.status_code == 200, path
        _check_page(r.get_data(as_text=True), path)


def test_every_engine_modifier_in_a_template_exists():
    defined = _modifiers_defined()
    for template in sorted(TEMPLATES.rglob('*.html')):
        for value in re.findall(r'class="([^"]*)"', template.read_text(encoding='utf-8')):
            for token in re.findall(r'(?<![\w-])((?:grid|tiles)--[a-z0-9-]+)(?![\w-]*[{%])', value):
                assert token in defined, f'{template.name}: {token}'


def test_the_style_guide_documents_the_engine(client):
    html = client.get('/styleguide').get_data(as_text=True)
    for name in ('--tile-text', '--tile-chrome', '--tile-min', '--tile-max-cols', '--tile-max', 'grid--min-sm', 'grid--min-lg', 'grid--center'):
        assert f'<code>{name}</code>' in html, name
    assert 'class="sg-resize"' in html, 'a box the reader can drag, to watch the columns follow the box'
    resize = _rule(STYLES, '.sg-resize')
    assert 'resize: horizontal' in resize and 'overflow: auto' in resize and 'padding' in resize


def test_the_judge_card_text_has_no_wrapping_rule_left_in_the_shared_css(client):
    """The owner's screenshot: "Interview teams and choose awards." in a role card. The card is a .card in a .grid, so
    the engine sizes it and nothing in the shared stylesheet may balance or prettify its paragraph."""
    html = client.get('/volunteer').get_data(as_text=True)
    assert 'Interview teams and choose awards.' in html
    assert re.search(r'<div class="grid grid--center">\s*<\w+ class="card[^"]*vol-role', html)
    for _ctx, sel, body in _rules(STYLES):
        if re.search(r'text-wrap:\s*(balance|pretty)', body):
            raise AssertionError(f'{sel} still balances or prettifies text')


# -------------------------------------------------------------------------------- what the page stylesheets still carry
# Budgets, per page stylesheet: (text-wrap balance or pretty declarations, legacy --cols or --cap assignments), counted
# when the engine landed. They only go down. A page owner who converts a family deletes the rules the tile audit names
# and lowers the numbers; a new balance or pretty rule is allowed only for display text OUTSIDE a tile (a centered
# band lead, a page-head title), and then the number is raised on purpose, with the reason in the commit.
# conference.css keeps --cols on .conference-session for its own container-query engine: not counted.
BUDGET = {
    'about.css': (4, 0), 'auth.css': (0, 0), 'calendar.css': (0, 0), 'calgames.css': (0, 0), 'cms.css': (3, 0),
    'collateral.css': (1, 0), 'conference.css': (0, 0), 'contact.css': (1, 0), 'faq.css': (0, 0), 'home.css': (2, 0),
    'merch.css': (0, 0), 'privacy.css': (2, 0), 'resources.css': (0, 0), 'search.css': (1, 0), 'shell.css': (4, 0),
    'sponsor.css': (2, 0), 'staff.css': (0, 0), 'trust.css': (1, 0), 'volunteer.css': (0, 0),
}


def _carried(sheet: Path) -> tuple[int, int]:
    wraps = legacy = 0
    for _ctx, sel, body in _rules(sheet):
        wraps += len(re.findall(r'text-wrap(?:-style)?:\s*(?:balance|pretty)', body))
        if '.conference-session' not in sel:
            legacy += len(_decl(body, '--cols')) + len(_decl(body, '--cap'))
    return wraps, legacy


def test_page_stylesheets_carry_no_more_of_the_old_system_than_before():
    over = []
    for sheet in sorted(PAGES.glob('*.css')):
        wraps, legacy = _carried(sheet)
        max_wraps, max_legacy = BUDGET.get(sheet.name, (0, 0))
        if wraps > max_wraps:
            over.append(f'{sheet.name}: {wraps} text-wrap balance or pretty declarations (budget {max_wraps}). Tile text wraps greedily (R3).')
        if legacy > max_legacy:
            over.append(f'{sheet.name}: {legacy} --cols or --cap assignments (budget {max_legacy}). Use --tile-text and --tile-max-cols (R2).')
    assert not over, '\n'.join(over)
