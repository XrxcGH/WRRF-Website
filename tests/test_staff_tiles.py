"""Staff area on the fluid tile system (the tile rules of tests/test_fluid_tiles.py, applied to /staff/*).

Owner: "Why do some tiles wrap their text early?" and "Fix all tiles to have dynamic widths, flexible number of
columns, flexible sentence length without early wrapping". On the staff pages that meant:

  R3  two rules balanced or "prettified" every hint, caption and note in the staff area, and 88ch caps stopped a hint
      before its block ended (more than half of all early wraps on the site): staff text now wraps greedily.
  R2  the dashboard panels, the count tiles, the feeds in columns, the editor's two columns and the photo groups were
      laid out by screen width (768, 1024, 1600, 1920 and 2400px steps, or rem steps the growing text outran): each now
      follows the width of its own row, counted in ch.

The rendered pages are measured by the tile audit. These checks hold the decisions in the stylesheet and the markup,
and replay the engine's column rule with the site's own tokens for the widths that used to go wrong.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from cms_support import admin_client

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
STYLES = CSS_DIR / 'styles.css'
STAFF = CSS_DIR / 'pages' / 'staff.css'
COLLATERAL = CSS_DIR / 'pages' / 'collateral.css'
TEMPLATES = ROOT / 'app' / 'templates' / 'admin'
CH = 0.566          # the width of "0" in Barlow, in em: what 1ch is in the body font (the tile audit measures the same)


def _css(path: Path) -> str:
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)


def _rules(path: Path):
    """(selector, declarations) of every style rule, innermost blocks included."""
    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', _css(path)):
        yield ' '.join(m.group(1).split(';')[-1].split()), m.group(2)


def _rule(path: Path, selector: str) -> str:
    found = [body for sel, body in _rules(path) if sel == selector]
    assert found, f'no rule for {selector} in {path.name}'
    return ' '.join(found)


# ---------------------------------------------------------------------------------------------- the site's own tokens
def _px(length: str) -> float:
    length = length.strip()
    return float(length[:-3]) * 16 if length.endswith('rem') else float(length[:-2])


def _clamp(expr: str):
    """clamp(low, [base +] Nvw, high) as a function of the viewport width in px."""
    low, mid, high = (part.strip() for part in re.fullmatch(r'clamp\((.*)\)', expr.strip()).group(1).split(','))
    base, vw = re.fullmatch(r'(?:(.+?)\s*\+\s*)?([\d.]+)vw', mid).groups()
    return lambda width: min(max(_px(low), (_px(base) if base else 0) + float(vw) * width / 100), _px(high))


def _token(name: str):
    return _clamp(re.search(re.escape(name) + r':\s*(clamp\([^;]+\));', _css(STYLES)).group(1))


FONT, PAD_CARD, GRID_GAP, FS_STAT = _token('--fs-base'), _token('--pad-card'), _token('--grid-gap'), _token('--fs-stat')


def _gutter(width: float) -> float:
    css = _css(STYLES)
    for step in (2400, 1920):          # the two wide steps set the gutter outright
        fixed = re.search(r'@media \(min-width: %dpx\) \{ :root \{[^}]*--gutter: (\d+)px' % step, css)
        if width >= step and fixed:
            return float(fixed.group(1))
    return _token('--gutter')(width)


def _staff_row(width: float) -> float:
    """The width of the staff main column (what a row of staff tiles gets) at a viewport width: the band's gutters,
    and from 1024px the sidebar and the gap beside it."""
    row = width - 2 * _gutter(width)
    if width >= 1024:
        sidebar = _clamp(re.search(r'\.admin-shell \{ grid-template-columns: (clamp\([^)]*\)) minmax', _css(STAFF)).group(1))
        gap = _clamp(re.search(r'\.admin-shell \{[^}]*gap: var\(--space-5\) (clamp\([^)]*\))', _css(STYLES)).group(1))
        row -= sidebar(width) + gap(width)
    return row


def _columns(row: float, tile_min: float, gap: float, ceiling: int) -> int:
    """The engine's rule: the largest k, up to the ceiling, for which k tiles of the minimum and their gaps fit the row."""
    return max(k for k in range(1, ceiling + 1) if k == 1 or k * tile_min + (k - 1) * gap <= row)


def _ch(body: str, prop: str) -> float:
    return float(re.search(re.escape(prop) + r': ([\d.]+)ch', body).group(1))


def test_the_token_model_matches_the_measured_staff_column():
    """The tile audit measured the staff main column from 288px (a 320px phone) to 2032px (a 2560px screen)."""
    assert round(_staff_row(320)) == 288 and round(_staff_row(2560)) == 2032


def test_the_sidebar_column_grows_with_the_browser_font():
    """VB-03: at a 20px root font the sidebar kept its 264px pixel floor and cut "Sponsors and Partners" at 1440px.
    Its bounds are in rem (the same 264px and 320px at the default 16px), so the column follows the font."""
    shell = re.search(r'\.admin-shell \{ grid-template-columns: (clamp\([^)]*\)) minmax', _css(STAFF)).group(1)
    assert shell == 'clamp(16.5rem, 18vw, 20rem)'
    assert 'px' not in shell
    assert round(_staff_row(768)) == 707 and round(_staff_row(1280)) == 883 and round(_staff_row(1440)) == 1029


# ------------------------------------------------------------------------------------------------------ R3: wrapping
def test_staff_text_wraps_greedily():
    """No staff rule balances or prettifies text any more. `.admin-main :is(.caption, .field-hint, .admin-note)
    { text-wrap: balance }` and `.admin-main :is(p, li, dd) { text-wrap: pretty }` alone caused more than half of the
    early wraps the audit found on the whole site; table cells, empty states, the tile notes, the status key and
    the document titles had their own."""
    for sel, body in _rules(STAFF):
        assert not re.search(r'text-wrap(?:-style)?:\s*(?:balance|pretty)', body), f'{sel} breaks a line early'
    css = _css(STAFF)
    assert '.admin-main :is(p, li, dd)' not in css and '.admin-main :is(.caption, .field-hint, .admin-note)' not in css
    # the one wrapping rule left keeps a short name whole (the kind of an event), which is not an early wrap
    assert 'text-wrap: nowrap' in _rule(STAFF, '.admin-table--list.admin-table--events tbody td[data-label="Kind"]')
    for sel in ('.lists-checks li > span:not(.visually-hidden)', '.lists-problems li'):      # Staff > Mailing Lists
        assert 'text-wrap' not in _rule(COLLATERAL, sel), sel


def test_no_measure_caps_text_inside_a_staff_tile():
    """The tile is the measure. An 88ch cap on a hint inside a wider block (or on the callout's sentences, the copy
    notes, the release text, a hint under a full-width field) stopped the line before the box ended. The only ch cap
    left in staff.css is on the page head's caption, which is display text outside any tile."""
    capped = [sel for sel, body in _rules(STAFF) if re.search(r'max-(?:width|inline-size):\s*\d+ch', body)]
    assert capped == ['.admin-head-main > :is(.caption, .admin-note)'], capped
    # the message text fills its tinted box: no staff rule narrows it (the 80ch end padding is gone, see
    # test_a_message_fills_its_tinted_box)
    for sel, body in _rules(STAFF):
        if 'admin-message-text' in sel:
            assert not re.search(r'max-(?:width|inline-size)|padding-inline-end|\d+ch', body), sel


# --------------------------------------------------------------------------------------- R2: the dashboard's panels
def test_dashboard_panels_are_an_engine_row_that_pairs_only_when_two_fit(app):
    html = admin_client(app).get('/staff').get_data(as_text=True)
    assert '<div class="grid admin-dash">' in html
    dash = _rule(STAFF, '.admin-dash')
    assert '--tile-max-cols: 2' in dash and 'display' not in dash and 'grid-template-columns' not in dash
    assert 'flex-basis: 100%' in _rule(STAFF, '.admin-dash > :is(.admin-dash-pages, .admin-dash-activity)')
    assert not re.search(r'@media[^{]*\{\s*\.admin-dash', _css(STAFF)), 'no screen step lays the dashboard out'
    text = _ch(dash, '--tile-text')

    def pair(width: float) -> int:
        tile_min = text * CH * FONT(width) + 2 * PAD_CARD(width)
        return _columns(_staff_row(width), tile_min, GRID_GAP(width), 2)

    # the squeeze the audit found: two 308px columns at 768px broke "WRRF Workshop Series 2026: Hardware Day" (34ch)
    assert pair(768) == 1 and pair(1024) == 1, 'a row narrower than two panels of text stacks them'
    assert pair(960) == 2 and pair(1280) == 2 and pair(1440) == 2 and pair(2560) == 2
    for width in (960, 1280, 1440, 1920, 2560):         # side by side, each panel holds the 34ch event title on one line
        column = (_staff_row(width) - GRID_GAP(width)) / 2 - 2 * PAD_CARD(width) - 2
        assert column >= 34.1 * CH * FONT(width), width


def test_count_tiles_follow_their_row_and_never_squeeze_a_note(app):
    html = admin_client(app).get('/staff').get_data(as_text=True)
    assert '<div class="grid admin-tiles">' in html and html.count('class="admin-tile"') == 8
    tiles = _rule(STAFF, '.admin-tiles')
    assert '--tile-max-cols: 4' in tiles and '--cap' not in tiles and '--cols' not in tiles
    assert '--tile-min: max(calc(var(--tile-text) + var(--tile-chrome)), calc(2.4 * var(--fs-stat) + var(--tile-chrome)))' in tiles
    text = _ch(tiles, '--tile-text')
    pad = _clamp(re.search(r'--admin-tile-pad: (clamp\([^)]*\))', tiles).group(1))
    assert 'padding: var(--admin-tile-pad)' in _rule(STAFF, '.admin-tiles > .admin-tile')
    assert pad(320) >= 12 and pad(1440) >= 16, 'the spacing standard: 12px inside a filled box on a phone, 16px on a desktop'

    def layout(width: float):
        chrome = 2 * pad(width) + 6
        tile_min = max(text * CH * FONT(width), 2.4 * FS_STAT(width)) + chrome
        cols = _columns(_staff_row(width), tile_min, GRID_GAP(width), 4)
        return cols, (_staff_row(width) - (cols - 1) * GRID_GAP(width)) / cols - chrome

    expect = {320: 1, 390: 1, 430: 2, 600: 2, 768: 3, 1024: 2, 1280: 3, 1440: 4, 1920: 4, 2560: 4}
    assert {width: layout(width)[0] for width in expect} == expect
    for width in expect:
        cols, column = layout(width)
        # a four-digit count (about 2.3em of the count's size) always has its room, without a smaller font
        assert column >= 2.3 * FS_STAT(width), width
        if cols > 1:        # side by side, a tile's text column holds a 17ch note ("From the Field gallery") on one line
            assert column >= text * CH * FONT(width) - 0.5, width
    # one tile per row (phones): the count sits beside its label and note. The step is the engine's own: the row is
    # narrower than two tiles (twice the text and 30px of padding and border) and the 14px gap between them
    phone = re.search(r'@container admin-tiles \(max-width: calc\((\d+)ch \+ ([\d.]+)px\)\) \{(.*?)\n\}', STAFF.read_text(encoding='utf-8'), re.S)
    assert phone and float(phone.group(1)) == 2 * text and 73 < float(phone.group(2)) < 74
    assert 'container: admin-tiles / inline-size' in tiles
    assert 'grid-template-columns: calc(2.4 * var(--fs-stat)) minmax(0, 1fr)' in phone.group(3)


def test_feeds_in_columns_need_no_query():
    """Not Published Yet and Recent Activity: CSS columns of at least 38ch, four at most. The steps used to be 40, 62
    and 96rem of panel, which the growing text outran (a 322px column broke the longest switch name, "Printable
    volunteer flyer and sponsor one-pager", 37.5ch; at 36ch the audit still found it 3px short at 820 and 1920px)."""
    feed = _rule(STAFF, '.admin-feed.admin-feed--columns')
    assert 'display: block' in feed
    count, width = re.search(r'columns: (\d) ([\d.]+)ch', feed).groups()
    assert count == '4' and float(width) >= 37.5, 'a column holds the longest switch name on one line'
    css = _css(STAFF)
    assert not re.search(r'@(?:container|media)[^{]*\{\s*\.admin-feed(?:--columns|\.admin-|\s*\{)', css), 'no query sets the feed columns'
    assert '.admin-feed.admin-hidden-list' not in css, 'both feeds share the one rule'
    assert 'break-inside: avoid' in _rule(STAFF, '.admin-feed--columns > .admin-feed-item, .admin-feed--columns > .admin-feed-item:first-child, '
                                                 '.admin-feed--columns > .admin-feed-item:last-child')
    for name in ('admin-feed admin-feed--columns admin-hidden-list', 'admin-feed admin-feed--columns'):
        assert f'class="{name}"' in (TEMPLATES / 'dashboard.html').read_text(encoding='utf-8')


# ------------------------------------------------------------------------------------------- R1, R2: the content editor
def test_the_editor_pairs_its_blocks_by_its_own_width():
    """Two columns of one-line blocks as soon as the FORM holds them (a container query in ch), not from a 1920px
    screen; and no 80rem stop that left the page's right side empty between 1700 and 1919px."""
    raw = STAFF.read_text(encoding='utf-8')
    assert '.admin-content-form { container: content-form / inline-size; }' in raw
    step = re.search(r'@container content-form \(min-width: (\d+)ch\) \{\s*\.admin-blocks \{ display: grid; grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);', raw)
    assert step, 'the two-column editor is a container query on the form'
    need = float(step.group(1))
    for sheet in (STAFF, STYLES):
        for sel, body in _rules(sheet):
            if '.admin-content-form' in sel or '.admin-blocks' == sel:
                assert 'max-width' not in body and 'max-inline-size' not in body, f'{sheet.name}: {sel}'
    assert not re.search(r'@media[^{]*\{\s*(?:\.admin-main:has\(\.admin-content-form\)|\.admin-blocks)', _css(STAFF))

    def two(width: float) -> bool:
        return _staff_row(width) >= need * CH * FONT(width)

    assert not two(1280) and not two(1440) and not two(1600)
    assert two(1920) and two(2560)
    assert two(1700), 'the room the 80rem stop used to leave empty now holds the second column'
    # each column still holds a typical hint (the p50 hint is 30ch, the gap between the columns is --space-7, 48px)
    assert (need * CH * FONT(1700) - 48) / 2 >= 50 * CH * FONT(1700)


def test_not_published_callout_lists_its_switches_by_its_own_width():
    assert ('grid-template-columns: repeat(auto-fit, minmax(min(100%, 72ch), 1fr))' in _rule(STAFF, '.admin-hidden-banner > ul'))
    assert not re.search(r'@media[^{]*\{\s*\.admin-hidden-banner', _css(STAFF))


# ----------------------------------------------------------------------------------------------------- R2: photos
def test_photo_groups_are_an_engine_row_and_cards_keep_one_size(app):
    html = admin_client(app).get('/staff/photos').get_data(as_text=True)
    assert '<div class="admin-grid admin-photo-groups">' in html
    groups = _rule(STAFF, '.admin-photo-groups')
    assert '--tile-max-cols: 3' in groups and 'grid-template-columns' not in groups and 'display' not in groups
    assert not re.search(r'@media[^{]*\{\s*\.admin-photo-groups', _css(STAFF)), 'no screen step lays the groups out'
    # a panel's text column is two photo cards and the gap between them: 2 x (30ch + 2 x 12px + 2px) + 16px, the
    # ch part as the text column and the px part with the panel's padding as its chrome
    assert '--tile-text: 60ch' in groups
    assert '--tile-chrome: calc(2 * var(--pad-card) + 4 * var(--space-3) + 4px + var(--space-4))' in groups
    cards = _rule(STAFF, '.admin-media-grid')
    assert '--tile-text: 30ch' in cards and '--tile-chrome: calc(2 * var(--space-3) + 2px)' in cards
    # the photo cards: an intrinsic row (the panel's width decides), one size down the list; a lone photo keeps the
    # card size (auto-fill) instead of filling the panel. A card is at least its button row (16rem) and a 30ch caption
    assert 'repeat(auto-fill, minmax(min(100%, max(16rem, var(--tile-text) + var(--tile-chrome))), 1fr))' in cards

    def card(width: float) -> float:
        return max(16 * 16, 30 * CH * FONT(width) + 26)

    def across(width: float) -> int:
        text = 60 * CH * FONT(width) + 68
        return _columns(_staff_row(width), text + 2 * PAD_CARD(width), 24, 3)      # the gap is --space-5

    assert across(1280) == 1 and across(1440) == 1 and across(2560) == 2
    for width in (1280, 1440, 1600, 1700, 1920, 2560):
        panel = (_staff_row(width) - (across(width) - 1) * 24) / across(width) - 2 * PAD_CARD(width) - 2
        # a group never shows its photos one per row while it shares the row, and a 29ch caption fits its card
        assert panel >= 2 * card(width) + 16, width
        assert card(width) - 26 >= 29.4 * CH * FONT(width) * 0.875, width


# ------------------------------------------------------------------------------------------- rendered staff pages
STAFF_PAGES = ('/staff', '/staff/content', '/staff/events', '/staff/people', '/staff/documents', '/staff/messages',
               '/staff/users', '/staff/account', '/staff/activity', '/staff/pages', '/staff/photos', '/staff/sponsors',
               '/staff/lists', '/staff/print-codes')


@pytest.mark.parametrize('path', STAFF_PAGES)
def test_staff_pages_put_side_by_side_panels_and_counters_in_engine_rows(app, path):
    """Every element that holds two or more staff panels or count tiles as direct children is a tile row of the engine
    (grid or admin-grid), or the one page layout that stacks its panels at full width on purpose (Mailing Lists)."""
    html = admin_client(app).get(path).get_data(as_text=True)
    assert 'css/pages/staff.css' in html
    for m in re.finditer(r'<(?:div|ul|ol|section) class="([^"]*)">\s*<(?:section|a|details|form|div) class="(?:form )?(admin-panel|admin-tile)\b', html):
        classes = set(m.group(1).split())
        if m.group(2) == 'admin-tile' or classes & {'admin-dash', 'admin-photo-groups'}:
            assert classes & {'grid', 'tiles', 'admin-grid'}, f'{path}: <… class="{m.group(1)}"> holds {m.group(2)} tiles but is not a tile row'
        for token in classes:
            assert not token.startswith('grid--min-'), f'{path}: {token} on a staff row: the family sets its own --tile-text'


# ------------------------------------------------------------------------------------------- R3, R4: document folders
def test_a_folder_name_reads_on_one_line_before_the_actions_share_its_row(app):
    """Staff > Documents: Upload and Folders share an admin-grid row from about 960px. The folder name column used to
    ask for 12rem, so between 960 and 1440px (current database) "Governing Documents and Policies" (27ch in bold) broke
    in a 194px column beside its five action buttons. The name now asks for 30ch: where the panel cannot hold that and
    the actions, the actions wrap under the name (the row wraps; the cluster itself never does)."""
    html = admin_client(app).get('/staff/documents').get_data(as_text=True)
    assert re.search(r'<div class="admin-grid">\s*<section class="admin-panel" id="upload">', html)
    main = _rule(STAFF, '.admin-folder-main')
    basis = re.search(r'flex: 1 1 ([\d.]+)ch', main)
    assert basis and float(basis.group(1)) >= 28, 'the name column is sized by the text it holds, in ch'
    assert 'rem' not in main and 'px' not in main
    assert 'flex-wrap: wrap' in _rule(STYLES, '.admin-sponsor, .admin-user, .admin-folder'), 'the actions can move under the name'
    actions = _rule(STAFF, '.admin-folder > .admin-row-actions')
    assert 'flex: none' in actions and 'flex-wrap: nowrap' in actions
    # the actions drop 12px under the name (the row gap), the spacing standard between stacked controls
    assert 'gap: var(--space-3) var(--space-4)' in _rule(STYLES, '.admin-sponsor, .admin-user, .admin-folder')


# ----------------------------------------------------------------------------------------------- R3: message cards
def test_a_message_fills_its_tinted_box(app):
    """Staff > Messages: the tinted box runs to the card's edge, and since this package its text fills the box. The
    box used to hold the text at 80ch with a wide end padding, so at 2560px a line broke after "We can also" with a
    third of the box empty (seen in a screenshot with three sample messages)."""
    from app import db
    with app.app_context():
        db.run('INSERT INTO contact_messages (name, email, team, topic, subject, message, ip, user_agent, is_read, '
               'is_archived, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
               ['Alex Sample', 'alex@example.test', '', 'Sponsorship', 'Sponsoring', 'Who should we talk to about '
                'levels and timing? We can also lend a forklift for load-in.', '127.0.0.1', 'test', 0, 0, db.now_iso()])
    html = admin_client(app).get('/staff/messages').get_data(as_text=True)
    assert '<div class="admin-message-text">' in html
    for sheet in (STAFF, STYLES):
        for sel, body in _rules(sheet):
            if 'admin-message-text' in sel:
                assert not re.search(r'max-(?:width|inline-size)|padding-inline-end|\d+ch', body), f'{sheet.name}: {sel}'
